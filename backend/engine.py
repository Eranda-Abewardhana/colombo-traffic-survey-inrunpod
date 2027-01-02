"""Parallel GPU execution engine, dynamic frontend video queue, zero-delay WebSocket frames, and History archival."""

from __future__ import annotations

import csv
import errno
import json
import os
import re
import queue
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import uuid
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Tuple

import cv2
import numpy as np
import pandas as pd
import psutil
import torch

from .config import COLUMNS, DIRECTIONS, EF_CO2, Settings, parse_video_links
from .counting import (
    COUNTING_VERSION,
    HALVES_S,
    JOIN_STILL_S,
    LOOKAHEAD_S,
    MOVEMENT_LINES_VERSION,
    STILL_OFFSETS_S,
    Detections,
    GateRule,
    LineRule,
    MovementLines,
    MovementLinesRule,
    Track,
    Trip,
    TripCounter,
    TwoLineRule,
    movement_lines,
    standing_flags,
)
from .corridor import interval_of, is_corridor, started_late
from .downloader import (
    VideoDownloader,
    build_deferred_job,
    download_video_specs,
    fetch_model,
    find_cached_or_local_video,
    free_disk_gb,
    prepare_video_jobs,
    video_meta,
)
from .history import HistoryStore
from .log_manager import LOG
from .survey_presets import (
    ALL_PRESET_VIDEOS,
    DATASET_SHARDS,
    DAY4_VIDEOS,
    DEFAULT_VIDEOS,
    MOVEMENT_TYPES,
    PLACE_BY_CODE,
    PLACE_OD_SPECS,
    classify_od_movement,
    counted_movements,
    detect_camera_id,
    detect_default_gates_for_camera,
    detect_default_line_for_camera,
    detect_place_from_name,
    expand_folder_url_to_items,
    gates_fit_view,
    has_movement_lines,
    place_kind,
    resolve_footage_stem,
    shows_no_movement,
)
from .video_io import (
    LiveVideo,
    PreviewWriter,
    decode_cmd,
    nv12_crop,
    nv12_to_bgr,
    probe_gpu_video,
    reset_live_dir,
    video_stream_info,
    widen_pipe,
    work_size,
    write_frames,
    yuv_factors,
)
from .vision import (
    ClipVanVerifier,
    DetectorPool,
    LayerCache,
    as_csv,
    as_text,
    box_iou,
    clean_lines,
    clock,
    draw_gates,
    draw_line,
    draw_movement_lines,
    draw_od_panel,
    draw_panel,
    draw_two_lines,
    draw_vehicle_box,
    draw_video_time,
    encode_jpg,
    fit_inbound,
    interval_table,
    line_geometry,
    look_of,
    resolve_counting_lines,
    resolve_video_identity,
    save_counts,
    shrink,
    smooth_track_box,
    two_line_geometry,
)

SPEEDS = [0.5, 0.75, 1, 2, 4, 0]  # 0.5 and 0.75: slow motion for checking heavy traffic; 0 = Max unthrottled GPU throughput
CHUNK = 4
BATCH = 32
ROUND = 48        # frames counted per round, by all videos together: short rounds keep every picture moving
SMOOTH_FPS = 20   # pictures per second at a chosen speed
BACKLOG_S = 4.0   # a chosen speed catches up after a hold-up of at most this long
HURRY_STEP_S = 0.25  # seconds of the video between two pictures while +5 s is being counted

Frame = Tuple[int, np.ndarray, Tuple[np.ndarray, ...]]  # (frame number, NV12 frame, the frames in between before it)
VehicleBox = Tuple[Optional[np.ndarray], np.ndarray, str, Optional[str], int]  # (box one step before, box, category, direction, id)
TILE_SECONDS = 0.5
RECORDING_MIN_FREE_GB = 8.0  # with less free disk a video is counted without a recording: the next videos need 6 GB
FINISHED = ("done", "stopped", "failed")
OD_DIR_KEYS = {"inbound": "in", "outbound": "out", "internal": "internal", "external": "external"}
OD_TAGS = {"inbound": "IN", "outbound": "OUT", "internal": "INT", "external": "EXT"}

try:
    import pynvml
    pynvml.nvmlInit()
except Exception:
    pynvml = None


def query_gpu_stats(num_gpus: int) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for g in range(num_gpus):
        try:
            free_b, total_b = torch.cuda.mem_get_info(g)
            used_b = total_b - free_b
            util: Dict[str, Any] = {}
            if pynvml is not None:
                try:
                    h = pynvml.nvmlDeviceGetHandleByIndex(g)
                    util = {
                        "util": pynvml.nvmlDeviceGetUtilizationRates(h).gpu,
                        "dec": pynvml.nvmlDeviceGetDecoderUtilization(h)[0],
                        "enc": pynvml.nvmlDeviceGetEncoderUtilization(h)[0],
                    }
                except Exception:
                    pass
            out.append(
                {
                    **util,
                    "id": g,
                    "name": torch.cuda.get_device_name(g),
                    "used_gb": round(used_b / 1e9, 2),
                    "free_gb": round(free_b / 1e9, 2),
                    "total_gb": round(total_b / 1e9, 2),
                }
            )
        except Exception:
            pass
    return out


