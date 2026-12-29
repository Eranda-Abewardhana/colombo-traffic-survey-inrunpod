"""Entrypoint for the RunPod GPU Vehicle Counter Backend + FastAPI telemetry server."""

from __future__ import annotations

import argparse
import os
import sys
import threading
import time

import uvicorn

from .config import load_settings
from .engine import PipelineHub, run_pipeline
from .log_manager import LOG
from .server import create_app


def main() -> int:
    parser = argparse.ArgumentParser(description="RunPod GPU 6-Category Vehicle Counter Backend")
    parser.add_argument("--host", default=None, help="Override FastAPI bind host (default 0.0.0.0)")
    parser.add_argument("--port", type=int, default=None, help="Override FastAPI bind port (default 8000)")
    parser.add_argument(
        "--exit-when-done",
        action="store_true",
        help="Exit after counting finishes (plus KEEP_ALIVE_MIN) — ideal for CI/CD batch execution",
    )
    args = parser.parse_args()

    settings = load_settings()
    if args.host:
        settings.host = args.host
    if args.port:
        settings.port = args.port
    if args.exit_when_done:
        settings.batch_exit_on_finish = True

    LOG.set_log_file(settings.work_dir / "process.log")
    boot_log = settings.work_dir / "bootstrap.log"
    if boot_log.is_file():
        for line in boot_log.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.strip():
                LOG.info("BOOTSTRAP", line.strip())
    LOG.info("BOOT", f"Starting RunPod Vehicle Counter Backend v2.0 on {settings.host}:{settings.port}")
    LOG.info("BOOT", f"Outputs directory: {settings.work_dir}")

    hub = PipelineHub(settings)
    app = create_app(hub)

    server_cfg = uvicorn.Config(
        app,
        host=settings.host,
        port=settings.port,
        log_level="warning",
        access_log=False,
    )
    uv_server = uvicorn.Server(server_cfg)
    server_thread = threading.Thread(target=uv_server.run, name="fastapi-uvicorn", daemon=True)
    server_thread.start()

    # Wait briefly for API socket readiness
    time.sleep(0.8)
    LOG.ok("API", f"FastAPI telemetry & HLS server online at http://{settings.host}:{settings.port}")

    # Run GPU counting pipeline on the main worker thread (clean signal handling & CUDA context affinity)
    run_pipeline(hub)

    if settings.keep_alive_min > 0:
        LOG.info(
            "KEEPALIVE",
            f"Keeping backend & Next.js live telemetry online for {settings.keep_alive_min:.1f} min before shutdown...",
        )
        deadline = time.time() + settings.keep_alive_min * 60.0
        try:
            while time.time() < deadline:
                time.sleep(2.0)
        except KeyboardInterrupt:
            LOG.info("KEEPALIVE", "Keep-alive interrupted.")

    if settings.batch_exit_on_finish:
        LOG.info("SHUTDOWN", f"Batch run finished with phase='{hub.phase}'. Shutting down API server.")
        uv_server.should_exit = True
        server_thread.join(timeout=5.0)
        return 0 if hub.phase == "completed" else 1

    LOG.info("SERVE", "Pipeline finished. API server stays online for Next.js UI inspection & downloads (Ctrl+C to exit).")
    try:
        while server_thread.is_alive():
            time.sleep(2.0)
    except KeyboardInterrupt:
        uv_server.should_exit = True
        server_thread.join(timeout=5.0)

    return 0 if hub.phase != "failed" else 1


if __name__ == "__main__":
    sys.exit(main())
