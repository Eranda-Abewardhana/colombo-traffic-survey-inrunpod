"""Live pictures: even at a chosen speed, never more than the connection of the viewer carries."""

import asyncio
import io
import json
import queue
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import numpy as np
import pytest

from backend.live_feed import FULL_SPEED_FPS, LEVELS, ViewerFeed

FPS = 20


def watch(feed, mbit_s, seconds, distance_s=0.08, paced=True, kbyte=(150, 100, 57, 38, 20)):
    """A viewer behind a connection of `mbit_s`. Returns (pictures per second, worst delay) of the second half."""
    now, ver, free_at = 1000.0, 0, 1000.0
    coming, got = [], []
    while now < 1000.0 + seconds:
        while coming and coming[0][0] <= now:
            at, v, sent = coming.pop(0)
            got.append((at, at - sent))
            feed.message({"action": "ack", "ver": v}, now)
        if feed.may_send(paced, now):
            ver += 1
            level = LEVELS.index(feed.sending(ver, now))
            free_at = max(free_at, now) + kbyte[level] * 8 / 1000 / mbit_s
            coming.append((free_at + distance_s, ver, now))
        now += 1 / FPS
    late = [d for at, d in got if at > 1000.0 + seconds / 2]
    return len(late) / (seconds / 2), max(late)


def test_good_connection_gets_every_picture_in_the_best_size():
    feed = ViewerFeed(1000.0)
    per_s, delay = watch(feed, 50, 40)
    assert per_s > 0.95 * FPS and delay < 0.5 and feed.level == 0


def test_slow_connection_gets_smaller_pictures_and_stays_up_to_date():
    feed = ViewerFeed(1000.0)
    per_s, delay = watch(feed, 7, 60)
    assert feed.level >= 2 and per_s > 0.8 * FPS and delay < 1.5


def test_very_slow_connection_drops_pictures_instead_of_falling_behind():
    feed = ViewerFeed(1000.0)
    per_s, delay = watch(feed, 1, 60)
    assert feed.level == len(LEVELS) - 1 and 3 < per_s < 8 and delay < 3


def test_cards_counted_at_full_speed_are_sent_sparingly():
    per_s, _ = watch(ViewerFeed(1000.0), 50, 20, paced=False)
    assert per_s <= FULL_SPEED_FPS + 0.5


def test_card_off_the_screen_gets_nothing_until_it_is_back():
    feed = ViewerFeed(1000.0)
    feed.message({"action": "show", "on": False}, 1000.0)
    assert not feed.may_send(True, 1001.0)
    feed.message({"action": "show", "on": True}, 1002.0)
    assert feed.may_send(True, 1002.0)


def test_page_of_an_older_version_still_gets_pictures():
    feed = ViewerFeed(1000.0)
    for n in range(200):
        if feed.may_send(True, 1000.0 + n / FPS):
            feed.sending(n, 1000.0 + n / FPS)
        else:
            assert n < 3 * FPS  # waits a moment for a confirmation, then sends everything


def test_lost_confirmations_do_not_stop_the_video():
    feed = ViewerFeed(1000.0)
    feed.message({"action": "ack", "ver": 0}, 1000.0)
    n = 0
    while feed.may_send(True, 1000.0):
        n += 1
        feed.sending(n, 1000.0)
    assert not feed.may_send(True, 1003.0)
    assert feed.may_send(True, 1007.0)


# ---------- the counting side ----------

pytest.importorskip("torch")
pytest.importorskip("gdown")

from collections import deque  # noqa: E402

from backend.config import Settings  # noqa: E402
from backend.engine import BATCH, Stream  # noqa: E402


def stream(speed, queued=BATCH):
    """Only the parts of a stream that hand out frames and pictures."""
    s = Stream.__new__(Stream)
    s.settings = SimpleNamespace(frame_stride=2, live_width=960, live_quality=85)
    s.fps, s.speed, s.lookahead, s.ahead = 20.0, speed, 20, deque(range(20))
    s.state, s.eof, s.late, s.rate = "running", False, False, 0.97
    s.pace_from, s.pace_speed, s.paced = None, 0.0, 0
    s.skips, s.hurry, s.hurry_to, s.done, s.next_live_t = deque(), 0, 0.0, 99, 0.0
    s.frames = queue.Queue()
    for n in range(queued):
        s.frames.put((n, None))
    s._pkt_lock, s.frame_ver, s.seen_at = threading.Lock(), 0, 0.0
    s._published, s._encoded = deque(maxlen=40), {}
    return s


class Clock:
    def __init__(self, monkeypatch):
        self.now = 1000.0
        monkeypatch.setattr("backend.engine.time.time", lambda: self.now)


