"""Decides what one viewer of a live card gets: which picture comes next, how large it is, and when to hold back.

The page confirms every picture it has received. The time until that confirmation shows what the connection really carries,
also through proxies that would otherwise hide a slow connection behind a growing queue (= video that lags behind).
"""

from __future__ import annotations

import time
from collections import deque
from typing import Any, Deque, Dict, Optional, Tuple

LEVELS: Tuple[Tuple[int, int], ...] = ((960, 80), (960, 62), (800, 58), (640, 55), (480, 50))  # (width, JPEG quality)
IN_FLIGHT = {True: 24, False: 5}  # unconfirmed pictures: played at a chosen speed (about 1 s) / counting at full speed
FULL_SPEED_FPS = 10.0  # a video that is counted at full speed is only watched in passing
LOST_S = 6.0


class ViewerFeed:
    def __init__(self, now: Optional[float] = None) -> None:
        now = time.time() if now is None else now
        self.on_screen = True
        self.confirms = False  # a page of an older version does not confirm pictures: it is sent everything
        self.level = 1
        self.best: Optional[float] = None  # shortest time until a confirmation = the distance to the viewer
        self.sent: Deque[Tuple[int, float]] = deque()
        self.sent_at = 0.0
        self.heard_at = 0.0  # last confirmation
        self.heard: Deque[float] = deque(maxlen=60)
        self.changed_at = now
        self.climbed = False
        self.good_since = now
        self.climb_s = 8.0  # so long the connection must be good before a larger picture is tried

    def message(self, data: Dict[str, Any], now: Optional[float] = None) -> None:
        now = time.time() if now is None else now
        if data.get("action") == "show":
            self.on_screen = bool(data.get("on", True))
            self.sent.clear()
        elif data.get("action") == "ack":
            self.confirms, self.heard_at = True, now
            self.heard.append(now)
            took = None
            while self.sent and self.sent[0][0] <= int(data.get("ver", -1)):
                took = now - self.sent.popleft()[1]
            if took is not None:
                self._adapt(took, now)

    def _adapt(self, took: float, now: float) -> None:
        self.best = took if self.best is None else min(took, self.best * 1.002)
        waiting = took - self.best
        if waiting > 0.35:
            self.good_since = now
            self._smaller(now)
        elif waiting > 0.12:
            self.good_since = now
        elif now - self.good_since > self.climb_s and self.level > 0:
            self.level, self.changed_at, self.good_since, self.climbed = self.level - 1, now, now, True

    def _smaller(self, now: float) -> None:
        if now - self.changed_at > 1.0 and self.level < len(LEVELS) - 1:
            if self.climbed:  # the larger picture was too much: the next try comes later
                self.climb_s = min(3 * self.climb_s, 300.0)
            self.level, self.changed_at, self.climbed = self.level + 1, now, False

    def may_send(self, paced: bool, now: Optional[float] = None) -> bool:
        now = time.time() if now is None else now
        if not self.on_screen:
            return False
        if not paced and now - self.sent_at < 1.0 / FULL_SPEED_FPS:
            return False
        if self._full(paced, now):
            if now - max(self.sent[0][1], self.heard_at) < LOST_S:
                if paced and now - self.sent[0][1] > 1.5:
                    self.good_since = now
                    self._smaller(now)
                return False
            self.sent.clear()
        return True

    def _full(self, paced: bool, now: float) -> bool:
        """Enough is under way: about what the connection carried in the last half second."""
        if not self.confirms:  # nothing heard yet: a few pictures, and after a while everything (an older page)
            return 8 <= len(self.sent) and now - self.sent[0][1] < 2.5
        per_s = sum(now - t < 2.0 for t in self.heard) / 2.0
        return len(self.sent) >= min(IN_FLIGHT[paced], 3 + per_s * (0.5 + min(self.best or 0.3, 0.5)))

    def sending(self, ver: int, now: Optional[float] = None) -> Tuple[int, int]:
        """Notes a picture as sent and returns its (width, quality)."""
        now = time.time() if now is None else now
        self.sent.append((ver, now))
        while len(self.sent) > 60:
            self.sent.popleft()
        self.sent_at = now
        return LEVELS[self.level]