class PipelineHub:
    """Shared state exposed to the FastAPI server, WebSocket zero-delay players, and Next.js frontend."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.lock = threading.Lock()
        self.phase: str = "initializing"  # initializing | downloading_model | downloading_videos | detecting_lines | ready | running | completed | failed
        self.error: Optional[str] = None
        self.started_at: float = time.time()
        self.finished_at: Optional[float] = None
        self.finished_all: bool = False
        self.session_stop = threading.Event()

        self.num_gpus: int = torch.cuda.device_count()
        self.device: str = "cuda:0" if self.num_gpus > 0 else "cpu"
        self.vcpus: int = os.cpu_count() or 2

        self.start_parallel: int = (
            settings.max_parallel
            if settings.max_parallel is not None
            else (max(2, min(6, max(2 * self.num_gpus, self.vcpus))) if self.num_gpus > 0 else 1)
        )
        self.ceil_parallel: int = (
            settings.max_parallel
            if settings.max_parallel is not None
            else (min(7, max(self.start_parallel + 1, 3 * self.num_gpus)) if self.num_gpus > 0 else 1)
        )

        self.max_parallel: int = self.ceil_parallel
        self.effective_parallel: int = self.start_parallel
        self.auto_governor: bool = settings.auto_governor
        self.governor_note: str = "Initializing RunPod GPU pipeline..."
        self.fps: float = 0.0

        self.next_video_no: int = 1
        self.jobs: List[Dict[str, Any]] = []
        self.streams: List["Stream"] = []
        self.ingest_tasks: Dict[str, Dict[str, Any]] = {}
        self.results: List[Tuple[Dict[str, Any], List[Dict[str, Any]], pd.DataFrame, Optional[str], str]] = []
        self.final_report: Dict[str, Any] = {}
        self.control_q: "queue.Queue[Dict[str, Any]]" = queue.Queue()

        self.pool: Optional[DetectorPool] = None
        self.verifier: Optional[ClipVanVerifier] = None
        self.nvenc_ok: Dict[int, bool] = {}
        self.review_dir: Path = settings.model_dir.parent / "review"
        self.history = HistoryStore(settings.work_dir)
        self._prefetch_wake = threading.Event()
        self._priority_prefetch_nos: List[int] = []
        self._camera_auto_lines: Dict[str, Dict[str, Any]] = {}
        self._clean_frames_dir: Path = settings.video_dir / "_clean_frames"
        self._clean_frames_dir.mkdir(parents=True, exist_ok=True)
        self._startup_disk_cleanup()
        self.history.upgrade_csv_exports(settings)

    def _startup_disk_cleanup(self) -> None:
        """Frees transient review JPEGs, stale preview MP4s, and excess cached raw MP4s while preserving History."""
        shutil.rmtree(self.review_dir, ignore_errors=True)
        for stale_mp4 in self.settings.work_dir.glob("preview_*.mp4"):
            try:
                stale_mp4.unlink(missing_ok=True)
            except OSError:
                pass
        if free_disk_gb(self.settings.video_dir) < 16.0 and self.settings.video_dir.is_dir():
            cached_files: List[Tuple[float, Path]] = []
            for p in self.settings.video_dir.rglob("*"):
                if not p.is_file() or "_clean_frames" in p.parts:
                    continue
                try:
                    cached_files.append((p.stat().st_mtime, p))
                except OSError:
                    continue
            cached_files.sort(key=lambda x: x[0])
            freed_b = 0
            for _, p in cached_files:
                if free_disk_gb(self.settings.video_dir) >= 22.0:
                    break
                try:
                    sz = p.stat().st_size
                    p.unlink(missing_ok=True)
                    freed_b += sz
                    if p.parent != self.settings.video_dir and not any(p.parent.iterdir()):
                        p.parent.rmdir()
                except OSError:
                    pass
            if freed_b > 0:
                LOG.info(
                    "DISK",
                    f"Startup disk recovery freed {freed_b / 1e9:.2f} GB from raw video cache "
                    f"({free_disk_gb(self.settings.video_dir):.1f} GB now free; History preserved).",
                )

    def _is_managed_cache_path(self, path_str: str) -> bool:
        """True only for files inside settings.video_dir (/workspace/cache/videos); NEVER /workspace/videos."""
        if not path_str:
            return False
        try:
            p = Path(path_str).resolve()
            cache_root = self.settings.video_dir.resolve()
            return cache_root in p.parents
        except Exception:
            return False

    def evict_finished_video_cache(self, aggressive: bool = False) -> float:
        """Evicts raw cached MP4s of finished streams from /workspace/cache/videos so 78+ videos never fill disk."""
        streams = list(self.streams)
        protected_paths = set()
        low_disk = aggressive or free_disk_gb(self.settings.video_dir) < 14.0
        for s in streams:
            p_str = str(s.job.get("path") or "")
            if not p_str:
                continue
            if s.cap is not None or s.state in ("running", "queued", "throttled", "paused"):
                protected_paths.add(str(Path(p_str).resolve()))
            elif s.state in ("waiting", "failed") and not low_disk:
                protected_paths.add(str(Path(p_str).resolve()))

        freed_mb = 0.0
        for s in streams:
            if s.cap is not None:
                continue
            if s.state not in FINISHED and not (aggressive and s.state == "waiting"):
                continue
            p_str = str(s.job.get("path") or "")
            if not p_str or not self._is_managed_cache_path(p_str):
                continue
            p_res = str(Path(p_str).resolve())
            if p_res in protected_paths:
                continue
            p = Path(p_res)
            if p.is_file():
                s.ensure_clean_thumb_saved()
                try:
                    sz_mb = p.stat().st_size / 1e6
                    p.unlink(missing_ok=True)
                    if p.parent != self.settings.video_dir.resolve() and p.parent.is_dir() and not any(p.parent.iterdir()):
                        p.parent.rmdir()
                    freed_mb += sz_mb
                    s.job["path"] = ""
                    s.job["deferred_download"] = True
                    LOG.info(
                        "DISK",
                        f"Evicted finished raw video cache for Video {s.job['no']} ({p.name}, {sz_mb:.1f} MB freed · "
                        f"{free_disk_gb(self.settings.video_dir):.1f} GB free)",
                    )
                except OSError:
                    pass
            else:
                s.job["path"] = ""
                s.job["deferred_download"] = True

        if aggressive and self.review_dir.is_dir():
            shutil.rmtree(self.review_dir, ignore_errors=True)
        return freed_mb

    def request_priority_prefetch(self, video_no: int) -> None:
        with self.lock:
            if video_no in self._priority_prefetch_nos:
                self._priority_prefetch_nos.remove(video_no)
            self._priority_prefetch_nos.insert(0, video_no)
        self._prefetch_wake.set()

    def materialize_stream_source(self, st: "Stream") -> bool:
        """Downloads and probes a deferred stream just-in-time before opening on GPU (or opening Line Editor)."""
        with st._source_lock:
            if st.is_source_ready():
                return True
            self.evict_finished_video_cache(aggressive=free_disk_gb(self.settings.video_dir) < 10.0)
            src_url = str(st.job.get("url") or "").strip()
            if not src_url:
                raise RuntimeError(f"Video {st.job['no']} has no source URL to download.")

            downloader = VideoDownloader(self.settings)
            paths = downloader.fetch_all(src_url, name_hint=str(st.job.get("name") or ""))
            if not paths:
                raise RuntimeError(f"Download produced no video file for Video {st.job['no']}.")
            path = paths[0]
            minutes, fps, w, h = video_meta(path)
            if minutes < 10.0 / 60.0:
                raise RuntimeError(f"Downloaded Video {st.job['no']} ({Path(path).name}) is unreadable or <10s.")

            st.job["path"] = path
            st.job["name"] = Path(path).name
            st.job["minutes"] = minutes
            st.job["fps"] = fps
            st.job["width"] = w
            st.job["height"] = h
            st.job["deferred_download"] = False
            st.fps = fps

            stamp = re.search(r"(\d{4}-\d\d-\d\d)_(\d\d)-(\d\d)_to_(\d\d)-(\d\d)", st.job["name"])
            if stamp:
                date, h1, m1, h2, m2 = stamp.groups()
                st.job["date"] = date
                st.job["start_time"] = st.job.get("start_time") or f"{h1}:{m1}:00"
                st.job["named_minutes"] = (int(h2) * 60 + int(m2) - int(h1) * 60 - int(m1)) % 1440

            probe_gpu_video([st.job], self.settings, self.num_gpus)
            cam_key = st._camera_view_key()
            if st.job.get("needs_auto_line") and self.pool is not None:
                cached_cam_line = self._camera_auto_lines.get(cam_key) if cam_key else None
                if cached_cam_line and st.job.get("line_source") != "manually positioned in Next.js UI":
                    st.job["line"] = [list(p) for p in cached_cam_line["line"]]
                    st.job["inbound"] = cached_cam_line["inbound"]
                    st.job["line_source"] = cached_cam_line["line_source"]
                else:
                    if st.job.get("line_source") != "manually positioned in Next.js UI":
                        st.job["line"] = None
                    resolve_counting_lines([st.job], self.pool, self.settings)
                    if cam_key and st.job.get("line") and "auto-detected" in str(st.job.get("line_source") or ""):
                        self._record_and_propagate_camera_auto_line(cam_key, st.job, exclude_no=st.job["no"])
            st.job["needs_auto_line"] = False

            if st.cap is None:
                st.render_initial_preview()
            return True

    def _rolling_prefetch_loop(self) -> None:
        """Background sliding-window downloader: keeps next GPU slots preloaded while capping disk usage."""
        while not self.session_stop.is_set():
            self._prefetch_wake.wait(timeout=2.0)
            self._prefetch_wake.clear()
            if self.session_stop.is_set() or self.pool is None:
                continue

            self.evict_finished_video_cache()
            streams = list(self.streams)
            if not streams:
                continue

            target_stream: Optional[Stream] = None
            with self.lock:
                while self._priority_prefetch_nos:
                    pno = self._priority_prefetch_nos.pop(0)
                    cand = next((s for s in streams if s.job["no"] == pno), None)
                    if cand is not None and not cand.is_source_ready() and cand.state != "failed":
                        target_stream = cand
                        break

            if target_stream is None:
                ready_queued = sum(
                    1 for s in streams if s.state in ("running", "queued", "throttled") and s.is_source_ready()
                )
                want_ready = max(3, self.effective_parallel + 2)
                free_gb = free_disk_gb(self.settings.video_dir)
                if ready_queued < want_ready and (free_gb >= 6.0 or (ready_queued == 0 and free_gb >= 1.2)):
                    deferred_active = [
                        s for s in streams if s.state in ("throttled", "queued") and not s.is_source_ready()
                    ]
                    if deferred_active:
                        target_stream = deferred_active[0]
                elif free_gb >= 18.0:
                    ready_any = sum(1 for s in streams if s.state not in FINISHED and s.is_source_ready())
                    if ready_any < want_ready:
                        deferred_wait = [s for s in streams if s.state == "waiting" and not s.is_source_ready()]
                        if deferred_wait:
                            target_stream = deferred_wait[0]

            if target_stream is not None:
                try:
                    self.materialize_stream_source(target_stream)
                    self._prefetch_wake.set()
                except Exception as exc:
                    LOG.error("DOWNLOAD", f"Rolling prefetch failed for Video {target_stream.job['no']} ({target_stream.job['name']}): {exc}")
                    if target_stream.state in ("queued", "throttled"):
                        target_stream.set_state("failed")
                    time.sleep(2.0)
                continue

            # Seed real road reference frames for any deferred camera view still showing a placeholder canvas
            unseen = next(
                (
                    s
                    for s in streams
                    if s.state not in FINISHED and not s._has_real_preview_frame and not s.is_source_ready()
                ),
                None,
            )
            if unseen is not None and free_disk_gb(self.settings.video_dir) >= 3.0:
                try:
                    self.seed_camera_preview_frame(unseen)
                    self._prefetch_wake.set()
                except Exception as exc:
                    LOG.warn("PREVIEW", f"Background preview frame seed skipped for Video {unseen.job['no']}: {exc}")
                    unseen._has_real_preview_frame = True

    def _record_and_propagate_camera_auto_line(
        self,
        cam_key: str,
        source_job: Dict[str, Any],
        exclude_no: int = -1,
    ) -> None:
        """Shares a newly auto-detected yellow boundary across sibling hours of the same fixed camera-day."""
        if not cam_key or not source_job.get("line"):
            return
        cached = {
            "line": [list(p) for p in source_job["line"]],
            "inbound": str(source_job.get("inbound") or "down"),
            "line_source": str(source_job.get("line_source") or "auto-detected yellow road boundary"),
        }
        self._camera_auto_lines[cam_key] = cached
        for s in list(self.streams):
            if s.job["no"] == exclude_no or s.cap is not None or s.done >= s.first:
                continue
            if s._camera_view_key() == cam_key and s.job.get("needs_auto_line"):
                if s.job.get("line_source") == "manually positioned in Next.js UI":
                    continue
                s.job["line"] = [list(p) for p in cached["line"]]
                s.job["inbound"] = cached["inbound"]
                s.job["line_source"] = cached["line_source"]
                s.job["needs_auto_line"] = False
                try:
                    s.render_initial_preview()
                except Exception:
                    pass

    def refresh_sibling_camera_previews(self, cam_key: str, exclude_no: int = -1) -> None:
        if not cam_key:
            return
        for s in list(self.streams):
            if s.job["no"] == exclude_no or s.cap is not None or s._has_real_preview_frame:
                continue
            if s._camera_view_key() == cam_key:
                try:
                    s.render_initial_preview()
                except Exception:
                    pass

    def seed_camera_preview_frame(self, st: "Stream") -> None:
        """Fetches 1 representative clip to populate real road preview JPEGs for a camera group without filling disk."""
        self.materialize_stream_source(st)
        st.ensure_clean_thumb_saved()
        cam_key = st._camera_view_key()
        if cam_key:
            self.refresh_sibling_camera_previews(cam_key, exclude_no=st.job["no"])
        streams = list(self.streams)
        ready_non_fin = sum(1 for s in streams if s.state not in FINISHED and s.is_source_ready())
        want_ready = max(4, self.effective_parallel + 2)
        if st.cap is None and st.state != "running" and (ready_non_fin > want_ready or free_disk_gb(self.settings.video_dir) < 16.0):
            p_str = str(st.job.get("path") or "")
            if p_str and self._is_managed_cache_path(p_str):
                try:
                    p = Path(p_str)
                    p.unlink(missing_ok=True)
                    if p.parent != self.settings.video_dir.resolve() and p.parent.is_dir() and not any(p.parent.iterdir()):
                        p.parent.rmdir()
                    st.job["path"] = ""
                    st.job["deferred_download"] = True
                except OSError:
                    pass

    def allocate_video_no(self, count: int = 1) -> int:
        with self.lock:
            start = self.next_video_no
            self.next_video_no += max(1, count)
            return start

    def enqueue_video_urls(
        self,
        raw_urls: Any = "",
        count_mode: str = "both",
        inbound: str = "left",
        start_min: Optional[float] = None,
        end_min: Optional[float] = None,
        auto_start: bool = False,
        items: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Asynchronously downloads per-video URL configs (preserving preset Place/Line/Direction when provided) & auto-detects yellow lines."""
        normalized_items: List[Dict[str, Any]] = []
        if isinstance(items, list) and items:
            for entry in items:
                entry_urls = parse_video_links(str(entry.get("url", "")))
                explicit_place = PLACE_BY_CODE.get(str(entry.get("place_code") or "").upper())
                preset_line = entry.get("line") if isinstance(entry.get("line"), list) and len(entry.get("line")) >= 2 else None
                for u in entry_urls:
                    expanded_folder = expand_folder_url_to_items(
                        u,
                        count_mode=str(entry.get("count_mode") or ""),
                        inbound=str(entry.get("inbound") or ""),
                    )
                    if expanded_folder:
                        for f_item in expanded_folder:
                            if explicit_place:
                                f_item["place_code"] = explicit_place["place_code"]
                                f_item["place_name"] = explicit_place["name"]
                            if preset_line:
                                f_item["line"] = [list(p) for p in preset_line]
                                f_item["line_source"] = "preset yellow boundary"
                            normalized_items.append(f_item)
                        continue
                    matched_place = explicit_place or detect_place_from_name(str(entry.get("name") or u))
                    cam_line = detect_default_line_for_camera(str(entry.get("name") or u))
                    raw_cm = str(entry.get("count_mode") or "").lower()
                    if raw_cm in ("both", "inbound", "outbound"):
                        cm = raw_cm
                    elif matched_place:
                        cm = matched_place["default_count_mode"]
                    else:
                        cm = count_mode if count_mode in ("both", "inbound", "outbound") else "both"

                    raw_ib = str(entry.get("inbound") or "").lower()
                    if raw_ib in ("left", "right", "up", "down"):
                        ib = raw_ib
                    elif cam_line:
                        ib = cam_line["inbound"]
                    elif matched_place:
                        ib = matched_place["default_inbound"]
                    else:
                        ib = inbound if inbound in ("left", "right", "up", "down") else self.settings.default_inbound

                    use_line = preset_line or (cam_line["line"] if cam_line else None)
                    raw_gates = entry.get("gates")
                    use_gates = (
                        raw_gates
                        if isinstance(raw_gates, list) and len(raw_gates) >= 2
                        else detect_default_gates_for_camera(str(entry.get("name") or u))
                    )
                    normalized_items.append(
                        {
                            "url": u,
                            "name": str(entry.get("name") or ""),
                            "count_mode": cm,
                            "inbound": ib,
                            "line": use_line,
                            "gates": use_gates,
                            "place_code": matched_place["place_code"] if matched_place else "",
                            "place_name": matched_place["name"] if matched_place else "",
                            "line_source": (
                                cam_line["line_source"]
                                if (use_line and cam_line)
                                else ("preset yellow boundary" if use_line else "")
                            ),
                        }
                    )
        else:
            if isinstance(raw_urls, list):
                urls: List[str] = []
                for item in raw_urls:
                    urls.extend(parse_video_links(str(item)))
            else:
                urls = parse_video_links(str(raw_urls))
            for u in urls:
                expanded_folder = expand_folder_url_to_items(
                    u,
                    count_mode=count_mode if count_mode in ("both", "inbound", "outbound") else "",
                    inbound=inbound if inbound in ("left", "right", "up", "down") else "",
                )
                if expanded_folder:
                    normalized_items.extend(expanded_folder)
                    continue
                matched_place = detect_place_from_name(u)
                cam_line = detect_default_line_for_camera(u)
                cm = (
                    matched_place["default_count_mode"]
                    if (matched_place and count_mode not in ("both", "inbound", "outbound"))
                    else (count_mode if count_mode in ("both", "inbound", "outbound") else "both")
                )
                ib = (
                    cam_line["inbound"]
                    if (cam_line and inbound not in ("left", "right", "up", "down"))
                    else (
                        matched_place["default_inbound"]
                        if (matched_place and inbound not in ("left", "right", "up", "down"))
                        else (inbound if inbound in ("left", "right", "up", "down") else self.settings.default_inbound)
                    )
                )
                normalized_items.append(
                    {
                        "url": u,
                        "count_mode": cm,
                        "inbound": ib,
                        "line": cam_line["line"] if cam_line else None,
                        "gates": detect_default_gates_for_camera(u),
                        "place_code": matched_place["place_code"] if matched_place else "",
                        "place_name": matched_place["name"] if matched_place else "",
                        "line_source": cam_line["line_source"] if cam_line else "",
                    }
                )

        if not normalized_items:
            raise ValueError("Please provide at least one valid video URL (Google Drive, MP4, or stream URL).")

        urls = [it["url"] for it in normalized_items]
        modes_summary = "/".join(sorted({it["count_mode"] for it in normalized_items}))

        # Deduplicate double-clicks: if an identical URL set is already downloading/detecting, return that task!
        with self.lock:
            for existing in self.ingest_tasks.values():
                if existing["status"] in ("downloading", "detecting_line") and existing["urls"] == urls:
                    LOG.info("INGEST", f"[{existing['task_id']}] Skipping duplicate submit — already processing same URL(s).")
                    return existing

        task_id = f"add_{uuid.uuid4().hex[:8]}"
        task_state = {
            "task_id": task_id,
            "urls": urls,
            "count_mode": modes_summary,
            "status": "downloading",
            "message": f"Downloading {len(normalized_items)} video URL(s)...",
            "added_videos": [],
            "created_at": time.time(),
        }
        with self.lock:
            self.ingest_tasks[task_id] = task_state

        def _on_progress(msg: str) -> None:
            task_state["message"] = msg

        def _worker() -> None:
            try:
                while self.pool is None and not self.session_stop.is_set() and self.phase != "failed":
                    task_state["message"] = "Waiting for YOLO26n GPU model initialization..."
                    time.sleep(0.5)
                if self.pool is None:
                    raise RuntimeError("GPU DetectorPool is unavailable.")

                specs = [
                    {
                        "url": it["url"],
                        "name": it.get("name", ""),
                        "line": it.get("line"),  # Uses C5 preset boundary line when mapped, else auto-detects!
                        "inbound": it["inbound"],
                        "count_mode": it["count_mode"],
                        "place_code": it.get("place_code", ""),
                        "place_name": it.get("place_name", ""),
                        "line_source": it.get("line_source", ""),
                        "gates": it.get("gates") or [],
                        "start_min": start_min,
                        "end_min": end_min,
                        "start_time": None,
                    }
                    for it in normalized_items
                ]

                base_no = self.allocate_video_no(len(specs) * 4)
                eager_cap = max(3, min(6, self.start_parallel))
                LOG.info("INGEST", f"[{task_id}] Preparing {len(specs)} video URL(s) submitted from Next.js UI (rolling disk cache={eager_cap} preload slots)...")
                self.evict_finished_video_cache()
                new_jobs = download_video_specs(
                    specs,
                    self.settings,
                    starting_no=base_no,
                    progress_cb=_on_progress,
                    max_eager_downloads=eager_cap,
                    min_free_gb=10.0,
                )
                if not new_jobs:
                    raise RuntimeError("Video download failed or produced no readable video files. Check URL sharing permissions.")

                with self.lock:
                    self.next_video_no = max(self.next_video_no, max(j["no"] for j in new_jobs) + 1)

                task_state["status"] = "detecting_line"
                task_state["message"] = f"Auto-detecting yellow counting line boundary for {len(new_jobs)} video(s)..."
                probe_gpu_video(new_jobs, self.settings, self.num_gpus)

                # Resolve & register each video immediately as its yellow line finishes so multiple videos run in parallel!
                added_nos: List[int] = []
                for job in new_jobs:
                    # Auto-enrich place code/name & camera-specific line from filename/URL
                    place = detect_place_from_name(job["name"]) or detect_place_from_name(job.get("url", ""))
                    cam_line = detect_default_line_for_camera(job["name"]) or detect_default_line_for_camera(job.get("url", ""))
                    if place:
                        if not job.get("place_code"):
                            job["place_code"] = place["place_code"]
                        if not job.get("place_name"):
                            job["place_name"] = place["name"]
                    if not job.get("camera_id"):
                        job["camera_id"] = detect_camera_id(job["name"]) or detect_camera_id(job.get("url", "")) or ""
                    if (not job.get("line") or job.get("needs_auto_line")) and cam_line:
                        job["line"] = cam_line["line"]
                        job["inbound"] = cam_line["inbound"]
                        job["line_source"] = cam_line["line_source"]
                        job["needs_auto_line"] = False
                    if not job.get("gates"):
                        job["gates"] = detect_default_gates_for_camera(job["name"]) or detect_default_gates_for_camera(job.get("url", ""))
                    task_state["message"] = (
                        f"Preparing {job.get('place_code') or job.get('camera_id') or 'Video'} {job['no']} ({job['name']})..."
                    )
                    m_ck = re.match(r"^(C\d+_Lens\d+_\d{4}-\d\d-\d\d)", str(job.get("name") or ""), flags=re.I)
                    ck = m_ck.group(1).upper() if m_ck else ""
                    if job.get("needs_auto_line") and ck and ck in self._camera_auto_lines:
                        cached_cl = self._camera_auto_lines[ck]
                        job["line"] = [list(p) for p in cached_cl["line"]]
                        job["inbound"] = cached_cl["inbound"]
                        job["line_source"] = cached_cl["line_source"]
                        job["needs_auto_line"] = False
                    elif not job.get("deferred_download") or not job.get("needs_auto_line"):
                        resolve_counting_lines([job], self.pool, self.settings)
                        if ck and job.get("line") and "auto-detected" in str(job.get("line_source") or ""):
                            self._camera_auto_lines[ck] = {
                                "line": [list(p) for p in job["line"]],
                                "inbound": str(job.get("inbound") or "down"),
                                "line_source": str(job.get("line_source") or "auto-detected yellow road boundary"),
                            }
                            self._record_and_propagate_camera_auto_line(ck, job, exclude_no=job["no"])
                    st = Stream(job, self, self.review_dir)
                    if auto_start:
                        st.set_state("queued")
                    with self.lock:
                        self.jobs.append(job)
                        self.streams.append(st)
                    added_nos.append(job["no"])
                self.save_workspace_state()
                self._prefetch_wake.set()

                task_state["status"] = "ready"
                task_state["added_videos"] = added_nos
                task_state["message"] = (
                    f"Ready! Added Video(s) {added_nos} with preset/auto-detected yellow counting line."
                    + (" Queued for counting." if auto_start else " Inspect/adjust line or press Play.")
                )
                LOG.ok("INGEST", f"[{task_id}] {task_state['message']}")
            except Exception as exc:
                task_state["status"] = "failed"
                task_state["message"] = str(exc)
                LOG.error("INGEST", f"[{task_id}] Failed to ingest video URL(s): {exc}")

        threading.Thread(target=_worker, name=f"ingest-{task_id}", daemon=True).start()
        return task_state

    def remove_video(self, no: int) -> bool:
        target = next((s for s in self.streams if s.job["no"] == no), None)
        if target is None:
            return False
        target.release()
        target.state = "stopped"
        old_path = str(target.job.get("path") or "")
        clean_thumb = target._clean_thumb_path()
        with self.lock:
            self.streams = [s for s in self.streams if s.job["no"] != no]
            self.jobs = [j for j in self.jobs if j["no"] != no]
        self.save_workspace_state()
        clean_thumb.unlink(missing_ok=True)
        if old_path and self._is_managed_cache_path(old_path):
            still_used = any(str(s.job.get("path") or "") == old_path for s in self.streams)
            if not still_used:
                try:
                    p = Path(old_path)
                    p.unlink(missing_ok=True)
                    if p.parent != self.settings.video_dir.resolve() and p.parent.is_dir() and not any(p.parent.iterdir()):
                        p.parent.rmdir()
                except OSError:
                    pass
        self._prefetch_wake.set()
        LOG.info("VIDEO", f"Removed Video {no} ({target.job['name']}) from active workspace.")
        return True

    def seed_dataset_if_empty(self, dataset: str = "", auto_start: bool = True) -> Dict[str, Any]:
        """
        Additive, zero-loss dataset / GPU-shard synchronizer:
        - Preserves 100% of old History runs and completed/in-progress Live Workspace cards (e.g. Day 1-3 on RTX 4090
          or active C12 runs on A40).
        - When syncing a Day 4 GPU shard ('day4_a40' or 'day4_rtx4090'), prunes ONLY unstarted (0%) Day 4 queued cards
          that were reassigned to the other GPU shard.
        - Appends any missing videos from the target shard and starts queueing them automatically.
        """
        ds = (dataset or self.settings.survey_dataset or "").strip().lower()
        targets = DATASET_SHARDS.get(ds)
        if not targets:
            return {"ok": False, "seeded": False, "dataset": ds, "reason": f"unknown_dataset:{ds}"}

        with self.lock:
            active_ingests = [
                t for t in self.ingest_tasks.values() if t.get("status") in ("downloading", "detecting_line")
            ]
            if active_ingests:
                return {
                    "ok": True,
                    "seeded": False,
                    "dataset": ds,
                    "reason": "ingest_already_running",
                    "existing_videos": len(self.streams),
                }

        target_names = {v["name"].lower() for v in targets}
        all_day4_names = {v["name"].lower() for v in DAY4_VIDEOS}
        pruned_nos: List[int] = []

        # On a split Day 4 shard, drop ONLY unstarted (0%) Day 4 videos reassigned to the sibling GPU Pod
        if ds in ("day4_a40", "day4_rtx4090"):
            for s in list(self.streams):
                sname = str(s.job.get("name") or "").lower()
                has_progress = s.state == "done" or s.done >= s.first or bool(s.rows) or bool(s.od_rows)
                if sname in all_day4_names and sname not in target_names and not has_progress:
                    vno = int(s.job["no"])
                    if self.remove_video(vno):
                        pruned_nos.append(vno)

        existing_names = {str(s.job.get("name") or "").lower() for s in list(self.streams)}
        existing_urls = {str(s.job.get("url") or "").strip() for s in list(self.streams)}

        # Ensure any already-loaded unstarted target shard streams are queued when auto_start is enabled
        requeued_n = 0
        if auto_start:
            for s in list(self.streams):
                sname = str(s.job.get("name") or "").lower()
                if sname in target_names and s.state == "waiting":
                    s.set_state("queued")
                    requeued_n += 1
            if requeued_n > 0:
                self.save_workspace_state()
                self._prefetch_wake.set()

        missing = [
            v
            for v in targets
            if v["name"].lower() not in existing_names and v["url"].strip() not in existing_urls
        ]
        if not missing:
            LOG.info(
                "DATASET",
                f"Shard '{ds.upper()}' already synced ({len(self.streams)} workspace video(s), "
                f"pruned={len(pruned_nos)}, requeued={requeued_n}).",
            )
            return {
                "ok": True,
                "seeded": False,
                "dataset": ds,
                "count": 0,
                "pruned": len(pruned_nos),
                "requeued": requeued_n,
                "existing_videos": len(self.streams),
            }

        task = self.enqueue_video_urls(items=missing, auto_start=auto_start)
        LOG.ok(
            "DATASET",
            f"Synced shard '{ds.upper()}': appended {len(missing)} video(s), pruned {len(pruned_nos)} reassigned 0% "
            f"video(s), preserved {len(self.streams)} existing workspace video(s) (auto_start={auto_start})!",
        )
        return {
            "ok": True,
            "seeded": True,
            "dataset": ds,
            "count": len(missing),
            "pruned": len(pruned_nos),
            "preserved": len(self.streams),
            "task": task,
        }

    def save_workspace_state(self) -> None:
        """Atomically persists all Live Workspace cards & latest card JPEGs so container updates/restarts lose zero UI state."""
        try:
            streams = list(self.streams)
            ws_path = self.settings.work_dir / "workspace_state.json"
            frames_dir = self.settings.work_dir / "frames"
            frames_dir.mkdir(parents=True, exist_ok=True)
            snaps = []
            for s in streams:
                snaps.append({**s.public_snapshot(), "speed_chosen": s.speed_chosen, "counting_version": s.counting_version})
                jpg = s.still()
                if jpg and s._has_real_preview_frame:
                    f_dest = frames_dir / f"frame_v{s.job['no']}.jpg"
                    if not f_dest.is_file() or s.state in ("done", "paused", "failed", "stopped"):
                        f_dest.write_bytes(jpg)
            payload = {
                "saved_at": time.time(),
                "next_video_no": self.next_video_no,
                "videos": snaps,
            }
            tmp = ws_path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            os.replace(tmp, ws_path)
        except Exception:
            pass

    def restore_workspace_from_disk(self) -> int:
        """Rehydrates Live Workspace cards (completed 100% cards, mid-run checkpoints, and queued videos) from disk."""
        if self.streams:
            return len(self.streams)
        ws_path = self.settings.work_dir / "workspace_state.json"
        if not ws_path.is_file():
            return 0
        try:
            ws_data = json.loads(ws_path.read_text(encoding="utf-8"))
        except Exception as exc:
            LOG.warn("RESTORE", f"Could not parse workspace_state.json: {exc}")
            return 0

        raw_videos = ws_data.get("videos") or []
        if not raw_videos:
            return 0

        saved_gates_names: set = set()
        gates_file = self.settings.work_dir / "gates.json"
        if gates_file.is_file():
            try:
                saved_gates = json.loads(gates_file.read_text(encoding="utf-8"))
                saved_gates_names = {n for n, g in saved_gates.items() if gates_fit_view(n, g.get("gates") if isinstance(g, dict) else g)}
            except Exception:
                pass

        saved_lines_names: set = set()
        lines_file = self.settings.work_dir / "lines.json"
        if lines_file.is_file():
            try:
                saved_lines_names = set(json.loads(lines_file.read_text(encoding="utf-8")).keys())
            except Exception:
                pass

        default_url_by_name = {v["name"].lower(): v["url"] for v in ALL_PRESET_VIDEOS}
        restored_jobs: List[Dict[str, Any]] = []
        restored_streams: List["Stream"] = []
        max_no = int(ws_data.get("next_video_no") or 1)

        def _read_event_csvs(st_obj: "Stream") -> None:
            ev_candidates = [self.settings.work_dir / f"events_{st_obj.tag}.csv"]
            if st_obj.last_history_id:
                hp = self.history.get_file_path(st_obj.last_history_id, "events.csv")
                if hp is not None:
                    ev_candidates.append(hp)
            for ep in ev_candidates:
                if ep.is_file():
                    try:
                        with open(ep, "r", encoding="utf-8", newline="") as fp:
                            rows = []
                            for r in csv.DictReader(fp):
                                rows.append(
                                    {
                                        **r,
                                        "playback_s": float(r.get("playback_s") or 0.0),
                                        "time_s": float(r.get("time_s") or 0.0),
                                        "co2_kg": float(r.get("co2_kg") or 0.0),
                                        "track_id": int(float(r.get("track_id") or 0)),
                                    }
                                )
                            if rows:
                                st_obj.rows = rows
                                break
                    except Exception:
                        pass

            od_candidates = [self.settings.work_dir / f"od_counts_{st_obj.tag}.csv"]
            if st_obj.last_history_id:
                ohp = self.history.get_file_path(st_obj.last_history_id, "od_counts.csv")
                if ohp is not None:
                    od_candidates.append(ohp)
            for op in od_candidates:
                if op.is_file():
                    try:
                        with open(op, "r", encoding="utf-8", newline="") as fp:
                            od_rows = []
                            for r in csv.DictReader(fp):
                                od_rows.append(
                                    {
                                        **r,
                                        "time_s": float(r.get("time_s") or 0.0),
                                        "track_id": int(float(r.get("track_id") or 0)),
                                    }
                                )
                            if od_rows:
                                st_obj.od_rows = od_rows
                                break
                    except Exception:
                        pass

        for v in raw_videos:
            try:
                no = int(v["no"])
                name = str(v.get("name") or f"video_{no}.mp4")
                url = str(v.get("url") or "").strip() or default_url_by_name.get(name.lower(), "")
                pct = float(v.get("pct") or 0.0)
                orig_state = str(v.get("pre_deploy_state") or v.get("state") or "waiting").lower()
                if shows_no_movement(name) and orig_state != "done" and pct < 99.8:
                    LOG.info("RESTORE", f"Left out Video {no} ({name}): the survey marks no movement in this camera view.")
                    continue

                place = PLACE_BY_CODE.get(str(v.get("place_code") or "").upper()) or detect_place_from_name(name) or detect_place_from_name(url)
                cam_line = detect_default_line_for_camera(name) or detect_default_line_for_camera(url)
                cam_gates = detect_default_gates_for_camera(name) or detect_default_gates_for_camera(url)

                # Upgrade unstarted videos (or previously uncalibrated fallback/auto-line cards that now have O-D gates or calibrated lines)
                had_saved_gates = bool(isinstance(v.get("gates"), list) and len(v.get("gates")) >= 2)
                has_manual_gates = name in saved_gates_names
                prev_lsrc = str(v.get("line_source") or "").lower()
                has_manual_line = name in saved_lines_names or "saved from next.js ui" in prev_lsrc
                was_uncalibrated_line = (
                    not prev_lsrc
                    or "fallback" in prev_lsrc
                    or "queued in rolling cache" in prev_lsrc
                    or "auto-detected" in prev_lsrc
                )
                # Never reset completed (100%) cards — only unfinished cards adopt newly calibrated boundaries.
                was_completed_prev = orig_state == "done" or pct >= 99.8
                # A junction video that was counted between gates across the roads is counted again, also when it was complete:
                # the sheet of a junction does not mix those counts with the ones of the two lines per movement.
                outdated = had_saved_gates and has_movement_lines(cam_gates) and not has_movement_lines(v.get("gates"))
                upgraded_to_od_gates = bool(
                    cam_gates and not has_manual_gates and ((not had_saved_gates and not was_completed_prev) or outdated)
                )
                upgraded_to_cam_line = bool(
                    cam_line
                    and not cam_gates
                    and not had_saved_gates
                    and not has_manual_line
                    and was_uncalibrated_line
                    and not was_completed_prev
                )
                upgraded_boundaries = upgraded_to_od_gates or upgraded_to_cam_line

                if (pct <= 0.0 or upgraded_to_od_gates) and not has_manual_gates and cam_gates:
                    use_gates = cam_gates
                    use_line = cam_line["line"] if cam_line else (v.get("line") or None)
                    use_inbound = cam_line["inbound"] if cam_line else str(v.get("inbound") or "down")
                    use_line_src = cam_line["line_source"] if cam_line else str(v.get("line_source") or "")
                elif (pct <= 0.0 or upgraded_to_cam_line) and not has_manual_line and cam_line:
                    use_gates = v.get("gates") if had_saved_gates else []
                    use_line = cam_line["line"]
                    use_inbound = cam_line["inbound"]
                    use_line_src = cam_line["line_source"]
                else:
                    use_gates = v.get("gates") if had_saved_gates else cam_gates
                    use_line = v.get("line") if isinstance(v.get("line"), list) and len(v.get("line")) >= 2 else (cam_line["line"] if cam_line else None)
                    use_inbound = str(v.get("inbound") or (cam_line["inbound"] if cam_line else "down"))
                    use_line_src = str(v.get("line_source") or (cam_line["line_source"] if cam_line else ""))

                w_est = int(v.get("width") or 2304)
                h_est = int(v.get("height") or 1296)
                if use_line and len(use_line) >= 2:
                    use_inbound = fit_inbound(use_line, use_inbound, w_est, h_est)

                had_place_code = bool(str(v.get("place_code") or "").strip())
                newly_assigned_place = bool(not had_place_code and place and str(place.get("place_code") or "").strip())
                resolved_pcode = str(v.get("place_code") or (place["place_code"] if place else "")).strip()
                resolved_pname = (
                    place["name"]
                    if newly_assigned_place or (place and is_corridor(resolved_pcode))
                    else str(v.get("place_name") or (place["name"] if place else ""))
                )
                cam_cm = str(cam_line.get("count_mode") or "") if cam_line else ""
                resolved_cm = (
                    (cam_cm or place["default_count_mode"])
                    if newly_assigned_place
                    else str(v.get("count_mode") or cam_cm or (place["default_count_mode"] if place else "both"))
                )

                spec = {
                    "url": url,
                    "name": name,
                    "count_mode": resolved_cm,
                    "inbound": use_inbound,
                    "line": use_line,
                    "line_source": use_line_src,
                    "gates": use_gates or [],
                    "place_code": resolved_pcode,
                    "place_name": resolved_pname,
                    "camera_id": detect_camera_id(name) or detect_camera_id(url) or "",
                    "start_min": 0.0,
                    "end_min": None,
                    "start_time": None,
                }
                job = build_deferred_job(spec, no, self.settings)
                job["minutes"] = float(v.get("duration_s") or 0.0) / 60 or float(v.get("total_min") or job.get("minutes") or 60.0)
                job["fps"] = float(v.get("fps") or job.get("fps") or 20.0)
                job["width"] = w_est
                job["height"] = h_est
                if use_line:
                    job["needs_auto_line"] = False

                local_hit = find_cached_or_local_video(url, name, self.settings)
                if local_hit:
                    job["path"] = local_hit
                    job["deferred_download"] = False

                st = Stream(job, self, self.review_dir)
                st.fps = float(job["fps"] or 20.0)
                if v.get("speed_chosen") in SPEEDS:
                    st.set_speed_value(v["speed_chosen"])
                if not st._resume_pending:
                    st.counting_version = int(v.get("counting_version") or 1)
                st.last_history_id = v.get("last_history_id")
                prev_err = str(v.get("last_error") or "")
                was_axis_err = "parallel to the inbound direction" in prev_err
                st.last_error = None if (pct <= 0.0 and was_axis_err) else (v.get("last_error") or None)

                saved_frame_path = self.settings.work_dir / "frames" / f"frame_v{no}.jpg"
                saved_frame_img = cv2.imread(str(saved_frame_path)) if saved_frame_path.is_file() else None

                if upgraded_boundaries and pct > 0.0:
                    # Previously ran with temporary fallback/auto line before calibrated gates/line were defined:
                    # keep any old History entry intact, reset Live Workspace card to 0% with the calibrated boundary, and queue.
                    st._resume_pending = False
                    st._clear_checkpoint()
                    st.rows.clear()
                    st.od_rows.clear()
                    st.live.clear()
                    st.co2.clear()
                    for c_dict in st.od_counts.values():
                        c_dict.clear()
                    st.od_movement_counts.clear()
                    st.intervals_cache = []
                    st.done = -1
                    st.last_error = None
                    st._archived_current_run = False
                    st.counting_version = st.method
                    pct = 0.0
                    orig_state = "queued"
                    saved_frame_img = None

                is_completed = orig_state == "done" or pct >= 99.8
                if is_completed:
                    if not st.rows:
                        _read_event_csvs(st)
                    st._rebuild_counters_from_rows()
                    if not st.rows:
                        od_snap = v.get("od_counts") or {}
                        for mtype, dkey in (("inbound", "in"), ("outbound", "out"), ("internal", "internal"), ("external", "external")):
                            for cat, cnt in (od_snap.get(mtype) or {}).items():
                                if cat in COLUMNS and int(cnt or 0) > 0:
                                    st.live[(0, dkey, cat)] += int(cnt)
                                    st.od_counts[mtype][cat] += int(cnt)
                        if not any(st.live.values()):
                            for dkey, src_k in (("in", "counts_in"), ("out", "counts_out")):
                                for cat, cnt in (v.get(src_k) or {}).items():
                                    if cat in COLUMNS and int(cnt or 0) > 0:
                                        st.live[(0, dkey, cat)] += int(cnt)
                        for mid, mcnt in (v.get("od_movement_counts") or {}).items():
                            if int(mcnt or 0) > 0:
                                st.od_movement_counts[str(mid)] = int(mcnt)
                    st.first = int(st.start_min * 60 * st.fps)
                    tot_frames = max(st.first + 2, int(round(float(job["minutes"]) * 60.0 * st.fps)))
                    st.expected = tot_frames
                    st.done = tot_frames - 1
                    st._resume_pending = False
                    st._clear_checkpoint()
                    st._archived_current_run = bool(st.last_history_id)
                    st.state = "done"
                    tbl = st.table(st.done + 1)
                    if st.rows:
                        st.intervals_cache = tbl.to_dict("records")
                        st._safe_disk_write(lambda: save_counts(tbl, st.tag, self.settings, cfg=st.job))
                        self.results[:] = [r for r in self.results if r[0]["no"] != no]
                        self.results.append((st.job, st.rows, tbl, None, st.tag))
                    elif v.get("intervals"):
                        st.intervals_cache = list(v["intervals"])
                    if saved_frame_img is not None:
                        st.last_img = saved_frame_img
                        st._has_real_preview_frame = True
                        st.frame_ver += 1
                        st._publish_ws_packet(saved_frame_img, video_sec=(st.done + 1) / st.fps)
                elif pct > 0.0:
                    if not st._resume_pending:
                        _read_event_csvs(st)
                        st._rebuild_counters_from_rows()
                        st.first = int(st.start_min * 60 * st.fps)
                        tot_frames = max(st.first + 100, int(round(float(job["minutes"]) * 60.0 * st.fps)))
                        max_row_f = max([int(float(r.get("time_s") or 0.0) * st.fps) for r in st.rows] + [0])
                        pct_f = st.first + int(round((pct / 100.0) * max(1, tot_frames - st.first))) - 1
                        st.expected = max(tot_frames, max_row_f + 2)
                        st.done = max(st.first, pct_f, max_row_f)
                        st.intervals_cache = st.table(st.done + 1).to_dict("records")
                        st._resume_pending = True
                        st._safe_disk_write(lambda: st._save_checkpoint())
                    if orig_state in ("running", "queued", "throttled"):
                        st.state = "queued"
                        if not st.is_source_ready():
                            self.request_priority_prefetch(no)
                    elif orig_state == "failed":
                        st.state = "failed"
                    else:
                        st.state = "paused"
                    if saved_frame_img is not None:
                        st.last_img = saved_frame_img
                        st._has_real_preview_frame = True
                        st.frame_ver += 1
                        _, seen_s = st._progress_pct_and_sec()
                        st._publish_ws_packet(saved_frame_img, video_sec=seen_s)
                else:
                    st.render_initial_preview()
                    if orig_state in ("running", "queued", "throttled") or (orig_state == "failed" and was_axis_err):
                        st.state = "queued"
                    elif orig_state in ("failed", "paused"):
                        st.state = orig_state  # "waiting" would be started by the next dataset sync, against the pause
                    else:
                        st.state = "waiting"
                    _, seen_s = st._progress_pct_and_sec()
                    if st.last_img is not None:
                        st._publish_ws_packet(st.last_img, video_sec=seen_s)

                restored_jobs.append(job)
                restored_streams.append(st)
                max_no = max(max_no, no + 1)
            except Exception as exc:
                LOG.warn("RESTORE", f"Skipped restoring workspace video {v.get('no')}: {exc}")

        if not restored_streams:
            return 0

        with self.lock:
            self.jobs.extend(restored_jobs)
            self.streams.extend(restored_streams)
            self.next_video_no = max(self.next_video_no, max_no)

        # Only now, next to the card of the next hour, a recording that was started late is known as such
        for st in restored_streams:
            if st.rows and st.started_late():
                st._rebuild_counters_from_rows()
                tbl = st.table(st.done + 1)
                st.intervals_cache = tbl.to_dict("records")
                if st.state == "done":
                    st._safe_disk_write(lambda: save_counts(tbl, st.tag, self.settings, cfg=st.job))
                    self.results[:] = [(*r[:2], tbl, *r[3:]) if r[0]["no"] == st.job["no"] else r for r in self.results]

        if self.results:
            try:
                self.final_report = build_final_reports(self)
            except Exception:
                pass
        self._prefetch_wake.set()
        n_done = sum(1 for s in restored_streams if s.state == "done")
        n_res = sum(1 for s in restored_streams if s._resume_pending)
        n_q = sum(1 for s in restored_streams if s.state == "queued")
        LOG.ok(
            "RESTORE",
            f"Restored {len(restored_streams)} Live Workspace video(s): "
            f"{n_done} done, {n_res} mid-run resumable, {n_q} queued for GPU processing!",
        )
        return len(restored_streams)


