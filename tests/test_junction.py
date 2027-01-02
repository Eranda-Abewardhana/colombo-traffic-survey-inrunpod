"""Junction sheets: movements put together from several camera views, in the layout of the THRIVE workbook."""

import csv
import io
import json
import types

import numpy as np
import pytest

from backend.config import COLUMNS
from backend.counting import MOVEMENT_LINES_VERSION, MovementLinesRule, Track, TripCounter, movement_lines
from backend.junction import build_junctions
from backend.survey_presets import (
    DATASET_SHARDS,
    JUNCTION_SURVEYS,
    JUNCTION_VIDEOS,
    MOVEMENT_LINE_COLORS,
    PLACE_OD_SPECS,
    PRESET_FOLDER_VIDEOS,
    counted_movements,
    detect_default_gates_for_camera,
    detect_default_line_for_camera,
    detect_place_from_name,
    gates_fit_view,
    get_presets_payload,
    junction_movements,
    junction_view,
    shows_no_movement,
)

J2, J2_TUESDAY = JUNCTION_SURVEYS["J2"]
J2_VIDEOS = JUNCTION_VIDEOS["J2"]
CAMERA = {v["view"]: v["camera"] for v in J2["views"]}
SHOWS = {v["view"]: v["movements"] for v in J2["views"]}
SOURCES = J2["sources"]
SURVEYS = [pytest.param(code, s, id=f"{code}-{s['date']}") for code, surveys in JUNCTION_SURVEYS.items() if code.startswith("J") for s in surveys]  # C3: see test_cordon.py
NOT_COUNTED = "Not counted: the survey PDF marks this movement in none of the camera views"


def card(view, hour, rows=(), *, date="2026-12-12", state="done", done=0, place="J2", no=1, minutes=60.0, camera=""):
    name = f"{camera or CAMERA[view]}_{date}_{hour:02d}-00_to_{hour + 1:02d}-00.mp4"
    job = {"no": no, "name": name, "place_code": place, "date": date, "start_time": f"{hour:02d}:00:00", "minutes": minutes, "named_minutes": 60}
    od = [{"time_s": t, "movement_id": m, "category": kind} for t, m, kind in rows]
    return types.SimpleNamespace(
        job=job, state=state, done=done, fps=20.0, rows=[], od_rows=od, count_mode="both", counting_version=MOVEMENT_LINES_VERSION
    )


def junction_of(cards, place="J2"):
    (found,) = [j for j in build_junctions(cards) if j["place_code"] == place]
    return found


def sheet(cards, kind="Weekend", place="J2"):
    junction = junction_of(cards, place)
    (found,) = [s for s in junction["sheets"] if s["day_type"] == kind]
    return found


def tabs(text):
    """The tabs of the workbook, as the blocks of the CSV."""
    blocks, rows = [], []
    for row in csv.reader(io.StringIO(text)):
        if row:
            rows.append(row)
        else:
            blocks.append(rows)
            rows = []
    return blocks + [rows]


def test_layout_of_the_workbook():
    found = tabs(sheet([card(2, 8, [(10, "M1", "Car")])])["text"])
    assert len(found) == 10 and all(len(t) == 3 + 48 + 1 and {len(r) for r in t} == {10} for t in found)
    m1, total = found[0], found[9]
    assert m1[0] == ["J2 M1 Junction Count: A to B (Weekend)", "", "", "", "", "", "Date", "2026-12-12", "", ""]
    assert m1[1][:2] == ["From", "A: York Street north (LK006)"]
    assert m1[1][5:7] == ["To", "B: Sir Baron Jayathilake Mw east (LK007)"]
    heads = ["Start Time", "End Time", "MCL", "TWL", "Car", "Van / SUV / Jeep / Pickup", "Bus", "Freight", "Total"]
    assert m1[2] == [*heads, "Remarks"] and total[2] == [*heads, "Check"]
    assert m1[3][:2] == ["07:00", "07:15"] and m1[50][:2] == ["18:45", "19:00"] and m1[51][0] == "Total"
    assert total[0][0] == "J2 Junction Count total, all movements (Weekend)"
    assert total[1][:2] == ["Made of", "M1 + M2 + M3 + M4 + M5 + M6 + M7 + M8"]
    assert [t[0][0].split(":")[0] for t in found[:9]] == [f"J2 M{n} Junction Count" for n in range(1, 10)]


@pytest.mark.parametrize("place, camera, date, kind, movement, way", [
    ("J1", "C13_Lens1", "2026-12-15", "Weekday", "M4", "A to B"), ("J2", "Camera22_Lens1", "2026-12-12", "Weekend", "M9", "D to B"),
    ("J2", "C21_Lens1", "2026-12-15", "Weekday", "M9", "D to B"),
])
def test_a_movement_that_no_picture_of_the_pdf_marks_is_not_counted(place, camera, date, kind, movement, way):
    junction = junction_of([card(1, 9, [(1, "M2", "Car")], camera=camera, date=date, place=place)], place)
    found, other = sorted(junction["sheets"], key=lambda s: s["day_type"] != kind)
    block = next(t for t in tabs(found["text"]) if t[0][0].startswith(f"{place} {movement} "))
    assert block[3][9] == NOT_COUNTED and all(row[2:9] == [""] * 7 for row in block[3:])
    assert found["notes"] == [f"{movement} ({way}): not counted: the survey PDF marks this movement in none of the camera views."]
    assert movement not in [m["id"] for m in found["movements"]] and movement not in tabs(found["text"])[-1][1][1]
    assert NOT_COUNTED not in other["text"]  # the day of the other kind was not filmed: an empty form


def test_weekday_and_weekend_file():
    junction = junction_of([card(2, 8, [(1, "M1", "Car")])])
    assert [(s["name"], s["date"]) for s in junction["sheets"]] == [
        ("J2_Junction_Weekday.csv", ""), ("J2_Junction_Weekend.csv", "2026-12-12")
    ]
    empty = tabs(junction["sheets"][0]["text"])  # no weekday videos: the empty form
    assert empty[0][0][0] == "J2 M1 Junction Count: A to B (Weekday)" and empty[0][0][7] == ""
    assert all(set(row[2:9]) == {""} for t in empty for row in t[3:])

    junction = junction_of([card(2, 8, [(1, "M1", "Car")], date="2026-12-11")])
    assert [(s["name"], s["weekday"]) for s in junction["sheets"]] == [
        ("J2_Junction_Weekday.csv", "Friday"), ("J2_Junction_Weekend.csv", "")
    ]


def test_two_days_of_the_same_kind_get_their_own_files():
    cards = [card(2, 8, [(1, "M1", "Car")], date=d) for d in ("2026-12-12", "2026-12-13")]
    junction = junction_of(cards)
    assert [s["name"] for s in junction["sheets"]] == [
        "J2_Junction_Weekday.csv", "J2_Junction_Weekend_2026-12-12.csv", "J2_Junction_Weekend_2026-12-13.csv"
    ]


