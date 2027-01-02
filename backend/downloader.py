"""Model (.pt) and Video downloader supporting Google Drive files/folders, yt-dlp, HTTP URLs, and local paths."""

from __future__ import annotations

import base64
import hashlib
import http.cookiejar
import inspect
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import unquote

import cv2
import gdown
import requests

from .config import Settings
from .log_manager import LOG

VIDEO_EXT = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v", ".ts", ".mpg", ".mpeg"}
DOWNLOAD_TRIES = 4
_URL_LOCKS_GUARD = threading.Lock()
_URL_LOCKS: Dict[str, threading.Lock] = {}


def _get_url_lock(key: str) -> threading.Lock:
    with _URL_LOCKS_GUARD:
        lock = _URL_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _URL_LOCKS[key] = lock
        return lock


def _gdown_download(**kwargs: Any) -> Any:
    """Version-safe wrapper around gdown.download across gdown 5.x, 6.x, and 7.x+."""
    sig = inspect.signature(gdown.download)
    has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
    filtered = kwargs if has_var_kw else {k: v for k, v in kwargs.items() if k in sig.parameters}
    return gdown.download(**filtered)


def _gdown_download_folder(**kwargs: Any) -> Any:
    """Version-safe wrapper around gdown.download_folder across gdown 5.x, 6.x, and 7.x+."""
    sig = inspect.signature(gdown.download_folder)
    has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
    filtered = kwargs if has_var_kw else {k: v for k, v in kwargs.items() if k in sig.parameters}
    return gdown.download_folder(**filtered)


