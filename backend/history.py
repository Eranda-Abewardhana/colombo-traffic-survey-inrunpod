"""Persistent video & counting History Store supporting replay, moment-by-moment count sync, summary, and deletion."""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional

if TYPE_CHECKING:
    import pandas as pd

from .config import COLUMNS, Settings
from .log_manager import LOG
from .survey_presets import PLACE_BY_CODE, detect_camera_id, detect_place_from_name, resolve_footage_stem


class HistoryStore:
    """Manages completed video runs on disk under outputs/history/<history_id>/."""

    def __init__(self, work_dir: Path) -> None:
        self.root = (work_dir / "history").resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _safe_dir(self, history_id: str) -> Path:
        clean_id = Path(history_id).name
        target = (self.root / clean_id).resolve()
        if target.parent != self.root or not clean_id:
            raise ValueError("Invalid history ID")
        return target

    def save_run(
        self,
        job: Dict[str, Any],
        rows: List[Dict[str, Any]],
        table: pd.DataFrame,
        summary_text: str,
        preview_mp4: Optional[str],
        thumb_jpg: Optional[bytes],
        counts_csv_path: Optional[Path],
        counts_txt_path: Optional[Path],
        events_csv_path: Optional[Path],
        processed_start_s: float,
        processed_end_s: float,
        settings: Settings,
        od_counts_csv_path: Optional[Path] = None,
    ) -> Dict[str, Any]:
        now = time.time()
        dt = datetime.fromtimestamp(now, tz=timezone.utc)
        short_hash = hashlib.md5(f"{job['name']}_{now}".encode()).hexdigest()[:6]
        history_id = f"hist_{dt.strftime('%Y%m%d_%H%M%S')}_v{job['no']}_{short_hash}"

        entry_dir = self._safe_dir(history_id)
        entry_dir.mkdir(parents=True, exist_ok=True)

        # Move preview MP4 directly into History (zero duplicate multi-GB file copies!)
        files_saved: List[str] = []
        has_video = False
        if preview_mp4 and Path(preview_mp4).is_file() and Path(preview_mp4).stat().st_size > 1024:
            dest_mp4 = entry_dir / "video.mp4"
            try:
                shutil.move(str(preview_mp4), str(dest_mp4))
                has_video = True
                files_saved.append("video.mp4")
            except OSError as exc:
                dest_mp4.unlink(missing_ok=True)
                try:
                    Path(preview_mp4).unlink(missing_ok=True)
                except OSError:
                    pass
                LOG.warn("HISTORY", f"Low disk space — skipped MP4 video archival for Video {job['no']} ({exc}); saving all CSV/JSON counts.")

        has_thumb = False
        if thumb_jpg:
            try:
                (entry_dir / "thumb.jpg").write_bytes(thumb_jpg)
                has_thumb = True
            except OSError:
                pass

        for src_p, arc_name in [
            (counts_csv_path, "counts.csv"),
            (counts_txt_path, "counts.txt"),
            (events_csv_path, "events.csv"),
            (od_counts_csv_path, "od_counts.csv"),
        ]:
            if src_p and src_p.is_file():
                shutil.copy2(src_p, entry_dir / arc_name)
                files_saved.append(arc_name)

        _, _, _, dir_label, dir_short = settings.direction_Info()
        count_mode = job.get("count_mode", "both")

        # Build sorted compact crossing events for 60fps zero-delay playback sync
        sorted_rows = sorted(rows, key=lambda r: float(r.get("playback_s", 0.0)))
        compact_events: List[Dict[str, Any]] = []
        counts_in = {c: 0 for c in COLUMNS}
        counts_out = {c: 0 for c in COLUMNS}
        counts_internal = {c: 0 for c in COLUMNS}
        counts_external = {c: 0 for c in COLUMNS}

        for idx, r in enumerate(sorted_rows, start=1):
            d_key = r.get("dir_key") or ("in" if r.get("direction") == dir_label["in"] else "out")
            cat = r.get("category", "")
            if cat in COLUMNS:
                if d_key == "in":
                    counts_in[cat] += 1
                elif d_key == "internal":
                    counts_internal[cat] += 1
                elif d_key == "external":
                    counts_external[cat] += 1
                else:
                    counts_out[cat] += 1
            compact_events.append(
                {
                    "id": idx,
                    "p_s": round(float(r.get("playback_s", 0.0)), 3),
                    "t_s": round(float(r.get("time_s", 0.0)), 2),
                    "clock": r.get("clock", ""),
                    "dir": d_key,
                    "cat": cat,
                    "tid": r.get("track_id", 0),
                }
            )

        counts_in["Total"] = sum(counts_in[c] for c in COLUMNS)
        counts_out["Total"] = sum(counts_out[c] for c in COLUMNS)
        counts_internal["Total"] = sum(counts_internal[c] for c in COLUMNS)
        counts_external["Total"] = sum(counts_external[c] for c in COLUMNS)
        counts_both = {
            c: counts_in[c] + counts_out[c] + counts_internal[c] + counts_external[c]
            for c in COLUMNS
        }
        counts_both["Total"] = (
            counts_in["Total"]
            + counts_out["Total"]
            + counts_internal["Total"]
            + counts_external["Total"]
        )

        duration_s = round(max(0.0, processed_end_s - processed_start_s), 2)
        vid_name = str(job.get("name") or "")
        src_url = str(job.get("url") or "")
        footage_stem = resolve_footage_stem(vid_name, src_url, fallback=f"video_{job['no']}")
        cam_id = str(job.get("camera_id") or detect_camera_id(footage_stem or vid_name) or detect_camera_id(src_url) or "")
        p_code = str(job.get("place_code") or "").strip().upper()
        matched_p = PLACE_BY_CODE.get(p_code) or detect_place_from_name(footage_stem or vid_name) or detect_place_from_name(src_url)
        if not p_code and matched_p:
            p_code = str(matched_p.get("place_code") or "")
        p_name = str(job.get("place_name") or (matched_p.get("name") if matched_p else "") or "")

        metadata: Dict[str, Any] = {
            "id": history_id,
            "created_at": round(now, 3),
            "created_iso": dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "video_no": job["no"],
            "name": job["name"],
            "footage": footage_stem,
            "camera_id": cam_id,
            "place_code": p_code,
            "place_name": p_name,
            "source_url": src_url,
            "count_mode": count_mode,
            "line": job.get("line", []),
            "lines": job.get("lines"),
            "inbound": job.get("inbound", "left"),
            "line_source": job.get("line_source", ""),
            "duration_s": duration_s,
            "source_minutes": round(float(job.get("minutes", 0.0)), 2),
            "width": job.get("width", 1280),
            "height": job.get("height", 720),
            "fps": round(float(job.get("fps", 25.0)), 2),
            "dir_labels": dir_label,
            "dir_short": dir_short,
            "colors": dict(settings.vehicle_hex),
            "labels": dict(settings.display_label),
            "hud_order": list(settings.hud_order),
            "event_count": len(compact_events),
            "final_counts": {
                "in": counts_in,
                "out": counts_out,
                "internal": counts_internal,
                "external": counts_external,
                "both": counts_both,
            },
            "intervals": table.to_dict("records"),
            "summary_text": summary_text,
            "has_video": has_video,
            "has_thumb": has_thumb,
            "files": files_saved,
        }

        (entry_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        (entry_dir / "events.json").write_text(json.dumps(compact_events), encoding="utf-8")

        LOG.ok(
            "HISTORY",
            f"Archived Video {job['no']} ({job['name']}) to History [{history_id}] "
            f"(mode={count_mode.upper()}, total={counts_both['Total']}, events={len(compact_events)}, video={has_video})",
        )
        return metadata

    def upgrade_csv_exports(self, settings: Settings) -> int:
        """Upgrades legacy flat History counts.csv/counts.txt files into the 15-min block matrix with Camera ID & Place Name."""
        if not self.root.is_dir():
            return 0
        try:
            import pandas as pd
            from .vision import as_csv, as_text, resolve_video_identity
        except Exception:
            return 0

        upgraded = 0
        for entry_dir in sorted(self.root.iterdir()):
            meta_p = entry_dir / "metadata.json"
            if not entry_dir.is_dir() or not meta_p.is_file():
                continue
            try:
                meta = json.loads(meta_p.read_text(encoding="utf-8"))
                intervals = meta.get("intervals") or []
                if not intervals:
                    continue
                cam_id, p_code, p_name, _, footage_stem = resolve_video_identity(meta)
                meta_dirty = False
                for k_id, v_id in (
                    ("camera_id", cam_id),
                    ("place_code", p_code),
                    ("place_name", p_name),
                    ("footage", footage_stem),
                ):
                    if v_id and not meta.get(k_id):
                        meta[k_id] = v_id
                        meta_dirty = True

                csv_p = entry_dir / "counts.csv"
                txt_p = entry_dir / "counts.txt"
                need_csv_upgrade = True
                if csv_p.is_file():
                    head_txt = csv_p.read_text(encoding="utf-8", errors="ignore")[:120]
                    if head_txt.startswith("Name,"):
                        need_csv_upgrade = False

                if need_csv_upgrade or meta_dirty:
                    df = pd.DataFrame(intervals)
                    csv_txt = as_csv(df, settings, cfg=meta)
                    csv_p.write_text(csv_txt, encoding="utf-8", newline="")
                    if footage_stem:
                        named_csv_dir = self.root.parent / "csv"
                        named_csv_dir.mkdir(parents=True, exist_ok=True)
                        (named_csv_dir / f"{footage_stem}.csv").write_text(csv_txt, encoding="utf-8", newline="")
                    new_txt = as_text(df, settings, cfg=meta)
                    txt_p.write_text(new_txt + "\n", encoding="utf-8")
                    meta["summary_text"] = new_txt
                    files = list(meta.get("files") or [])
                    for fn in ("counts.csv", "counts.txt"):
                        if fn not in files:
                            files.append(fn)
                    meta["files"] = files
                    meta_p.write_text(json.dumps(meta, indent=2), encoding="utf-8")
                    upgraded += 1
            except Exception as exc:
                LOG.warn("HISTORY", f"Could not upgrade CSV format for {entry_dir.name}: {exc}")
        if upgraded > 0:
            LOG.ok("HISTORY", f"Upgraded {upgraded} saved History run(s) to 15-min block CSV format with Camera ID & Place Name.")
        return upgraded

    def list_entries(self) -> List[Dict[str, Any]]:
        entries: List[Dict[str, Any]] = []
        if not self.root.is_dir():
            return entries
        for folder in self.root.iterdir():
            if not folder.is_dir():
                continue
            meta_file = folder / "metadata.json"
            if meta_file.is_file():
                try:
                    entries.append(json.loads(meta_file.read_text(encoding="utf-8")))
                except Exception:
                    pass
        entries.sort(key=lambda x: float(x.get("created_at", 0.0)), reverse=True)
        return entries

    @staticmethod
    def _add_movements(events: List[Dict[str, Any]], od_csv: Path) -> None:
        """Junctions: tells for every counted vehicle which movement it made, so a recording can show the counts of any moment."""
        if not od_csv.is_file():
            return
        with open(od_csv, newline="", encoding="utf-8") as f:
            made = {(round(float(r["time_s"]), 2), int(float(r["track_id"]))): r["movement_id"] for r in csv.DictReader(f)}
        for ev in events:
            movement = made.get((ev["t_s"], ev["tid"]))
            if movement:
                ev["mv"] = movement

    def get_entry(self, history_id: str, include_events: bool = True) -> Optional[Dict[str, Any]]:
        try:
            folder = self._safe_dir(history_id)
        except ValueError:
            return None
        meta_file = folder / "metadata.json"
        if not meta_file.is_file():
            return None
        data = json.loads(meta_file.read_text(encoding="utf-8"))
        if include_events:
            ev_file = folder / "events.json"
            data["events"] = json.loads(ev_file.read_text(encoding="utf-8")) if ev_file.is_file() else []
            self._add_movements(data["events"], folder / "od_counts.csv")
        return data

    def get_file_path(self, history_id: str, filename: str) -> Optional[Path]:
        try:
            folder = self._safe_dir(history_id)
        except ValueError:
            return None
        safe_name = Path(filename).name
        target = (folder / safe_name).resolve()
        if target.parent != folder or not target.is_file():
            return None
        return target

    def delete_entry(self, history_id: str) -> bool:
        try:
            folder = self._safe_dir(history_id)
        except ValueError:
            return False
        if not folder.is_dir():
            return False
        shutil.rmtree(folder, ignore_errors=True)
        LOG.info("HISTORY", f"Deleted history record: {history_id}")
        return True