def test_columns_quarters_and_totals():
    got = [(1, "M1", "Motorbike"), (2, "M1", "Three-wheel"), (901, "M1", "Van"), (3599, "M1", "Freight")]
    found = sheet([card(2, 8, got)])
    m1, total = tabs(found["text"])[0], tabs(found["text"])[9]
    assert m1[7] == ["08:00", "08:15", "1", "1", "0", "0", "0", "0", "2", "Camera view 2"]
    assert m1[8][2:9] == ["0", "0", "0", "1", "0", "0", "1"] and m1[51][2:9] == ["1", "1", "0", "1", "0", "1", "4"]
    assert m1[3][2:] == [""] * 8  # 07:00 has no video: empty, not zero
    assert total[7] == ["08:00", "08:15", "1", "1", "0", "0", "0", "0", "2", "7 movement(s) empty"]
    assert total[3][2:] == [""] * 7 + ["8 movement(s) empty"] and total[51][8] == "4"
    row = found["movements"][0]
    assert (row["id"], row["total"], row["bins_counted"], row["views"]) == ("M1", 4, 4, [2])


def test_a_movement_on_two_cameras_is_not_added_up():
    near, far = {"camera": "C9_Lens2"}, {"camera": "C32_Lens1"}  # both film M4 of J5 on the weekday; the first one is used
    tuesday = {"date": "2026-12-15", "place": "J5"}
    a = card(4, 9, [(t, "M4", "Car") for t in range(5)], no=1, **near, **tuesday)
    b = card(1, 9, [(t, "M4", "Car") for t in range(7)], no=2, **far, **tuesday)
    later = card(1, 10, [(5, "M4", "Bus")], no=3, **far, **tuesday)  # only the second camera has this hour
    found = sheet([b, later, a], "Weekday", "J5")
    row = next(m for m in found["movements"] if m["id"] == "M4")
    assert (row["total"], row["counts"]["Car"], row["counts"]["Bus"]) == (6, 5, 1)
    assert row["views"] == [1, 4] and row["bins_counted"] == 8
    assert row["overlap"] == {"views": [4, 1], "totals": [5, 7], "bins": 4}
    block = tabs(found["text"])[3]
    assert block[3 + 8][9] == "Camera view 4" and block[3 + 12][9] == "Camera view 1"


def test_all_movements_counted_leaves_the_check_empty():
    cards = [card(v, 9, [(1, m, "Car") for m in SHOWS[v]], no=v) for v in CAMERA]
    found = sheet(cards)
    total = tabs(found["text"])[9]
    assert found["bins_counted"] == 4 and total[3 + 8] == ["09:00", "09:15", "0", "0", "8", "0", "0", "0", "8", ""]


def test_running_video_shows_only_complete_quarters():
    found = sheet([card(2, 8, [(10, "M1", "Car"), (1000, "M1", "Car")], state="running", done=1500 * 20)])
    assert found["movements"][0]["bins_counted"] == 1 and found["movements"][0]["total"] == 1


def test_other_places_are_left_out():
    junction = junction_of([card(2, 8, [(1, "M1", "Car")], place="C11")])
    assert all(not s["date"] for s in junction["sheets"])


def test_j2_has_other_cameras_on_each_survey_day():
    tuesday = [
        card(1, 8, [(1, "M2", "Car"), (2, "M4", "Bus")], date="2026-12-15", camera="C21_Lens1", no=1),
        card(2, 8, [(1, "M1", "Van")], date="2026-12-15", camera="C11_Lens2", no=2),
        card(3, 8, [(1, "M8", "Car"), (2, "M8", "Freight")], date="2026-12-15", camera="C4_Lens2", no=3),
    ]
    saturday = [card(3, 8, [(t, "M4", "Motorbike") for t in range(3)], no=4)]
    day, end = sheet(tuesday + saturday, "Weekday"), sheet(tuesday + saturday, "Weekend")
    assert (day["name"], day["date"], day["weekday"], end["name"], end["date"]) == (
        "J2_Junction_Weekday.csv", "2026-12-15", "Tuesday", "J2_Junction_Weekend.csv", "2026-12-12"
    )
    assert {m["id"]: m["total"] for m in day["movements"]} == {"M1": 1, "M2": 1, "M3": 0, "M4": 1, "M5": 0, "M6": 0, "M7": 0, "M8": 2}
    assert {m["id"]: m["total"] for m in end["movements"] if m["total"]} == {"M4": 3}
    assert day["bins_counted"] == 4 and tabs(day["text"])[9][1][:2] == ["Made of", "M1 + M2 + M3 + M4 + M5 + M6 + M7 + M8"]


# ---------- J5 and J12 ----------

def test_j5_has_other_cameras_on_each_survey_day():
    weekday = [
        card(4, 8, [(1, "M2", "Car"), (2, "M4", "Bus")], date="2026-12-15", place="J5", camera="C9_Lens2", no=1),
        card(1, 8, [(1, "M1", "Van"), (2, "M4", "Bus"), (3, "M4", "Bus")], date="2026-12-15", place="J5", camera="C32_Lens1", no=2),
    ]
    weekend = [card(1, 8, [(t, "M4", "Motorbike") for t in range(3)], place="J5", camera="Camera28_Lens1", no=3)]
    day, end = sheet(weekday + weekend, "Weekday", "J5"), sheet(weekday + weekend, "Weekend", "J5")
    assert (day["name"], day["date"], end["name"], end["date"]) == (
        "J5_Junction_Weekday.csv", "2026-12-15", "J5_Junction_Weekend.csv", "2026-12-12"
    )
    assert {m["id"]: m["total"] for m in day["movements"]} == {"M1": 1, "M2": 1, "M3": 0, "M4": 1, "M5": 0, "M6": 0}
    assert {m["id"]: m["total"] for m in end["movements"]} == {"M1": 0, "M2": 0, "M3": 0, "M4": 3, "M5": 0, "M6": 0}
    m4 = next(m for m in day["movements"] if m["id"] == "M4")
    assert m4["views"] == [4] and m4["overlap"]["views"] == [4, 1] and m4["overlap"]["totals"] == [1, 2]
    found = tabs(day["text"])
    assert len(found) == 7 and found[0][0][0] == "J5 M1 Junction Count: A to D (Weekday)"
    assert found[6][1][:2] == ["Made of", "M1 + M2 + M3 + M4 + M5 + M6"]


def test_j12_is_a_weekend_survey():
    cards = [
        card(1, 9, [(1, "M1", "Car"), (2, "M4", "Van")], date="2026-12-19", place="J12", camera="C38_Lens1", no=1),
        card(2, 9, [(1, "M3", "Bus"), (2, "M2", "Freight")], date="2026-12-19", place="J12", camera="C38_Lens2", no=2),
    ]
    found = sheet(cards, place="J12")
    assert (found["name"], found["date"], found["bins_counted"]) == ("J12_Junction_Weekend.csv", "2026-12-19", 4)
    assert [(m["id"], m["type"], m["total"]) for m in found["movements"]] == [
        ("M1", "inbound", 1), ("M2", "inbound", 1), ("M3", "outbound", 1), ("M4", "internal", 1)
    ]