@pytest.mark.parametrize("speed", [0.5, 0.75, 1, 2, 4])
def test_chosen_speed_is_exact_over_time(monkeypatch, speed):
    clock, s, got = Clock(monkeypatch), stream(speed, queued=5000), 0
    s.take(BATCH)
    for k in range(400):  # 100 s in rounds of 0.1 to 0.4 s
        clock.now += (0.1, 0.4, 0.3, 0.2)[k % 4]
        got += len(s.take(BATCH))
    assert got == pytest.approx(100 * 10 * speed, abs=1)
    assert not s.late and s.shown_rate() == speed  # the card says 1, not 0.97


@pytest.mark.parametrize("speed", [0.5, 1, 4])
def test_plus_5_s_counts_5_s_more_and_leaves_nothing_out(monkeypatch, speed):
    clock, s = Clock(monkeypatch), stream(speed, queued=5000)
    got = s.take(BATCH)
    for k in range(40):  # 10 s
        if k == 20:
            s.skip_ahead(s.done / s.fps + 4, 5)
        clock.now += 0.25
        got += s.take(20)
    assert len(got) == pytest.approx(10 * 10 * speed + 50, abs=1)
    assert [n for n, _ in got] == list(range(len(got)))  # every frame is counted, in order
    assert s.hurry == 0 and not s.late and s.shown_rate() == speed


def test_plus_5_s_does_nothing_to_a_video_at_full_speed_or_on_pause(monkeypatch):
    Clock(monkeypatch)
    for state, speed in (("running", 0), ("paused", 1.0)):
        s = stream(speed, queued=100)
        s.state = state
        s.skip_ahead(10, 5)
        assert not s.skips


def test_plus_5_s_shows_few_pictures_until_the_asked_moment():
    s = stream(1.0)
    s.rate, s.live_fps = 1.0, 10.0
    s.skips.append((9.0, 5.0))  # the last counted frame is 99 = second 5
    s.hurried(50)
    shown = []
    for i in range(100, 220):
        if i / s.fps >= s.next_live_t - 1e-6:
            shown.append(i / s.fps)
            s._next_picture(i)
    assert sum(t < 9 for t in shown) == 16 and 9.0 in shown  # 4 s with 4 each, and exactly the asked moment
    assert sum(9 <= t < 10 for t in shown) == 20


def test_a_short_hold_up_is_caught_up_and_a_long_one_is_shown(monkeypatch):
    clock, s = Clock(monkeypatch), stream(1, queued=5000)
    s.take(BATCH)
    clock.now += 3
    assert len(s.take(99)) == 30 and not s.late
    clock.now += 60
    assert len(s.take(99)) == 40  # 4 s are made up for, not 60
    assert s.late and s.shown_rate() == 0.97
    clock.now += 0.5
    s.take(99)
    assert not s.late and s.shown_rate() == 1


def test_a_speed_applies_from_the_moment_it_is_chosen(monkeypatch):
    clock, s = Clock(monkeypatch), stream(0, queued=5000)
    s.job = {"no": 1}
    assert len(s.take(BATCH)) == BATCH
    clock.now += 10
    s.set_speed_value(1.0)
    assert len(s.take(BATCH)) == 0
    clock.now += 1
    assert len(s.take(BATCH)) == 10
    s.set_speed_value(0.5)
    s.take(BATCH)
    clock.now += 2
    assert len(s.take(BATCH)) == 10


def test_frames_that_are_not_ready_are_not_lost(monkeypatch):
    clock, s = Clock(monkeypatch), stream(1, queued=0)
    s.take(BATCH)
    clock.now += 1
    assert s.take(BATCH) == []
    for n in range(20):
        s.frames.put((n, None, ()))
    assert len(s.take(BATCH)) == 10


def test_last_seconds_of_a_video_keep_the_chosen_speed(monkeypatch):
    clock, s, counted = Clock(monkeypatch), stream(1), []
    s.ahead = deque((n, 2 * n, None, ()) for n in range(20))
    s.advance = lambda *item: counted.append(item)
    s.run_out(BATCH)
    clock.now += 1
    assert s.run_out(BATCH) == 10 and len(counted) == 10
    s.set_speed_value, s.speed = None, 0
    assert s.run_out(BATCH) == 10 and not s.ahead