def is_valid_pt(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size < 100_000:
        return False
    with open(path, "rb") as f_chk:
        head = f_chk.read(64).lstrip()
    return not head.startswith((b"<!DOCTYPE", b"<html", b"<HTML"))


def pick_best_pt(folder: Path, model_file: str = "") -> Optional[Path]:
    pts = [p for p in sorted(folder.rglob("*.pt")) if is_valid_pt(p)]
    if not pts:
        return None
    if model_file:
        named = [p for p in pts if p.name.lower() == model_file.lower()]
        return named[0] if named else None
    best_pts = [p for p in pts if "best" in p.stem.lower()]
    return best_pts[0] if best_pts else pts[0]


def fetch_model(settings: Settings) -> str:
    """Downloads .pt model from Google Drive folder link, file link, HTTP URL, or local path.
    Several links can be given with " | " between them: the first one that works is used."""
    src = (settings.model_link or "").strip()
    links = [link.strip() for link in src.split("|") if link.strip()]
    for k, link in enumerate(links[:-1], start=1):
        try:
            return fetch_model(replace(settings, model_link=link))
        except Exception as exc:
            LOG.warn("MODEL", f"Model link {k} of {len(links)} does not work ({type(exc).__name__}). Counting with the next one, which may be an older model.")
    src = links[-1] if links else ""
    model_file = settings.model_file
    model_dir = settings.model_dir

    if not src:
        raise ValueError(
            "MODEL_LINK is empty! Add MODEL_LINK to your GitHub Secrets (Google Drive share link or direct .pt URL)."
        )

    p = Path(src)
    if p.is_file():
        LOG.ok("MODEL", f"Using local model checkpoint: {p} ({p.stat().st_size / 1e6:.2f} MB)")
        return str(p)
    if p.is_dir():
        chosen = pick_best_pt(p, model_file)
        if not chosen:
            raise FileNotFoundError(f"No valid {model_file or '.pt'} file found inside directory: {p}")
        LOG.ok("MODEL", f"Selected model checkpoint from folder: {chosen.name} ({chosen.stat().st_size / 1e6:.2f} MB)")
        return str(chosen)
    if not src.startswith("http"):
        raise FileNotFoundError(f"Model path does not exist and is not an HTTP URL: {src}")

    # Case 1: Google Drive FOLDER link
    m_folder = re.search(r"drive\.google\.com/.*folders/([a-zA-Z0-9_-]+)", src)
    if m_folder:
        folder_id = m_folder.group(1)
        target_dir = model_dir / f"gdrive_folder_{folder_id[:10]}"
        target_dir.mkdir(parents=True, exist_ok=True)
        chosen = pick_best_pt(target_dir, model_file)
        if not chosen:
            LOG.info("MODEL", f"Inspecting Google Drive model folder ({folder_id})...")
            listed = None
            try:
                req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})
                raw_html = urllib.request.urlopen(req, timeout=25).read().decode("utf-8", errors="ignore")
                unesc = raw_html.encode("utf-8").decode("unicode_escape", errors="ignore")
                pt_entries = []
                for m in re.finditer(
                    r'"([a-zA-Z0-9_-]{25,45})"\s*,\s*\["' + re.escape(folder_id) + r'"\]\s*,\s*"([^"]+\.pt)"',
                    unesc,
                    re.I,
                ):
                    pt_entries.append((m.group(1), m.group(2)))
                listed = sorted({Path(name).name for _, name in pt_entries})
                if model_file:
                    pt_entries = [e for e in pt_entries if Path(e[1]).name.lower() == model_file.lower()]
                if pt_entries:
                    pt_entries.sort(key=lambda x: (0 if "best" in x[1].lower() else 1, x[1]))
                    fid, fname = pt_entries[0]
                    dest = target_dir / Path(fname).name
                    LOG.info("MODEL", f"Downloading {fname} (Drive ID: {fid})...")
                    _gdown_download(id=fid, output=str(dest), quiet=False)
            except Exception as exc:
                LOG.warn("MODEL", f"Direct folder .pt lookup note: {exc}")

            chosen = pick_best_pt(target_dir, model_file)
            if not chosen and model_file and listed is not None and model_file.lower() not in [n.lower() for n in listed]:
                raise FileNotFoundError(
                    f"{model_file} was not found in Google Drive folder. Found: {', '.join(listed) or 'none'}."
                )
            if not chosen:
                LOG.info("MODEL", "Falling back to full Google Drive folder download via gdown...")
                _gdown_download_folder(id=folder_id, output=str(target_dir), quiet=False)
                chosen = pick_best_pt(target_dir, model_file)

        if not chosen:
            raise RuntimeError(
                "Could not find or download a valid .pt model from Google Drive folder. "
                "Ensure the folder is shared as 'Anyone with the link'."
            )
        LOG.ok("MODEL", f"Model ready: {chosen.name} ({chosen.stat().st_size / 1e6:.2f} MB)")
        return str(chosen)

    # Case 2: Single Google Drive file link or direct HTTP URL
    key = hashlib.md5(src.encode()).hexdigest()[:10]
    out_path = model_dir / f"custom_6class_{key}.pt"
    if not is_valid_pt(out_path):
        part = model_dir / f"custom_6class_{key}.pt.part"
        part.unlink(missing_ok=True)
        LOG.info("MODEL", "Downloading custom trained YOLO checkpoint from configured MODEL_LINK...")
        if "drive.google.com" in src or "docs.google.com" in src:
            fid = drive_file_id(src)
            if fid:
                _gdown_download(id=fid, output=str(part), quiet=False)
            else:
                _gdown_download(url=src, output=str(part), quiet=False, fuzzy=True)
        else:
            subprocess.run(["curl", "-L", "--fail", "--retry", "3", "-o", str(part), src], check=True)
        if not is_valid_pt(part):
            part.unlink(missing_ok=True)
            raise RuntimeError(
                "Downloaded model file is not a valid PyTorch .pt checkpoint! Check MODEL_LINK sharing permissions."
            )
        os.replace(part, out_path)
    LOG.ok("MODEL", f"Model ready: {out_path.name} ({out_path.stat().st_size / 1e6:.2f} MB)")
    return str(out_path)


def drive_file_id(src: str) -> Optional[str]:
    m = re.search(r"(?:drive|docs)\.google\.com/(?:file/d/|(?:open|uc)\?(?:[^#]*&)?id=)([\w-]+)", src)
    return m.group(1) if m else None


