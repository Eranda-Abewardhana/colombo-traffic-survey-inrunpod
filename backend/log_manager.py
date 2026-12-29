"""Thread-safe real-time process log broadcaster for CI/CD and Next.js UI."""

from __future__ import annotations

import os
import sys
import time
import threading
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


class LogManager:
    """Captures structured pipeline logs to stdout, disk (process.log), and memory ring-buffer for SSE/API."""

    def __init__(self, max_entries: int = 20000) -> None:
        self._lock = threading.Lock()
        self._cond = threading.Condition(self._lock)
        self._entries: deque[Dict[str, Any]] = deque(maxlen=max_entries)
        self._seq: int = 0
        self._log_file: Optional[Path] = None
        self._fp = None

    def set_log_file(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            if self._fp is not None:
                try:
                    self._fp.close()
                except Exception:
                    pass
            self._log_file = path
            self._fp = open(path, "a", encoding="utf-8", buffering=1)

    def emit(self, level: str, tag: str, message: str) -> Dict[str, Any]:
        now = time.time()
        dt = datetime.fromtimestamp(now, tz=timezone.utc)
        iso = dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        ts_short = dt.strftime("%H:%M:%S")
        lvl = level.upper()
        tg = tag.upper()

        # Preserve multi-line blocks cleanly (e.g., 15-min interval ASCII tables)
        lines = str(message).rstrip("\n").splitlines() or [""]
        formatted_lines = [f"[{ts_short}] [{lvl:<5}] [{tg:<10}] {lines[0]}"]
        indent = " " * (len(ts_short) + 23)
        for extra in lines[1:]:
            formatted_lines.append(f"{indent}{extra}")
        formatted = "\n".join(formatted_lines)

        with self._cond:
            self._seq += 1
            entry = {
                "seq": self._seq,
                "ts": round(now, 3),
                "iso": iso,
                "level": lvl,
                "tag": tg,
                "message": str(message).rstrip("\n"),
                "formatted": formatted,
            }
            self._entries.append(entry)
            if self._fp is not None:
                try:
                    self._fp.write(formatted + "\n")
                    self._fp.flush()
                except Exception:
                    pass
            self._cond.notify_all()

        try:
            sys.__stdout__.write(formatted + "\n")
            sys.__stdout__.flush()
        except Exception:
            pass
        return entry

    def info(self, tag: str, msg: str) -> None:
        self.emit("INFO", tag, msg)

    def ok(self, tag: str, msg: str) -> None:
        self.emit("OK", tag, msg)

    def warn(self, tag: str, msg: str) -> None:
        self.emit("WARN", tag, msg)

    def error(self, tag: str, msg: str) -> None:
        self.emit("ERROR", tag, msg)

    def progress(self, msg: str) -> None:
        self.emit("INFO", "PROGRESS", msg)

    def interval(self, msg: str) -> None:
        self.emit("OK", "INTERVAL", msg)

    def get_since(self, since_seq: int = 0, limit: int = 1000) -> Dict[str, Any]:
        with self._lock:
            items = [e for e in self._entries if e["seq"] > since_seq]
            if limit and len(items) > limit:
                items = items[-limit:] if since_seq == 0 else items[:limit]
            latest_seq = self._seq
        return {
            "entries": items,
            "next_seq": items[-1]["seq"] if items else since_seq,
            "latest_seq": latest_seq,
        }

    def wait_for_new(self, since_seq: int, timeout: float = 10.0) -> List[Dict[str, Any]]:
        with self._cond:
            if self._seq <= since_seq:
                self._cond.wait(timeout=timeout)
            return [e for e in self._entries if e["seq"] > since_seq]

    def log_file_path(self) -> Optional[Path]:
        return self._log_file


LOG = LogManager()
