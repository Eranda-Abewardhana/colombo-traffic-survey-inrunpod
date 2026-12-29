#!/usr/bin/env python3
"""
Zero-dependency stdlib HTTP server launched at second 0 of RunPod container boot.
Streams live package installation & Next.js build logs (bootstrap.log) on port 8000
to GitHub Actions CI/CD before FastAPI/Uvicorn takes over port 8000.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--log-file", required=True)
    args = parser.parse_args()

    log_path = Path(args.log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    if not log_path.exists():
        log_path.write_text("", encoding="utf-8")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

        def _send_json(self, code: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path == "/api/health":
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "phase": "building",
                        "bootstrap_only": True,
                        "model_ready": False,
                        "deploy_sha": os.environ.get("DEPLOY_SHA", ""),
                    },
                )
                return

            if parsed.path == "/api/bootstrap-logs":
                qs = parse_qs(parsed.query)
                try:
                    offset = max(0, int(qs.get("offset", ["0"])[0]))
                except ValueError:
                    offset = 0

                data = log_path.read_bytes() if log_path.is_file() else b""
                if offset > len(data):
                    offset = 0
                chunk = data[offset:].decode("utf-8", errors="replace")
                self._send_json(
                    200,
                    {
                        "offset": len(data),
                        "chunk": chunk,
                        "phase": "building",
                    },
                )
                return

            self._send_json(200, {"status": "RunPod container building..."})

    server = ReusableThreadingHTTPServer((args.host, args.port), Handler)

    def _stop(*_a) -> None:
        threading_stop = getattr(server, "shutdown", None)
        if threading_stop:
            sys.exit(0)

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    try:
        server.serve_forever()
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