# ---------- the videos of the junctions ----------

# The movements with an arrow in the picture of each camera in the survey PDFs
IN_THE_PDF = {
    ("J1", "2026-12-15"): {"C22_Lens1": "M5", "C22_Lens2": "", "C13_Lens1": "M1 M2 M3"},
    ("J2", "2026-12-12"): {"Camera22_Lens1": "M2 M7", "Camera2_Lens2": "M1", "Camera14_Lens2": "M3 M4 M5 M6 M8", "Camera22_Lens2": ""},
    ("J2", "2026-12-15"): {"C21_Lens1": "M2 M3 M4 M7", "C11_Lens2": "M1", "C4_Lens2": "M5 M6 M8"},
    ("J5", "2026-12-15"): {"C32_Lens1": "M1 M4", "C9_Lens1": "M3", "C32_Lens2": "M6", "C9_Lens2": "M2 M4 M5"},
    ("J5", "2026-12-12"): {"Camera28_Lens1": "M1 M2 M3 M4 M5", "Camera28_Lens2": "M6"},
    ("J12", "2026-12-19"): {"C38_Lens1": "M1 M4", "C38_Lens2": "M2 M3"},
}


@pytest.mark.parametrize("code, survey", SURVEYS)
def test_a_view_has_the_movements_of_its_pdf_picture_and_no_others(code, survey):
    shows = {v["camera"]: " ".join(v["movements"]) for v in survey["views"]}
    assert shows | dict.fromkeys(survey.get("without_movements", []), "") == IN_THE_PDF[code, survey["date"]]
    for m, views in survey["sources"].items():
        assert sorted(views) == [v["view"] for v in survey["views"] if m in v["movements"]]
    missing = [m["id"] for m in PLACE_OD_SPECS[code]["od_movements"].values() if m["id"] not in survey["sources"]]
    assert missing == {"J1": ["M4"], "J2": ["M9"]}.get(code, []) and bool(missing) == ("not_counted" in survey)


@pytest.mark.parametrize("code, survey", SURVEYS)
def test_every_movement_has_two_lines_of_one_colour_in_the_picture(code, survey):
    roads = {m["id"]: od.split("->") for od, m in PLACE_OD_SPECS[code]["od_movements"].items()}
    for view in survey["views"]:
        assert [(g["movement"], g["end"], g["arm"]) for g in view["gates"]] == [
            (m, end, road) for m in view["movements"] for end, road in zip(("entry", "exit"), roads[m])
        ]
        assert all(0 <= c <= 1 for g in view["gates"] for p in g["line"] for c in p)
        assert all(g["color"] == MOVEMENT_LINE_COLORS[g["movement"]] for g in view["gates"])
        assert gates_fit_view(f"{view['camera']}_{survey['date']}_08-00_to_09-00.mp4", view["gates"])
    assert len(set(MOVEMENT_LINE_COLORS.values())) == len(MOVEMENT_LINE_COLORS)


# ---------- two lines per movement ----------

W, H, FPS = 960, 540, 10.0


def view_of(code, camera, date):
    return next(v for s in JUNCTION_SURVEYS[code] if s["date"] == date for v in s["views"] if v["camera"] == camera)


def rule_of(code, view):
    return MovementLinesRule(movement_lines(view["gates"], PLACE_OD_SPECS[code]["od_movements"], W, H), W, H)


def taken(rule, path, size=0.08):
    """The movement of a vehicle that is seen at these places, one after the other (shares of the picture)."""
    t, half = Track(1), size * W / 2
    for k, (x, y) in enumerate(np.array(path) * (W, H)):
        t.f.append(k), t.box.append(np.array([x - half, y - 2 * half, x + half, y])), t.still.append(False), t.path.append((x, y))
        if k:
            rule.advance(t, t.path[-2], t.path[-1], k)
    trip = rule.leave(t) if t.exit else rule.finish(t)
    return trip.movement["id"] if trip else None


def straight(a, b, steps=40):
    return np.linspace(a, b, steps)


@pytest.mark.parametrize("code, survey", SURVEYS)
def test_a_vehicle_that_drives_over_both_lines_gets_the_movement(code, survey):
    """From the middle of line 1 to the middle of line 2: no other pair of lines of the view is complete before."""
    for view in survey["views"]:
        rule, middle = rule_of(code, view), {(g["movement"], g["end"]): np.mean(g["line"], axis=0) for g in view["gates"]}
        for m in view["movements"]:
            a, b = middle[m, "entry"], middle[m, "exit"]
            assert taken(rule, straight(a - (b - a) * 0.1, b + (b - a) * 0.1)) == m, (view["camera"], m)
            assert taken(rule, straight(b + (b - a) * 0.1, a - (b - a) * 0.1)) != m, (view["camera"], m, "the other way")


def drive(points, start, steps, kind="Car", size=(60, 40)):
    """{step: (box, type)} of a vehicle whose ground point follows these points (shares of the picture) at an even speed."""
    pts = np.array(points) * (W, H)
    far = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    way = np.stack([np.interp(np.linspace(0, far[-1], steps), far, pts[:, k]) for k in (0, 1)], 1)
    return {start + n: ((x - size[0] / 2, y - size[1], x + size[0] / 2, y), COLUMNS.index(kind)) for n, (x, y) in enumerate(way)}


def count(*vehicles, steps=140):
    """The trips that the counter finds at the lines of the first camera of J2: blue for M2, red for M7."""
    tc, trips = TripCounter(rule_of("J2", J2["views"][0]), FPS, W, H, conf_high=0.4), []
    for n in range(steps):
        now = [v[n] for v in vehicles if n in v]
        boxes, kinds = np.array([b for b, _ in now], np.float32).reshape(-1, 4), np.array([c for _, c in now], int)
        trips += tc.update(n, (boxes, np.full(len(now), 0.9, np.float32), kinds), np.zeros(len(now), bool))[1]
    return sorted((t.movement["id"], t.track.category()) for t in trips + tc.finish())


BLUE, RED = [(0.50, 0.36), (0.56, 0.47), (0.89, 0.50), (0.99, 0.51)], [(0.99, 0.63), (0.88, 0.65), (0.345, 0.48), (0.33, 0.36)]


@pytest.mark.parametrize("kind", COLUMNS)
def test_both_blue_lines_are_m2_and_both_red_lines_are_m7(kind):
    size = {"Motorbike": (18, 32), "Bus": (110, 70), "Freight": (90, 60)}.get(kind, (60, 40))
    assert count(drive(BLUE, 5, 50, kind, size)) == [("M2", kind)]
    assert count(drive(RED, 5, 50, kind, size)) == [("M7", kind)]


def test_one_line_alone_or_lines_of_two_colours_count_nothing():
    first_blue = [(0.50, 0.36), (0.56, 0.47), (0.55, 0.70), (0.50, 0.99)]
    second_blue = [(0.60, 0.99), (0.80, 0.60), (0.90, 0.49), (0.99, 0.40)]
    blue_then_red = [(0.50, 0.36), (0.56, 0.47), (0.50, 0.60), (0.35, 0.60), (0.345, 0.48), (0.33, 0.36)]  # turns round
    assert count(drive(first_blue, 5, 50)) == count(drive(second_blue, 5, 50)) == count(drive(blue_then_red, 5, 60)) == []
    assert count(drive(first_blue, 5, 40), drive(second_blue, 60, 40)) == []  # one line each, but not the same vehicle


