"""Live pictures: even at a chosen speed, never more than the connection of the viewer carries."""

import queue
import threading
import time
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
        assert feed.may_send(True, 1000.0 + n / FPS)
        feed.sending(n, 1000.0 + n / FPS)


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

from backend.engine import BATCH, CHUNK, Stream  # noqa: E402


def stream(speed, queued=BATCH, credit=0.0):
    """Only the parts of a stream that hand out frames and pictures."""
    s = Stream.__new__(Stream)
    s.settings = SimpleNamespace(frame_stride=2, live_width=960, live_quality=85)
    s.fps, s.speed, s.lookahead, s.ahead = 20.0, speed, 20, deque(range(20))
    s.eof, s.credit, s.credit_at = False, credit, time.time()
    s.frames = queue.Queue()
    for n in range(queued):
        s.frames.put((n, None))
    s._pkt_cond = threading.Condition(threading.Lock())
    s._published, s._encoded = deque(maxlen=40), {}
    return s


def test_video_at_normal_speed_keeps_up_although_rounds_take_long():
    s, got = stream(1.0, queued=100), 0
    for _ in range(10):  # ten rounds of 2 s
        s.credit_at -= 2.0
        got += len(s.take(watched=True))
    assert got == pytest.approx(100, abs=1)  # all there is: 20 s x 10 frames/s = 200 wanted

    s, got = stream(1.0, queued=400), 0
    for _ in range(10):
        s.credit_at -= 2.0
        got += len(s.take(watched=True))
    assert got == pytest.approx(200, abs=3)


def test_other_videos_take_short_turns_while_one_is_watched():
    assert len(stream(0).take(watched=True)) == 2 * CHUNK
    assert len(stream(0).take(watched=False)) == BATCH


def test_pictures_come_in_order_at_a_chosen_speed_and_newest_first_otherwise():
    s = stream(1.0)
    for v in range(5, 10):
        s._published.append((v, b"{}", np.zeros((54, 96, 3), np.uint8)))
    assert s.wait_for_frame(5, True, 0.01)[0] == 6
    assert s.wait_for_frame(5, False, 0.01)[0] == 9
    assert s.wait_for_frame(9, True, 0.01) is None


def test_viewers_with_the_same_size_share_one_jpeg():
    s = stream(1.0)
    frame = (1, b'{"ver": 1}', np.zeros((540, 960, 3), np.uint8))
    packet = s.ws_packet(frame, 640, 55)
    assert packet[4:14] == b'{"ver": 1}' and packet[14:16] == b"\xff\xd8"
    assert s.ws_packet(frame, 640, 55) == packet and len(s._encoded) == 1
    s.ws_packet(frame, 960, 80)
    assert len(s._encoded) == 2