class ResourceManager:
    def __init__(self, hub: PipelineHub) -> None:
        self.hub = hub
        self.min_slots = max(1, hub.num_gpus or 1)
        self.max_parallel = max(1, int(hub.ceil_parallel))
        self.effective = max(1, min(int(hub.start_parallel), self.max_parallel))
        self.auto_governor = hub.settings.auto_governor
        self.min_rt = hub.settings.min_realtime
        self.last_check = time.time()
        self.last_action = 0.0
        self.slow_streak = 0
        self.note = f"Ready — {self.effective} parallel GPU slot(s) configured ({hub.num_gpus} GPU(s))"
        self._sync_hub()

    def _sync_hub(self) -> None:
        self.hub.max_parallel = self.max_parallel
        self.hub.effective_parallel = self.effective
        self.hub.auto_governor = self.auto_governor
        self.hub.governor_note = self.note

    def adjust_slots(self, delta: int) -> None:
        self.max_parallel = int(np.clip(self.max_parallel + delta, 1, 8))
        self.effective = int(np.clip(self.effective + delta, 1, self.max_parallel))
        self.note = f"Parallel slots adjusted: {self.effective} active / {self.max_parallel} max"
        LOG.info("GOVERNOR", self.note)
        self._sync_hub()

    def schedule(self, streams: List["Stream"]) -> None:
        running = [s for s in streams if s.state == "running"]
        while len(running) > self.effective:
            victim = next((s for s in reversed(running) if not s.speed), running[-1])
            running.remove(victim)
            victim.set_state("throttled")

        candidates = [s for s in streams if s.state == "throttled"] + [s for s in streams if s.state == "queued"]
        saw_deferred = False
        for nxt in candidates:
            if len(running) >= self.effective:
                break
            if not nxt.is_source_ready():
                saw_deferred = True
                continue
            nxt.set_state("running")
            running.append(nxt)
        if saw_deferred:
            self.hub._prefetch_wake.set()

        if not streams:
            self.note = "Ready — Add video URL(s) in the Next.js UI to auto-detect yellow counting lines & start counting"
            self._sync_hub()
            return

        now = time.time()
        if not self.auto_governor or now - self.last_check < 6.0:
            self._sync_hub()
            return
        self.last_check = now

        warm = [s for s in running if s.started_run_at and (now - s.started_run_at) >= 12.0 and s.rate > 0]
        gpu_info = query_gpu_stats(self.hub.num_gpus)
        min_free_vram = min([g["free_gb"] for g in gpu_info], default=16.0)
        ram_pct = psutil.virtual_memory().percent
        cpu_pct = psutil.cpu_percent(interval=None)
        avg_rt = float(np.mean([s.rate for s in warm])) if warm else None
        # a video someone slowed down to check it says nothing about how busy the GPU is
        free_running = [s.rate for s in warm if not s.speed]
        held_up = any(s.speed and s.late for s in warm)

        if now - self.last_action >= 15.0:
            mem_tight = (min_free_vram < 1.2) or (ram_pct > 88.0)
            too_slow = bool(free_running) and float(np.mean(free_running)) < self.min_rt * 0.90
            self.slow_streak = self.slow_streak + 1 if too_slow or held_up else 0
            # a video someone watches at a chosen speed goes on: the last one without a chosen speed has to wait
            victim = next((s for s in reversed(running) if not s.speed), None)

            if (mem_tight or self.slow_streak >= 2) and victim and self.effective > self.min_slots and len(running) > self.min_slots:
                self.effective -= 1
                victim.set_state("throttled")
                reason = "low VRAM/RAM" if mem_tight else "a chosen speed was not reached" if held_up else f"avg speed {avg_rt:.2f}x < {self.min_rt:.1f}x"
                self.note = f"Auto-throttled to {self.effective} parallel video(s) ({reason})"
                LOG.warn("GOVERNOR", self.note)
                self.last_action = now
                self.slow_streak = 0
            elif (
                self.effective < self.max_parallel
                and any(s.state in ("throttled", "queued") for s in streams)
                and not mem_tight
                and min_free_vram > 2.2
                and ram_pct < 80.0
                and cpu_pct < 85.0
                and avg_rt is not None
                and not held_up
                and len(warm) == len(running)
                and (avg_rt >= self.min_rt * 1.38 or all(s.speed and s.rate >= 0.92 * s.speed for s in warm))
            ):
                self.effective += 1
                self.note = f"Auto-scaled up to {self.effective} parallel videos (avg {avg_rt:.2f}x realtime)"
                LOG.info("GOVERNOR", self.note)
                self.last_action = now
        elif avg_rt is not None:
            self.note = f"{len(running)} active · avg {avg_rt:.2f}x real-time · free VRAM {min_free_vram:.1f} GB"
        self._sync_hub()