def test_a_vehicle_hidden_between_the_lines_is_the_same_vehicle():
    way = drive(BLUE, 5, 50)
    assert count({n: v for n, v in way.items() if not 24 <= n < 32}) == [("M2", "Car")]
    # partly hidden its box is smaller, so its track breaks; behind a bus it also drives over the second line unseen
    small = drive(BLUE, 5, 50, size=(30, 20))
    for lost, seen in ((24, 32), (36, 44)):
        assert count({n: v for n, v in way.items() if n < lost} | {n: v for n, v in small.items() if n >= seen}) == [("M2", "Car")]


def test_another_vehicle_that_turns_up_between_the_lines_is_not_the_hidden_one():
    """A three-wheeler goes out of sight behind a truck that drives off over the second line."""
    three_wheeler, truck = drive(BLUE, 5, 50, "Three-wheel"), drive(BLUE, 5, 50, "Freight", (30, 20))
    assert count({n: v for n, v in three_wheeler.items() if n < 24} | {n: v for n, v in truck.items() if n >= 32}) == []


# Real vehicles of the videos that come close to an end of a line, or that the camera sees only for a part of the way
REAL_PATHS = [
    # lost at the lower edge of the picture, just before the second line
    ("J5", "C32_Lens2", "2026-12-15", "M6", 0.11, [(0.75, 0.84), (0.73, 0.89), (0.71, 0.92), (0.66, 0.93), (0.60, 0.93), (0.56, 0.92), (0.52, 0.92)]),
    ("J5", "Camera28_Lens2", "2026-12-12", "M6", 0.14, [(0.63, 0.79), (0.60, 0.81), (0.57, 0.86), (0.55, 0.88)]),
    # behind a bus on the first line
    ("J5", "C32_Lens1", "2026-12-15", "M1", 0.07, [(0.24, 0.44), (0.20, 0.46), (0.15, 0.47), (0.11, 0.48), (0.09, 0.48)]),
    ("J5", "C32_Lens1", "2026-12-15", "M4", 0.08, [(0.43, 0.52), (0.42, 0.52), (0.36, 0.53), (0.30, 0.53), (0.27, 0.53), (0.19, 0.54), (0.14, 0.55)]),
    # behind a bus on the second line
    ("J5", "C32_Lens1", "2026-12-15", "M4", 0.22, [(0.93, 0.45), (0.80, 0.48), (0.70, 0.49), (0.62, 0.53), (0.53, 0.51), (0.42, 0.52), (0.42, 0.53)]),
    ("J5", "C9_Lens2", "2026-12-15", "M4", 0.07, [(0.97, 0.86), (0.85, 0.79), (0.75, 0.74), (0.61, 0.65), (0.51, 0.59), (0.45, 0.55), (0.40, 0.51), (0.39, 0.50)]),
    # over the ends of the lines
    ("J5", "C9_Lens2", "2026-12-15", "M2", 0.09, [(0.88, 0.52), (0.71, 0.54), (0.59, 0.57), (0.51, 0.59), (0.43, 0.61), (0.31, 0.63), (0.25, 0.64), (0.07, 0.66)]),
    ("J5", "C9_Lens2", "2026-12-15", "M4", 0.04, [(0.97, 0.70), (0.91, 0.64), (0.82, 0.60), (0.70, 0.55), (0.61, 0.51), (0.57, 0.43), (0.48, 0.41), (0.33, 0.43)]),
    ("J5", "C9_Lens2", "2026-12-15", "M5", 0.17, [(0.96, 0.92), (0.79, 0.90), (0.63, 0.84), (0.47, 0.78), (0.36, 0.72), (0.26, 0.65), (0.19, 0.64), (0.10, 0.64)]),
    ("J2", "Camera14_Lens2", "2026-12-12", "M4", 0.05, [(0.14, 0.25), (0.14, 0.28), (0.12, 0.31), (0.10, 0.34), (0.07, 0.37), (0.04, 0.40), (0.02, 0.43)]),
    # comes in beside the road it leaves by, so it turns round between the lines
    ("J2", "Camera14_Lens2", "2026-12-12", "M4", 0.05, [(0.05, 0.22), (0.10, 0.23), (0.13, 0.24), (0.16, 0.26), (0.16, 0.31), (0.11, 0.41), (0.02, 0.55)]),
    ("J12", "C38_Lens2", "2026-12-19", "M3", 0.14, [(0.91, 0.85), (0.79, 0.70), (0.61, 0.72), (0.51, 0.73), (0.34, 0.67), (0.16, 0.57), (0.07, 0.51), (0.01, 0.47)]),
    # first seen too far behind the first line to know where it came from
    ("J5", "C32_Lens1", "2026-12-15", None, 0.04, [(0.20, 0.46), (0.18, 0.46), (0.14, 0.47), (0.12, 0.48)]),
    # oncoming: over the second line, then over the first one
    ("J12", "C38_Lens1", "2026-12-19", None, 0.25, [(0.96, 0.99), (0.89, 0.99), (0.77, 0.99), (0.63, 0.99), (0.24, 0.99), (0.09, 0.99)]),
    # takes M1, which the PDF marks in the picture of another camera
    ("J5", "C9_Lens2", "2026-12-15", None, 0.05, [(0.95, 0.48), (0.82, 0.47), (0.70, 0.51), (0.58, 0.48), (0.48, 0.49), (0.43, 0.46), (0.35, 0.44)]),
]


@pytest.mark.parametrize("code, camera, date, movement, size, path", REAL_PATHS)
def test_real_vehicles_at_the_ends_of_the_lines(code, camera, date, movement, size, path):
    assert taken(rule_of(code, view_of(code, camera, date)), path, size) == movement