def test_every_frame_reaches_the_picture_but_only_every_second_is_counted():
    s = stream(0, queued=0)
    s.w, s.h, s.decode_start_frame, s.last = 4, 2, 100, None
    s.quit, s.job, s.decode_gpu = threading.Event(), {"no": 1}, None
    s.cap = SimpleNamespace(stdout=io.BytesIO(bytes(b for n in range(7) for b in [n] * 12)), wait=lambda: 0)
    s.read_loop()
    got = [s.frames.get() for _ in range(5)]
    assert got[-1] is None
    assert [(pos, int(f[0, 0]), [int(b[0, 0]) for b in between]) for pos, f, between in got[:4]] == [
        (100, 0, []), (102, 2, [1]), (104, 4, [3]), (106, 6, [5])]


def test_pictures_come_in_order_at_a_chosen_speed_and_newest_first_otherwise():
    s = stream(1.0)
    for v in range(5, 10):
        s._published.append((v, b"{}", np.zeros((54, 96, 3), np.uint8)))
        s.frame_ver = v
    assert s.next_frame(5, True)[0] == 6
    assert s.next_frame(5, False)[0] == 9
    assert s.next_frame(9, True) is None


class Page:
    """One card of an open page. Confirms every picture, like the real one."""

    def __init__(self):
        self.pictures, self.to_confirm = 0, asyncio.Queue()

    async def accept(self):
        pass

    async def receive_text(self):
        return json.dumps({"action": "ack", "ver": await self.to_confirm.get()})

    async def send_bytes(self, packet):
        n = int.from_bytes(packet[:4], "big")
        if len(packet) > 4 + n:
            self.pictures += 1
            self.to_confirm.put_nowait(json.loads(packet[4:4 + n])["ver"])


def test_many_idle_cards_do_not_slow_down_the_playing_one():
    from backend.server import create_app

    def card(no, state):
        s = stream(1.0)
        s.state, s.job = state, {"no": no}
        s.public_snapshot = lambda: dict.fromkeys(("state", "speed", "rate", "pct", "clock", "count_mode", "counts_in", "counts_out", "recent_event"))
        return s

    cards = [card(1, "running")] + [card(n, "paused") for n in range(2, 42)]
    app = create_app(SimpleNamespace(streams=cards, settings=Settings(), control_q=queue.Queue()))
    view = next(r.endpoint for r in app.routes if r.path == "/api/ws/video/{no}")

    async def watch_all():
        asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(4))
        pages = [Page() for _ in cards]
        tasks = [asyncio.create_task(view(page, c.job["no"])) for page, c in zip(pages, cards)]
        for v in range(1, 41):  # 20 pictures per second
            cards[0]._published.append((v, json.dumps({"ver": v}).encode(), np.zeros((54, 96, 3), np.uint8)))
            cards[0].frame_ver = v
            await asyncio.sleep(0.05)
        for t in tasks:
            t.cancel()
        return pages[0].pictures

    assert asyncio.run(watch_all()) >= 30


def test_viewers_with_the_same_size_share_one_jpeg():
    s = stream(1.0)
    frame = (1, b'{"ver": 1}', np.zeros((540, 960, 3), np.uint8))
    packet = s.ws_packet(frame, 640, 55)
    assert packet[4:14] == b'{"ver": 1}' and packet[14:16] == b"\xff\xd8"
    assert s.ws_packet(frame, 640, 55) == packet and len(s._encoded) == 1
    s.ws_packet(frame, 960, 80)
    assert len(s._encoded) == 2


# ---------- drawing ----------

def test_a_layer_looks_like_the_drawing_itself():
    import cv2

    from backend.vision import LayerCache

    def draw(img):
        part = img[10:60, 20:120]
        cv2.addWeighted(part, 0.24, np.full_like(part, 10), 0.76, 0, dst=part)
        cv2.putText(img, "Car 12", (25, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 178, 56), 1, cv2.LINE_AA)
        cv2.line(img, (5, 80), (140, 95), (94, 197, 34), 3, cv2.LINE_AA)

    street = np.random.default_rng(1).integers(0, 256, (100, 150, 3), np.uint8)
    direct, pasted, cache = street.copy(), street.copy(), LayerCache()
    draw(direct)
    cache.paste(pasted, "x", 1, draw)
    assert np.abs(direct.astype(int) - pasted).max() <= 3
    again = street.copy()
    cache.paste(again, "x", 1, lambda img: pytest.fail("drawn again although nothing changed"))
    assert (again == pasted).all()


def test_a_size_that_was_too_large_is_not_tried_again_and_again():
    feed, now, changes, last = ViewerFeed(1000.0), 1000.0, 0, None
    for _ in range(600 * 5):  # ten minutes in which the largest picture is always too much
        now += 0.2
        feed._adapt(0.9 if feed.level == 0 else 0.1, now)
        changes, last = changes + (feed.level != last), feed.level
    assert changes < 16