class Stream:
    """Processes a single camera video with zero-delay synchronized frame+count packets and automatic History archival."""

    def __init__(self, job: Dict[str, Any], hub: PipelineHub, review_dir: Path) -> None:
        self.job = job
        self.hub = hub
        self.settings = hub.settings
        self.review_dir = review_dir

        s_min = job.get("start_min") if job.get("start_min") is not None else self.settings.start_min
        self.start_min = float(s_min or 0.0)
        self.end_min = job["end_min"] if "end_min" in job else self.settings.end_min
        self.tag = f"video{job['no']}_from{int(self.start_min)}min"

        self.state = "waiting"
        # Runs at full GPU speed unless SMOOTH_LIVE asks for 1x playback or the viewer picks a speed
        self.speed: float = 1 if self.settings.smooth_live else 0
        self.speed_chosen: Optional[float] = None
        self.cap: Optional[subprocess.Popen] = None
        self.eof = False  # the video is read to its end
        self.tail = False  # ... and everything is detected: only the frames in the look-ahead are left
        self.shown_at = 0.0
        self.mark: Optional[Tuple[float, float]] = None
        self.rate = 0.0
        self.started_run_at: Optional[float] = None

        self.last_img: Optional[np.ndarray] = None
        self.frame_ver = 0
        self.still_cache: Tuple[int, bytes] = (-1, b"")

        # Zero-delay synchronized packet lock & condition for WebSocket live player
        self._source_lock = threading.Lock()
        self._pkt_lock = threading.Lock()
        self._published: Deque[Tuple[int, bytes, np.ndarray]] = deque(maxlen=60)  # (version, header, picture) of the last frames
        self._encoded: Dict[Tuple[int, int, int], bytes] = {}
        self.last_crossing_event: Optional[Dict[str, Any]] = None
        self.last_history_id: Optional[str] = None
        self._archived_current_run: bool = False
        self._resume_pending: bool = False
        self._tid_offset: int = 0
        self.decode_start_frame: int = 0
        self.last_error: Optional[str] = None
        self._late_start: Tuple[Any, Optional[str]] = (None, None)  # (known when it was found, result) of start_clock
        self._prev_preview_part: Optional[str] = None
        self._has_real_preview_frame: bool = False

        self.hls: Optional[LiveVideo] = None
        self.hq: Optional["queue.Queue[Optional[np.ndarray]]"] = None
        self.wq: Optional["queue.Queue[Optional[np.ndarray]]"] = None
        self.intervals_cache: List[Dict[str, Any]] = []
        self.cache_at = 0.0

        # Counting runs LOOKAHEAD_S of video behind detection; frames wait here (NV12) so picture and count stay in step
        self.ahead: Deque[Tuple[int, int, np.ndarray, Tuple[np.ndarray, ...]]] = deque()  # (step, frame number, frame, in between)
        self.window: Dict[int, Detections] = {}                   # step -> detections, +-LOOKAHEAD_S around the picture
        self.unsaved: List[Track] = []                            # counted, table row not written yet
        self.rows: List[Dict[str, Any]] = []
        self.live: Counter = Counter()
        self.co2: Counter = Counter()
        # Origin->Destination (Arm A/B/C/D/E) state for 4-class Inbound/Outbound/Internal/External counting
        self.od_counts: Dict[str, Counter] = {m: Counter() for m in MOVEMENT_TYPES}
        self.od_movement_counts: Counter = Counter()
        self.od_rows: List[Dict[str, Any]] = []
        self.gate_polys: List[Tuple[str, np.ndarray, str]] = []
        self.gate_center: np.ndarray = np.array([0.0, 0.0])
        self.movement_lines: List[MovementLines] = []
        self._load_saved_gates()
        self.counting_version = self.method  # the one that produced the rows held by this card
        self.line_geo: List[Tuple[str, np.ndarray, np.ndarray]] = []
        self._load_two_lines()

        play_fps = self.settings.live_fps if self.settings.live_fps > 0 else 20
        self.pace_from: Optional[float] = None  # a chosen speed: since when it is kept
        self.pace_speed = 0.0
        self.paced = 0  # frames counted since then
        self.late = False  # the chosen speed cannot be kept
        self.skips: Deque[Tuple[float, float]] = deque()  # asked with +5 s: (second to show next, seconds to count at once)
        self.hurry = 0  # frames that are still to be counted at once
        self.hurry_to = 0.0  # until this second of the video only a few pictures are shown
        self.seen_at = 0.0  # last time a viewer had this card on the screen
        self.layers = LayerCache()
        self.live_fps = float(max(1, play_fps))
        self.first = 0
        self.done = -1
        self.expected = 1
        self.next_live_t = 0.0
        self.fps = float(job.get("fps", 25.0))

        self._try_restore_checkpoint()
        self.render_initial_preview()

    @property
    def can_resume(self) -> bool:
        has_prog = self.done >= self.first
        not_finished = self.expected <= 0 or (self.done + 1) < int(0.995 * self.expected)
        return bool(has_prog and not_finished and (self.state in ("failed", "paused") or self._resume_pending))

    def _progress_pct_and_sec(self) -> Tuple[float, float]:
        has_prog = self.done >= self.first
        seen = max(0.0, (self.done + 1) / max(self.fps, 1e-3)) if has_prog else self.start_min * 60.0
        if self.state == "done":
            pct = 100.0
        elif has_prog and self.expected > self.first:
            pct = 100.0 * max(0, self.done + 1 - self.first) / max(1, self.expected - self.first)
        else:
            pct = 0.0
        return min(100.0, max(0.0, pct)), seen

    def _checkpoint_path(self) -> Path:
        safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", str(self.job.get("name") or f"video_{self.job['no']}"))
        ckpt_dir = self.settings.work_dir / "checkpoints"
        ckpt_dir.mkdir(parents=True, exist_ok=True)
        # with the number of the card: the same video can be on two cards, which must not take over each other's counts
        return ckpt_dir / f"ckpt_{safe_name}_v{self.job['no']}_s{int(self.start_min)}.json"

    def _rebuild_counters_from_rows(self) -> None:
        self.live = Counter()
        self.co2 = Counter()
        for r in self.rows:
            cat = r.get("category", "")
            dkey = r.get("dir_key", "in")
            if cat in COLUMNS:
                k = self.interval(float(r.get("time_s", 0.0)))
                self.live[(k, dkey, cat)] += 1
                self.co2[k] += float(r.get("co2_kg", 0.0))
        self.od_counts = {m: Counter() for m in MOVEMENT_TYPES}
        self.od_movement_counts = Counter()
        for orow in self.od_rows:
            mtype = orow.get("movement_type", "")
            cat = orow.get("category", "")
            mid = orow.get("movement_id", "")
            if mtype in self.od_counts and cat in COLUMNS:
                self.od_counts[mtype][cat] += 1
            if mid:
                self.od_movement_counts[mid] += 1

    def _save_checkpoint(self) -> None:
        if self.done < self.first:
            return
        ckpt = {
            "name": self.job.get("name", ""),
            "first": int(self.first),
            "done": int(self.done),
            "expected": int(self.expected),
            "fps": float(self.fps),
            "start_min": float(self.start_min),
            "end_min": self.end_min,
            "count_mode": self.count_mode,
            "last_error": self.last_error,
            "counting_version": self.counting_version,
            "rows": self.rows,
            "od_rows": self.od_rows,
        }
        p = self._checkpoint_path()
        tmp = p.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(ckpt), encoding="utf-8")
        os.replace(tmp, p)

    def _clear_checkpoint(self) -> None:
        try:
            p = self._checkpoint_path()
            p.unlink(missing_ok=True)
            p.with_suffix(".json.tmp").unlink(missing_ok=True)
        except OSError:
            pass

    def _try_restore_checkpoint(self) -> None:
        p = self._checkpoint_path()
        if not p.is_file():
            return
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            c_first = int(data.get("first", 0))
            c_done = int(data.get("done", -1))
            c_exp = int(data.get("expected", 0))
            if c_done < c_first or (c_exp > 0 and (c_done + 1) >= int(0.995 * c_exp)):
                return
            self.first = c_first
            self.done = c_done
            self.expected = max(c_exp, c_done + 2)
            self.fps = float(data.get("fps") or self.fps or 20.0)
            self.counting_version = int(data.get("counting_version") or 1)
            self.rows = list(data.get("rows") or [])
            self.od_rows = list(data.get("od_rows") or [])
            self._rebuild_counters_from_rows()
            self.intervals_cache = self.table(self.done + 1).to_dict("records")
            self._resume_pending = True
            pct, seen = self._progress_pct_and_sec()
            LOG.ok(
                "RESUME",
                f"Restored mid-run checkpoint for Video {self.job['no']} ({self.job['name']}): "
                f"{pct:.1f}% @ {clock(seen, self.start_clock())} ({len(self.rows)} counted vehicles preserved)",
            )
        except Exception as exc:
            LOG.warn("RESUME", f"Could not restore checkpoint for {self.job.get('name')}: {exc}")

    def prepare_resume(
        self,
        immediate_run: bool = False,
        rm_effective: int = 1,
        streams: Optional[List["Stream"]] = None,
    ) -> None:
        """Queues or starts a failed stream from its exact last processed frame (or retries from 0% if unstarted)."""
        if self.cap is not None:
            self.release()
        self.last_error = None
        self.eof = False
        self.rate = 0.0
        self.mark = None
        has_prog = self.done >= self.first and (self.expected <= 0 or (self.done + 1) < int(0.995 * self.expected))
        if not has_prog or self.counting_version != self.method:
            self.reset(auto_queue=True)
            return

        self._resume_pending = True
        pct, seen = self._progress_pct_and_sec()
        LOG.ok(
            "RESUME",
            f"Resuming Video {self.job['no']} ({self.job['name']}) from {pct:.1f}% "
            f"(clock {clock(seen, self.start_clock())}, frame {self.done + 1}/{self.expected}, "
            f"{len(self.rows)} vehicles preserved)...",
        )
        if not self.is_source_ready():
            self.set_state("queued")
            self.hub.request_priority_prefetch(self.job["no"])
        elif immediate_run and streams is not None:
            running = [s for s in streams if s.state == "running"]
            if len(running) >= rm_effective and running:
                next((s for s in reversed(running) if not s.speed), running[-1]).set_state("throttled")
            self.set_state("queued")  # a failed video cannot go straight to "running"
            self.set_state("running")
        else:
            self.set_state("queued")

    @property
    def method(self) -> int:
        """Version of the method that counts this video."""
        return MOVEMENT_LINES_VERSION if has_movement_lines(self.job.get("gates")) else COUNTING_VERSION

    @property
    def count_mode(self) -> str:
        m = str(self.job.get("count_mode", "both")).lower()
        return m if m in ("both", "inbound", "outbound") else "both"

    def _load_saved_gates(self) -> None:
        # Gates saved from the Next.js editor (gates.json) always override camera defaults
        has_saved_override = False
        gates_file = self.settings.work_dir / "gates.json"
        if gates_file.is_file():
            try:
                saved = json.loads(gates_file.read_text(encoding="utf-8"))
                entry = saved.get(self.job["name"])
                gates = entry.get("gates") if isinstance(entry, dict) else entry
                if self.job["name"] in saved and gates_fit_view(self.job["name"], gates):
                    has_saved_override = True
                    if isinstance(entry, dict):
                        self.job["gates"] = entry.get("gates") or []
                        pcode = str(entry.get("place_code") or "").upper().strip()
                        if pcode and pcode in PLACE_BY_CODE:
                            self.job["place_code"] = pcode
                            self.job["place_name"] = PLACE_BY_CODE[pcode]["name"]
                    else:
                        self.job["gates"] = entry
            except Exception:
                pass
        if not has_saved_override and not (self.job.get("gates") and gates_fit_view(self.job["name"], self.job["gates"])):
            default_g = detect_default_gates_for_camera(str(self.job.get("name") or "")) or detect_default_gates_for_camera(
                str(self.job.get("url") or "")
            )
            if default_g:
                self.job["gates"] = default_g
                if not self.job.get("place_code"):
                    pl = detect_place_from_name(str(self.job.get("name") or self.job.get("url") or ""))
                    if pl:
                        self.job["place_code"] = pl["place_code"]
                        self.job["place_name"] = pl["name"]

    def _load_two_lines(self) -> None:
        """One line per carriageway: as saved in the editor, otherwise as set for this camera."""
        lines_file = self.settings.work_dir / "lines.json"
        try:
            saved = json.loads(lines_file.read_text(encoding="utf-8")).get(self.job["name"]) if lines_file.is_file() else None
        except Exception:
            saved = None
        if saved:
            self.job["lines"] = clean_lines(saved.get("lines"))
            return
        camera = detect_default_line_for_camera(str(self.job.get("name") or "")) or detect_default_line_for_camera(
            str(self.job.get("url") or "")
        )
        if camera and camera.get("lines") and not self.job.get("gates"):
            self.job.update(
                line=[list(p) for p in camera["line"]],
                lines=clean_lines(camera["lines"]),
                inbound=camera["inbound"],
                line_source=camera["line_source"],
                needs_auto_line=False,
            )

    def _compile_gate_polys(self, w: int, h: int) -> List[Tuple[str, np.ndarray, str]]:
        polys: List[Tuple[str, np.ndarray, str]] = []
        for g in self.job.get("gates") or []:
            arm = str(g.get("arm", "")).upper().strip()
            raw_line = g.get("line") or []
            if not arm or len(raw_line) < 2:
                continue
            pts = np.array([[float(x) * w, float(y) * h] for x, y in raw_line], dtype=float)
            polys.append((arm, pts, str(g.get("label", ""))))
        place = PLACE_OD_SPECS.get(str(self.job.get("place_code") or "").upper(), {})
        self.movement_lines = movement_lines(self.job.get("gates") or [], place.get("od_movements") or {}, w, h)
        # Junction centre = mean of gate midpoints; used to tell ENTRY (toward centre) from EXIT (away)
        self.gate_center = (
            np.mean([p.mean(axis=0) for _, p, _ in polys], axis=0) if polys else np.array([w / 2.0, h / 2.0])
        )
        return polys

    def _draw_gates(self, img: np.ndarray, gates: List[Tuple[str, np.ndarray, str]]) -> None:
        """The gates, or the two lines of every movement of a junction view, with their counts."""
        place, counts = str(self.job.get("place_code") or ""), self.od_movement_counts
        if self.movement_lines:
            lines = [(m.movement["id"], m.first, m.second) for m in self.movement_lines]
            shows = tuple((name, a.tobytes(), b.tobytes()) for name, a, b in lines)
            self.layers.paste(img, "lines", shows, lambda part: draw_movement_lines(part, lines))
            counts = Counter({name: counts[name] for name, _, _ in lines})
        else:
            draw_gates(img, gates, gate_center=self.gate_center, place_code=place)
        draw_od_panel(img, self._od_snapshot(), place, counts)

    def _od_snapshot(self) -> Dict[str, Dict[str, int]]:
        totals = self.direction_totals()
        return {
            "inbound": dict(totals["in"]),
            "outbound": dict(totals["out"]),
            "internal": dict(totals["internal"]),
            "external": dict(totals["external"]),
        }

    def is_source_ready(self) -> bool:
        p_str = str(self.job.get("path") or "")
        return bool(p_str) and not self.job.get("deferred_download") and Path(p_str).is_file()

    def start_clock(self) -> Optional[str]:
        """Clock time of the first picture: the hour in the file name, or later when the recording was started late."""
        named, length_s = self.job.get("start_time"), float(self.job.get("minutes") or 60.0) * 60
        span_s = int(self.job.get("named_minutes") or 60) * 60
        if not named or not self.job.get("date") or length_s >= span_s - 30:
            return named
        known = (len(self.hub.streams), length_s)
        if self._late_start[0] != known:
            def begins(job: Dict[str, Any]) -> int:
                h, m = str(job.get("start_time") or "0:0").split(":")[:2]
                return int(h) * 3600 + int(m) * 60

            key = self._camera_view_key()
            same = [s.job for s in list(self.hub.streams) if s.job.get("date") == self.job["date"] and s._camera_view_key() == key]
            at = begins(self.job)
            late = bool(key) and started_late(at, span_s, length_s, {at, *map(begins, same)})
            self._late_start = (known, clock(at + span_s - length_s, "00:00:00") if late else named)
        return self._late_start[1]

    def started_late(self) -> bool:
        return self.start_clock() != self.job.get("start_time")

    def interval(self, t_sec: float) -> int:
        """The interval that second `t_sec` of the video belongs to, as in the table of the card and in the data entry sheets."""
        return interval_of(t_sec, self.job, self.started_late(), max(1, self.settings.interval_min * 60))

    def _camera_view_key(self) -> str:
        name = str(self.job.get("name") or "")
        m = re.match(r"^(C(?:amera)?\d+_Lens\d+_\d{4}-\d\d-\d\d)", name, flags=re.I)
        if m:
            return m.group(1).upper()
        m2 = re.match(r"^(C(?:amera)?\d+_Lens\d+)", name, flags=re.I)
        return m2.group(1).upper() if m2 else ""

    def _clean_thumb_path(self) -> Path:
        return self.hub._clean_frames_dir / f"clean_v{self.job['no']}.jpg"

    def _clean_cam_thumb_path(self) -> Optional[Path]:
        ckey = self._camera_view_key()
        return (self.hub._clean_frames_dir / f"cam_{ckey}.jpg") if ckey else None

    def _persist_clean_frame_bytes(self, raw_bgr: np.ndarray) -> None:
        try:
            f_resized = cv2.resize(raw_bgr, (1280, max(2, int(1280 * raw_bgr.shape[0] / max(1, raw_bgr.shape[1])))))
            jpg_bytes = cv2.imencode(".jpg", f_resized, [cv2.IMWRITE_JPEG_QUALITY, 86])[1].tobytes()
            dest = self._clean_thumb_path()
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.is_file():
                dest.write_bytes(jpg_bytes)
            cam_dest = self._clean_cam_thumb_path()
            if cam_dest is not None and not cam_dest.is_file():
                cam_dest.write_bytes(jpg_bytes)
                self.hub.refresh_sibling_camera_previews(self._camera_view_key(), exclude_no=self.job["no"])
        except Exception:
            pass

    def ensure_clean_thumb_saved(self) -> None:
        dest = self._clean_thumb_path()
        cam_dest = self._clean_cam_thumb_path()
        if dest.is_file() and (cam_dest is None or cam_dest.is_file()):
            return
        p_str = str(self.job.get("path") or "")
        if not p_str or not Path(p_str).is_file():
            return
        try:
            cap = cv2.VideoCapture(p_str)
            cap.set(cv2.CAP_PROP_POS_MSEC, max(1000.0, self.start_min * 60000.0))
            ok, f = cap.read()
            if not ok:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, f = cap.read()
            cap.release()
            if ok and f is not None:
                self._persist_clean_frame_bytes(f)
        except Exception:
            pass

    def _safe_disk_write(self, fn: Any) -> None:
        """Executes a disk write; on ENOSPC, evicts cached raw videos & drops preview MP4 so counting never fails."""
        try:
            fn()
        except OSError as exc:
            if getattr(exc, "errno", None) == errno.ENOSPC:
                LOG.warn("DISK", f"Disk space low during Video {self.job['no']} write — evicting finished raw cache & temporary preview...")
                self.hub.evict_finished_video_cache(aggressive=True)
                self.close_writer()
                if getattr(self, "preview", None):
                    try:
                        Path(self.preview).unlink(missing_ok=True)
                    except OSError:
                        pass
                fn()
            else:
                raise

    def render_initial_preview(self) -> None:
        frame: Optional[np.ndarray] = None
        if self.is_source_ready():
            cap = cv2.VideoCapture(self.job["path"])
            cap.set(cv2.CAP_PROP_POS_MSEC, max(1000.0, self.start_min * 60000.0))
            ok, raw = cap.read()
            if not ok:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, raw = cap.read()
            cap.release()
            if ok and raw is not None:
                frame = raw
                self._persist_clean_frame_bytes(raw)
        if frame is None:
            for cand_thumb in (self._clean_thumb_path(), self._clean_cam_thumb_path()):
                if cand_thumb is not None and cand_thumb.is_file():
                    try:
                        cached = cv2.imread(str(cand_thumb))
                        if cached is not None:
                            frame = cached
                            break
                    except Exception:
                        pass
        if frame is not None:
            self._has_real_preview_frame = True
        else:
            self._has_real_preview_frame = False
            frame = np.full((720, 1280, 3), 14, dtype=np.uint8)
            cv2.putText(
                frame,
                f"LOADING CAMERA PREVIEW: {self.job.get('name', '')}",
                (38, 360),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.72,
                (0, 214, 255),
                2,
                cv2.LINE_AA,
            )
            cv2.putText(
                frame,
                "Queued in rolling disk cache — fetching reference frame automatically...",
                (38, 398),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.52,
                (220, 220, 220),
                1,
                cv2.LINE_AA,
            )

        g_polys = self._compile_gate_polys(frame.shape[1], frame.shape[0])
        if g_polys:
            self._draw_gates(frame, g_polys)
        else:
            if self.job.get("line") and len(self.job["line"]) >= 2:
                self.job["inbound"] = fit_inbound(
                    self.job["line"],
                    self.job.get("inbound", "down"),
                    frame.shape[1],
                    frame.shape[0],
                )
            two = two_line_geometry(self.job, frame.shape[1], frame.shape[0])
            if two:
                draw_two_lines(frame, two, self.settings, count_mode=self.count_mode)
            else:
                draw_line(
                    frame,
                    *line_geometry(self.job, frame.shape[1], frame.shape[0]),
                    self.settings,
                    count_mode=self.count_mode,
                )
        _, cur_sec = self._progress_pct_and_sec()
        cur_k = self.interval(cur_sec)
        draw_panel(
            frame,
            self.live,
            self.co2,
            cur_k,
            self.settings,
            *self._tables(g_polys),
        )
        draw_video_time(frame, cur_sec, *self._tables(g_polys))
        self.last_img = frame
        self.frame_ver += 1
        self._publish_ws_packet(frame, video_sec=cur_sec)

    def _publish_ws_packet(self, canvas: np.ndarray, video_sec: float) -> None:
        """Keeps the picture together with its exact counts for the viewers. Each viewer gets the JPEG size that fits."""
        totals = self.direction_totals()
        pct, _ = self._progress_pct_and_sec()
        header = {
            "ver": self.frame_ver,
            "no": self.job["no"],
            "state": self.state,
            "speed": self.speed,
            "rate": self.shown_rate(),
            "pct": round(pct, 2),
            "video_sec": round(video_sec, 3),
            "clock": clock(video_sec, self.start_clock()),
            "count_mode": self.count_mode,
            "can_resume": self.can_resume,
            "last_error": self.last_error,
            "counts_in": dict(totals["in"]),
            "counts_out": dict(totals["out"]),
            "od_counts": self._od_snapshot(),
            "od_movement_counts": dict(self.od_movement_counts),
            "gates_count": len(self.job.get("gates") or []),
            "recent_event": self.last_crossing_event,
        }
        hdr_bytes = json.dumps(header).encode("utf-8")
        small = shrink(canvas, self.settings.live_width)
        with self._pkt_lock:
            self._published.append((self.frame_ver, hdr_bytes, small))
            while not self.speed and len(self._published) > 2:  # only a chosen speed is played picture by picture
                self._published.popleft()

    def next_frame(self, since_ver: int, in_order: bool) -> Optional[Tuple[int, bytes, np.ndarray]]:
        """The next frame after `since_ver` (in_order: none is left out while it is still kept), or the newest one. Does not wait."""
        if self.frame_ver <= since_ver:
            return None
        with self._pkt_lock:
            newer = [f for f in self._published if f[0] > since_ver]
        return (newer[0] if in_order else newer[-1]) if newer else None

    def ws_packet(self, frame: Tuple[int, bytes, np.ndarray], width: int, quality: int) -> bytes:
        """Header and JPEG in one message. Viewers with the same size share the JPEG."""
        ver, header, canvas = frame
        key = (ver, width, quality)
        jpg = self._encoded.get(key)
        if jpg is None:
            jpg = encode_jpg(canvas, min(width, self.settings.live_width or width), min(quality, self.settings.live_quality))
            if len(self._encoded) > 40:
                self._encoded = {}
            self._encoded[key] = jpg
        return struct.pack(">I", len(header)) + header + jpg

    def still(self) -> bytes:
        ver, img = self.frame_ver, self.last_img
        if img is not None and self.still_cache[0] != ver:
            self.still_cache = (ver, encode_jpg(img, self.settings.live_width, self.settings.live_quality))
        return self.still_cache[1]

    def set_state(self, state: str) -> None:
        if self.state in FINISHED and state not in ("waiting", "queued"):
            return
        if state == "running" and self.state != "running":
            self.started_run_at = time.time()
            self.pace_from = None
            self.mark = None
            LOG.info("STREAM", f"Video {self.job['no']} ({self.job['name']}) -> RUNNING (mode={self.count_mode.upper()})")
        elif state != "running" and state != self.state:
            self.mark = None
            LOG.info("STREAM", f"Video {self.job['no']} ({self.job['name']}) -> {state.upper()}")
        self.state = state

    def next_speed(self) -> None:
        self.set_speed_value(SPEEDS[(SPEEDS.index(self.speed) + 1) % len(SPEEDS)])

    def set_speed_value(self, speed_val: float) -> None:
        if speed_val in SPEEDS:
            self.speed = self.speed_chosen = SPEEDS[SPEEDS.index(speed_val)]
            self.late = False
            lbl = f"{self.speed}x" if self.speed else "Max"
            LOG.info("STREAM", f"Video {self.job['no']} processing/playback speed -> {lbl}")

    def direction_totals(self) -> Dict[str, Counter]:
        vbgr = self.settings.vehicle_bgr
        all_keys = ("in", "out", "internal", "external")
        totals = {d: Counter() for d in all_keys}
        has_gates = bool(self.job.get("gates"))
        mode = self.count_mode
        for (_, d, category), v in list(self.live.items()):
            if d not in totals:
                continue
            if not has_gates:
                if mode == "inbound" and d != "in":
                    continue
                if mode == "outbound" and d != "out":
                    continue
            if category in vbgr:
                totals[d][category] += v
        for d in all_keys:
            totals[d]["Total"] = sum(totals[d][c] for c in self.settings.hud_order)
        return totals

    def shown_rate(self) -> float:
        """The speed on the card: exactly the chosen one while it is kept, otherwise the measured one."""
        return float(self.speed) if self.speed and self.state == "running" and not self.late else round(self.rate, 2)

    def update_rate(self) -> None:
        if self.cap is not None and self.state == "running":
            seen = max(0.0, (self.done + 1) / self.fps)
            now = time.time()
            if self.mark and now - self.mark[0] >= 0.4:
                inst = (seen - self.mark[1]) / max(now - self.mark[0], 1e-6)
                self.rate = inst if self.rate <= 0 else (0.65 * self.rate + 0.35 * inst)
                self.mark = (now, seen)
            elif not self.mark:
                self.mark = (now, seen)

    def public_snapshot(self) -> Dict[str, Any]:
        totals = self.direction_totals()
        pct, seen = self._progress_pct_and_sec()
        footage_stem = resolve_footage_stem(
            str(self.job.get("name") or ""),
            str(self.job.get("url") or ""),
            fallback=f"video_{self.job['no']}",
        )
        files = []
        for lbl, pat, dl_name in [
            ("CSV", f"counts_{self.tag}.csv", f"{footage_stem}.csv"),
            ("TXT", f"counts_{self.tag}.txt", f"{footage_stem}.txt"),
            ("Events", f"events_{self.tag}.csv", f"{footage_stem}_events.csv"),
            ("O-D CSV", f"od_counts_{self.tag}.csv", f"{footage_stem}_od_counts.csv"),
            ("MP4 Video", f"preview_{self.tag}.mp4", f"{footage_stem}.mp4"),
        ]:
            exists_direct = (self.settings.work_dir / pat).is_file()
            exists_hist_mp4 = (
                lbl == "MP4 Video"
                and bool(self.last_history_id)
                and self.hub.history.get_file_path(self.last_history_id, "video.mp4") is not None
            )
            if exists_direct or exists_hist_mp4:
                files.append({"label": lbl, "file": pat, "download_name": dl_name})
        return {
            "no": self.job["no"],
            "name": self.job["name"],
            "footage": footage_stem,
            "url": self.job.get("url", ""),
            "state": self.state,
            "speed": self.speed,
            "rate": self.shown_rate(),
            "pct": round(min(100.0, pct), 1),
            "clock": clock(seen, self.start_clock()),
            "total_min": round(self.job["minutes"], 1),
            "duration_s": round(self.job["minutes"] * 60, 2),
            "width": self.job["width"],
            "height": self.job["height"],
            "fps": round(self.fps, 1),
            "count_mode": self.count_mode,
            "place_code": self.job.get("place_code", ""),
            "place_name": self.job.get("place_name", ""),
            "section": place_kind(str(self.job.get("place_code") or "")),
            "line": self.job.get("line", []),
            "lines": self.job.get("lines"),
            "line_source": self.job.get("line_source", ""),
            "inbound": self.job.get("inbound", "left"),
            "counts_in": dict(totals["in"]),
            "counts_out": dict(totals["out"]),
            "gates": self.job.get("gates") or [],
            "od_counts": self._od_snapshot(),
            "od_movement_counts": dict(self.od_movement_counts),
            "intervals": self.intervals_cache,
            "frame_ver": self.frame_ver,
            "live": hls.url if (hls := self.hls) and hls.ready() else None,
            "last_history_id": self.last_history_id,
            "recent_event": self.last_crossing_event,
            "can_resume": self.can_resume,
            "last_error": self.last_error,
            "files": files,
        }

    def reset(self, auto_queue: Optional[bool] = None) -> None:
        was = self.state
        if self.cap is not None:
            self.release()
        self.cap, self.eof, self.rate, self.mark, self.done = None, False, 0.0, None, -1
        self._resume_pending = False
        self._tid_offset = 0
        self.decode_start_frame = 0
        self.last_error = None
        self._prev_preview_part = None
        self._clear_checkpoint()
        self.live, self.co2 = Counter(), Counter()
        self.od_counts = {m: Counter() for m in MOVEMENT_TYPES}
        self.od_movement_counts = Counter()
        self.od_rows = []
        self.rows, self.unsaved, self.intervals_cache = [], [], []
        self.last_crossing_event = None
        self._archived_current_run = False
        self.next_live_t = 0.0
        self.skips.clear()
        self.hurry, self.hurry_to = 0, 0.0
        for f in self.settings.work_dir.glob(f"*_{self.tag}.*"):
            f.unlink(missing_ok=True)
        self.hub.results[:] = [r for r in self.hub.results if r[0]["no"] != self.job["no"]]
        self.render_initial_preview()
        self.state = "waiting"
        if auto_queue is True:
            self.set_state("queued")
            if not self.is_source_ready():
                self.hub.request_priority_prefetch(self.job["no"])
        elif auto_queue is False:
            self.set_state("waiting")
        else:
            self.set_state(was if was in ("waiting", "paused") else "queued")
            if self.state == "queued" and not self.is_source_ready():
                self.hub.request_priority_prefetch(self.job["no"])

    def open(self) -> None:
        resuming = bool(self._resume_pending and self.done >= self.first)
        self._resume_pending = False
        self._archived_current_run = False
        self.eof = self.tail = False
        self.last_error = None
        if not self.is_source_ready():
            self.hub.materialize_stream_source(self)
        self.ensure_clean_thumb_saved()
        cap = cv2.VideoCapture(self.job["path"])
        fps = self.fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.first = int(self.start_min * 60 * fps)
        self.last = int(float(self.end_min) * 60 * fps) if self.end_min is not None else None
        self.expected = min(total, self.last) if self.last is not None and total > 0 else (self.last or total)
        cap.release()

        if resuming and self.expected > 0 and (self.done + 1) >= self.expected:
            resuming = False
        if resuming and self.counting_version != self.method:
            LOG.warn("RESUME", f"Video {self.job['no']}: its first part was counted with the previous counting method. Restarting from 0% so the whole video uses one method.")
            resuming = False
        self.counting_version = self.method

        self.w, self.h = work_size(W, H, self.settings.work_width)
        self.gate_polys = self._compile_gate_polys(self.w, self.h)
        if not self.job.get("line") or len(self.job["line"]) < 2:
            self.job["line"] = [[0.10, 0.60], [0.90, 0.60]]
        self.job["inbound"] = fit_inbound(
            self.job["line"],
            self.job.get("inbound", "down"),
            self.w,
            self.h,
        )
        try:
            self.P, self.N = line_geometry(self.job, self.w, self.h)
        except ValueError:
            if self.gate_polys:
                self.P = np.array([[0.10 * self.w, 0.60 * self.h], [0.90 * self.w, 0.60 * self.h]], dtype=float)
                self.N = np.array([[0.0, 1.0]], dtype=float)
            else:
                raise
        self.line_geo = [] if self.gate_polys else two_line_geometry(self.job, self.w, self.h)
        self.max_gap = max(6, round(1.5 * fps))
        play_fps = self.settings.live_fps if self.settings.live_fps > 0 else 25
        step_fps = fps / self.settings.frame_stride
        self.live_fps = max(1.0, min(step_fps, float(play_fps)))
        self.lookahead = round(LOOKAHEAD_S * step_fps)
        self.still_steps = [round(s * step_fps) for s in STILL_OFFSETS_S]
        self.steps = 0
        self.ahead.clear()
        self.window.clear()

        self.preview = str(self.settings.work_dir / f"preview_{self.tag}.mp4")
        self._prev_preview_part = None
        if resuming and Path(self.preview).is_file() and Path(self.preview).stat().st_size > 16_384:
            if video_meta(self.preview)[0] > 0.02:
                prev_part = str(self.settings.work_dir / f"preview_{self.tag}.prev.mp4")
                try:
                    os.replace(self.preview, prev_part)
                    self._prev_preview_part = prev_part
                except OSError:
                    Path(self.preview).unlink(missing_ok=True)
            else:
                Path(self.preview).unlink(missing_ok=True)
        else:
            Path(self.preview).unlink(missing_ok=True)

        self.wq = None
        if self.settings.preview_min != 0:
            if free_disk_gb(self.settings.work_dir) >= RECORDING_MIN_FREE_GB:
                writer = PreviewWriter(
                    self.preview,
                    (self.w, self.h),
                    fps / self.settings.frame_stride,
                    self.job["gpu"],
                    self.hub.nvenc_ok,
                )
                self.wq = queue.Queue(maxsize=16)
                self.wt = threading.Thread(target=write_frames, args=(writer, self.wq), daemon=True)
                self.wt.start()
            else:
                LOG.warn("DISK", f"Free disk < {RECORDING_MIN_FREE_GB:.0f} GB — skipping MP4 preview video for Video {self.job['no']} to guarantee CSV/O-D counting completes.")

        self.hls, self.hq = None, None
        ev_fields = [
            "name",
            "camera_id",
            "place_code",
            "place_name",
            "date",
            "playback_s",
            "time_s",
            "clock",
            "dir_key",
            "direction",
            "category",
            "co2_kg",
            "track_id",
            "model_category",
            "freight_prob",
        ]
        self.log = open(self.settings.work_dir / f"events_{self.tag}.csv", "w", newline="", encoding="utf-8")
        self.events = csv.DictWriter(self.log, ev_fields, extrasaction="ignore")
        self.events.writeheader()

        if resuming:
            self.decode_start_frame = self.done + self.settings.frame_stride
            max_prev_tid = max(
                [int(r.get("track_id") or 0) for r in self.rows]
                + [int(r.get("track_id") or 0) for r in self.od_rows]
                + [self._tid_offset]
            )
            self._tid_offset = max_prev_tid + 1000
            self.unsaved = []
            self._rebuild_counters_from_rows()
            if self.rows:
                self.events.writerows(self.rows)
                self.log.flush()
            self.pos = self.done
            self.saved_at = self.decode_start_frame
            self.next_report = max(getattr(self, "next_report", 0), self.interval(self.decode_start_frame / fps))
            self.next_live_t = self.decode_start_frame / fps
            LOG.ok(
                "RESUME",
                f"Video {self.job['no']} decoder opened at frame {self.decode_start_frame}/{self.expected} "
                f"({self.decode_start_frame / fps / 60.0:.2f} min · tid_offset={self._tid_offset})",
            )
        else:
            self.decode_start_frame = self.first
            self._tid_offset = 0
            self.unsaved, self.rows, self.live, self.co2 = [], [], Counter(), Counter()
            self.od_counts = {m: Counter() for m in MOVEMENT_TYPES}
            self.od_movement_counts = Counter()
            self.od_rows = []
            self.pos = self.done = self.first - 1
            self.saved_at = self.first
            self.next_report = self.interval(self.first / fps)
            self.next_live_t = self.first / fps

        self.counter = TripCounter(
            self._direction_rule(step_fps),
            step_fps,
            self.w,
            self.h,
            conf_high=self.settings.conf_thres,
            first_id=self._tid_offset + 1,
        )
        self.stream_info = video_stream_info(self.job["path"])
        self.start_decoder(self.job["gpu"])
        self.frames: "queue.Queue[Optional[Frame]]" = queue.Queue(maxsize=BATCH)
        self.quit = threading.Event()
        self.reader = threading.Thread(target=self.read_loop, daemon=True)
        self.reader.start()

    def _direction_rule(self, step_fps: float) -> Any:
        if self.line_geo:
            return TwoLineRule(self.line_geo, self.w, self.h)
        if not self.gate_polys:
            if self.count_mode == "both":
                return LineRule(self.P, self.N, self.w, self.h)
            way, normals = ("in", self.N) if self.count_mode == "inbound" else ("out", -self.N)
            return TwoLineRule([(way, self.P, normals)], self.w, self.h)  # only who crosses it that way
        if self.movement_lines:
            return MovementLinesRule(self.movement_lines, self.w, self.h)
        place = str(self.job.get("place_code") or "").upper()
        spec = PLACE_OD_SPECS.get(place, {})
        pairs = [tuple(a.strip() for a in k.split("->")) for k in spec.get("od_movements") or {} if "->" in k]
        return GateRule(
            self.gate_polys,
            lambda origin, dest, observed: classify_od_movement(place, origin, dest, observed),
            spec.get("entry_only_arms") or [],
            spec.get("exit_only_arms") or [],
            [o for o, d in pairs if o == d],
            step_fps,
            self.w,
            self.h,
        )

    def start_decoder(self, gpu: Optional[int]) -> None:
        self.decode_gpu = gpu
        self.yuv = yuv_factors(self.stream_info, gpu is not None)
        self.dec_log = tempfile.TemporaryFile()
        cmd = decode_cmd(
            self.job["path"],
            (self.w, self.h),
            self.job["codec"],
            gpu=gpu,
            start=max(0.0, self.decode_start_frame - 0.5) / self.fps,  # half a frame early, so rounding never skips one
        )
        self.cap = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=self.dec_log, bufsize=4 * self.w * self.h)
        widen_pipe(self.cap.stdout)

    def put(self, item: Optional[Frame]) -> None:
        while not self.quit.is_set():
            try:
                self.frames.put(item, timeout=0.1)
                return
            except queue.Full:
                pass

    def read_loop(self) -> None:
        """Every frame_stride-th frame is counted. The ones in between only make the picture smoother."""
        n, size, stride = 0, self.w * self.h * 3 // 2, self.settings.frame_stride
        between: List[np.ndarray] = []
        try:
            while not self.quit.is_set():
                if self.state in ("paused", "throttled"):
                    time.sleep(0.05)
                    continue
                pos = self.decode_start_frame + n
                if self.last is not None and pos >= self.last:
                    break
                buf = bytearray(size)
                assert self.cap is not None and self.cap.stdout is not None
                if self.cap.stdout.readinto(buf) < size:
                    if self.quit.is_set():
                        break
                    failed = self.cap.wait() != 0
                    if failed:
                        self.dec_log.seek(0)
                        err_tail = self.dec_log.read().decode(errors="ignore")[-300:]
                        LOG.warn("DECODER", f"Video {self.job['no']} decoder note: {err_tail}")
                    if n == 0 and self.decode_gpu is not None:
                        LOG.warn("DECODER", f"Video {self.job['no']}: NVDEC yielded 0 frames, falling back to CPU FFmpeg decode")
                        self.start_decoder(None)
                        continue
                    break
                frame = np.frombuffer(buf, np.uint8).reshape(self.h * 3 // 2, self.w)
                n += 1
                if (n - 1) % stride:
                    between.append(frame)
                    continue
                self.pos = pos
                self.put((pos, frame, tuple(between)))
                between = []
        except Exception:
            if not self.quit.is_set():
                LOG.error("DECODER", traceback.format_exc())
        finally:
            self.put(None)

    def allowed(self, want: int) -> int:
        """How many frames may be counted now. A chosen speed is kept by the clock, so it stays exact over time."""
        speed = self.speed
        if not speed:
            return want
        now, per_s = time.time(), self.fps * speed / self.settings.frame_stride
        if self.pace_from is None or self.pace_speed != speed:
            self.pace_from, self.pace_speed, self.paced, self.late = now, speed, 0, False
        due = (now - self.pace_from) * per_s - self.paced
        if due > BACKLOG_S * per_s:  # too slow for this speed: what is lost is not made up for
            self.pace_from += due / per_s - BACKLOG_S
            due, self.late = BACKLOG_S * per_s, True
        elif due < per_s:
            self.late = False
        n = max(0, min(want, int(due)))
        self.paced += n
        return n

    def skip_ahead(self, to_s: float, seconds: float) -> None:
        """+5 s on a running video: the next `seconds` are counted at once, so no vehicle is left out, and shown from `to_s` on."""
        if self.state == "running" and self.speed and 0 < seconds <= 30 and len(self.skips) < 20:
            self.skips.append((float(to_s), float(seconds)))

    def hurried(self, most: int) -> int:
        """How many frames are to be counted at once, whatever the chosen speed."""
        per_s = self.fps / self.settings.frame_stride
        while self.skips:
            to_s, seconds = self.skips.popleft()
            self.hurry += round(seconds * per_s)
            self.hurry_to = min(to_s, (self.done + 1) / self.fps + self.hurry / per_s)
        return min(self.hurry, most)

    def take(self, want: int) -> List[Frame]:
        """The next frames to count."""
        got: List[Frame] = []
        paced = bool(self.speed) and len(self.ahead) >= self.lookahead  # the look-ahead itself is filled at full speed
        hurry = self.hurried(want) if paced else 0
        if hurry:
            want = hurry
        elif paced:
            want = self.allowed(want)
        else:
            self.pace_from = None
            if not self.speed:  # full speed is as fast as it gets
                self.skips.clear()
                self.hurry = 0
        while not self.eof and len(got) < want:
            try:
                item = self.frames.get(timeout=0.03 if not got else 0.004)
            except queue.Empty:
                break
            if item is None:
                self.eof = True
            else:
                got.append(item)
        if hurry:
            self.hurry -= len(got)
        elif paced:
            self.paced -= want - len(got)
        return got

    def record_trip(self, trip: Trip) -> None:
        """A vehicle was counted: shows it at once. Its table row follows a moment later, when the category is settled."""
        t, mode = trip.track, self.count_mode
        dkey = OD_DIR_KEYS.get(trip.direction, trip.direction)
        if trip.movement is None and mode != "both" and dkey != ("in" if mode == "inbound" else "out"):
            return  # this video counts the other direction only
        if trip.movement:
            only = counted_movements(str(self.job.get("place_code") or ""), str(self.job.get("name") or ""))
            if only is not None and trip.movement["id"] not in only:
                return  # another camera of this junction counts that movement
        frame_idx = self.decode_start_frame + trip.step * self.settings.frame_stride
        t_sec = round(frame_idx / self.fps, 2)
        cat = t.category()
        t.info.update(
            dir=dkey,
            tag=f"{OD_TAGS[trip.direction]} {trip.movement['id']}" if trip.movement else dkey,
            time_s=t_sec,
            playback_s=round(max(0.0, (frame_idx - self.first) / self.fps), 3),
            shown=(self.interval(t_sec), dkey, cat),
        )
        self.live[t.info["shown"]] += 1
        self.unsaved.append(t)
        what = trip.direction
        if trip.movement:
            self.od_movement_counts[trip.movement["id"]] += 1
            what = f"{trip.direction} ({trip.movement['id']} {trip.origin}->{trip.dest})"
        self.last_crossing_event = {
            "cat": cat,
            "dir": what,
            "clock": clock(t_sec, self.start_clock()),
            "video_sec": t_sec,
            "tid": t.id,
        }

    def _second_opinion(self, tracks: List[Track]) -> Dict[int, Dict[str, float]]:
        """CLIP category probabilities per track id, for vehicles the detector calls "Van"."""
        verifier = self.hub.verifier
        vans = [t for t in tracks if t.category() == "Van" and t.views]
        if not vans or verifier is None or not verifier.enabled:
            return {}
        try:
            return {t.id: p for t, p in zip(vans, verifier.verify([[v[2] for v in t.views] for t in vans]))}
        except Exception as exc:
            LOG.warn("CLIP", f"Van check failed for {len(vans)} vehicle(s): {exc}")
            return {}

    def save_rows(self, tracks: List[Track], verify: bool = True) -> None:
        """Writes the table rows of counted vehicles with their final category."""
        if not tracks:
            return
        opinions = self._second_opinion(tracks) if verify else {}
        _, _, _, dir_label, _ = self.settings.direction_Info()
        labels = {"in": dir_label["in"], "out": dir_label["out"], "internal": "INTERNAL", "external": "EXTERNAL"}
        cam_id, p_code, p_name, _, footage_stem = resolve_video_identity(self.job)
        for t in tracks:
            model_category, probs = t.category(), opinions.get(t.id, {})
            category = max(probs, key=probs.get) if probs else model_category
            if verify and self.settings.save_review and model_category in ("Van", "Freight"):
                try:
                    self.save_review(t, model_category, category, probs.get("Freight", ""))
                except Exception as exc:
                    LOG.warn("REVIEW", f"Could not save review image for track #{t.id}: {exc}")
            info, trip = t.info, t.trip
            info["final"] = category
            t_sec, dkey = info["time_s"], info["dir"]
            place = {"name": footage_stem, "camera_id": cam_id, "place_code": p_code, "place_name": p_name}
            when = {"time_s": t_sec, "clock": clock(t_sec, self.start_clock())}
            row = {
                **place,
                "date": self.job.get("date", ""),
                "playback_s": info["playback_s"],
                **when,
                "dir_key": dkey,
                "direction": labels[dkey],
                "category": category,
                "track_id": t.id,
                "co2_kg": EF_CO2[category] * self.settings.road_km,
                "model_category": model_category,
                "freight_prob": probs.get("Freight", ""),
            }
            self.rows.append(row)
            self.live[info["shown"]] -= 1
            k = self.interval(t_sec)
            self.live[(k, dkey, category)] += 1
            self.co2[k] += row["co2_kg"]
            if trip is not None and trip.movement:
                self.od_counts[trip.direction][category] += 1
                self.od_rows.append(
                    {
                        **place,
                        **when,
                        "origin_arm": trip.origin,
                        "dest_arm": trip.dest,
                        "movement_id": trip.movement["id"],
                        "movement_type": trip.direction,
                        "category": category,
                        "track_id": t.id,
                    }
                )
            if verify:
                self._safe_disk_write(lambda: self.events.writerow(row))
        if verify:
            self._safe_disk_write(self.log.flush)

    def keep_view(self, t: Track, i: int, frame: np.ndarray, det: Detections) -> None:
        """Keeps the 3 best pictures of a possible van for the second opinion."""
        H, W = self.h, self.w
        x1, y1, x2, y2 = (float(v) for v in t.box[-1])
        if min(x2 - x1, y2 - y1) < 20:
            return
        edge = x1 <= 2 or y1 <= 2 or x2 >= W - 3 or y2 >= H - 3
        score = (x2 - x1) * (y2 - y1) * (0.4 if edge else 1.0)
        near = next((v for v in t.views if abs(i - v[1]) < 0.5 * self.fps), None)
        if near is not None:
            if score <= 1.15 * near[0]:
                return
            t.views.remove(near)
        elif len(t.views) == 3 and score <= t.views[-1][0]:
            return
        t.views.append((score, i, nv12_crop(frame, (x1, y1, x2, y2))))
        t.views.sort(key=lambda v: -v[0])
        del t.views[3:]
        if self.settings.save_review and t.views[0][1] == i:
            t.info["sample"] = (frame, det, t.box[-1])

    def save_review(self, t: Track, before: str, after: str, p_freight: Any) -> None:
        if not t.views or self.hub.pool is None or free_disk_gb(self.settings.work_dir) < 5.0:
            return
        cat_to_id = self.hub.pool.cat_to_id
        folder = self.review_dir / "check" / (f"{before}_changed_to_{after}" if before != after else f"kept_{after}")
        folder.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(folder / f"{self.tag}_id{t.id}_clip{p_freight}.jpg"), t.views[0][2])
        if "sample" not in t.info:
            return
        frame, (boxes, confs, classes), target = t.info.pop("sample")
        W, H = self.w, self.h
        jpg = cv2.imencode(".jpg", nv12_to_bgr(frame), [cv2.IMWRITE_JPEG_QUALITY, 92])[1]
        others = [
            (b, COLUMNS[int(c)])
            for b, s, c in zip(boxes, confs, classes)
            if s >= self.settings.conf_thres and box_iou(b, target) < 0.6
        ]
        lines = [
            f"{cat_to_id[c]} {(b[0] + b[2]) / 2 / W:.6f} {(b[1] + b[3]) / 2 / H:.6f} "
            f"{(b[2] - b[0]) / W:.6f} {(b[3] - b[1]) / H:.6f}"
            for b, c in others + [(target, after)]
            if c in cat_to_id
        ]
        for sub_dir in ("images", "labels"):
            (self.review_dir / "retrain" / sub_dir).mkdir(parents=True, exist_ok=True)
        (self.review_dir / "retrain" / "images" / f"{self.tag}_id{t.id}.jpg").write_bytes(jpg.tobytes())
        (self.review_dir / "retrain" / "labels" / f"{self.tag}_id{t.id}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def table(self, end_frame: int) -> pd.DataFrame:
        cfg = {**self.job, "started_late": self.started_late()}
        return interval_table(self.rows, cfg, self.first / self.fps, end_frame / self.fps, self.settings, self.od_rows)

    def step(self, i: int, frame: np.ndarray, between: Tuple[np.ndarray, ...], det: Detections) -> None:
        """Takes in one detected frame and counts the frame LOOKAHEAD_S before it."""
        self.window[self.steps] = det
        self.ahead.append((self.steps, i, frame, between))
        self.steps += 1
        if len(self.ahead) > self.lookahead:
            self.advance(*self.ahead.popleft())

    def run_out(self, most: int) -> int:
        """Counts the last frames of the video, at the chosen speed too. Returns how many."""
        hurry = min(self.hurried(most), len(self.ahead))
        self.hurry -= hurry
        n = hurry or min(self.allowed(most), len(self.ahead))
        for _ in range(n):
            self.advance(*self.ahead.popleft())
        return n

    def advance(self, n: int, i: int, frame: np.ndarray, between: Tuple[np.ndarray, ...] = ()) -> None:
        """Tracks, counts and shows one frame. `n` is its step number, `i` its frame number in the video."""
        fps = self.fps
        mode = self.count_mode
        self.done = i
        if (
            self.wq is not None
            and self.settings.preview_min is not None
            and (i - self.first) >= self.settings.preview_min * 60 * fps
        ):
            self.close_writer()

        due = (time.time() - self.shown_at) >= TILE_SECONDS
        play_fps = self.settings.live_fps if self.settings.live_fps > 0 else 25
        live = bool(play_fps and (i / fps) >= (self.next_live_t - 1e-6))

        det = self.window[n]
        still = standing_flags(det, [self.window[n + k] for k in self.still_steps if n + k in self.window])
        self.window.pop(n - self.lookahead, None)
        tracks, trips = self.counter.update(n, det, still)
        for trip in trips:
            self.record_trip(trip)
        if self.settings.save_review or (self.hub.verifier and self.hub.verifier.enabled):
            for t in tracks:
                if COLUMNS[t.cls[-1]] in ("Van", "Freight") and "final" not in t.info:
                    self.keep_view(t, i, frame, det)
        settled = [t for t in self.unsaved if t.f[-1] < n or i / fps - t.info["time_s"] >= 3]
        if settled:
            self.unsaved = [t for t in self.unsaved if t not in settled]
            self.save_rows(settled)

        boxes: List[VehicleBox] = []
        if self.wq is not None or live or between:
            for t in tracks:
                was, was_i = t.info.get("smooth"), t.info.get("smooth_i")
                box = smooth_track_box(t.info, t.box[-1], i, self.max_gap)
                before = None if was is None or was_i != i - self.settings.frame_stride else np.array(
                    [was[0] - was[2] / 2, was[1] - was[3] / 2, was[0] + was[2] / 2, was[1] + was[3] / 2])
                boxes.append((before, box, t.info.get("final") or t.category(), t.info.get("tag"), t.id))

        # At a chosen speed a viewer sees the frames in between too, with each box on its way
        if between and self.speed and time.time() - self.seen_at < 3.0:
            for k, extra in enumerate(between, start=1):
                j, part = i - len(between) - 1 + k, k / (len(between) + 1)
                if j / fps < self.next_live_t - 1e-6:
                    continue
                picture = self._draw(extra, [(None, a + (b - a) * part if a is not None else b, *rest) for a, b, *rest in boxes], j)
                self.frame_ver += 1
                self._publish_ws_packet(picture, video_sec=(j + 1) / fps)
                self._next_picture(j)

        live = bool(play_fps and (i / fps) >= (self.next_live_t - 1e-6))
        if self.wq is not None or live:
            canvas = self._draw(frame, boxes, i)
            if self.wq is not None:
                self.wq.put(canvas)
            self.last_img = canvas
            self.frame_ver += 1
            if live:
                self._publish_ws_packet(canvas, video_sec=(i + 1) / fps)
                self._next_picture(i)

        if due:
            self.update_rate()
            self.shown_at = time.time()
            if time.time() - self.cache_at >= 3.0:
                self.intervals_cache = self.table(i + 1).to_dict("records")
                self.cache_at = time.time()

        # an interval is complete once vehicles that were still waiting to be re-joined are counted too
        if self.interval(i / fps - (JOIN_STILL_S + HALVES_S + 5)) > self.next_report:
            done_tbl = self.table(i + 1)
            self.intervals_cache = done_tbl.to_dict("records")
            first_k = self.interval(self.first / fps)
            self.next_report = max(self.next_report, first_k)
            completed_slice = done_tbl[done_tbl["from"] == done_tbl["from"].unique()[self.next_report - first_k]]
            if not completed_slice.empty:
                LOG.interval(
                    f"Completed {self.settings.interval_min}-min interval on Video {self.job['no']} ({self.job['name']}):\n"
                    + as_text(completed_slice, self.settings, cfg=self.job)
                )
            self.next_report += 1

        if (i - self.saved_at) >= 60 * fps:
            tbl = self.table(i + 1)
            self.intervals_cache = tbl.to_dict("records")
            self._safe_disk_write(lambda: (save_counts(tbl, self.tag, self.settings, cfg=self.job), self._save_checkpoint()))
            self.saved_at = i

    def _next_picture(self, i: int) -> None:
        """When the next picture is due, so that a viewer gets about the same number per second at every speed."""
        step_s = self.speed / SMOOTH_FPS if self.speed else max(self.rate or 1.0, 0.5) / self.live_fps
        if self.speed and i / self.fps < self.hurry_to:  # +5 s: enough to look at when the viewer steps back into it
            self.next_live_t = min(max(self.next_live_t, i / self.fps) + HURRY_STEP_S, self.hurry_to)
        else:
            self.next_live_t = max(self.next_live_t + step_s, i / self.fps)

    def _tables(self, gates: Any) -> Tuple[str, bool]:
        """What the tables on the picture show: (directions, whether inbound, outbound, internal and external are split).
        The turning movements of a junction are none of these four."""
        if gates and place_kind(str(self.job.get("place_code") or "")) == "junction":
            return "internal", False
        return self.count_mode, bool(gates)

    def _draw(self, frame: np.ndarray, boxes: List[VehicleBox], i: int) -> np.ndarray:
        """The picture of one frame with vehicles, lines and counts."""
        canvas, mode, gates = nv12_to_bgr(frame), self.count_mode, self.gate_polys
        tables = self._tables(gates)
        look = look_of(self.settings)
        for _, box, category, tag, tid in boxes:
            draw_vehicle_box(canvas, box, category, self.settings, direction=tag, tid=tid)
        if gates:
            self._draw_gates(canvas, gates)
        elif self.line_geo:
            shows = (look, mode, tuple((way, P.tobytes()) for way, P, _ in self.line_geo))
            self.layers.paste(canvas, "lines", shows, lambda img: draw_two_lines(img, self.line_geo, self.settings, count_mode=mode))
        else:
            self.layers.paste(canvas, "lines", (look, mode, self.P.tobytes()), lambda img: draw_line(img, self.P, self.N, self.settings, count_mode=mode))
        k, live = self.interval(i / self.fps), dict(self.live)
        shows = (look, mode, bool(gates), k, tuple(live.items()), round(self.co2[k], 1))
        self.layers.paste(canvas, "panel", shows, lambda img: draw_panel(img, live, self.co2, k, self.settings, *tables))
        draw_video_time(canvas, (i + 1) / self.fps, *tables)
        return canvas

    def close_writer(self) -> None:
        if self.wq is not None:
            self.wq.put(None)
            self.wt.join()
            self.wq = None

    def close_live(self) -> None:
        if self.hq is not None:
            self.hq.put(None)
            self.ht.join(timeout=15.0)
            self.hls, self.hq = None, None

    def release(self) -> None:
        if self.cap is not None:
            self.quit.set()
            try:
                self.cap.kill()
            except Exception:
                pass
            self.reader.join(timeout=3.0)
            try:
                self.cap.kill()
                self.cap.wait()
            except Exception:
                pass
            try:
                self.log.close()
            except Exception:
                pass
            self.close_writer()
            self.close_live()
            self.cap = None
        self.ahead.clear()
        self.window.clear()

    def drain(self) -> None:
        """Counts the frames still waiting in the look-ahead, and the vehicles still in view."""
        while self.ahead:
            self.advance(*self.ahead.popleft())
        for trip in self.counter.finish():
            self.record_trip(trip)
        self.save_rows(self.unsaved)
        self.unsaved = []

    def close(self, state: str) -> None:
        if self.cap is not None:
            try:
                self.drain()
            except Exception as exc:
                self.fail(exc)
                return
            if state == "done":
                self.done = max(self.done, self.pos)
        if self.cap is None or self.done < self.first:
            self.release()
            self.set_state("failed" if state == "done" else state)
            return

        LOG.ok(
            "COUNT",
            f"Video {self.job['no']}: {len(self.rows)} vehicles counted | {self.counter.rejoined} broken paths re-joined | "
            f"{self.counter.unassigned} moved without "
            + ("driving over both lines of a movement" if self.movement_lines else "passing through (parking, turning back, leaving the view)"),
        )
        self.rows.sort(key=lambda r: r["time_s"])
        self.od_rows.sort(key=lambda r: r["time_s"])
        table = self.table(self.done + 1)
        self.intervals_cache = table.to_dict("records")
        self._safe_disk_write(lambda: save_counts(table, self.tag, self.settings, cfg=self.job))
        od_csv: Optional[Path] = None
        if self.od_rows:
            od_csv = self.settings.work_dir / f"od_counts_{self.tag}.csv"
            self._safe_disk_write(lambda: pd.DataFrame(self.od_rows).to_csv(od_csv, index=False))
            LOG.ok("OD", f"Saved {len(self.od_rows)} O-D movement events -> {od_csv.name}")
        self.release()

        if self._prev_preview_part and Path(self._prev_preview_part).is_file():
            prev_p = Path(self._prev_preview_part)
            self._prev_preview_part = None
            if os.path.exists(self.preview) and Path(self.preview).stat().st_size > 1024:
                concat_list = self.settings.work_dir / f"concat_{self.tag}.txt"
                merged_mp4 = self.settings.work_dir / f"preview_{self.tag}.merged.mp4"
                try:
                    p1_esc = str(prev_p.resolve()).replace("'", "'\\''")
                    p2_esc = str(Path(self.preview).resolve()).replace("'", "'\\''")
                    concat_list.write_text(f"file '{p1_esc}'\nfile '{p2_esc}'\n", encoding="utf-8")
                    res_c = subprocess.run(
                        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(merged_mp4)],
                        capture_output=True,
                        timeout=45,
                    )
                    if res_c.returncode == 0 and merged_mp4.is_file() and merged_mp4.stat().st_size > prev_p.stat().st_size:
                        os.replace(merged_mp4, self.preview)
                except Exception as exc:
                    LOG.warn("RESUME", f"Preview MP4 segment concat skipped ({exc}); keeping latest segment.")
                finally:
                    concat_list.unlink(missing_ok=True)
                    merged_mp4.unlink(missing_ok=True)
                    prev_p.unlink(missing_ok=True)
            else:
                try:
                    os.replace(prev_p, self.preview)
                except OSError:
                    prev_p.unlink(missing_ok=True)

        preview = self.preview if os.path.exists(self.preview) else None
        self.hub.results[:] = [r for r in self.hub.results if r[0]["no"] != self.job["no"]]
        self.hub.results.append((self.job, self.rows, table, preview, self.tag))
        self._safe_disk_write(
            lambda: per_video_counts(self.hub.results).to_csv(self.settings.work_dir / "counts_per_video.csv")
        )

        # Archive completed or user-finalized run into persistent History (moves preview MP4 -> zero duplicate copy!)
        if not self._archived_current_run and state in ("done", "stopped"):
            self._archived_current_run = True
            try:
                txt_path = self.settings.work_dir / f"counts_{self.tag}.txt"
                csv_path = self.settings.work_dir / f"counts_{self.tag}.csv"
                ev_path = self.settings.work_dir / f"events_{self.tag}.csv"
                summary_txt = txt_path.read_text(encoding="utf-8") if txt_path.is_file() else ""
                thumb_bytes = encode_jpg(self.last_img, 640, 82) if self.last_img is not None else None
                meta = self.hub.history.save_run(
                    job=self.job,
                    rows=self.rows,
                    table=table,
                    summary_text=summary_txt,
                    preview_mp4=preview,
                    thumb_jpg=thumb_bytes,
                    counts_csv_path=csv_path,
                    counts_txt_path=txt_path,
                    events_csv_path=ev_path,
                    processed_start_s=self.first / self.fps,
                    processed_end_s=(self.done + 1) / self.fps,
                    settings=self.settings,
                    od_counts_csv_path=od_csv,
                )
                self.last_history_id = meta["id"]
            except Exception as exc:
                LOG.error("HISTORY", f"Failed to archive Video {self.job['no']} to history: {exc}")

        if self.hub.num_gpus > 0:
            torch.cuda.empty_cache()
        if state == "done" and self.expected > 0 and (self.done + 1) < 0.98 * self.expected:
            LOG.warn("STREAM", f"Video {self.job['no']} ended earlier than expected ({self.done + 1}/{self.expected} frames).")
        self.set_state(state)
        if state == "done":
            self.last_error = None
            self._clear_checkpoint()
        if state in ("done", "stopped"):
            self.hub.evict_finished_video_cache()
            self.hub._prefetch_wake.set()
        if self.last_img is not None:
            self.frame_ver += 1
            self._publish_ws_packet(self.last_img, video_sec=(self.done + 1) / self.fps)

        # Rebuild global reports & persist Live Workspace snapshot whenever a stream finishes
        try:
            self.hub.final_report = build_final_reports(self.hub)
        except Exception:
            pass
        self.hub.save_workspace_state()

    def fail(self, exc: Optional[BaseException] = None) -> None:
        tb_txt = traceback.format_exc()
        err_lines = [ln.strip() for ln in tb_txt.strip().splitlines() if ln.strip()]
        summary_err = str(exc).strip() if exc else (err_lines[-1] if err_lines else "Stream interrupted")
        self.last_error = summary_err[:240]
        LOG.error("STREAM", f"Video {self.job['no']} FAILED ({self.last_error}):\n{tb_txt}")

        # Preserve in-flight counted vehicles in memory & save resumable checkpoint before releasing decoder
        self.save_rows(self.unsaved, verify=False)
        self.unsaved = []
        self._rebuild_counters_from_rows()
        if self.done >= self.first:
            try:
                tbl = self.table(self.done + 1)
                self.intervals_cache = tbl.to_dict("records")
                self._safe_disk_write(lambda: (save_counts(tbl, self.tag, self.settings, cfg=self.job), self._save_checkpoint()))
            except Exception:
                pass

        self.release()
        self.set_state("failed")
        if self.last_img is not None:
            self.frame_ver += 1
            _, seen_sec = self._progress_pct_and_sec()
            self._publish_ws_packet(self.last_img, video_sec=seen_sec)
        self.hub.save_workspace_state()


