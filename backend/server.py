"""FastAPI server providing dynamic video ingestion, WebSocket zero-delay video+count streaming, HTTP Range MP4 replay, History API, and yellow line editor."""

from __future__ import annotations

import asyncio
import base64
import io
import json
import os
import re
import shutil
import struct
import time
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

import cv2
import numpy as np
import psutil
from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, Response, StreamingResponse

from .config import COLUMNS, DIRECTIONS, apply_ui_overrides
from .corridor import build_sheets, corridor_codes, workbooks
from .downloader import free_disk_gb
from .engine import PipelineHub, query_gpu_stats
from .junction import build_junctions
from .live_feed import ViewerFeed
from .log_manager import LOG
from .survey_presets import (
    MOVEMENT_COLORS,
    PLACE_BY_CODE,
    PLACE_OD_SPECS,
    detect_default_gates_for_camera,
    detect_default_line_for_camera,
    get_presets_payload,
    has_movement_lines,
    place_kind,
    resolve_footage_stem,
)
from .vision import clean_lines, fit_inbound, line_geometry, moving_tracks, suggest_line, two_line_geometry


def _verify_mutation_auth(hub: PipelineHub, req: Request, body: Optional[Dict[str, Any]] = None) -> None:
    body = body or {}
    pin_expected = hub.settings.dashboard_pin
    tok_expected = hub.settings.api_auth_token

    if tok_expected:
        auth_hdr = req.headers.get("authorization", "")
        bearer = auth_hdr[7:].strip() if auth_hdr.lower().startswith("bearer ") else ""
        provided_tok = bearer or str(body.get("token", "")).strip()
        if provided_tok == tok_expected:
            return
        if not pin_expected:
            raise HTTPException(status_code=403, detail="Invalid or missing API_AUTH_TOKEN")

    if pin_expected:
        provided_pin = str(body.get("pin", "")).strip() or req.headers.get("x-dashboard-pin", "").strip()
        if provided_pin != str(pin_expected):
            raise HTTPException(status_code=403, detail="Invalid Dashboard PIN")