# Ways through J2 on the Tuesday, put together from the places where vehicles stand in still pictures of the 36 videos
J2_TUESDAY_WAYS = [
    ("C21_Lens1", "M2", [(0.90, 0.40), (0.93, 0.435), (0.95, 0.475), (0.985, 0.505)]),
    ("C21_Lens1", "M3", [(0.86, 0.40), (0.85, 0.46), (0.805, 0.52), (0.585, 0.67), (0.225, 0.748), (0.065, 0.767)]),
    ("C21_Lens1", "M4", [(0.83, 0.40), (0.82, 0.46), (0.72, 0.513), (0.597, 0.538), (0.345, 0.575), (0.13, 0.515), (0.06, 0.527)]),
    ("C21_Lens1", "M7", [(0.975, 0.64), (0.86, 0.56), (0.79, 0.50), (0.713, 0.46), (0.70, 0.40)]),
    ("C21_Lens1", None, [(0.03, 0.62), (0.35, 0.60), (0.765, 0.53), (0.713, 0.46), (0.70, 0.40)]),  # M9
    ("C21_Lens1", None, [(0.975, 0.64), (0.73, 0.607), (0.345, 0.597), (0.13, 0.51), (0.03, 0.53)]),  # M6, of the third camera
    ("C21_Lens1", None, [(0.975, 0.75), (0.604, 0.728), (0.225, 0.748), (0.065, 0.767)]),  # M5, of the third camera
    ("C11_Lens2", "M1", [(0.90, 0.98), (0.53, 0.82), (0.40, 0.73), (0.29, 0.60), (0.21, 0.57)]),
    ("C11_Lens2", "M1", [(0.97, 0.90), (0.70, 0.74), (0.50, 0.62), (0.33, 0.545), (0.20, 0.54)]),
    ("C11_Lens2", None, [(0.14, 0.46), (0.31, 0.45), (0.50, 0.45)]),  # behind the hedge
    ("C11_Lens2", None, [(0.50, 0.45), (0.31, 0.45), (0.14, 0.46)]),
    ("C4_Lens2", "M5", [(0.44, 0.49), (0.45, 0.53), (0.47, 0.56), (0.53, 0.595), (0.695, 0.612), (0.90, 0.59)]),
    ("C4_Lens2", "M6", [(0.43, 0.49), (0.40, 0.54), (0.36, 0.60), (0.19, 0.742), (0.06, 0.80)]),
    ("C4_Lens2", "M8", [(0.945, 0.69), (0.84, 0.718), (0.742, 0.77), (0.508, 0.862), (0.30, 0.90), (0.127, 0.945)]),
    ("C4_Lens2", "M8", [(0.94, 0.85), (0.80, 0.95), (0.60, 0.999), (0.42, 0.999)]),  # cut by the lower edge of the picture
    ("C4_Lens2", None, [(0.02, 0.57), (0.18, 0.58), (0.30, 0.60), (0.41, 0.60), (0.53, 0.60), (0.695, 0.612), (0.90, 0.59)]),  # M3
    ("C4_Lens2", None, [(0.945, 0.69), (0.742, 0.727), (0.448, 0.69), (0.25, 0.61), (0.11, 0.575)]),  # M9
    ("C4_Lens2", None, [(0.11, 0.575), (0.23, 0.60), (0.19, 0.742), (0.06, 0.815)]),  # M4, of the first camera
]
# How far the road had moved in the picture at the end of the day, measured at these three places. C11 was pushed after 10:00.
MEASURED_AT = [(0.2, 0.5), (0.5, 0.6), (0.9, 0.7)]
MOVED_BY = {
    "C21_Lens1": [(-0.002, -0.002), (-0.002, -0.002), (-0.003, -0.002)],
    "C11_Lens2": [(0.064, 0.067), (0.065, 0.050), (0.066, 0.028)],
    "C4_Lens2": [(-0.007, -0.013), (-0.008, -0.013), (-0.010, -0.012)],
}


@pytest.mark.parametrize("part_of_the_way", [0.0, 0.5, 1.0])
@pytest.mark.parametrize("camera, movement, points", J2_TUESDAY_WAYS)
def test_the_lines_of_j2_hold_while_the_cameras_move(camera, movement, points, part_of_the_way):
    rule = rule_of("J2", view_of("J2", camera, "2026-12-15"))
    one = np.ones((len(points), 1))
    move = np.linalg.solve(np.c_[MEASURED_AT, np.ones(3)], MOVED_BY[camera]) * part_of_the_way
    way = np.array(points) + np.c_[points, one] @ move
    way[:, 1] = np.minimum(way[:, 1], 0.999)
    far = np.r_[0, np.cumsum(np.hypot(*(np.diff(way, axis=0) * (W, H)).T))]
    path = np.stack([np.interp(np.linspace(0, far[-1], 45), far, way[:, k]) for k in (0, 1)], 1)
    for size in (0.03, 0.06, 0.12, 0.2):
        assert taken(rule, path, size) == movement


# ---------- the videos ----------

@pytest.mark.parametrize("code, per_view", [("J1", [12, 12]), ("J2", [12, 11, 12, 12, 12, 12]), ("J5", [12] * 6), ("J12", [12, 12])])
def test_videos_of_a_junction(code, per_view):
    videos = JUNCTION_VIDEOS[code]
    assert len(videos) == len({v["url"] for v in videos}) == len({v["name"] for v in videos}) == sum(per_view)
    views = [v for s in JUNCTION_SURVEYS[code] for v in s["views"]]
    assert [len(PRESET_FOLDER_VIDEOS[v["folder_id"]]) for v in views] == per_view
    for v in videos:
        assert detect_place_from_name(v["name"])["place_code"] == code
        assert detect_default_gates_for_camera(v["name"]) == v["gates"] and detect_default_line_for_camera(v["name"]) is None


def test_the_data_set_of_all_sections():
    everything = DATASET_SHARDS["s4_s5_j1_j2_j5_j12"]
    assert len(everything) == len({v["url"] for v in everything}) == len({v["name"] for v in everything}) == 24 + 24 + 71 + 72 + 24
    assert [p["place_code"] for p in get_presets_payload("s4_s5_j1_j2_j5_j12")["places"]] == ["S5", "S4", "J1", "J2", "J5", "J12"]


def test_the_data_set_of_j2():
    assert DATASET_SHARDS["s4_s5_j2"] == DATASET_SHARDS["s4_s5"] + J2_VIDEOS
    payload = get_presets_payload("s4_s5_j2")
    assert [p["place_code"] for p in payload["places"]] == ["S5", "S4", "J2"] and len(payload["folders"]) == 8


def test_the_same_cameras_on_another_day_and_at_other_places():
    assert junction_view("Camera2_Lens2_2026-12-11_08-00_to_09-00.mp4")[1]["view"] == 2
    for name in ("C2_Lens2_2026-12-12_07-00_to_08-00.mp4", "C14_Lens2_2026-12-19_07-00_to_08-00.mp4", "Camera22_Lens10_x.mp4"):
        assert junction_view(name) is None
    # C21, C11 and C4 stood at junction J2 on 2026-12-15 only
    tuesday = [junction_view(f"{c}_2026-12-15_08-00_to_09-00.mp4") for c in ("C21_Lens1", "C11_Lens2", "C4_Lens2")]
    assert [(code, v["view"]) for code, v in tuesday] == [("J2", 1), ("J2", 2), ("J2", 3)] and [v for _, v in tuesday] == J2_TUESDAY["views"]
    assert not any(junction_view(f"{c}_2026-12-19_08-00_to_09-00.mp4") for c in ("C21_Lens1", "C11_Lens2", "C4_Lens2", "C4_Lens1"))
    # C22 and C13 stood at junction J1 on 2026-12-15 only
    assert [junction_view(f"{c}_2026-12-15_08-00_to_09-00.mp4")[0] for c in ("C22_Lens1", "C13_Lens1")] == ["J1", "J1"]
    assert not any(junction_view(f"{c}_2026-12-19_08-00_to_09-00.mp4") for c in ("C22_Lens1", "C13_Lens1", "C22_Lens2"))
    assert detect_place_from_name("C14_Lens2_2026-12-19_07-00_to_08-00.mp4")["place_code"] == "C9"