def per_video_counts(results: List[Tuple[Dict[str, Any], List[Dict[str, Any]], pd.DataFrame, Optional[str], str]]) -> pd.DataFrame:
    enriched = []
    for job, _, table, _, _ in results:
        cam_id, p_code, p_name, _, footage_stem = resolve_video_identity(job)
        enriched.append(
            table.assign(
                video=job["no"],
                name=footage_stem,
                camera_id=cam_id,
                place_code=p_code,
                place_name=p_name,
            )
        )
    t = pd.concat(enriched)
    return t.groupby(["video", "name", "camera_id", "place_code", "place_name", "direction"], sort=False)[COLUMNS + ["Total"]].sum()


def build_final_reports(hub: PipelineHub) -> Dict[str, Any]:
    """Generates final CSVs, survey summary, and structured report + logs full tables to CI/CD stdout."""
    settings = hub.settings
    results = sorted(hub.results, key=lambda r: r[0]["no"])
    if not results:
        return {}

    to_in, to_out, _, _, _ = settings.direction_Info()
    per_video_blocks: List[Dict[str, Any]] = []

    for job, rows, table, preview, tag in results:
        txt_file = settings.work_dir / f"counts_{tag}.txt"
        txt = txt_file.read_text(encoding="utf-8") if txt_file.is_file() else ""
        LOG.ok("RESULTS", f"{'=' * 58}\nVideo {job['no']}: {job['name']} (mode={job.get('count_mode', 'both').upper()})\n{txt.strip()}")
        per_video_blocks.append(
            {
                "no": job["no"],
                "name": job["name"],
                "count_mode": job.get("count_mode", "both"),
                "tag": tag,
                "text": txt,
                "intervals": table.to_dict("records"),
                "preview": Path(preview).name if preview else None,
            }
        )

    everything = pd.concat(
        [
            t.assign(
                name=resolve_footage_stem(str(job.get("name") or ""), str(job.get("url") or ""), fallback=f"video_{job['no']}"),
                video=job["no"],
            )
            for job, _, t, _, _ in results
        ]
    )
    combined_csv_blocks = "\n\n".join(as_csv(t, settings, cfg=job).rstrip("\r\n") for job, _, t, _, _ in results) + "\n"
    (settings.work_dir / "counts_all_videos.csv").write_text(combined_csv_blocks, encoding="utf-8", newline="")
    everything.to_csv(settings.work_dir / "counts_all_videos_flat.csv", index=False)

    pv_df = per_video_counts(results).reset_index()
    pv_df.to_csv(settings.work_dir / "counts_per_video.csv", index=False)

    cols_sum = COLUMNS + ["Total"] + (["CO2_kg"] if settings.show_co2 else [])
    # M1 of one junction is not M1 of another: together they are added up by what their movements are
    ways = {"inbound": to_in, "outbound": to_out, "internal": "INTERNAL", "external": "EXTERNAL"}
    way_of = {(p, m["id"]): ways[m["type"]] for p, spec in PLACE_OD_SPECS.items() for m in spec["od_movements"].values()}
    by_way = everything.assign(direction=[way_of.get(pd_, pd_[1]) for pd_ in zip(everything["place_code"], everything["direction"])])
    by_date_dir = by_way.groupby(["date", "direction"], sort=False)[cols_sum].sum().reset_index()

    summary = by_way.groupby("direction")[COLUMNS + ["Total"]].sum().T
    extra_od_cols = ["INTERNAL", "EXTERNAL"] if any(job.get("gates") for job, *_ in results) else []
    summary = summary.reindex(columns=[to_in, to_out] + extra_od_cols, fill_value=0)
    summary["Both directions"] = summary[[to_in, to_out]].sum(axis=1)
    if extra_od_cols:
        summary["All movements"] = summary[[to_in, to_out] + extra_od_cols].sum(axis=1)
    summary.to_csv(settings.work_dir / "survey_summary.csv", index_label="Category")

    LOG.ok("SUMMARY", "PER-VIDEO CLASSIFIED TOTALS:\n" + pv_df.to_string(index=False))
    LOG.ok("SUMMARY", "SURVEY SUMMARY ACROSS ALL VIDEOS:\n" + summary.to_string())

    summary_records = []
    for cat in summary.index:
        rec: Dict[str, Any] = {
            "category": cat,
            "label": settings.display_label.get(cat, cat),
            "inbound": int(summary.at[cat, to_in]),
            "outbound": int(summary.at[cat, to_out]),
            "both": int(summary.at[cat, "Both directions"]),
        }
        if "INTERNAL" in summary.columns:
            rec["internal"] = int(summary.at[cat, "INTERNAL"])
        if "EXTERNAL" in summary.columns:
            rec["external"] = int(summary.at[cat, "EXTERNAL"])
        summary_records.append(rec)

    report = {
        "inbound_header": to_in,
        "outbound_header": to_out,
        "per_video": per_video_blocks,
        "per_video_totals": pv_df.to_dict("records"),
        "by_date_direction": by_date_dir.to_dict("records"),
        "survey_summary": summary_records,
        "files": sorted([p.name for p in settings.work_dir.iterdir() if p.is_file()]),
    }
    (settings.work_dir / "final_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


class LoopWatch:
    """Writes to the log where the counting loop is stuck when one round takes too long: every video waits for it."""

    def __init__(self, limit_s: float = 5.0) -> None:
        self.limit_s, self.began, self.thread = limit_s, time.time(), threading.get_ident()
        self.over = threading.Event()
        threading.Thread(target=self._watch, daemon=True).start()

    def beat(self) -> None:
        self.began = time.time()

    def _watch(self) -> None:
        told = 0.0
        while not self.over.wait(1.0):
            began = self.began
            if time.time() - began > self.limit_s and told != began:
                told = began
                LOG.warn("LOOP", f"One round takes longer than {self.limit_s:.0f} s. {self.where()}")

    def where(self) -> str:
        names = {t.ident: t.name for t in threading.enumerate()}
        out = []
        for ident, frame in sys._current_frames().items():
            name = names.get(ident, "")
            if ident != self.thread and not name.startswith("count"):
                continue
            own = [f for f in traceback.extract_stack(frame) if "backend" in f.filename][-3:]
            if own:
                out.append(f"{'loop' if ident == self.thread else name}: " + " > ".join(f"{f.name}:{f.lineno}" for f in own))
        return " | ".join(out)


def run_pipeline(hub: PipelineHub) -> None:
    """Executes the continuous GPU vehicle counting service supporting dynamic frontend video additions."""
    settings = hub.settings
    cv2.setNumThreads(1)
    sys.setswitchinterval(0.001)  # many short jobs side by side: nobody waits 5 ms for a turn
    # benchmark = True searches the fastest method for every new batch size. That took 20 s each time, and all videos waited.
    torch.backends.cudnn.benchmark = False

    try:
        # 1. Hardware & Environment Inspection
        if hub.device == "cpu":
            LOG.warn("HARDWARE", f"No CUDA GPU detected! Running on CPU ({hub.vcpus} vCPUs).")
        else:
            gpu_desc = [
                f"cuda:{g} = {torch.cuda.get_device_name(g)} ({torch.cuda.get_device_properties(g).total_memory / 1e9:.1f} GB VRAM)"
                for g in range(hub.num_gpus)
            ]
            LOG.ok("HARDWARE", f"Detected {hub.num_gpus} GPU(s): " + " | ".join(gpu_desc))
        LOG.info(
            "HARDWARE",
            f"System CPUs: {hub.vcpus} vCPUs | RAM: {psutil.virtual_memory().total / 1e9:.1f} GB | "
            f"Parallel Plan: start={hub.start_parallel}, ceiling={hub.ceil_parallel}",
        )

        # 2. Download & Initialize Custom YOLO26n 6-Category Model
        hub.phase = "downloading_model"
        hub.governor_note = "Downloading & initializing custom 6-class YOLO26n model..."
        model_path = fetch_model(settings)
        hub.pool = DetectorPool(model_path, settings, hub.num_gpus, hub.device)
        if hub.device != "cpu":
            hub.pool.warm_up(settings.work_width)
        reset_live_dir(settings.live_dir)
        shutil.rmtree(hub.review_dir, ignore_errors=True)

        # Load CLIP van verifier & Rolling Disk-Cache Prefetcher in the background!
        def _load_clip_bg() -> None:
            hub.verifier = ClipVanVerifier(settings, hub.num_gpus)

        threading.Thread(target=_load_clip_bg, name="clip-loader", daemon=True).start()
        threading.Thread(target=hub._rolling_prefetch_loop, name="rolling-video-prefetch", daemon=True).start()

        # 3. Optional initial videos (if VIDEO_LINKS was supplied; otherwise empty & ready for frontend URLs!)
        initial_jobs = prepare_video_jobs(settings)
        if initial_jobs:
            hub.phase = "detecting_lines"
            hub.governor_note = "Probing GPU codecs & auto-detecting yellow counting lines..."
            hub.nvenc_ok = probe_gpu_video(initial_jobs, settings, hub.num_gpus)
            resolve_counting_lines(initial_jobs, hub.pool, settings)
            hub.jobs = initial_jobs
            hub.next_video_no = max(j["no"] for j in initial_jobs) + 1
            hub.streams = [
                Stream(job, hub, hub.review_dir)
                for job in initial_jobs
                if not settings.run_videos or job["no"] in settings.run_videos
            ]
        else:
            # Probe NVENC once even with empty initial video list & restore any persisted Live Workspace
            hub.nvenc_ok = probe_gpu_video([], settings, hub.num_gpus)
            hub.restore_workspace_from_disk()
            if (
                settings.survey_dataset in DATASET_SHARDS
                and not os.environ.get("DEPLOY_SHA", "").strip()
            ):
                hub.seed_dataset_if_empty(settings.survey_dataset, auto_start=settings.auto_start)

        rm = ResourceManager(hub)

        def apply_control(cmd: Dict[str, Any]) -> None:
            act = cmd.get("action")
            streams = hub.streams
            if act == "start_all":
                for s in streams:
                    if s.state in ("waiting", "paused", "throttled"):
                        s.set_state("queued")
                    elif s.state == "failed":
                        s.prepare_resume(immediate_run=False)
                hub._prefetch_wake.set()
            elif act == "resume_failed":
                resumed_n = 0
                for s in streams:
                    if s.state == "failed":
                        s.prepare_resume(immediate_run=False)
                        resumed_n += 1
                if resumed_n:
                    LOG.ok("RESUME", f"Queued {resumed_n} failed video(s) to resume from their exact interrupted timestamp.")
                    hub._prefetch_wake.set()
            elif act == "pause_all":
                for s in streams:
                    if s.state in ("running", "queued", "throttled"):
                        s.set_state("paused")
            elif act in ("set_line", "video_reset"):
                target = next((s for s in streams if s.job["no"] == cmd.get("no")), None)
                if target:
                    target.reset(auto_queue=cmd.get("auto_start"))
            elif act == "stop_all":
                LOG.warn("CONTROL", "Finalizing all active video streams & saving to History...")
                for s in streams:
                    if s.state not in FINISHED:
                        if s.cap is not None and s.done >= s.first:
                            s.close("stopped")
                        else:
                            s.release()
                            s.set_state("stopped")
            elif act == "finish_session":
                LOG.ok("SESSION", "Session finish requested from UI / CI — finalizing active streams & shutting down...")
                for s in streams:
                    if s.state not in FINISHED and s.cap is not None and s.done >= s.first:
                        s.close("stopped")
                hub.session_stop.set()
            elif act == "add_parallel":
                rm.adjust_slots(int(cmd.get("delta", 0)))
            elif act == "toggle_governor":
                rm.auto_governor = not rm.auto_governor
                if not rm.auto_governor:
                    rm.effective = rm.max_parallel
                rm._sync_hub()
                LOG.info("GOVERNOR", f"Auto-Governor toggled {'ON' if rm.auto_governor else 'OFF'}")
            elif act in ("video_start", "video_resume"):
                target = next((s for s in streams if s.job["no"] == cmd.get("no")), None)
                if target:
                    # A paused video that is still open simply goes on. Opening it again would forget the vehicles on the road.
                    still_open = target.state == "paused" and target.cap is not None and not target._resume_pending
                    if target.state == "failed" or (act == "video_resume" and target.can_resume and not still_open):
                        target.prepare_resume(immediate_run=True, rm_effective=rm.effective, streams=streams)
                    elif target.state in ("done", "stopped"):
                        target.reset(auto_queue=True)
                    elif target._resume_pending and target.state != "running":
                        target.prepare_resume(immediate_run=True, rm_effective=rm.effective, streams=streams)
                    elif not target.is_source_ready():
                        target.set_state("queued")
                        hub.request_priority_prefetch(target.job["no"])
                    elif target.state != "running":
                        running = [s for s in streams if s.state == "running"]
                        if len(running) >= rm.effective and running:
                            next((s for s in reversed(running) if not s.speed), running[-1]).set_state("throttled")
                        target.set_state("running")
            elif act == "video_pause":
                target = next((s for s in streams if s.job["no"] == cmd.get("no")), None)
                if target and target.state in ("running", "queued", "throttled"):
                    target.set_state("paused")
            elif act == "video_stop":
                target = next((s for s in streams if s.job["no"] == cmd.get("no")), None)
                if target and target.state not in FINISHED:
                    if target.cap is not None and target.done >= target.first:
                        target.close("stopped")
                    else:
                        target.reset(auto_queue=False)
            elif act == "video_speed":
                target = next((s for s in streams if s.job["no"] == cmd.get("no")), None)
                if target:
                    if "speed" in cmd and cmd["speed"] is not None:
                        target.set_speed_value(float(cmd["speed"]))
                    else:
                        target.next_speed()

        if hub.streams and settings.auto_start:
            LOG.info("ENGINE", f"AUTO_START enabled — queueing {len(hub.streams)} initial video stream(s).")
            apply_control({"action": "start_all"})
        else:
            LOG.ok("READY", "GPU Engine is ONLINE and READY! Add video URLs in the Next.js frontend to begin.")

        n_workers = len(hub.pool.models)
        gpu_executors = [ThreadPoolExecutor(1) for _ in range(n_workers)]
        step_pool = ThreadPoolExecutor(max(2, min(16, hub.vcpus)), thread_name_prefix="count")
        pending: Optional[Tuple[List[Tuple[Stream, Frame]], List[Any], List[Stream]]] = None
        since = time.time()
        last_log_tick = time.time()
        frame_count = 0

        def handle_batch(
            work: List[Tuple[Stream, Frame]],
            futures: List[Any],
            ending: List[Stream],
        ) -> None:
            nonlocal frame_count
            dets: List[Any] = [None] * len(work)
            for g, fut in enumerate(futures):
                dets[g::n_workers] = fut.result()
            per_stream: Dict[int, Tuple[Stream, List[Any]]] = {}
            for (s, item), det in zip(work, dets):
                per_stream.setdefault(id(s), (s, []))[1].append((*item, det))

            def run(s: Stream, items: List[Any]) -> int:
                for item in items:
                    s.step(*item)
                return len(items)

            # videos are counted and drawn side by side, each one strictly in order
            jobs = [(s, step_pool.submit(run, s, items)) for s, items in per_stream.values() if s.state not in FINISHED]
            for s, job in jobs:
                try:
                    frame_count += job.result()
                except Exception as exc:
                    s.fail(exc)
            for s in ending:
                s.tail = True

        watch = LoopWatch()
        try:
            while not hub.session_stop.is_set():
                watch.beat()
                while not hub.control_q.empty():
                    cmd = hub.control_q.get_nowait()
                    if cmd.get("action") in ("set_line", "set_gates", "video_reset", "video_stop", "stop_all") and pending:
                        handle_batch(*pending)
                        pending = None
                    apply_control(cmd)

                streams_snapshot = list(hub.streams)
                rm.schedule(streams_snapshot)

                any_active_or_queued = any(s.state in ("running", "queued", "throttled") for s in streams_snapshot)
                hub.phase = "running" if any_active_or_queued else "ready"

                for s in streams_snapshot:
                    if s.state == "running" and s.cap is None:
                        try:
                            s.open()
                        except Exception as exc:
                            s.fail(exc)

                active = [s for s in streams_snapshot if s.state == "running" and not s.eof]
                share = min(BATCH, max(CHUNK, ROUND // max(1, len(active))))
                work = [(s, item) for s in active for item in s.take(BATCH if s.hurry or s.skips else share)]  # +5 s comes first
                ending = [s for s in active if s.eof]
                futures = (
                    [
                        gpu_executors[g].submit(hub.pool.detect_many, [(s.yuv, item[1]) for s, item in work[g::n_workers]], g, BATCH)
                        for g in range(n_workers)
                    ]
                    if work
                    else []
                )
                if pending:
                    handle_batch(*pending)
                pending = (work, futures, ending) if (work or ending) else None

                # Videos that are read to the end: their last seconds are counted bit by bit, like the rest
                tails = [s for s in streams_snapshot if s.state == "running" and s.tail]
                left = [(s, step_pool.submit(s.run_out, share)) for s in tails if s.ahead]
                for s, job in left:
                    try:
                        frame_count += job.result()
                    except Exception as exc:
                        s.fail(exc)
                for s in tails:
                    if s.state == "running" and not s.ahead:
                        s.close("done")

                # In pure batch mode (when initial videos were supplied and BATCH_EXIT_ON_FINISH=true), exit once all done
                if (
                    settings.batch_exit_on_finish
                    and streams_snapshot
                    and pending is None
                    and all(s.state in FINISHED for s in streams_snapshot)
                ):
                    break

                if pending is None:
                    time.sleep(0.03)

                now = time.time()
                if now - since >= 2.0:
                    hub.fps = frame_count / max(now - since, 1e-6)
                    since, frame_count = now, 0

                if any_active_or_queued and (now - last_log_tick >= 6.0):
                    last_log_tick = now
                    n_run = sum(1 for s in streams_snapshot if s.state == "running")
                    n_q = sum(1 for s in streams_snapshot if s.state in ("queued", "throttled"))
                    n_d = sum(1 for s in streams_snapshot if s.state == "done")
                    vid_parts = []
                    for s in streams_snapshot:
                        snap = s.public_snapshot()
                        in_tot = snap["counts_in"].get("Total", 0)
                        out_tot = snap["counts_out"].get("Total", 0)
                        vid_parts.append(
                            f"V{snap['no']}[{snap['count_mode'].upper()} {snap['state']} {snap['pct']:.1f}% {snap['rate']:.2f}x IN:{in_tot} OUT:{out_tot}]"
                        )
                    gpu_parts = [
                        f"GPU{g['id']}:{g['used_gb']}/{g['total_gb']}GB util={g.get('util', '?')}%"
                        for g in query_gpu_stats(hub.num_gpus)
                    ]
                    LOG.progress(
                        f"{hub.fps:.1f} det/s | {n_run} run, {n_q} queue, {n_d}/{len(streams_snapshot)} done | "
                        + " ".join(vid_parts)
                        + (" | " + " ".join(gpu_parts) if gpu_parts else "")
                    )
        finally:
            watch.over.set()
            if pending:
                try:
                    handle_batch(*pending)
                except Exception:
                    LOG.error("ENGINE", traceback.format_exc())
            for s in list(hub.streams):
                if s.state not in FINISHED and s.cap is not None and s.done >= s.first:
                    s.close("stopped")
                elif s.state not in FINISHED:
                    s.release()
            for pool_ex in gpu_executors + [step_pool]:
                pool_ex.shutdown()

            if settings.save_review and hub.review_dir.is_dir():
                zip_path = shutil.make_archive(str(settings.work_dir / "review_van_freight"), "zip", hub.review_dir)
                LOG.ok("REVIEW", f"Saved Van/Freight CLIP review & YOLO retraining samples: {zip_path}")

            hub.fps = 0.0
            hub.final_report = build_final_reports(hub)
            hub.finished_all = True
            hub.finished_at = time.time()
            hub.phase = "completed"
            elapsed_min = (hub.finished_at - hub.started_at) / 60.0
            hub.governor_note = f"Session completed in {elapsed_min:.1f} min — outputs & history saved to {settings.work_dir}"
            LOG.ok("COMPLETE", hub.governor_note)

    except Exception as exc:
        hub.phase = "failed"
        hub.error = str(exc)
        hub.finished_all = True
        hub.finished_at = time.time()
        hub.governor_note = f"Pipeline failed: {exc}"
        LOG.error("FATAL", f"Pipeline terminated with error: {exc}\n{traceback.format_exc()}")
