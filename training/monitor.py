"""Small read-only website that shows the training progress. Python standard library only, so it starts at once."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

from .common import FRAMES, RESULT, ROOT, SAMPLES, STAGES, STATUS, read_json

PAGE = Path(__file__).with_name("monitor.html")
FILES = {"model.pt": "application/octet-stream", "report.md": "text/markdown; charset=utf-8",
         "evaluation.json": "application/json", "test_labels.json": "application/json", "labels.json": "application/json", "review.json": "application/json"}
# Guesses used until a step has started: (seconds to start, seconds per item, items)
GUESS = {"frames": (0, 0.25, 2500), "detect": (120, 0.35, 2500), "classify": (240, 0.06, 30000), "train": (60, 60, 80), "evaluate": (60, 0.1, 400)}
_gpu: Dict[str, Any] = {}


def watch_gpu() -> None:
    while True:
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=10).stdout.splitlines()[0].split(", ")
            _gpu.update(name=out[0], load=float(out[1]), memory_gb=float(out[2]) / 1024, memory_total_gb=float(out[3]) / 1024, temperature=float(out[4]))
        except (OSError, IndexError, ValueError, subprocess.SubprocessError):
            pass
        time.sleep(4)


def guess_seconds(key: str, stages: Dict[str, Dict[str, Any]], config: Dict[str, Any]) -> float:
    start, each, items = GUESS[key]
    if key in ("detect", "classify"):
        items = (stages.get("frames") or {}).get("total") or 2400
        if key == "classify":
            items = (stages.get("detect") or {}).get("objects") or items * 12
    elif key == "train":
        items = config.get("epochs") or items
    return start + each * items


def status() -> Dict[str, Any]:
    now = time.time()
    run = read_json(ROOT / "run.json", {"state": "installing"})
    raw = {k: read_json(STATUS / f"{k}.json") or {} for k in STAGES}
    stages: List[Dict[str, Any]] = []
    left, firm = 0.0, True
    for key, title in STAGES.items():
        s = raw[key]
        state = s.get("state", "waiting")
        if run.get("failed_stage") == key:
            state = "failed"
        elif run.get("state") == "installing":
            state = "waiting"
        eta: Optional[float] = None
        if state == "running":
            if s.get("eta_s") is not None:
                eta = max(0.0, s["eta_s"] - (now - s["updated"]))
            else:
                eta, firm = max(30.0, guess_seconds(key, raw, run.get("config") or {}) - (now - s["started"])), False
        elif state == "waiting":
            eta = guess_seconds(key, raw, run.get("config") or {})
            firm = firm and key == "evaluate"
        left += eta or 0
        stages.append({"key": key, "title": title, "state": state, "done": s.get("done", 0) + s.get("part", 0) if state != "waiting" else 0,
                       "total": s.get("total", 0), "note": s.get("note", "") if state != "waiting" else "", "eta_s": eta,
                       "seconds": ((s.get("finished") or now) - s["started"]) if state in ("running", "done") and "started" in s else None})
    samples = sorted((p.name for p in SAMPLES.glob("*.jpg")), key=lambda n: (["compare", "training", "check", "labels"].index(n.split("_")[0]), n)) if SAMPLES.is_dir() else []
    return {"now": now, "run": run, "stages": stages, "left_s": left if run.get("state") in ("running", "installing") else 0, "left_is_firm": firm,
            "history": raw["train"].get("history") or [], "dataset": read_json(ROOT / "dataset.json"), "evaluation": read_json(RESULT / "evaluation.json"),
            "samples": samples, "files": [f for f in FILES if (RESULT / f).is_file()], "gpu": _gpu}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args: Any) -> None:
        pass

    def reply(self, code: int, body: bytes, kind: str, cache: str = "no-store") -> None:
        self.send_response(code)
        for k, v in (("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", cache), ("X-Content-Type-Options", "nosniff")):
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_file(self, path: Path, kind: str) -> None:
        with open(path, "rb") as fp:
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(path.stat().st_size))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            shutil.copyfileobj(fp, self.wfile, 1 << 20)

    def do_GET(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        try:
            picture = re.fullmatch(r"/(samples|frames)/([\w.-]+\.jpg)", url.path)
            if url.path == "/":
                return self.reply(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            if url.path == "/api/status":
                return self.reply(200, json.dumps(status()).encode(), "application/json")
            if url.path == "/api/log":
                data = (ROOT / "pipeline.log").read_bytes() if (ROOT / "pipeline.log").is_file() else b""
                offset = int(re.sub(r"\D", "", parse_qs(url.query).get("offset", ["0"])[0]) or 0)
                offset = offset if offset <= len(data) else 0
                return self.reply(200, json.dumps({"offset": len(data), "text": data[offset:][-60000:].decode("utf-8", "replace")}).encode(), "application/json")
            if picture and (path := (SAMPLES if picture[1] == "samples" else FRAMES) / picture[2]).is_file():
                return self.send_file(path, "image/jpeg")
            name = url.path.removeprefix("/files/")
            if url.path.startswith("/files/") and name in FILES and (RESULT / name).is_file():
                return self.send_file(RESULT / name, FILES[name])
            self.reply(404, b"Not found", "text/plain")
        except (BrokenPipeError, ConnectionResetError):
            pass

    do_HEAD = do_GET


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--port", type=int, default=8000)
    args.add_argument("--host", default="0.0.0.0")
    a = args.parse_args()
    threading.Thread(target=watch_gpu, daemon=True).start()
    server = ThreadingHTTPServer((a.host, a.port), Handler)
    server.daemon_threads = True
    server.serve_forever()


if __name__ == "__main__":
    main()