def drive_real_name(file_id: str) -> str:
    try:
        req = urllib.request.Request(
            f"https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t",
            headers={"Range": "bytes=0-0", "User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            header = r.headers.get("Content-Disposition", "")
        m = re.search(r"filename\*=UTF-8''([^;]+)", header) or re.search(r'filename="([^"]+)"', header)
        return Path(unquote(m.group(1))).name if m else ""
    except Exception:
        return ""


def fix_name(path_str: str, file_id: str) -> str:
    path = Path(path_str)
    if path.name.startswith(("download?", "uc?")):
        real = drive_real_name(file_id)
        if real:
            target = path.with_name(real)
            if not target.exists():
                path = path.rename(target)
            else:
                path = target
    return str(path)


def _is_quota_error(text: str) -> bool:
    low = (text or "").lower()
    return (
        "too many users have viewed or downloaded" in low
        or "download quota" in low
        or "exceeded the sharing quota" in low
        or "quota exceeded" in low
    )


def free_disk_gb(path: Path) -> float:
    """Returns available free disk space in GiB for path (or its nearest existing parent)."""
    try:
        cur = Path(path).resolve()
        while not cur.exists() and cur.parent != cur:
            cur = cur.parent
        return shutil.disk_usage(str(cur)).free / (1024 ** 3)
    except Exception:
        return 999.0


def is_expandable_source(src: str) -> bool:
    """True when src is a Google Drive folder URL or a local directory that expands to multiple files."""
    if re.search(r"drive\.google\.com/.*folders/([\w-]+)", src):
        return True
    try:
        return Path(src).is_dir()
    except Exception:
        return False


def find_cached_or_local_video(src: str, name_hint: str, settings: Settings) -> Optional[str]:
    """Fast 0-network lookup for an already-downloaded file in /workspace/videos or settings.video_dir."""
    try:
        if not src.startswith("http") and Path(src).is_file():
            return str(Path(src).resolve())
    except Exception:
        pass
    fid = drive_file_id(src) or ""
    hit = _find_local_video(name_hint, fid, settings)
    if hit:
        return hit
    if src.startswith("http"):
        key = hashlib.md5(src.encode()).hexdigest()[:8]
        cand_dir = Path(settings.video_dir) / key
        if cand_dir.is_dir():
            ready = [p for p in cand_dir.iterdir() if p.is_file() and p.suffix != ".part" and p.stat().st_size > 10_000]
            if ready:
                return str(ready[0].resolve())
        flat = [p for p in Path(settings.video_dir).glob(f"{key}.*") if p.is_file() and p.suffix not in (".part", ".ytdl") and p.stat().st_size > 10_000]
        if flat:
            return str(flat[0].resolve())
    return None


def build_deferred_job(v: Dict[str, Any], number: int, settings: Settings) -> Dict[str, Any]:
    """Creates a placeholder job dict for rolling just-in-time download so large batches don't fill /workspace."""
    raw_name = str(v.get("name") or "").strip()
    if not raw_name:
        fid = drive_file_id(str(v.get("url", "")))
        raw_name = f"gdrive_{fid[:10]}.mp4" if fid else f"video_{number}.mp4"
    name = Path(raw_name).name
    count_mode = str(v.get("count_mode") or settings.default_count_mode or "both").lower()
    if count_mode not in ("both", "inbound", "outbound"):
        count_mode = "both"

    job: Dict[str, Any] = {
        **v,
        **v.get("per_file", {}).get(name, {}),
        "no": number,
        "name": name,
        "path": "",
        "deferred_download": True,
        "minutes": 60.0,
        "fps": 20.0,
        "width": 2304,
        "height": 1296,
        "codec": "h264",
        "gpu": None,
        "count_mode": count_mode,
    }
    stamp = re.search(r"(\d{4}-\d\d-\d\d)_(\d\d)-(\d\d)_to_(\d\d)-(\d\d)", name)
    if stamp:
        date, h1, m1, h2, m2 = stamp.groups()
        named_min = (int(h2) * 60 + int(m2) - int(h1) * 60 - int(m1)) % 1440
        job["date"] = date
        job["start_time"] = job.get("start_time") or f"{h1}:{m1}:00"
        job["named_minutes"] = named_min
        if named_min > 0:
            job["minutes"] = float(named_min)

    if not job.get("line"):
        gated = bool(job.get("gates"))  # arm gates, and the lines of junction movements, count without this line
        job["needs_auto_line"] = not gated
        job["line"] = [[0.10, 0.60], [0.90, 0.60]]
        job["inbound"] = "down"
        job["line_source"] = "arm gates" if gated else "queued in rolling cache (auto-detects on download)"
    return job


def _find_local_video(name_hint: str, file_id: str, settings: Settings) -> Optional[str]:
    """Reuses already-downloaded videos from /workspace/videos or settings.video_dir (zero Drive quota!)."""
    search_roots: List[Path] = []
    for cand in (Path("/workspace/videos"), Path(settings.video_dir)):
        if cand.is_dir() and cand not in search_roots:
            search_roots.append(cand)
    hint_low = Path(name_hint).name.lower() if name_hint else ""
    id_low = (file_id or "").lower()
    for root in search_roots:
        try:
            for p in root.rglob("*"):
                if not p.is_file() or p.suffix.lower() not in VIDEO_EXT or p.stat().st_size < 10_000:
                    continue
                pl = p.name.lower()
                if (hint_low and pl == hint_low) or (id_low and id_low in pl):
                    return str(p.resolve())
        except Exception:
            continue
    return None


def _resolve_rclone_remote() -> Tuple[Optional[str], Optional[str]]:
    """
    Returns (rclone_binary, remote_name) when rclone is installed and has an authenticated Drive remote.
    Supports both RCLONE_CONF_B64 env var (GitHub Secret) and a manual `rclone config` remote on the pod.
    """
    conf_b64 = os.environ.get("RCLONE_CONF_B64", "").strip()
    if conf_b64:
        try:
            conf_path = Path.home() / ".config" / "rclone" / "rclone.conf"
            conf_path.parent.mkdir(parents=True, exist_ok=True)
            decoded = base64.b64decode(conf_b64).lstrip(b"\xef\xbb\xbf").replace(b"\r\n", b"\n")
            if decoded.strip():
                conf_path.write_bytes(decoded)
                try:
                    os.chmod(conf_path, 0o600)
                except Exception:
                    pass
        except Exception as exc:
            LOG.warn("DOWNLOAD", f"Failed to decode RCLONE_CONF_B64: {exc}")

    rclone_bin = shutil.which("rclone")
    if not rclone_bin:
        return None, None

    want = os.environ.get("RCLONE_REMOTE", "gdrive").strip().rstrip(":") or "gdrive"
    try:
        res = subprocess.run([rclone_bin, "listremotes"], capture_output=True, text=True, timeout=10)
        if res.returncode != 0:
            return None, None
        remotes = [line.strip().rstrip(":") for line in res.stdout.splitlines() if line.strip()]
        if want in remotes:
            return rclone_bin, want
        for rem in remotes:
            if "drive" in rem.lower():
                return rclone_bin, rem
    except Exception:
        return None, None
    return None, None


class VideoDownloader:
    def __init__(self, settings: Settings, progress_cb: Optional[Callable[[str], None]] = None) -> None:
        self.settings = settings
        self.progress_cb = progress_cb
        self.drive_blocked = False
        self.rclone_bin, self.rclone_remote = _resolve_rclone_remote()
        self.cookie_jar = self._load_cookie_jar()
        if self.rclone_bin and self.rclone_remote:
            LOG.ok("DOWNLOAD", f"Authenticated rclone remote ready: '{self.rclone_remote}:' (750 GB/day Drive API quota)")

    def _load_cookie_jar(self) -> Optional[http.cookiejar.MozillaCookieJar]:
        raw_b64 = os.environ.get("GDRIVE_COOKIES_B64", "").strip()
        if not raw_b64:
            return None
        try:
            ck_path = self.settings.work_dir / ".gdrive_cookies.txt"
            text = base64.b64decode(raw_b64).decode("utf-8-sig", errors="replace").replace("\r\n", "\n").lstrip()
            if not text.startswith("# Netscape HTTP Cookie File"):
                text = "# Netscape HTTP Cookie File\n\n" + text
            ck_path.write_text(text, encoding="utf-8", newline="\n")
            try:
                os.chmod(ck_path, 0o600)
            except Exception:
                pass
            jar = http.cookiejar.MozillaCookieJar(str(ck_path))
            jar.load(ignore_discard=True, ignore_expires=True)
            LOG.ok("DOWNLOAD", f"Loaded authenticated Google Drive cookies ({len(jar)} cookie entries)")
            return jar
        except Exception as exc:
            LOG.warn("DOWNLOAD", f"Could not load GDRIVE_COOKIES_B64: {exc}")
            return None

    def _report(self, msg: str, log_it: bool = False) -> None:
        if self.progress_cb:
            try:
                self.progress_cb(msg)
            except Exception:
                pass
        if log_it:
            LOG.info("DOWNLOAD", msg)

    def _rclone_download_file(self, file_id: str, folder: Path, name_hint: str = "") -> Optional[str]:
        if not self.rclone_bin or not self.rclone_remote:
            return None
        target_name = Path(name_hint).name if name_hint else f"gdrive_{file_id}.mp4"
        dest = folder / target_name
        self._report(f"Downloading {target_name} via authenticated rclone ({self.rclone_remote}:)...", log_it=True)
        t0 = time.time()
        try:
            res = subprocess.run(
                [self.rclone_bin, "backend", "copyid", f"{self.rclone_remote}:", file_id, str(dest)],
                capture_output=True,
                text=True,
                timeout=900,
            )
            if res.returncode == 0 and dest.is_file() and dest.stat().st_size > 10_000:
                LOG.ok("DOWNLOAD", f"Downloaded {dest.name} via rclone ({dest.stat().st_size / 1e6:.1f} MB in {time.time() - t0:.1f}s)")
                return str(dest)
            # Some rclone versions expect a directory destination for copyid
            res2 = subprocess.run(
                [self.rclone_bin, "backend", "copyid", f"{self.rclone_remote}:", file_id, f"{folder}/"],
                capture_output=True,
                text=True,
                timeout=900,
            )
            if res2.returncode == 0:
                found = [p for p in folder.iterdir() if p.is_file() and p.suffix != ".part" and p.stat().st_size > 10_000]
                if found:
                    LOG.ok("DOWNLOAD", f"Downloaded {found[0].name} via rclone ({found[0].stat().st_size / 1e6:.1f} MB in {time.time() - t0:.1f}s)")
                    return str(found[0])
            LOG.warn("DOWNLOAD", f"rclone copyid failed for {file_id}: {(res.stderr or res2.stderr or '').strip()[:200]}")
        except Exception as exc:
            LOG.warn("DOWNLOAD", f"rclone download error for {file_id}: {exc}")
        return None

    def _stream_drive_direct(self, file_id: str, folder: Path) -> Optional[str]:
        """Streams a Google Drive file via requests (with optional GDRIVE_COOKIES_B64 auth & confirm-form handling)."""
        sess = requests.Session()
        if self.cookie_jar is not None:
            sess.cookies.update(self.cookie_jar)
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        req_url = f"https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t"
        req_params: Optional[Dict[str, str]] = None
        try:
            for step in range(2):
                with sess.get(req_url, params=req_params, headers=headers, stream=True, timeout=(20, 60), allow_redirects=True) as r:
                    ctype = (r.headers.get("Content-Type") or "").lower()
                    if r.status_code == 404:
                        raise FileNotFoundError(
                            f"Google Drive file not found (HTTP 404) for ID '{file_id}'. Check the link for typos or deletion."
                        )
                    if "text/html" in ctype:
                        body_html = r.text[:16000]
                        if _is_quota_error(body_html):
                            self.drive_blocked = True
                            raise RuntimeError(
                                f"Google Drive download quota exceeded for ID '{file_id}'. "
                                "Configure authenticated rclone (RCLONE_CONF_B64 or `rclone config` on pod), "
                                "GDRIVE_COOKIES_B64, or place files in /workspace/videos/."
                            )
                        if step == 0 and 'id="download-form"' in body_html:
                            m_act = re.search(r'<form[^>]+id="download-form"[^>]+action="([^"]+)"', body_html)
                            inputs = dict(
                                re.findall(r'<input[^>]+type="hidden"[^>]+name="([^"]+)"[^>]+value="([^"]*)"', body_html)
                            )
                            if m_act and inputs:
                                req_url = m_act.group(1)
                                req_params = inputs
                                continue
                        return None
                    if r.status_code != 200:
                        return None

                    cd = r.headers.get("Content-Disposition", "")
                    m = re.search(r"filename\*=UTF-8''([^;]+)", cd) or re.search(r'filename="([^"]+)"', cd)
                    fname = Path(unquote(m.group(1))).name if m else f"gdrive_{file_id}.mp4"
                    total = int(r.headers.get("Content-Length") or 0)
                    dest = folder / fname
                    part = folder / f"{fname}.part"

                    downloaded = 0
                    t0 = time.time()
                    last_ui = 0.0
                    last_pct_logged = -10

                    self._report(f"Downloading {fname} ({total / 1e6:.1f} MB)..." if total else f"Downloading {fname}...", log_it=True)
                    with open(part, "wb") as fp:
                        for chunk in r.iter_content(chunk_size=1024 * 1024):
                            if not chunk:
                                continue
                            fp.write(chunk)
                            downloaded += len(chunk)
                            now = time.time()
                            elapsed = max(now - t0, 1e-3)
                            mb_s = (downloaded / 1e6) / elapsed
                            if now - last_ui >= 0.75:
                                last_ui = now
                                if total > 0:
                                    pct = min(100, int(downloaded * 100 / total))
                                    self._report(
                                        f"Downloading {fname}: {downloaded / 1e6:.1f} / {total / 1e6:.1f} MB ({pct}% · {mb_s:.1f} MB/s)"
                                    )
                                    if pct >= last_pct_logged + 15:
                                        last_pct_logged = pct
                                        LOG.info("DOWNLOAD", f"{fname}: {downloaded / 1e6:.1f}/{total / 1e6:.1f} MB ({pct}% · {mb_s:.1f} MB/s)")
                                else:
                                    self._report(f"Downloading {fname}: {downloaded / 1e6:.1f} MB ({mb_s:.1f} MB/s)")

                    if downloaded < 10_000:
                        part.unlink(missing_ok=True)
                        return None
                    os.replace(part, dest)
                    LOG.ok("DOWNLOAD", f"Downloaded {fname} ({downloaded / 1e6:.1f} MB in {time.time() - t0:.1f}s)")
                    return str(dest)
            return None
        except (FileNotFoundError, RuntimeError):
            raise
        except Exception as exc:
            LOG.warn("DOWNLOAD", f"Direct Drive stream fallback to gdown ({file_id}): {str(exc)[:160]}")
            return None

    def fetch_drive_file(self, src: str, file_id: str, name_hint: str = "") -> str:
        local_hit = _find_local_video(name_hint, file_id, self.settings)
        if local_hit:
            self._report(f"Using local video on pod: {local_hit}", log_it=True)
            return local_hit

        folder = self.settings.video_dir / hashlib.md5(src.encode()).hexdigest()[:8]
        folder.mkdir(parents=True, exist_ok=True)
        lock = _get_url_lock(f"gdrive:{file_id}")
        with lock:
            ready = lambda: [p for p in folder.iterdir() if p.is_file() and p.suffix != ".part" and p.stat().st_size > 10_000]
            if ready():
                existing = fix_name(str(ready()[0]), file_id)
                self._report(f"Using cached video: {Path(existing).name}", log_it=True)
                return existing

            # 1) Authenticated rclone (750 GB/day Google Drive API quota — immune to anonymous IP blocks)
            rc_path = self._rclone_download_file(file_id, folder, name_hint=name_hint)
            if rc_path:
                return rc_path

            # 2) Direct HTTP stream (with optional GDRIVE_COOKIES_B64 auth) — detects 404 & quota immediately
            direct = self._stream_drive_direct(file_id, folder)
            if direct:
                return direct

            # 3) gdown fallback (anonymous or cookie-backed if configured)
            tries = 1 if self.drive_blocked else DOWNLOAD_TRIES
            for attempt in range(1, tries + 1):
                try:
                    self._report(f"Downloading Google Drive video via gdown (id={file_id}, attempt {attempt}/{tries})...", log_it=True)
                    _gdown_download(id=file_id, output=f"{folder}/", resume=True, quiet=False)
                    self.drive_blocked = False
                    break
                except Exception as exc:
                    if _is_quota_error(str(exc)):
                        self.drive_blocked = True
                        raise RuntimeError(
                            f"Google Drive anonymous download quota exceeded for ID '{file_id}'. "
                            "Use authenticated rclone (`rclone config` or RCLONE_CONF_B64), GDRIVE_COOKIES_B64, or /workspace/videos/."
                        ) from exc
                    if attempt == tries:
                        self.drive_blocked = True
                        raise
                    wait = 20 * (2 ** (attempt - 1))
                    LOG.warn("DOWNLOAD", f"Attempt {attempt}/{tries} failed, retrying in {wait}s: {' '.join(str(exc).split())[:200]}")
                    self._report(f"Download retry {attempt}/{tries} in {wait}s...")
                    time.sleep(wait)

            if not ready():
                raise RuntimeError(f"Download produced no file for Drive ID: {file_id}. Verify sharing is 'Anyone with the link'.")
            return fix_name(str(ready()[0]), file_id)

    def fetch_single_video(self, src: str, name_hint: str = "") -> str:
        if Path(src).is_file():
            return str(Path(src).resolve())
        if not src.startswith("http"):
            local_hit = _find_local_video(src, "", self.settings)
            if local_hit:
                return local_hit
            raise ValueError(f"Invalid video URL or missing local file path: {src}")
        fid = drive_file_id(src)
        if fid:
            return self.fetch_drive_file(src, fid, name_hint=name_hint)

        key = hashlib.md5(src.encode()).hexdigest()[:8]
        ready = lambda: [p for p in self.settings.video_dir.glob(f"{key}.*") if p.suffix not in (".part", ".ytdl")]
        if not ready():
            LOG.info("DOWNLOAD", f"Fetching video stream via yt-dlp ({key})...")
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "yt_dlp",
                    "--no-playlist",
                    "-f",
                    "bv*[height<=1080]/b[height<=1080]/b",
                    "-o",
                    str(self.settings.video_dir / f"{key}.%(ext)s"),
                    src,
                ],
                check=True,
            )
        if not ready():
            raise RuntimeError(f"Video download failed for key {key}")
        return str(ready()[0])

    def fetch_all(self, src: str, name_hint: str = "") -> List[str]:
        drive_folder = re.search(r"drive\.google\.com/.*folders/([\w-]+)", src)
        if drive_folder:
            folder_id = drive_folder.group(1)
            folder = self.settings.video_dir / folder_id
            folder.mkdir(parents=True, exist_ok=True)
            if self.rclone_bin and self.rclone_remote:
                LOG.info("DOWNLOAD", f"Downloading Google Drive folder ({folder_id}) via authenticated rclone ({self.rclone_remote}:)...")
                subprocess.run(
                    [
                        self.rclone_bin,
                        "copy",
                        f"{self.rclone_remote}:",
                        str(folder),
                        "--drive-root-folder-id",
                        folder_id,
                        "--transfers=6",
                    ],
                    check=True,
                )
            else:
                LOG.info("DOWNLOAD", f"Downloading Google Drive video folder ({folder_id})...")
                _gdown_download_folder(id=folder_id, output=str(folder), resume=True, quiet=False)
        elif Path(src).is_dir():
            folder = Path(src)
        else:
            return [self.fetch_single_video(src, name_hint=name_hint)]

        files = sorted(str(p) for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in VIDEO_EXT)
        if not files:
            found = [p.name for p in folder.rglob("*") if p.is_file()]
            raise RuntimeError(f"No video files found in folder. Files present: {found}")
        return files