def test_a_video_counts_only_the_movements_of_its_view():
    assert counted_movements("J2", J2_VIDEOS[0]["name"]) == frozenset(SHOWS[1])
    assert counted_movements("C11", J2_VIDEOS[0]["name"]) is None and counted_movements("J2", "other.mp4") is None


def test_videos_without_an_arrow_in_the_pdf_are_left_out():
    left_out = ["C22_Lens2_2026-12-15_08-00_to_09-00.mp4", "Camera22_Lens2_2026-12-12_08-00_to_09-00.mp4"]
    assert all(shows_no_movement(name) and junction_view(name) is None for name in left_out)
    assert not any(shows_no_movement(v["name"]) for videos in DATASET_SHARDS.values() for v in videos)
    assert not shows_no_movement("C22_Lens2_2026-12-19_08-00_to_09-00.mp4")  # another place


def test_engine_drops_trips_of_other_views():
    pytest.importorskip("torch")
    pytest.importorskip("gdown")
    from backend.engine import Stream

    counted = []
    for m in ("M1", "M9"):
        trip = types.SimpleNamespace(
            track=types.SimpleNamespace(category=lambda: "Car", info={}, id=1), step=10, direction="internal",
            movement={"id": m, "type": "internal"}, origin="A", dest="B",
        )
        me = types.SimpleNamespace(
            count_mode="both", job={"place_code": "J2", "name": f"{CAMERA[2]}_2026-12-12_08-00_to_09-00.mp4"},
            decode_start_frame=0, settings=types.SimpleNamespace(frame_stride=2, interval_min=15), fps=20.0, first=0, start_clock=lambda: "08:00:00",
            interval=lambda t_sec: 0,
            live=dict.fromkeys([(0, "internal", "Car")], 0), unsaved=[], od_movement_counts={"M1": 0, "M9": 0},
        )
        Stream.record_trip(me, trip)
        counted.append(len(me.unsaved))
    assert counted == [1, 0]


def test_a_video_with_gates_needs_no_line_search(tmp_path, monkeypatch):
    from backend import vision

    monkeypatch.setattr(vision, "moving_tracks", lambda *a, **k: pytest.fail("searched for a line"))
    job = {"no": 1, "name": J2_VIDEOS[0]["name"], "width": 2304, "height": 1296, "gates": J2_VIDEOS[0]["gates"]}
    vision.resolve_counting_lines([job], None, types.SimpleNamespace(work_dir=tmp_path, default_inbound="left"))
    assert job["line"] and job["line_source"] == "arm gates"


def hub_with(tmp_path, cards, gates=None):
    """The cards of the dashboard after a restart of the pod, with the gates drawn in the editor before it."""
    pytest.importorskip("torch")
    pytest.importorskip("gdown")
    from backend.config import Settings
    from backend.engine import PipelineHub

    settings = Settings(work_dir=tmp_path / "out", model_dir=tmp_path / "m" / "models", video_dir=tmp_path / "videos", live_dir=tmp_path / "live")
    settings.work_dir.mkdir()
    (settings.work_dir / "workspace_state.json").write_text(json.dumps({"videos": cards}), encoding="utf-8")
    (settings.work_dir / "gates.json").write_text(json.dumps(gates or {}), encoding="utf-8")
    for c in cards:
        if c["state"] != "waiting":
            rows = "name,time_s,origin_arm,dest_arm,movement_id,movement_type,category,track_id\n" + "".join(
                f"v,{t}.0,A,B,M1,internal,Car,{t}\n" for t in (3, 10, 1000)
            )
            (settings.work_dir / f"od_counts_video{c['no']}_from0min.csv").write_text(rows, encoding="utf-8")
    hub = PipelineHub(settings)
    hub.restore_workspace_from_disk()
    return hub


def saved_card(no, video, state="done", pct=100.0, version=MOVEMENT_LINES_VERSION, **more):
    return {
        "no": no, "name": video["name"], "url": video["url"], "state": state, "pct": pct, "count_mode": "both", "gates": video["gates"],
        "place_code": "J2", "duration_s": 3606, "fps": 19.5, "counting_version": version, **more,
    }


ACROSS_THE_ROADS = [{"arm": a, "line": [[0.1, y], [0.9, y]], "label": a} for a, y in (("A", 0.3), ("B", 0.6), ("C", 0.9))]


def test_a_counted_card_survives_a_restart_of_the_pod(tmp_path):
    video = next(v for v in J2_VIDEOS if "M1" in SHOWS[junction_view(v["name"])[1]["view"]])
    hub = hub_with(tmp_path, [saved_card(50, video)])
    (s,) = hub.streams
    assert s.state == "done" and s.job["gates"] == video["gates"] and not s.job.get("needs_auto_line")
    found = sheet(hub.streams)
    # the file starts 6 s before 08:00, so the vehicle at second 3 belongs to the hour before
    assert found["movements"][0]["total"] == 2 and found["movements"][0]["bins_counted"] == 4


@pytest.mark.parametrize("state, pct", [("done", 100.0), ("paused", 40.0), ("waiting", 0.0)])
def test_a_video_counted_between_gates_across_the_roads_is_counted_again(tmp_path, state, pct):
    video = J2_VIDEOS[0]
    drawn = {video["name"]: {"place_code": "J2", "gates": ACROSS_THE_ROADS}}
    hub = hub_with(tmp_path, [saved_card(7, video, state, pct, version=4, gates=ACROSS_THE_ROADS)], drawn)
    (s,) = hub.streams
    assert s.job["gates"] == video["gates"] and s.state == ("queued" if pct else "waiting")
    assert s.rows == s.od_rows == [] and s.done <= 0 and s.method == MOVEMENT_LINES_VERSION
    assert not pct or s.counting_version == s.method  # one that has not started yet gets its version at the start


def test_lines_drawn_by_hand_are_kept_after_a_restart(tmp_path):
    video = J2_VIDEOS[0]
    moved = [{**g, "line": [[0.1, 0.1], [0.2, 0.2]]} if g["movement"] == "M7" else g for g in video["gates"]]
    drawn = {video["name"]: {"place_code": "J2", "gates": moved}}
    hub = hub_with(tmp_path, [saved_card(7, video, "waiting", 0.0, gates=moved)], drawn)
    assert hub.streams[0].job["gates"] == moved


def test_cards_of_a_view_without_movements_are_left_out_after_a_restart(tmp_path):
    other = {**J2_VIDEOS[0], "name": "Camera22_Lens2_2026-12-12_07-00_to_08-00.mp4"}
    hub = hub_with(tmp_path, [saved_card(7, J2_VIDEOS[0], "waiting", 0.0), saved_card(8, other, "waiting", 0.0), saved_card(9, other, "paused", 30.0)])
    assert [s.job["no"] for s in hub.streams] == [7]


