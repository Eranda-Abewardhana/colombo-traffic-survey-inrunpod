"""Counting with one line per carriageway, on synthetic vehicles that repeat failures seen in the S4 and S5 videos."""

import numpy as np
import pytest

from backend.config import COLUMNS
from backend.counting import TripCounter, TwoLineRule

W, H, FPS = 1920, 1080, 10.0
CAR, VAN, BIKE, TUK, TRUCK = (COLUMNS.index(c) for c in ("Car", "Van", "Motorbike", "Three-wheel", "Freight"))
IN = ([[0.56, 0.6], [1.0, 0.6]], [0.0, 1.0])     # right carriageway, drives down the picture
OUT = ([[0.0, 0.6], [0.45, 0.6]], [0.0, -1.0])   # left carriageway, drives up


def rule():
    lines = [(way, np.array(pts) * (W, H), np.array([n])) for way, (pts, n) in (("in", IN), ("out", OUT))]
    return TwoLineRule(lines, W, H)


def drive(a, b, start, steps, kind=CAR, size=(160, 120)):
    """{step: box} of a vehicle whose ground point goes from a to b (shares of the picture)."""
    out = {}
    for k in range(steps):
        x, y = (np.array(a) + (np.array(b) - a) * k / (steps - 1)) * (W, H)
        out[start + k] = ((x - size[0] / 2, y - size[1], x + size[0] / 2, y), kind)
    return out


def count(*vehicles, steps=80, still=lambda step, box: False, end=True):
    tc = TripCounter(rule(), FPS, W, H, conf_high=0.4)
    trips = []
    for n in range(steps):
        now = [v[n] for v in vehicles if n in v]
        box = np.array([b for b, _ in now], np.float32).reshape(-1, 4)
        det = (box, np.full(len(now), 0.9, np.float32), np.array([c for _, c in now], int))
        trips += tc.update(n, det, np.array([still(n, b) for b, _ in now], bool))[1]
    if end:
        trips += tc.finish()
    return sorted((t.direction, t.track.category()) for t in trips)


def test_each_line_counts_its_own_direction():
    assert count(drive((0.8, 0.4), (0.8, 0.9), 10, 30), drive((0.2, 0.9), (0.2, 0.4), 10, 30, TUK)) == [
        ("in", "Car"), ("out", "Three-wheel")
    ]


def test_wrong_way_movement_is_not_counted():
    assert count(drive((0.8, 0.9), (0.8, 0.4), 10, 30)) == []


def test_motorbike_entering_beside_the_picture_edge_is_counted():
    bike = drive((0.01, 0.58), (0.15, 0.42), 10, 25, BIKE, (50, 90))  # first seen just behind the end of the line
    assert count(bike) == [("out", "Motorbike")]


def test_track_that_jumps_to_an_oncoming_vehicle_counts_both():
    away = drive((0.3, 0.9), (0.47, 0.42), 5, 30)
    back = drive((0.5, 0.42), (0.75, 0.9), 35, 35, VAN)
    assert count(away, back, steps=90) == [("in", "Van"), ("out", "Car")]


def test_moving_car_in_dense_traffic_counts_although_its_boxes_look_standing():
    car = drive((0.1, 0.95), (0.4, 0.45), 10, 25)
    assert count(car, still=lambda n, b: n > 12) == [("out", "Car")]


def test_parked_car_is_not_counted():
    parked = {n: ((100 + n % 2, 560, 300, 650 + 3 * (n % 3)), CAR) for n in range(80)}  # jitters across the line
    assert count(parked, still=lambda n, b: True) == []


def test_parking_place_behind_the_line_is_not_a_passage():
    waits = {n: ((400, 440, 560, 560), CAR) for n in range(10, 40)}
    assert count({**waits, **drive((0.25, 0.518), (0.42, 0.38), 40, 20)}, still=lambda n, b: n < 40) == []


def test_vehicle_in_sight_when_the_video_starts_belongs_to_the_video_before():
    assert count(drive((0.8, 0.63), (0.85, 0.95), 0, 15)) == []


def test_vehicle_hidden_by_a_truck_while_it_passes_the_line():
    assert count(drive((0.8, 0.64), (0.88, 0.95), 20, 12, TUK)) == [("in", "Three-wheel")]


@pytest.mark.parametrize("bike, kept", [(True, 1), (False, 2)])
def test_two_boxes_on_one_motorbike(bike, kept):
    vision = pytest.importorskip("backend.vision")
    boxes = np.array([[700, 500, 780, 640], [705, 575, 770, 640]], float)  # the rider, and the lower part of the bike
    assert vision.nms_keep(boxes, np.array([0.9, 0.6]), 0.6, np.array([bike, bike])).sum() == kept
