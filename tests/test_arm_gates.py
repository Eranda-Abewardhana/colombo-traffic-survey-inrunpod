"""Junction movements: a vehicle that crosses the line of one road and then the line of another one, whatever its type."""

import numpy as np
import pytest

from backend.config import COLUMNS
from backend.counting import GateRule, TripCounter
from backend.survey_presets import PLACE_OD_SPECS, classify_od_movement

W, H, FPS = 960, 540, 10.0
LINES = {  # one road on every side of the picture
    "A": [[0.3, 0.9], [0.7, 0.9]], "B": [[0.1, 0.3], [0.1, 0.7]], "C": [[0.3, 0.1], [0.7, 0.1]], "D": [[0.9, 0.3], [0.9, 0.7]],
}
AT = {"A": (0.5, 0.99), "B": (0.01, 0.5), "C": (0.5, 0.02), "D": (0.99, 0.5)}


def counter():
    gates = [(arm, np.array(line) * (W, H), "") for arm, line in LINES.items()]
    rule = GateRule(gates, lambda o, d, seen: classify_od_movement("J2", o, d, seen), [], [], [], FPS, W, H)
    return TripCounter(rule, FPS, W, H, conf_high=0.4)


def drive(points, start, steps, kind="Car", size=(60, 40)):
    """{step: (box, type)} of a vehicle whose ground point follows these points (shares of the picture)."""
    at, pts = np.linspace(0, len(points) - 1, steps), np.array(points) * (W, H)
    way = np.stack([np.interp(at, range(len(points)), pts[:, k]) for k in (0, 1)], 1)
    return {start + n: ((x - size[0] / 2, y - size[1], x + size[0] / 2, y), COLUMNS.index(kind)) for n, (x, y) in enumerate(way)}


def count(*vehicles, still=lambda step: False, steps=120):
    tc, trips = counter(), []
    for n in range(steps):
        now = [v[n] for v in vehicles if n in v]
        det = (
            np.array([b for b, _ in now], np.float32).reshape(-1, 4),
            np.full(len(now), 0.9, np.float32),
            np.array([c for _, c in now], int),
        )
        trips += tc.update(n, det, np.full(len(now), still(n)))[1]
    return sorted((t.movement["id"], t.track.category()) for t in trips + tc.finish())


@pytest.mark.parametrize("kind", COLUMNS)
@pytest.mark.parametrize("od, movement", [(od, m["id"]) for od, m in PLACE_OD_SPECS["J2"]["od_movements"].items()])
def test_every_movement_for_every_type_of_vehicle(od, movement, kind):
    origin, dest = od.split("->")
    size = {"Motorbike": (18, 32), "Bus": (110, 70), "Freight": (90, 60)}.get(kind, (60, 40))
    assert count(drive([AT[origin], (0.5, 0.5), AT[dest]], 5, 45, kind, size)) == [(movement, kind)]


def test_back_out_of_the_same_road_is_no_movement():
    assert count(drive([AT["B"], (0.3, 0.5), AT["B"]], 5, 45)) == []


def test_cars_waiting_one_behind_the_other_are_both_counted():
    """Seen from the front their boxes overlap for the whole red light; the second one was taken for a double box."""
    first = {n: ((452, 20, 512, 60), COLUMNS.index("Car")) for n in range(80)}
    second = {n: ((456, 10, 514, 48), COLUMNS.index("Car")) for n in range(80)}
    first.update(drive([(0.502, 0.111), (0.45, 0.45), AT["B"]], 80, 30))
    second.update(drive([(0.505, 0.089), (0.5, 0.5), AT["A"]], 85, 35, size=(58, 38)))
    for n in range(80, 85):
        second[n] = second[79]
    assert count(first, second, still=lambda n: n < 80, steps=130) == [("M6", "Car"), ("M7", "Car")]