def test_the_lines_of_a_video_in_the_editor(tmp_path):
    from fastapi.testclient import TestClient
    from backend.server import create_app

    video = J2_VIDEOS[0]
    hub = hub_with(tmp_path, [saved_card(7, video, "waiting", 0.0)])
    client, job = TestClient(create_app(hub)), hub.streams[0].job
    got = client.get("/api/gates/7").json()
    assert got["gates"] == got["default_gates"] == video["gates"] and got["place_code"] == "J2"

    drawn = [{**g, "line": [[0.1, 0.2], [0.3, 0.4]]} if (g["movement"], g["end"]) == ("M2", "exit") else g for g in video["gates"]]
    extra = {"arm": "A", "line": [[0, 0], [1, 1]], "label": "", "movement": "M9", "end": "entry"}  # a movement of no picture
    saved = client.post("/api/gates/7", json={"gates": [*drawn, extra], "place_code": "C5"})
    assert saved.status_code == 200 and saved.json()["gates"] == job["gates"] == drawn and job["place_code"] == "J2"
    assert json.loads((hub.settings.work_dir / "gates.json").read_text(encoding="utf-8"))[video["name"]]["gates"] == drawn

    for wrong in (drawn[1:], [], ACROSS_THE_ROADS, [{**drawn[0], "line": [[0.1, 1.2], [0.3, 0.4]]}, *drawn[1:]]):
        assert client.post("/api/gates/7", json={"gates": wrong}).status_code == 400 and job["gates"] == drawn

    assert client.delete("/api/gates/7").status_code == 200 and job["gates"] == video["gates"]
    assert json.loads((hub.settings.work_dir / "gates.json").read_text(encoding="utf-8")) == {}


def test_a_camera_that_was_started_late_is_remarked():
    second = SHOWS[3][0]
    found = sheet([card(3, 7, [(1, second, "Car"), (1000, second, "Bus")], minutes=1324 / 60), card(3, 8, [(1, second, "Car")])])
    rows = next(t for t in tabs(found["text"]) if t[0][0].startswith(f"J2 {second} "))
    assert rows[3][2:] == rows[4][2:] == [""] * 8
    assert rows[5][4] == "1" and rows[5][9] == "Camera view 3, from 07:37"
    assert rows[6][6] == "1" and rows[6][9] == "Camera view 3"
    assert found["notes"][0] == "View 3: the video from 07:00 starts at 07:37."


def test_the_sheet_of_a_place_by_kind_of_day():
    from fastapi.testclient import TestClient
    from backend.server import create_app

    corridor = card(1, 7, no=5, place="S4")
    corridor.job["name"], corridor.rows = "C14_Lens2_2026-12-19_07-00_to_08-00.mp4", [{"time_s": 1, "dir_key": "in", "category": "Car"}]
    hub = types.SimpleNamespace(streams=[card(3, 7, [(1, "M4", "Car")]), corridor])
    client = TestClient(create_app(hub))
    for place, kind, name in (
        ("J2", "weekday", "J2_Junction_Weekday.csv"), ("j2", "weekend", "J2_Junction_Weekend.csv"),
        ("S4", "weekday", "S4_Corridor_Weekday.csv"), ("S4", "weekend", "S4_Corridor_Weekend.csv"),
    ):
        got = client.get(f"/api/sheets/{place}/{kind}.csv")
        assert got.status_code == 200 and f'filename="{name}"' in got.headers["content-disposition"]
        assert f"({kind.capitalize()})" in got.text.splitlines()[0]
    assert client.get("/api/sheets/S9/weekday.csv").status_code == client.get("/api/sheets/S4/daily.csv").status_code == 404
    assert [c["place_code"] for c in client.get("/api/corridor").json()["corridors"]] == ["S4"]


def test_the_picture_of_a_junction_shows_its_movements(monkeypatch):
    from backend import vision
    from backend.config import Settings

    texts = []
    monkeypatch.setattr(vision.cv2, "putText", lambda img, text, *a, **k: texts.append(text))
    picture = np.zeros((720, 1280, 3), np.uint8)
    vision.draw_od_panel(picture, {}, "J2", {"M3": 9, "M7": 13})
    vision.draw_panel(picture, {(0, "internal", "Car"): 12, (1, "internal", "Car"): 3}, {}, 1, Settings(), "internal", False)
    assert texts[:5] == ["MOVEMENTS (J2)", "M3", "9", "M7", "13"] and {"3", "15"} <= set(texts)
    vision.draw_od_panel(picture, {}, "J2", {})
    assert "INBOUND" not in texts
    vision.draw_od_panel(picture, {}, "C5", {"C5-1": 2})
    assert "INBOUND" in texts and "C5-1:2" in texts


def test_the_picture_shows_both_lines_of_every_movement_in_its_colour(monkeypatch):
    from backend import vision

    picture = np.zeros((1080, 1920, 3), np.uint8)
    lines = [(m.movement["id"], m.first, m.second) for m in movement_lines(J2["views"][0]["gates"], PLACE_OD_SPECS["J2"]["od_movements"], 1920, 1080)]
    vision.draw_movement_lines(picture, lines)
    for name, *two in lines:
        b, g, r = (int(MOVEMENT_LINE_COLORS[name][k:k + 2], 16) for k in (5, 3, 1))
        for line in two:  # a third of the way along it, beside the arrow in the middle
            x, y = (line[0] + (line[1] - line[0]) * 0.3).round().astype(int)
            assert (np.abs(picture[y - 2:y + 3, x - 2:x + 3].astype(int) - (b, g, r)).sum(-1) < 30).any(), name
    texts = []
    monkeypatch.setattr(vision.cv2, "putText", lambda img, text, *a, **k: texts.append(text))
    vision.draw_movement_lines(picture, lines)
    assert sorted(set(texts)) == ["M2 1/2", "M2 2/2", "M7 1/2", "M7 2/2"]


def counted_vehicles(*seen):
    """What a video has counted, as the engine keeps it: (second, movement, direction, category) -> rows, movements."""
    rows = [{"time_s": t, "direction": d, "category": c, "co2_kg": 0.1, "track_id": n} for n, (t, _, d, c) in enumerate(seen)]
    return rows, [{"time_s": t, "movement_id": m, "category": c, "track_id": n} for n, (t, m, _, c) in enumerate(seen)]


def interval_rows(job, rows, od_rows, end_s, **settings):
    from backend.config import Settings
    from backend.vision import interval_table

    return interval_table(rows, job, 0.0, end_s, Settings(**settings), od_rows)


WAYS = {"inbound": "INBOUND", "outbound": "OUTBOUND", "internal": "INTERNAL", "external": "EXTERNAL"}