def _movement_lines(drawn: List[Dict[str, Any]], preset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The lines drawn in the editor for a junction view: both lines of each of its movements, and of no others."""
    by_end = {(g.get("movement"), g.get("end")): g.get("line") or [] for g in drawn}
    lines = []
    for g in preset:
        points = [[round(float(x), 4), round(float(y), 4)] for x, y in by_end.get((g["movement"], g["end"]), [])]
        if len(points) < 2:
            raise HTTPException(status_code=400, detail=f"Movement {g['movement']} needs both of its lines")
        if not all(0 <= v <= 1 for p in points for v in p):
            raise HTTPException(status_code=400, detail=f"The lines of {g['movement']} must be inside the video frame")
        lines.append({**g, "line": points})
    return lines


def _serve_mp4_with_range(video_path: Path, request: Request) -> Response:
    """Streams MP4 with full RFC 7233 HTTP 206 Partial Content byte-range support for smooth seeking & speed control."""
    file_size = video_path.stat().st_size
    range_header = request.headers.get("range")

    common_headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "public, max-age=3600",
    }

    if not range_header:
        return FileResponse(
            str(video_path),
            media_type="video/mp4",
            headers=common_headers,
        )

    m = re.match(r"bytes=(\d+)-(\d*)", range_header.strip())
    if not m:
        return FileResponse(str(video_path), media_type="video/mp4", headers=common_headers)

    start = int(m.group(1))
    end = int(m.group(2)) if m.group(2) else file_size - 1
    if start >= file_size:
        raise HTTPException(status_code=416, detail="Requested range not satisfiable")
    end = min(end, file_size - 1)
    chunk_len = (end - start) + 1

    def _iter_file(offset: int, length: int, chunk_size: int = 256 * 1024) -> Iterator[bytes]:
        with open(video_path, "rb") as fp:
            fp.seek(offset)
            remaining = length
            while remaining > 0:
                data = fp.read(min(chunk_size, remaining))
                if not data:
                    break
                remaining -= len(data)
                yield data

    headers = {
        **common_headers,
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Content-Length": str(chunk_len),
    }
    return StreamingResponse(_iter_file(start, chunk_len), status_code=206, media_type="video/mp4", headers=headers)


AT_ONCE = ("video_speed", "video_skip")


def at_once(st: Any, data: Dict[str, Any]) -> bool:
    """Clicks that must not wait for the current round of counting. Returns whether it was one."""
    if data.get("action") == "video_speed" and data.get("speed") is not None:
        st.set_speed_value(float(data["speed"]))
        return True
    if data.get("action") == "video_skip":
        st.skip_ahead(float(data.get("to") or 0), float(data.get("seconds") or 0))
        return True
    return False


def create_app(hub: PipelineHub) -> FastAPI:
    app = FastAPI(
        title="RunPod GPU 6-Category Vehicle Counter API",
        version="3.0.0",
        description="Frontend-driven GPU vehicle counting, zero-delay WebSocket live video, auto yellow line detection, and History replay API.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def find_job(no: int) -> Dict[str, Any]:
        job = next((j for j in hub.jobs if j["no"] == no), None)
        if job is None:
            raise HTTPException(status_code=404, detail=f"Video {no} not found")
        return job

    def find_stream(no: int):
        st = next((s for s in hub.streams if s.job["no"] == no), None)
        if st is None:
            raise HTTPException(status_code=404, detail=f"Stream {no} not found")
        return st

    @app.get("/api/presets")
    def api_presets(dataset: str = Query("")) -> Dict[str, Any]:
        """Returns C5-C11/S6 & Day 4 survey presets (ordered by active SURVEY_DATASET on this Pod)."""
        return get_presets_payload(dataset=dataset or hub.settings.survey_dataset)

    @app.get("/api/health")
    def api_health() -> Dict[str, Any]:
        return {
            "ok": hub.phase != "failed",
            "phase": hub.phase,
            "model_ready": hub.pool is not None,
            "finished_all": hub.finished_all,
            "error": hub.error,
            "uptime_s": round(time.time() - hub.started_at, 1),
            "num_gpus": hub.num_gpus,
            "deploy_sha": os.environ.get("DEPLOY_SHA", ""),
        }

    @app.get("/api/status")
    def api_status() -> Dict[str, Any]:
        settings = hub.settings
        _, _, _, dir_label, dir_short = settings.direction_Info()
        streams = list(hub.streams)
        totals = {d: Counter() for d in DIRECTIONS}
        vids = []
        for s in streams:
            snap = s.public_snapshot()
            for d in DIRECTIONS:
                totals[d].update(snap["counts_" + d])
            vids.append(snap)

        vm = psutil.virtual_memory()
        ingest_list = sorted(hub.ingest_tasks.values(), key=lambda t: t["created_at"], reverse=True)[:8]
        return {
            "phase": hub.phase,
            "deploy_sha": os.environ.get("DEPLOY_SHA", ""),
            "model_ready": hub.pool is not None,
            "error": hub.error,
            "finished_all": hub.finished_all,
            "started_at": hub.started_at,
            "finished_at": hub.finished_at,
            "uptime_s": round((hub.finished_at or time.time()) - hub.started_at, 1),
            "fps": round(float(hub.fps), 1),
            "max_parallel": hub.max_parallel,
            "effective_parallel": hub.effective_parallel,
            "auto_governor": hub.auto_governor,
            "governor_note": hub.governor_note,
            "needs_pin": bool(settings.dashboard_pin or settings.api_auth_token),
            "cpu_pct": round(psutil.cpu_percent(interval=None)),
            "vcpus": hub.vcpus,
            "ram_used_gb": round((vm.total - vm.available) / 1e9, 1),
            "ram_total_gb": round(vm.total / 1e9, 1),
            "disk_free_gb": round(free_disk_gb(settings.work_dir), 1),
            "disk_total_gb": round(shutil.disk_usage(str(settings.work_dir)).total / (1024 ** 3), 1),
            "gpus": query_gpu_stats(hub.num_gpus),
            "ui_title": settings.ui_title,
            "ui_subtitle": settings.ui_subtitle,
            "interval_min": settings.interval_min,
            "show_co2": settings.show_co2,
            "show_track_id": settings.show_track_id,
            "verify_van_freight": bool(hub.verifier and hub.verifier.enabled),
            "hud_order": settings.hud_order,
            "columns": COLUMNS,
            "colors": settings.vehicle_hex,
            "labels": settings.display_label,
            "dir_labels": dir_label,
            "dir_short": dir_short,
            "totals_in": dict(totals["in"]),
            "totals_out": dict(totals["out"]),
            "n_running": sum(1 for v in vids if v["state"] == "running"),
            "n_queued": sum(1 for v in vids if v["state"] in ("queued", "throttled")),
            "n_done": sum(1 for v in vids if v["state"] == "done"),
            "n_failed": sum(1 for v in vids if v["state"] == "failed"),
            "videos": vids,
            "ingest_tasks": ingest_list,
            "history_count": len(hub.history.list_entries()),
            "output_files": sorted([p.name for p in settings.work_dir.iterdir() if p.is_file()]),
        }

    # ==================== Dynamic Video URL Addition & Per-Video Mode ====================

    @app.post("/api/videos/seed-dataset")
    async def api_seed_dataset(req: Request) -> Dict[str, Any]:
        body = await req.json() if req.headers.get("content-type", "").startswith("application/json") else {}
        _verify_mutation_auth(hub, req, body)
        ds = str(body.get("dataset") or hub.settings.survey_dataset or "day4").strip().lower()
        auto_start = bool(body.get("auto_start", hub.settings.auto_start))
        return hub.seed_dataset_if_empty(dataset=ds, auto_start=auto_start)

    @app.post("/api/videos/add")
    async def api_add_videos(req: Request) -> Dict[str, Any]:
        body = await req.json()
        _verify_mutation_auth(hub, req, body)
        try:
            start_min = float(body["start_min"]) if body.get("start_min") not in (None, "") else 0.0
            end_raw = body.get("end_min")
            end_min = None if end_raw in (None, "", "full", "none") else float(end_raw)
            task = hub.enqueue_video_urls(
                raw_urls=body.get("urls", ""),
                count_mode=str(body.get("count_mode", "both")).lower(),
                inbound=str(body.get("inbound", hub.settings.default_inbound)).lower(),
                start_min=start_min,
                end_min=end_min,
                auto_start=bool(body.get("auto_start", False)),
                items=body.get("items"),
            )
            return {"ok": True, "task": task}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/videos/{no}/config")
    async def api_update_video_config(no: int, req: Request) -> Dict[str, Any]:
        st = find_stream(no)
        body = await req.json()
        _verify_mutation_auth(hub, req, body)

        changed = False
        if "count_mode" in body:
            cm = str(body["count_mode"]).lower()
            if cm not in ("both", "inbound", "outbound"):
                raise HTTPException(status_code=400, detail="count_mode must be 'both', 'inbound', or 'outbound'")
            if st.job.get("count_mode") != cm:
                st.job["count_mode"] = cm
                changed = True
                LOG.info("CONFIG", f"Video {no} counting direction mode changed to: {cm.upper()}")

        if "start_min" in body and body["start_min"] not in (None, ""):
            st.start_min = max(0.0, float(body["start_min"]))
            st.job["start_min"] = st.start_min
            changed = True

        if "end_min" in body:
            er = body["end_min"]
            st.end_min = None if er in (None, "", "full", "none") else float(er)
            st.job["end_min"] = st.end_min
            changed = True

        if changed:
            if st.state == "waiting" and st.cap is None:
                st.render_initial_preview()
            elif body.get("restart", False):
                hub.control_q.put({"action": "video_reset", "no": no, "auto_start": body.get("auto_start")})

        return {"ok": True, "video": st.public_snapshot()}

    @app.delete("/api/videos/{no}")
    async def api_delete_video(no: int, req: Request) -> Dict[str, Any]:
        _verify_mutation_auth(hub, req)
        if not hub.remove_video(no):
            raise HTTPException(status_code=404, detail=f"Video {no} not found")
        return {"ok": True}

    # ==================== Zero-Delay Live WebSocket Stream + HTTP Fallback ====================

    @app.websocket("/api/ws/video/{no}")
    async def ws_live_video(websocket: WebSocket, no: int) -> None:
        await websocket.accept()
        st = next((s for s in hub.streams if s.job["no"] == no), None)
        if st is None:
            await websocket.close(code=1008)
            return

        feed = ViewerFeed()

        async def _recv_controls() -> None:
            try:
                while True:
                    msg = await websocket.receive_text()
                    data = json.loads(msg)
                    act = data.get("action")
                    feed.message(data)
                    if at_once(st, data):
                        continue
                    if act in ("video_start", "video_resume", "video_reset", "video_pause", "video_stop", "video_speed"):
                        hub.control_q.put({**data, "no": no})
            except Exception:
                return

        ctrl_task = asyncio.create_task(_recv_controls())
        cursor_ver = -1
        quiet_since = 0.0
        try:
            while True:
                paced = st.state == "running" and bool(st.speed)
                if feed.on_screen:
                    st.seen_at = time.time()
                if cursor_ver >= 0 and st.frame_ver < cursor_ver:
                    cursor_ver = -1
                # Never wait in a helper thread: with all cards open, the idle ones would keep the threads from the playing ones
                frame = st.next_frame(cursor_ver, paced and cursor_ver >= 0) if feed.may_send(paced) else None
                if frame is not None:
                    cursor_ver, quiet_since = frame[0], time.time()
                    size = feed.sending(cursor_ver)
                    await websocket.send_bytes(await asyncio.to_thread(st.ws_packet, frame, *size))
                elif time.time() - quiet_since >= (0.8 if feed.on_screen else 3.0):
                    quiet_since = time.time()
                    # Send lightweight state heartbeat even while paused/waiting
                    snap = st.public_snapshot()
                    hdr = {
                        "ver": cursor_ver,
                        "no": no,
                        "state": snap["state"],
                        "speed": snap["speed"],
                        "rate": snap["rate"],
                        "pct": snap["pct"],
                        "clock": snap["clock"],
                        "count_mode": snap["count_mode"],
                        "can_resume": snap.get("can_resume", False),
                        "last_error": snap.get("last_error"),
                        "counts_in": snap["counts_in"],
                        "counts_out": snap["counts_out"],
                        "recent_event": snap["recent_event"],
                        "heartbeat": True,
                    }
                    hdr_b = json.dumps(hdr).encode("utf-8")
                    await websocket.send_bytes(struct.pack(">I", len(hdr_b)) + hdr_b)
                else:
                    await asyncio.sleep(0.25 if not feed.on_screen else 0.015 if st.state == "running" else 0.1)
        except WebSocketDisconnect:
            pass
        except Exception:
            pass
        finally:
            ctrl_task.cancel()

    @app.get("/api/live-packet/{no}")
    def api_live_packet(no: int) -> Dict[str, Any]:
        """Synchronized single-request JSON+Base64 frame packet fallback when WebSockets are blocked."""
        st = find_stream(no)
        snap = st.public_snapshot()
        jpg = st.still()
        return {
            "ver": snap["frame_ver"],
            "no": no,
            "state": snap["state"],
            "speed": snap["speed"],
            "rate": snap["rate"],
            "pct": snap["pct"],
            "video_sec": round(st._progress_pct_and_sec()[1], 3),
            "clock": snap["clock"],
            "count_mode": snap["count_mode"],
            "can_resume": snap.get("can_resume", False),
            "last_error": snap.get("last_error"),
            "counts_in": snap["counts_in"],
            "counts_out": snap["counts_out"],
            "od_counts": snap["od_counts"],
            "od_movement_counts": snap["od_movement_counts"],
            "gates_count": len(snap.get("gates") or []),
            "recent_event": snap["recent_event"],
            "frame_b64": base64.b64encode(jpg).decode("ascii") if jpg else None,
        }

    # ==================== Yellow Counting Line Boundary Editor & Auto-Detect ====================

    @app.get("/api/line/{no}")
    def api_get_line(no: int) -> Dict[str, Any]:
        j = find_job(no)
        auto = j.get("auto_line")
        return {
            "line": j["line"],
            "inbound": j["inbound"],
            "count_mode": j.get("count_mode", "both"),
            "lines": clean_lines(j.get("lines")),
            "default_lines": clean_lines((detect_default_line_for_camera(j["name"]) or {}).get("lines")),
            "source": j.get("line_source", ""),
            "auto": auto,
            "auto_inbound": fit_inbound(auto, hub.settings.default_inbound, j["width"], j["height"]) if auto else None,
        }

    @app.post("/api/line/{no}/autodetect")
    async def api_autodetect_line(no: int, req: Request) -> Dict[str, Any]:
        j = find_job(no)
        st = find_stream(no)
        _verify_mutation_auth(hub, req)
        if hub.pool is None:
            raise HTTPException(status_code=503, detail="YOLO26n model is still loading")
        if not st.is_source_ready():
            await asyncio.to_thread(hub.materialize_stream_source, st)
        tracks = await asyncio.to_thread(moving_tracks, j["path"], hub.pool, hub.settings)
        auto = suggest_line(tracks, j["width"], j["height"])
        if not auto:
            raise HTTPException(status_code=422, detail="Too few moving vehicles in sample to auto-detect line; place points manually.")
        auto_in = fit_inbound(auto, j.get("inbound", hub.settings.default_inbound), j["width"], j["height"])
        j["auto_line"] = auto
        return {"ok": True, "line": auto, "inbound": auto_in}

    @app.get("/api/clean/{no}.jpg")
    def api_clean(no: int) -> Response:
        j = find_job(no)
        st = find_stream(no)
        if not st.is_source_ready():
            for cand_p in (st._clean_thumb_path(), st._clean_cam_thumb_path()):
                if cand_p is not None and cand_p.is_file():
                    return Response(content=cand_p.read_bytes(), media_type="image/jpeg")
            hub.materialize_stream_source(st)
        s_min = float(j.get("start_min") or 0.0)
        cap = cv2.VideoCapture(j["path"])
        cap.set(cv2.CAP_PROP_POS_MSEC, max(1000.0, s_min * 60000.0))
        ok, f = cap.read()
        if not ok:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, f = cap.read()
        cap.release()
        if not ok:
            for cand_p in (st._clean_thumb_path(), st._clean_cam_thumb_path()):
                if cand_p is not None and cand_p.is_file():
                    return Response(content=cand_p.read_bytes(), media_type="image/jpeg")
            raise HTTPException(status_code=404, detail="Clean reference frame not ready")
        f = cv2.resize(f, (1280, int(1280 * f.shape[0] / f.shape[1])))
        return Response(content=cv2.imencode(".jpg", f)[1].tobytes(), media_type="image/jpeg")

    @app.post("/api/line/{no}")
    async def api_set_line(no: int, req: Request) -> Dict[str, Any]:
        j = find_job(no)
        st = find_stream(no)
        body = await req.json()
        _verify_mutation_auth(hub, req, body)
        try:
            lines = clean_lines(body.get("lines"))
            if body.get("lines") and not lines:
                raise ValueError("Place at least 2 points for both the inbound and the outbound line")
            line = lines["in"] if lines else [[round(float(x), 4), round(float(y), 4)] for x, y in body["line"]]
            for part in lines.values() if lines else (line,):
                if not 2 <= len(part) <= 20 or not all(0 <= v <= 1 for p in part for v in p):
                    raise ValueError("Place between 2 and 20 points inside the video frame")
                if any(np.hypot(b[0] - a[0], b[1] - a[1]) < 0.004 for a, b in zip(part, part[1:])):
                    raise ValueError("Two anchor points overlap")
            inbound = fit_inbound(
                line,
                str(body.get("inbound", j.get("inbound", "left"))).lower(),
                j["width"],
                j["height"],
            )
            count_mode = str(body.get("count_mode", j.get("count_mode", "both"))).lower()
            if count_mode not in ("both", "inbound", "outbound"):
                count_mode = "both"
            new = {"line": line, "lines": lines, "inbound": inbound, "count_mode": count_mode}
            line_geometry(new, j["width"], j["height"])
            two_line_geometry(new, j["width"], j["height"])
        except (KeyError, TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Line not saved: {exc}")

        j.update(new, line_source="manually positioned in Next.js UI")
        lines_file = hub.settings.work_dir / "lines.json"
        saved = json.loads(lines_file.read_text(encoding="utf-8")) if lines_file.is_file() else {}
        saved[j["name"]] = new
        lines_file.write_text(json.dumps(saved, indent=2), encoding="utf-8")
        LOG.ok("LINE", f"Video {no} counting line updated: mode={count_mode.upper()} inbound={inbound} pts={lines or line}")

        if st.state == "waiting" and st.cap is None and not body.get("auto_start"):
            st.render_initial_preview()
        else:
            hub.control_q.put({"action": "set_line", "no": no, "auto_start": body.get("auto_start")})
        return {"ok": True}

    # ==================== Gate Editor: One Gate per Road, or Two Lines per Movement at a Junction ====================

    def preset_gates(j: Dict[str, Any]) -> List[Dict[str, Any]]:
        return detect_default_gates_for_camera(j["name"]) or detect_default_gates_for_camera(j.get("url", ""))

    @app.get("/api/gates/{no}")
    def api_get_gates(no: int) -> Dict[str, Any]:
        j = find_job(no)
        pcode = (j.get("place_code") or "C5").upper()
        spec = PLACE_OD_SPECS.get(pcode, PLACE_OD_SPECS["C5"])
        default_gates = preset_gates(j)
        available_places = [
            {
                "place_code": code,
                "place_name": PLACE_BY_CODE[code]["name"] if code in PLACE_BY_CODE else code,
                "arms": s["arms"],
                "arm_labels": s["arm_labels"],
                "arm_zones": s.get("arm_zones", {}),
                "entry_only_arms": s.get("entry_only_arms", []),
                "exit_only_arms": s.get("exit_only_arms", []),
                "od_movements": s["od_movements"],
            }
            for code, s in PLACE_OD_SPECS.items()
        ]
        return {
            "place_code": pcode,
            "place_name": j.get("place_name", ""),
            "arms": spec["arms"],
            "arm_labels": spec["arm_labels"],
            "arm_zones": spec.get("arm_zones", {}),
            "entry_only_arms": spec.get("entry_only_arms", []),
            "exit_only_arms": spec.get("exit_only_arms", []),
            "od_movements": spec["od_movements"],
            "movement_colors": MOVEMENT_COLORS,
            "gates": j.get("gates") or [],
            "default_gates": default_gates,
            "available_places": available_places,
        }

    @app.post("/api/gates/{no}")
    async def api_set_gates(no: int, req: Request) -> Dict[str, Any]:
        j = find_job(no)
        st = find_stream(no)
        body = await req.json()
        _verify_mutation_auth(hub, req, body)
        raw_gates = body.get("gates") or []
        preset = preset_gates(j)
        by_movement = has_movement_lines(preset)
        clean_gates = _movement_lines(raw_gates, preset) if by_movement else []
        for g in raw_gates if not by_movement else []:
            arm = str(g.get("arm", "")).upper().strip()
            line = g.get("line") or []
            if not arm or len(line) < 2:
                continue
            pts = [[round(float(x), 4), round(float(y), 4)] for x, y in line]
            if not all(0 <= v <= 1 for p in pts for v in p):
                raise HTTPException(status_code=400, detail=f"Gate {arm} coordinates must be inside the video frame")
            clean_gates.append(
                {
                    "arm": arm,
                    "line": pts,
                    "label": str(g.get("label", "")),
                }
            )
        if clean_gates and len(clean_gates) < 2:
            raise HTTPException(status_code=400, detail="Place at least 2 Arm Gates (e.g. A, B, C, D, E) for O-D tracking, or clear all gates.")

        j["gates"] = clean_gates
        if body.get("place_code") and not by_movement:
            new_pcode = str(body["place_code"]).upper().strip()
            if new_pcode in PLACE_OD_SPECS:
                j["place_code"] = new_pcode
                if new_pcode in PLACE_BY_CODE:
                    j["place_name"] = PLACE_BY_CODE[new_pcode]["name"]
        gates_file = hub.settings.work_dir / "gates.json"
        saved = json.loads(gates_file.read_text(encoding="utf-8")) if gates_file.is_file() else {}
        saved[j["name"]] = {"place_code": j.get("place_code", "C5"), "gates": clean_gates}
        gates_file.write_text(json.dumps(saved, indent=2), encoding="utf-8")
        what = [f"{g['movement']} {g['end']}" if by_movement else g["arm"] for g in clean_gates]
        LOG.ok("GATES", f"Video {no} ({j.get('place_code')}) saved {len(clean_gates)} {'line' if by_movement else 'Arm Gate'}(s): {what}")

        if st.state == "waiting" and st.cap is None and not body.get("auto_start"):
            st.render_initial_preview()
        else:
            hub.control_q.put({"action": "video_reset", "no": no, "auto_start": body.get("auto_start")})
        return {"ok": True, "gates": clean_gates}

    @app.delete("/api/gates/{no}")
    async def api_clear_gates(no: int, req: Request) -> Dict[str, Any]:
        j = find_job(no)
        st = find_stream(no)
        _verify_mutation_auth(hub, req)
        preset = preset_gates(j)
        gates_file = hub.settings.work_dir / "gates.json"
        saved = json.loads(gates_file.read_text(encoding="utf-8")) if gates_file.is_file() else {}
        if has_movement_lines(preset):  # a junction video always counts its movements: back to the lines of its view
            j["gates"] = preset
            saved.pop(j["name"], None)
        else:
            j["gates"] = saved[j["name"]] = []
        gates_file.write_text(json.dumps(saved, indent=2), encoding="utf-8")
        if st.state == "waiting" and st.cap is None:
            st.render_initial_preview()
        else:
            hub.control_q.put({"action": "video_reset", "no": no, "auto_start": False})
        return {"ok": True}

    # ==================== Persistent History & Replay APIs ====================

    @app.get("/api/history")
    def api_list_history() -> Dict[str, Any]:
        return {"items": hub.history.list_entries()}

    @app.get("/api/history/{history_id}")
    def api_get_history_item(history_id: str) -> Dict[str, Any]:
        entry = hub.history.get_entry(history_id, include_events=True)
        if entry is None:
            raise HTTPException(status_code=404, detail="History record not found")
        return entry

    @app.delete("/api/history/{history_id}")
    async def api_delete_history_item(history_id: str, req: Request) -> Dict[str, Any]:
        _verify_mutation_auth(hub, req)
        if not hub.history.delete_entry(history_id):
            raise HTTPException(status_code=404, detail="History record not found")
        return {"ok": True, "deleted": history_id}

    @app.get("/api/history/{history_id}/thumb.jpg")
    def api_history_thumb(history_id: str) -> Response:
        p = hub.history.get_file_path(history_id, "thumb.jpg")
        if p is None:
            raise HTTPException(status_code=404, detail="Thumbnail not found")
        return FileResponse(str(p), media_type="image/jpeg")

    @app.get("/api/history/{history_id}/video.mp4")
    def api_history_video(history_id: str, request: Request) -> Response:
        p = hub.history.get_file_path(history_id, "video.mp4")
        if p is None:
            raise HTTPException(status_code=404, detail="Recorded video not found for this history item")
        return _serve_mp4_with_range(p, request)

    @app.get("/api/history/{history_id}/download/{filename}")
    def api_history_download(history_id: str, filename: str) -> FileResponse:
        p = hub.history.get_file_path(history_id, filename)
        if p is None:
            raise HTTPException(status_code=404, detail="File not found in history record")
        entry = hub.history.get_entry(history_id, include_events=False) or {}
        stem = resolve_footage_stem(
            str(entry.get("footage") or entry.get("name") or ""),
            str(entry.get("source_url") or ""),
            fallback=history_id,
        )
        name_map = {
            "counts.csv": f"{stem}.csv",
            "counts.txt": f"{stem}.txt",
            "events.csv": f"{stem}_events.csv",
            "od_counts.csv": f"{stem}_od_counts.csv",
            "video.mp4": f"{stem}.mp4",
        }
        return FileResponse(str(p), filename=name_map.get(p.name, f"{stem}_{p.name}"))

    # ==================== Logs, Control, UI Customization & Exports ====================

    @app.get("/api/logs")
    def api_logs(since: int = Query(0, ge=0), limit: int = Query(500, ge=1, le=5000)) -> Dict[str, Any]:
        res = LOG.get_since(since_seq=since, limit=limit)
        return {
            **res,
            "phase": hub.phase,
            "finished_all": hub.finished_all,
            "error": hub.error,
        }

    @app.get("/api/logs/raw", response_class=PlainTextResponse)
    def api_logs_raw() -> str:
        log_path = LOG.log_file_path()
        if log_path and log_path.is_file():
            return log_path.read_text(encoding="utf-8", errors="replace")
        res = LOG.get_since(0, limit=20000)
        return "\n".join(e["formatted"] for e in res["entries"])

    @app.get("/api/logs/stream")
    async def api_logs_stream(request: Request, since: int = Query(0, ge=0)) -> StreamingResponse:
        async def event_generator():
            cursor = since
            while True:
                if await request.is_disconnected():
                    break
                batch = await asyncio.to_thread(LOG.wait_for_new, cursor, 4.0)
                if batch:
                    for entry in batch:
                        cursor = entry["seq"]
                        yield f"data: {json.dumps(entry)}\n\n"
                else:
                    yield f": heartbeat phase={hub.phase}\n\n"
                if hub.finished_all and not LOG.get_since(cursor, 1)["entries"]:
                    done_evt = {"event": "done", "phase": hub.phase, "error": hub.error}
                    yield f"event: done\ndata: {json.dumps(done_evt)}\n\n"
                    break

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @app.get("/api/ui-config")
    def api_get_ui_config() -> Dict[str, Any]:
        s = hub.settings
        _, _, _, dir_label, dir_short = s.direction_Info()
        return {
            "ui_title": s.ui_title,
            "ui_subtitle": s.ui_subtitle,
            "colors": s.vehicle_hex,
            "labels": s.display_label,
            "hud_order": s.hud_order,
            "show_co2": s.show_co2,
            "show_track_id": s.show_track_id,
            "custom_inbound_label": s.custom_inbound_label or dir_label["in"],
            "custom_outbound_label": s.custom_outbound_label or dir_label["out"],
            "custom_inbound_short": s.custom_inbound_short or dir_short["in"],
            "custom_outbound_short": s.custom_outbound_short or dir_short["out"],
        }

    @app.post("/api/ui-config")
    async def api_set_ui_config(req: Request) -> Dict[str, Any]:
        body = await req.json()
        _verify_mutation_auth(hub, req, body)
        apply_ui_overrides(hub.settings, body)
        ui_cfg_path = hub.settings.work_dir / "ui_config.json"
        persisted = api_get_ui_config()
        ui_cfg_path.write_text(json.dumps(persisted, indent=2), encoding="utf-8")
        LOG.info("UI_CONFIG", "Updated runtime HUD & dashboard visual customization settings.")
        return {"ok": True, "config": persisted}

    @app.get("/api/frame/{no}.jpg")
    def api_frame(no: int) -> Response:
        for s in hub.streams:
            if s.job["no"] == no:
                jpg = s.still()
                if jpg:
                    return Response(content=jpg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
        raise HTTPException(status_code=404, detail="Annotated frame not ready")

    @app.post("/api/control")
    async def api_control(req: Request) -> Dict[str, Any]:
        body = await req.json()
        _verify_mutation_auth(hub, req, body)
        if body.get("action") not in AT_ONCE or not at_once(find_stream(int(body.get("no", 0))), body):
            hub.control_q.put(body)
        return {"ok": True}

    @app.post("/api/session/finish")
    async def api_finish_session(req: Request) -> Dict[str, Any]:
        body = await req.json() if req.headers.get("content-type", "").startswith("application/json") else {}
        _verify_mutation_auth(hub, req, body)
        hub.control_q.put({"action": "finish_session"})
        return {"ok": True, "message": "Session finish signaled — finalizing outputs & notifying CI/CD."}

    @app.get("/api/results")
    def api_results() -> Dict[str, Any]:
        return {
            "phase": hub.phase,
            "finished_all": hub.finished_all,
            "error": hub.error,
            "report": hub.final_report,
            "history": hub.history.list_entries(),
        }

    # ==================== Corridor Sheets (THRIVE data entry layout) ====================

    @app.get("/api/corridor")
    def api_corridor() -> Dict[str, Any]:
        sheets = build_sheets(hub.streams)
        for sheet in sheets:
            for f in sheet["files"]:
                del f["text"]
        corridors = [
            {"place_code": code, "files": [{k: b[k] for k in ("day_type", "date", "name")} for b in workbooks(hub.streams, code)]}
            for code in corridor_codes(hub.streams)
        ]
        return {"sheets": sheets, "corridors": corridors}

    @app.get("/api/corridor.zip")
    def api_corridor_zip() -> Response:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for sheet in build_sheets(hub.streams):
                for f in sheet["files"]:
                    zf.writestr(f"Corridor/{sheet['day_type']}/{f['name']}", f["text"])
        return Response(
            content=buf.getvalue(),
            media_type="application/zip",
            headers={"Content-Disposition": "attachment; filename=corridor_sheets.zip"},
        )

    @app.get("/api/corridor/{filename}")
    def api_corridor_csv(filename: str) -> Response:
        for sheet in build_sheets(hub.streams):
            for f in sheet["files"]:
                if f["name"] == filename:
                    return Response(
                        content=f["text"],
                        media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
                    )
        raise HTTPException(status_code=404, detail="No corridor sheet with this name")

    @app.get("/api/sheets/{place_code}/{kind}.csv")
    def api_place_sheet(place_code: str, kind: str, day: str = "") -> Response:
        """The THRIVE weekday or weekend file of a corridor, junction or cordon point: of this day, or of the newest one of that
        kind."""
        code = place_code.strip().upper()
        if code in corridor_codes(hub.streams):
            books = workbooks(hub.streams, code)
        else:
            books = [s for j in build_junctions(hub.streams, place_kind(code)) if j["place_code"] == code for s in j["sheets"]]
        books = [b for b in books if b["day_type"].lower() == kind.lower()]
        if not books:
            raise HTTPException(status_code=404, detail="No sheet for this place")
        book = next((b for b in books if day and b["date"] == day), books[-1])
        return Response(
            content=book["text"],
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{book["name"]}"'},
        )

    # ==================== Junction and Cordon Movements (THRIVE data entry layout) ====================

    def movements_without_files(kind: str) -> List[Dict[str, Any]]:
        places = build_junctions(hub.streams, kind)
        for place in places:
            for sheet in place["sheets"]:
                del sheet["text"]
        return places

    @app.get("/api/junctions")
    def api_junctions() -> Dict[str, Any]:
        return {"junctions": movements_without_files("junction")}

    @app.get("/api/cordons")
    def api_cordons() -> Dict[str, Any]:
        return {"cordons": movements_without_files("cordon")}

    @app.get("/api/junctions/{filename}")
    @app.get("/api/cordons/{filename}")
    def api_junction_csv(filename: str) -> Response:
        for junction in build_junctions(hub.streams) + build_junctions(hub.streams, "cordon"):
            for sheet in junction["sheets"]:
                if sheet["name"] == filename:
                    return Response(
                        content=sheet["text"],
                        media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
                    )
        raise HTTPException(status_code=404, detail="No sheet with this name")

    @app.get("/api/download_all.zip")
    def api_zip(
        include_previews: bool = Query(False),
        include_review: bool = Query(False),
    ) -> StreamingResponse:
        work = hub.settings.work_dir
        patterns = [
            "counts_*.csv",
            "counts_*.txt",
            "events_*.csv",
            "od_counts_*.csv",
            "survey_summary.csv",
            "final_report.json",
            "process.log",
            "lines.json",
            "gates.json",
            "ui_config.json",
            "workspace_state.json",
        ]
        if include_previews:
            patterns.append("preview_*.mp4")
        if include_review:
            patterns.append("review_van_freight.zip")

        buf = io.BytesIO()
        seen = set()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for pat in patterns:
                for p in sorted(work.glob(pat)):
                    if p.is_file() and p.name not in seen:
                        seen.add(p.name)
                        zf.write(p, arcname=p.name)
            # Include per-footage named CSV folder (e.g. csv/C2_Lens2_2026-12-17_14-00_to_15-00.csv)
            named_csv_seen = set()
            csv_root = work / "csv"
            if csv_root.is_dir():
                for cp_named in sorted(csv_root.glob("*.csv")):
                    if cp_named.is_file():
                        arc = f"csv/{cp_named.name}"
                        named_csv_seen.add(arc)
                        zf.write(cp_named, arcname=arc)
            for h_item in hub.history.list_entries():
                hid = str(h_item.get("id") or "")
                h_csv = hub.history.get_file_path(hid, "counts.csv") if hid else None
                if h_csv is not None and h_csv.is_file():
                    h_stem = resolve_footage_stem(
                        str(h_item.get("footage") or h_item.get("name") or ""),
                        str(h_item.get("source_url") or ""),
                        fallback=hid,
                    )
                    arc = f"csv/{h_stem}.csv"
                    if arc not in named_csv_seen:
                        named_csv_seen.add(arc)
                        zf.write(h_csv, arcname=arc)
            # Also include all saved History CSVs & metadata + mid-run checkpoints!
            hist_root = work / "history"
            if hist_root.is_dir():
                for hp in sorted(hist_root.rglob("*")):
                    if hp.is_file():
                        if not include_previews and hp.suffix.lower() == ".mp4":
                            continue
                        rel = f"history/{hp.relative_to(hist_root).as_posix()}"
                        zf.write(hp, arcname=rel)
            ckpt_root = work / "checkpoints"
            if ckpt_root.is_dir():
                for cp in sorted(ckpt_root.glob("ckpt_*.json")):
                    if cp.is_file():
                        zf.write(cp, arcname=f"checkpoints/{cp.name}")
            frames_root = work / "frames"
            if frames_root.is_dir():
                for fp_img in sorted(frames_root.glob("frame_v*.jpg")):
                    if fp_img.is_file():
                        zf.write(fp_img, arcname=f"frames/{fp_img.name}")
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/zip",
            headers={"Content-Disposition": "attachment; filename=vehicle_counts_results.zip"},
        )

    # ==================== Zero-Loss CI/CD History & Config Backup / Restore ====================

    def _validate_restore_rel_path(work_root: Path, rel_path: str) -> Path:
        norm = rel_path.strip().replace("\\", "/").lstrip("/")
        if not norm or ".." in norm.split("/"):
            raise HTTPException(status_code=400, detail="Invalid restore relative path")
        parts = norm.split("/")
        top = parts[0]
        allowed_roots = {
            "lines.json",
            "gates.json",
            "ui_config.json",
            "workspace_state.json",
            "survey_summary.csv",
            "final_report.json",
        }
        is_allowed_root_file = len(parts) == 1 and (
            top in allowed_roots
            or (top.startswith(("counts_", "events_", "od_counts_")) and top.endswith((".csv", ".txt")))
        )
        is_allowed_subdir = (
            (top == "history" and len(parts) == 3)
            or (top == "checkpoints" and len(parts) == 2)
            or (top == "frames" and len(parts) == 2 and parts[1].endswith(".jpg"))
            or (top == "csv" and len(parts) == 2 and parts[1].endswith(".csv"))
        )
        if not (is_allowed_root_file or is_allowed_subdir):
            raise HTTPException(status_code=400, detail=f"Restore path not permitted: {norm}")
        dest = (work_root / norm).resolve()
        if work_root not in dest.parents:
            raise HTTPException(status_code=400, detail="Path escapes work_dir")
        return dest

    @app.post("/api/backup/restore-file")
    async def api_backup_restore_file(
        req: Request,
        rel_path: str = Query(...),
        append: bool = Query(False),
    ) -> Dict[str, Any]:
        _verify_mutation_auth(hub, req)
        work_root = hub.settings.work_dir.resolve()
        dest = _validate_restore_rel_path(work_root, rel_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        mode = "ab" if append else "wb"
        written = 0
        with open(dest, mode) as fp:
            async for chunk in req.stream():
                if chunk:
                    fp.write(chunk)
                    written += len(chunk)
        return {"ok": True, "rel_path": rel_path, "written": written, "total_size": dest.stat().st_size}

    @app.post("/api/backup/restore-zip")
    async def api_backup_restore_zip(req: Request) -> Dict[str, Any]:
        """Allows 1-click ZIP backup upload directly from the Next.js History UI."""
        _verify_mutation_auth(hub, req)
        work_root = hub.settings.work_dir.resolve()
        raw = await req.body()
        restored_files = 0
        try:
            with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
                for member in zf.infolist():
                    if member.is_dir():
                        continue
                    try:
                        dest = _validate_restore_rel_path(work_root, member.filename)
                    except HTTPException:
                        continue
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(member, "r") as src_fp, open(dest, "wb") as dst_fp:
                        shutil.copyfileobj(src_fp, dst_fp)
                    restored_files += 1
        except zipfile.BadZipFile:
            raise HTTPException(status_code=400, detail="Uploaded file is not a valid ZIP archive")
        _reload_restored_state()
        cnt = len(hub.history.list_entries())
        LOG.ok("RESTORE", f"Restored {restored_files} file(s) from uploaded backup ZIP ({cnt} History runs online).")
        return {"ok": True, "restored_files": restored_files, "history_count": cnt}

    def _reload_restored_state() -> None:
        ui_cfg_path = hub.settings.work_dir / "ui_config.json"
        if ui_cfg_path.is_file():
            try:
                apply_ui_overrides(hub.settings, json.loads(ui_cfg_path.read_text(encoding="utf-8")))
            except Exception:
                pass
        rep_path = hub.settings.work_dir / "final_report.json"
        if rep_path.is_file() and not hub.final_report:
            try:
                hub.final_report = json.loads(rep_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        hub.history.upgrade_csv_exports(hub.settings)
        hub.restore_workspace_from_disk()

    @app.post("/api/backup/reload-state")
    async def api_backup_reload_state(req: Request) -> Dict[str, Any]:
        _verify_mutation_auth(hub, req)
        _reload_restored_state()
        cnt = len(hub.history.list_entries())
        ws_cnt = len(hub.streams)
        LOG.ok(
            "RESTORE",
            f"Reloaded persistent state ({cnt} History run(s) & {ws_cnt} Live Workspace video(s) active).",
        )
        return {"ok": True, "history_count": cnt, "workspace_videos": ws_cnt}

    def _friendly_stream_filename(clean_name: str) -> str:
        for s in hub.streams:
            stem = resolve_footage_stem(
                str(s.job.get("name") or ""),
                str(s.job.get("url") or ""),
                fallback=f"video_{s.job['no']}",
            )
            mapping = {
                f"counts_{s.tag}.csv": f"{stem}.csv",
                f"counts_{s.tag}.txt": f"{stem}.txt",
                f"events_{s.tag}.csv": f"{stem}_events.csv",
                f"od_counts_{s.tag}.csv": f"{stem}_od_counts.csv",
                f"preview_{s.tag}.mp4": f"{stem}.mp4",
            }
            if clean_name in mapping:
                return mapping[clean_name]
        return clean_name

    @app.get("/api/download/{filename}")
    def api_download(filename: str) -> FileResponse:
        work_root = hub.settings.work_dir.resolve()
        clean_name = Path(filename).name
        target = (work_root / clean_name).resolve()
        if target.parent == work_root and target.is_file():
            return FileResponse(str(target), filename=_friendly_stream_filename(target.name))
        named_csv = (work_root / "csv" / clean_name).resolve()
        if named_csv.parent == (work_root / "csv").resolve() and named_csv.is_file():
            return FileResponse(str(named_csv), filename=named_csv.name)
        if clean_name.startswith("preview_") and clean_name.endswith(".mp4"):
            for s in hub.streams:
                if f"preview_{s.tag}.mp4" == clean_name and s.last_history_id:
                    hist_mp4 = hub.history.get_file_path(s.last_history_id, "video.mp4")
                    if hist_mp4 is not None and hist_mp4.is_file():
                        return FileResponse(str(hist_mp4), filename=_friendly_stream_filename(clean_name))
        raise HTTPException(status_code=404, detail="Output file not found")

    return app
