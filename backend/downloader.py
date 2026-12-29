"""Model (.pt) and Video downloader supporting Google Drive files/folders, yt-dlp, HTTP URLs, and local paths."""

from __future__ import annotations

import hashlib
import inspect
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote

import cv2
import gdown

from .config import Settings
from .log_manager import LOG

VIDEO_EXT = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v", ".ts", ".mpg", ".mpeg"}
DOWNLOAD_TRIES = 4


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
    """Downloads .pt model from Google Drive folder link, file link, HTTP URL, or local path."""
    src = (settings.model_link or "").strip()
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


class VideoDownloader:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.drive_blocked = False

    def fetch_drive_file(self, src: str, file_id: str) -> str:
        folder = self.settings.video_dir / hashlib.md5(src.encode()).hexdigest()[:8]
        folder.mkdir(parents=True, exist_ok=True)
        ready = lambda: [p for p in folder.iterdir() if p.is_file() and p.suffix != ".part"]
        if ready():
            return fix_name(str(ready()[0]), file_id)

        tries = 1 if self.drive_blocked else DOWNLOAD_TRIES
        for attempt in range(1, tries + 1):
            try:
                LOG.info("DOWNLOAD", f"Downloading Google Drive video (file_id={file_id}, attempt {attempt}/{tries})...")
                _gdown_download(id=file_id, output=f"{folder}/", resume=True, quiet=False)
                self.drive_blocked = False
                break
            except Exception as exc:
                if attempt == tries:
                    self.drive_blocked = True
                    raise
                wait = 30 * (2 ** (attempt - 1))
                LOG.warn("DOWNLOAD", f"Attempt {attempt}/{tries} failed, retrying in {wait}s: {' '.join(str(exc).split())[:200]}")
                time.sleep(wait)

        if not ready():
            raise RuntimeError(f"Download produced no file for Drive ID: {file_id}")
        return fix_name(str(ready()[0]), file_id)

    def fetch_single_video(self, src: str) -> str:
        if Path(src).is_file():
            return str(Path(src).resolve())
        if not src.startswith("http"):
            raise ValueError(f"Invalid video URL or missing local file path: {src}")
        fid = drive_file_id(src)
        if fid:
            return self.fetch_drive_file(src, fid)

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

    def fetch_all(self, src: str) -> List[str]:
        drive_folder = re.search(r"drive\.google\.com/.*folders/([\w-]+)", src)
        if drive_folder:
            folder_id = drive_folder.group(1)
            folder = self.settings.video_dir / folder_id
            LOG.info("DOWNLOAD", f"Downloading Google Drive video folder ({folder_id})...")
            _gdown_download_folder(id=folder_id, output=str(folder), resume=True, quiet=False)
        elif Path(src).is_dir():
            folder = Path(src)
        else:
            return [self.fetch_single_video(src)]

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
) -> List[Dict[str, Any]]:
    """Downloads one or more video specs and returns prepared job dicts (can be called at startup or live from UI)."""
    if not videos_spec:
        return []

    downloader = VideoDownloader(settings)
    jobs: List[Dict[str, Any]] = []
    number = starting_no - 1
    failed: List[int] = []

    for idx, v in enumerate(videos_spec, start=1):
        try:
            paths = downloader.fetch_all(v["url"])
        except Exception as exc:
            number += 1
            failed.append(number)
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

    if jobs:
        total_min = sum(j["minutes"] for j in jobs)
        LOG.info("VIDEO", f"Prepared {len(jobs)} video(s): {total_min:.1f} min ({total_min / 60.0:.2f} hours)")
    if failed:
        LOG.warn("VIDEO", f"Failed video link index(es) not loaded: {failed}")
    return jobs


def prepare_video_jobs(settings: Settings) -> List[Dict[str, Any]]:
    videos_spec = settings.build_videos_spec()
    if not videos_spec:
        LOG.info("VIDEO", "No initial VIDEO_LINKS set in environment — ready to add video URLs from the Next.js frontend!")
        return []
    return download_video_specs(videos_spec, settings, starting_no=1)