@pytest.mark.parametrize("code, survey", SURVEYS)
def test_the_table_of_a_card_has_the_movements_and_the_quarters_of_the_sheet(code, survey):
    types_of = {m["id"]: m["type"] for m in PLACE_OD_SPECS[code]["od_movements"].values()}
    for view in survey["views"]:
        name = f"{view['camera']}_{survey['date']}_08-00_to_09-00.mp4"
        job = {"name": name, "place_code": code, "gates": view["gates"], "date": survey["date"], "start_time": "08:00:00", "minutes": 60.0, "named_minutes": 60}
        assert junction_movements(code, name) == sorted(view["movements"])
        seen = [(60.0 + 900 * k, m, WAYS[types_of[m]], "Car") for m in view["movements"] for k in (0, 3)]
        table = interval_rows(job, *counted_vehicles(*seen), 3600.0)
        quarters = [("08:00", "08:15"), ("08:15", "08:30"), ("08:30", "08:45"), ("08:45", "09:00")]
        assert list(zip(table["from"], table["to"], table["direction"])) == [(*q, m) for q in quarters for m in sorted(view["movements"])]
        assert list(table["Total"]) == [n for n in (1, 0, 0, 1) for _ in view["movements"]]


def test_a_recording_started_at_07_38_is_counted_in_the_quarters_of_the_clock():
    (video,) = [v for v in J2_VIDEOS if v["name"].startswith("Camera22_Lens1_2026-12-12_07-00")]
    job = {"name": video["name"], "place_code": "J2", "gates": video["gates"], "date": "2026-12-12", "start_time": "07:00:00",
           "minutes": 1299 / 60, "named_minutes": 60, "started_late": True}
    seen = [(0.0, "M7", "INTERNAL", "Bus"), (398.0, "M2", "INTERNAL", "Car"), (400.0, "M2", "INTERNAL", "Car"), (1299.0, "M7", "INTERNAL", "Van")]
    table = interval_rows(job, *counted_vehicles(*seen), 1299.0)  # 07:38:21, 07:44:59, 07:45:01 and 08:00:00
    assert [(r["from"], r["to"], r["direction"], r["Total"]) for r in table.to_dict("records")] == [
        ("07:30", "07:45", "M2", 1), ("07:30", "07:45", "M7", 1), ("07:45", "08:00", "M2", 1), ("07:45", "08:00", "M7", 1),
    ]


def test_the_files_of_a_junction_video_have_a_column_per_movement():
    from backend.config import Settings
    from backend.vision import as_csv, as_text

    video = J2_VIDEOS[0]
    job = {"name": video["name"], "place_code": "J2", "gates": video["gates"], "date": "2026-12-12", "start_time": "07:00:00", "minutes": 60.0, "named_minutes": 60}
    rows, od_rows = counted_vehicles((5.0, "M2", "INTERNAL", "Car"), (6.0, "M7", "INTERNAL", "Car"), (7.0, "M7", "INTERNAL", "Bus"))
    table = interval_rows(job, rows, od_rows, 1800.0)
    found = list(csv.reader(io.StringIO(as_csv(table, Settings(), cfg=job))))
    assert found[2][0] == "2026-12-12 07:00 to 07:15" and found[3] == ["", "M2", "M7", "Total"]
    assert ["Total", "1", "2", "3"] in found and not any("INBOUND" in row for row in found)
    text = as_text(table, Settings(), cfg=job).splitlines()
    assert text[3].split() == ["M2", "M7", "Total"] and text[2].startswith("2026-12-12 07:00 to 07:15")
    # a vehicle whose movement is not known still counts, so that the table adds up to the total of the video
    assert interval_rows(job, rows, od_rows[:2], 900.0)[["direction", "Total"]].values.tolist() == [["M2", 1], ["M7", 1], ["INTERNAL", 1]]


def test_other_videos_keep_their_directions():
    job = {"name": "C25_Lens2_2026-12-19_09-00_to_10-00.mp4", "place_code": "S4", "date": "2026-12-19", "start_time": "09:00:00", "minutes": 60.05, "named_minutes": 60}
    rows, _ = counted_vehicles((1.0, "", "INBOUND", "Car"), (3602.0, "", "OUTBOUND", "Car"))
    table = interval_rows(job, rows, [], 3603.0)  # 3 s longer than its hour: no interval from 10:00 on
    assert list(table["direction"]) == ["INBOUND", "OUTBOUND"] * 4 and list(table["Total"]) == [1, 0, 0, 0, 0, 0, 0, 1]
    assert list(table["from"].unique()) == ["09:00", "09:15", "09:30", "09:45"]
    undated = interval_rows({"name": "clip.mp4"}, rows[:1], [], 1000.0)
    assert list(zip(undated["from"], undated["to"]))[::2] == [("00:00:00", "00:15:00"), ("00:15:00", "00:16:40")]


def test_the_table_of_a_late_recording_agrees_with_the_sheet_after_a_restart(tmp_path):
    late, after = (next(v for v in J2_VIDEOS if v["name"].startswith(f"Camera22_Lens1_2026-12-12_{h}-00")) for h in ("07", "08"))
    cards = [saved_card(1, late, duration_s=1299), saved_card(2, after, "waiting", 0.0)]
    work = tmp_path / "out"
    seen = [(3.0, "M2", "Car"), (398.0, "M7", "Bus"), (400.0, "M7", "Car"), (1290.0, "M2", "Van")]
    hub_with(tmp_path, [])
    (work / "workspace_state.json").write_text(json.dumps({"videos": cards}), encoding="utf-8")
    (work / "events_video1_from0min.csv").write_text("dir_key,direction,category,playback_s,time_s,co2_kg,track_id\n" + "".join(
        f"internal,INTERNAL,{c},{t},{t},0.1,{n}\n" for n, (t, _, c) in enumerate(seen)), encoding="utf-8")
    (work / "od_counts_video1_from0min.csv").write_text("time_s,origin_arm,dest_arm,movement_id,movement_type,category,track_id\n" + "".join(
        f"{t},A,B,{m},internal,{c},{n}\n" for n, (t, m, c) in enumerate(seen)), encoding="utf-8")

    from backend.config import Settings
    from backend.engine import PipelineHub

    hub = PipelineHub(Settings(work_dir=work, model_dir=tmp_path / "m" / "models", video_dir=tmp_path / "videos", live_dir=tmp_path / "live"))
    hub.restore_workspace_from_disk()
    s = hub.streams[0]
    table = [(r["from"], r["to"], r["direction"], r["Total"]) for r in s.intervals_cache]
    assert table == [("07:30", "07:45", "M2", 1), ("07:30", "07:45", "M7", 1), ("07:45", "08:00", "M2", 1), ("07:45", "08:00", "M7", 1)]
    for n, m in ((0, "M2"), (1, "M7")):
        m_tab = tabs(sheet(hub.streams)["text"])[int(m[1]) - 1]
        in_sheet = {(r[0], r[1]): int(r[8]) for r in m_tab[3:-1] if r[8]}
        assert in_sheet == {(a, b): total for a, b, d, total in table if d == m}
    # the table on the picture counts in the same quarters
    assert s.interval(1298.0) == 31 and sum(v for (k, _, _), v in s.live.items() if k == 31) == 2
    assert "07:45 to 08:00" in (work / "counts_video1_from0min.csv").read_text(encoding="utf-8")
    # the summary over all videos still adds up what the movements are
    total = next(r for r in hub.final_report["survey_summary"] if r["category"] == "Total")
    assert (total["inbound"], total["outbound"], total["internal"], total["external"]) == (0, 0, 4, 0)