def video_meta(path: str) -> Tuple[float, float, int, int]:
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    ok = cap.read()[0]
    cap.release()
    return (frames / fps / 60.0 if ok else 0.0), float(fps), w, h


def download_video_specs(
    videos_spec: List[Dict[str, Any]],
    settings: Settings,
    starting_no: int = 1,
    progress_cb: Optional[Callable[[str], None]] = None,
    max_eager_downloads: Optional[int] = None,
    min_free_gb: float = 8.0,
) -> List[Dict[str, Any]]:
    """Downloads video specs (with optional rolling disk-budget window so large 78-video batches never exhaust disk)."""
    if not videos_spec:
        return []

    downloader = VideoDownloader(settings, progress_cb=progress_cb)
    jobs: List[Dict[str, Any]] = []
    number = starting_no - 1
    failed: List[str] = []
    eager_downloads = 0
    deferred_count = 0

    from .survey_presets import expand_folder_url_to_items

    expanded_specs: List[Dict[str, Any]] = []
    for v in videos_spec:
        src_u = str(v.get("url") or "")
        folder_items = expand_folder_url_to_items(
            src_u,
            count_mode=str(v.get("count_mode") or ""),
            inbound=str(v.get("inbound") or ""),
        )
        if folder_items:
            for fit in folder_items:
                expanded_specs.append({**v, **fit})
        else:
            expanded_specs.append(v)

    for idx, v in enumerate(expanded_specs, start=1):
        src_url = str(v.get("url") or "")
        name_hint = str(v.get("name") or "")
        existing_local = None if is_expandable_source(src_url) else find_cached_or_local_video(src_url, name_hint, settings)

        if existing_local is None and max_eager_downloads is not None and not is_expandable_source(src_url):
            cur_free = free_disk_gb(settings.video_dir)
            over_eager_cap = eager_downloads >= max_eager_downloads
            low_disk = eager_downloads >= 1 and cur_free < min_free_gb
            if over_eager_cap or low_disk:
                number += 1
                d_job = build_deferred_job(v, number, settings)
                deferred_count += 1
                jobs.append(d_job)
                continue

        try:
            if existing_local:
                paths = [existing_local]
            else:
                paths = downloader.fetch_all(src_url, name_hint=name_hint)
                eager_downloads += len(paths)
        except Exception as exc:
            number += 1
            failed.append(str(exc))
            LOG.error("DOWNLOAD", f"Video source #{idx} download failed, skipping: {exc}")
            continue

        for path in paths:
            number += 1
            name = Path(path).name
            minutes, fps, w, h = video_meta(path)
            if minutes < 10.0 / 60.0:
                LOG.warn("VIDEO", f"Video {number} SKIPPED (unreadable or <10s): {name}")
                continue
            count_mode = str(v.get("count_mode") or settings.default_count_mode or "both").lower()
            if count_mode not in ("both", "inbound", "outbound"):
                count_mode = "both"
            job: Dict[str, Any] = {
                **v,
                **v.get("per_file", {}).get(name, {}),
                "no": number,
                "name": name,
                "path": path,
                "deferred_download": False,
                "minutes": minutes,
                "fps": fps,
                "width": w,
                "height": h,
                "count_mode": count_mode,
            }
            stamp = re.search(r"(\d{4}-\d\d-\d\d)_(\d\d)-(\d\d)_to_(\d\d)-(\d\d)", name)
            if stamp:
                date, h1, m1, h2, m2 = stamp.groups()
                job["date"] = date
                job["start_time"] = job.get("start_time") or f"{h1}:{m1}:00"
                job["named_minutes"] = (int(h2) * 60 + int(m2) - int(h1) * 60 - int(m1)) % 1440

            need_fps = fps / settings.frame_stride
            short_note = " [WARNING: shorter than filename clock span]" if minutes < job.get("named_minutes", 0) - 1 else ""
            LOG.ok(
                "VIDEO",
                f"Video {number}: {name} | {minutes:.1f} min | {w}x{h} @ {fps:.1f} fps | mode={count_mode.upper()} "
                f"(1.0x RT = {need_fps:.1f} det/s){short_note}",
            )
            jobs.append(job)

    if deferred_count > 0:
        LOG.info(
            "DISK",
            f"Rolling disk cache active: {len(jobs) - deferred_count} video(s) preloaded on disk, "
            f"{deferred_count} queued for automatic rolling download as GPU slots free up "
            f"({free_disk_gb(settings.video_dir):.1f} GB disk free).",
        )
    if jobs:
        total_min = sum(j["minutes"] for j in jobs)
        LOG.info("VIDEO", f"Prepared {len(jobs)} video(s): {total_min:.1f} min ({total_min / 60.0:.2f} hours)")
    if failed:
        LOG.warn("VIDEO", f"Failed video link(s) not loaded: {failed}")
    if not jobs and failed:
        raise RuntimeError(f"Video download failed: {failed[0]}")
    return jobs


def prepare_video_jobs(settings: Settings) -> List[Dict[str, Any]]:
    videos_spec = settings.build_videos_spec()
    if not videos_spec:
        LOG.info("VIDEO", "No initial VIDEO_LINKS set in environment — ready to add video URLs from the Next.js frontend!")
        return []
    return download_video_specs(videos_spec, settings, starting_no=1)
