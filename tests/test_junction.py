"""Junction sheets: movements put together from several camera views, in the layout of the THRIVE workbook."""

import csv
import io
import json
import types

import numpy as np
import pytest

from backend.counting import COUNTING_VERSION, GateRule
from backend.junction import build_junctions
from backend.survey_presets import (
    DATASET_SHARDS,
    JUNCTION_SURVEYS,
    JUNCTION_VIDEOS,
    PLACE_OD_SPECS,
    PRESET_FOLDER_VIDEOS,
    classify_od_movement,
    counted_movements,
    detect_default_gates_for_camera,
    detect_default_line_for_camera,
    detect_place_from_name,
    get_presets_payload,
    junction_view,
)

(J2,) = JUNCTION_SURVEYS["J2"]
J2_VIDEOS = JUNCTION_VIDEOS["J2"]
CAMERA = {v["view"]: v["camera"] for v in J2["views"]}
SHOWS = {v["view"]: v["movements"] for v in J2["views"]}
SOURCES = J2["sources"]
SURVEYS = [pytest.param(code, s, id=f"{code}-{s['date']}") for code, surveys in JUNCTION_SURVEYS.items() for s in surveys]
JUNCTIONS = [p for p in SURVEYS if p.values[0].startswith("J")]  # cordon points: see test_cordon.py
SHARED = next(m for m, views in SOURCES.items() if len(views) > 1)  # a movement that two cameras film


def card(view, hour, rows=(), *, date="2026-12-12", state="done", done=0, place="J2", no=1, minutes=60.0, camera=""):
    name = f"{camera or CAMERA[view]}_{date}_{hour:02d}-00_to_{hour + 1:02d}-00.mp4"
    job = {"no": no, "name": name, "place_code": place, "date": date, "start_time": f"{hour:02d}:00:00", "minutes": minutes, "named_minutes": 60}
    od = [{"time_s": t, "movement_id": m, "category": kind} for t, m, kind in rows]
    return types.SimpleNamespace(
        job=job, state=state, done=done, fps=20.0, rows=[], od_rows=od, count_mode="both", counting_version=COUNTING_VERSION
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
    assert total[1][:2] == ["Made of", "M1 + M2 + M3 + M4 + M5 + M6 + M7 + M8 + M9"]
    assert [t[0][0].split(":")[0] for t in found[:9]] == [f"J2 M{n} Junction Count" for n in range(1, 10)]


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
    assert total[7] == ["08:00", "08:15", "1", "1", "0", "0", "0", "0", "2", "8 movement(s) empty"]
    assert total[3][2:] == [""] * 7 + ["9 movement(s) empty"] and total[51][8] == "4"
    row = found["movements"][0]
    assert (row["id"], row["total"], row["bins_counted"], row["views"]) == ("M1", 4, 4, [2])


def test_a_movement_on_two_cameras_is_not_added_up():
    first, second = SOURCES[SHARED][:2]
    a = card(first, 9, [(t, SHARED, "Car") for t in range(5)], no=1)
    b = card(second, 9, [(t, SHARED, "Car") for t in range(7)], no=2)
    later = card(second, 10, [(5, SHARED, "Bus")], no=3)  # only the second camera has this hour
    found = sheet([b, later, a])
    row = next(m for m in found["movements"] if m["id"] == SHARED)
    assert (row["total"], row["counts"]["Car"], row["counts"]["Bus"]) == (6, 5, 1)
    assert row["views"] == sorted([first, second]) and row["bins_counted"] == 8
    assert row["overlap"] == {"views": [first, second], "totals": [5, 7], "bins": 4}
    block = tabs(found["text"])[int(SHARED[1:]) - 1]
    assert block[3 + 8][9] == f"Camera view {first}" and block[3 + 12][9] == f"Camera view {second}"


def test_all_movements_counted_leaves_the_check_empty():
    cards = [card(v, 9, [(1, m, "Car") for m in SHOWS[v]], no=v) for v in CAMERA]
    found = sheet(cards)
    total = tabs(found["text"])[9]
    assert found["bins_counted"] == 4 and total[3 + 8] == ["09:00", "09:15", "0", "0", "9", "0", "0", "0", "9", ""]


def test_running_video_shows_only_complete_quarters():
    found = sheet([card(2, 8, [(10, "M1", "Car"), (1000, "M1", "Car")], state="running", done=1500 * 20)])
    assert found["movements"][0]["bins_counted"] == 1 and found["movements"][0]["total"] == 1


def test_other_places_are_left_out():
    junction = junction_of([card(2, 8, [(1, "M1", "Car")], place="C11")])
    assert all(not s["date"] for s in junction["sheets"])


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

@pytest.mark.parametrize("code, survey", JUNCTIONS)
def test_every_movement_has_a_view_that_shows_it(code, survey):
    shows = {v["view"]: v["movements"] for v in survey["views"]}
    ids = [m["id"] for m in PLACE_OD_SPECS[code]["od_movements"].values()]
    assert list(survey["sources"]) == ids == [f"M{n}" for n in range(1, len(ids) + 1)]
    for m, views in survey["sources"].items():
        assert views and all(m in shows[v] for v in views)
    assert all(v in survey["sources"][m] for v, movements in shows.items() for m in movements)


@pytest.mark.parametrize("code, survey", SURVEYS)
def test_gates_lie_in_the_picture_and_lead_to_known_roads(code, survey):
    for view in survey["views"]:
        arms = [g["arm"] for g in view["gates"]]
        assert len(set(arms)) == len(arms) >= 2
        assert all(0 <= c <= 1 for g in view["gates"] for p in g["line"] for c in p)
        for od, m in PLACE_OD_SPECS[code]["od_movements"].items():
            if m["id"] in view["movements"]:
                assert set(od.split("->")) <= set(arms), (view["view"], m["id"])


@pytest.mark.parametrize("code, survey", JUNCTIONS)
def test_a_vehicle_that_drives_from_gate_to_gate_gets_its_movement(code, survey):
    """The sides of the gates: a straight drive through the middle of two gates is the movement between their roads."""
    from backend.counting import Track

    spec = PLACE_OD_SPECS[code]
    for view in survey["views"]:
        gates = [(g["arm"], np.array(g["line"], float) * (2304, 1296), "") for g in view["gates"]]
        rule = GateRule(
            gates, lambda o, d, seen: classify_od_movement(code, o, d, seen), spec["entry_only_arms"], spec["exit_only_arms"], [], 10.0, 2304, 1296
        )
        for od, m in spec["od_movements"].items():
            if m["id"] not in view["movements"]:
                continue
            a, b = (np.array(rule.by_arm[arm].middle) for arm in od.split("->"))
            path = [tuple(a + (b - a) * k) for k in np.linspace(0.0, 1.0, 40)]
            t = Track(1)
            for k, p in enumerate(path):
                t.f.append(k), t.box.append(np.array([p[0] - 40, p[1] - 60, p[0] + 40, p[1]])), t.still.append(False), t.path.append(p)
            t.info["gone"] = False
            trip = rule.finish(t)
            assert trip and trip.movement["id"] == m["id"], (view["camera"], od, trip and trip.movement["id"])


# Real paths of vehicles that the camera sees only for a part of the way (share of the picture, 10 steps per second)
SEEN_IN_PART = [
    # first seen when it comes out from behind the pole, lost at the lower edge of the picture
    ("C32_Lens2", "2026-12-15", "M6", [(0.63, 0.86), (0.60, 0.88), (0.53, 0.90), (0.48, 0.91), (0.44, 0.91), (0.33, 0.92), (0.26, 0.92), (0.19, 0.96)]),
    ("C32_Lens2", "2026-12-15", "M6", [(0.73, 0.75), (0.68, 0.79), (0.64, 0.85), (0.53, 0.89), (0.47, 0.90), (0.33, 0.92), (0.23, 0.92), (0.16, 0.98)]),
    ("C32_Lens2", "2026-12-15", "M6", [(0.75, 0.84), (0.74, 0.86), (0.71, 0.92), (0.68, 0.93), (0.66, 0.93), (0.60, 0.93), (0.56, 0.92), (0.52, 0.92)]),
    ("Camera28_Lens2", "2026-12-12", "M6", [(0.71, 0.75), (0.69, 0.77), (0.66, 0.80), (0.62, 0.84), (0.60, 0.88), (0.585, 0.93), (0.52, 0.93), (0.45, 0.93)]),
    # hidden by a bus before: the lane tells the road, near the kerb from A, in the middle from B
    ("C32_Lens1", "2026-12-15", "M1", [(0.33, 0.44), (0.30, 0.44), (0.27, 0.45), (0.24, 0.46), (0.21, 0.47), (0.17, 0.47), (0.14, 0.49), (0.12, 0.49)]),
    ("C32_Lens1", "2026-12-15", "M4", [(0.43, 0.52), (0.42, 0.52), (0.36, 0.525), (0.30, 0.53), (0.27, 0.53), (0.19, 0.54), (0.14, 0.55), (0.11, 0.57)]),
    ("C32_Lens1", "2026-12-15", "M4", [(0.57, 0.56), (0.53, 0.57), (0.47, 0.59), (0.36, 0.61), (0.30, 0.62), (0.24, 0.62), (0.18, 0.63), (0.12, 0.64)]),
    ("Camera28_Lens1", "2026-12-12", "M4", [(0.32, 0.57), (0.29, 0.57), (0.25, 0.58), (0.22, 0.59), (0.19, 0.59), (0.17, 0.59), (0.15, 0.60), (0.13, 0.60)]),
    ("Camera28_Lens1", "2026-12-12", "M4", [(0.31, 0.56), (0.29, 0.56), (0.27, 0.57), (0.22, 0.57), (0.20, 0.58), (0.17, 0.58), (0.16, 0.59), (0.15, 0.59)]),
    ("Camera28_Lens1", "2026-12-12", "M1", [(0.12, 0.40), (0.11, 0.405), (0.10, 0.41), (0.085, 0.42), (0.07, 0.43), (0.06, 0.435), (0.053, 0.437), (0.04, 0.44)]),
]


@pytest.mark.parametrize("camera, date, movement, path", SEEN_IN_PART)
def test_a_vehicle_seen_for_a_part_of_the_way_gets_its_movement(camera, date, movement, path):
    from backend.counting import Track

    spec = PLACE_OD_SPECS["J5"]
    view = next(v for s in JUNCTION_SURVEYS["J5"] if s["date"] == date for v in s["views"] if v["camera"] == camera)
    gates = [(g["arm"], np.array(g["line"], float) * (2304, 1296), "") for g in view["gates"]]
    rule = GateRule(
        gates, lambda o, d, seen: classify_od_movement("J5", o, d, seen), spec["entry_only_arms"], spec["exit_only_arms"], [], 10.0, 2304, 1296
    )
    t = Track(1)
    for k, (x, y) in enumerate(path):
        p = (x * 2304, y * 1296)
        t.f.append(k), t.box.append(np.array([p[0] - 90, p[1] - 180, p[0] + 90, p[1]])), t.still.append(False), t.path.append(p)
        if k == 0:
            rule.start(t, p)
        elif not t.exit:
            rule.advance(t, t.path[-2], p, k)
    trip = rule.leave(t) if t.exit else rule.finish(t)
    assert trip and trip.movement["id"] == movement


@pytest.mark.parametrize("code, per_view", [("J2", [12, 11, 12, 12]), ("J5", [12] * 6), ("J12", [12, 12])])
def test_videos_of_a_junction(code, per_view):
    videos = JUNCTION_VIDEOS[code]
    assert len(videos) == len({v["url"] for v in videos}) == len({v["name"] for v in videos}) == sum(per_view)
    views = [v for s in JUNCTION_SURVEYS[code] for v in s["views"]]
    assert [len(PRESET_FOLDER_VIDEOS[v["folder_id"]]) for v in views] == per_view
    for v in videos:
        assert detect_place_from_name(v["name"])["place_code"] == code
        assert detect_default_gates_for_camera(v["name"]) == v["gates"] and detect_default_line_for_camera(v["name"]) is None


def test_the_data_set_of_all_sections():
    everything = DATASET_SHARDS["s4_s5_j2_j5_j12"]
    assert len(everything) == len({v["url"] for v in everything}) == 24 + 47 + 72 + 24
    assert [p["place_code"] for p in get_presets_payload("s4_s5_j2_j5_j12")["places"]] == ["S5", "S4", "J2", "J5", "J12"]


def test_the_data_set_of_j2():
    assert DATASET_SHARDS["s4_s5_j2"] == DATASET_SHARDS["s4_s5"] + J2_VIDEOS
    payload = get_presets_payload("s4_s5_j2")
    assert [p["place_code"] for p in payload["places"]] == ["S5", "S4", "J2"] and len(payload["folders"]) == 6


def test_the_same_cameras_on_another_day_and_at_other_places():
    assert junction_view("Camera2_Lens2_2026-12-11_08-00_to_09-00.mp4")[1]["view"] == 2
    assert detect_place_from_name("Camera22_Lens2_2026-12-11_08-00_to_09-00.mp4")["place_code"] == "J2"
    for name in ("C2_Lens2_2026-12-12_07-00_to_08-00.mp4", "C14_Lens2_2026-12-19_07-00_to_08-00.mp4", "Camera22_Lens10_x.mp4"):
        assert junction_view(name) is None
    assert detect_place_from_name("C14_Lens2_2026-12-19_07-00_to_08-00.mp4")["place_code"] == "C9"


def test_a_video_counts_only_the_movements_of_its_view():
    assert counted_movements("J2", J2_VIDEOS[0]["name"]) == frozenset(SHOWS[1])
    assert counted_movements("C11", J2_VIDEOS[0]["name"]) is None and counted_movements("J2", "other.mp4") is None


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


def test_a_counted_card_survives_a_restart_of_the_pod(tmp_path):
    pytest.importorskip("torch")
    pytest.importorskip("gdown")
    from backend.config import Settings
    from backend.engine import PipelineHub

    settings = Settings(work_dir=tmp_path / "out", model_dir=tmp_path / "m" / "models", video_dir=tmp_path / "videos", live_dir=tmp_path / "live")
    settings.work_dir.mkdir()
    video = next(v for v in J2_VIDEOS if "M1" in SHOWS[junction_view(v["name"])[1]["view"]])
    saved = {
        "no": 50, "name": video["name"], "url": video["url"], "state": "done", "pct": 100.0, "count_mode": "both", "place_code": "J2",
        "gates": video["gates"], "duration_s": 3606, "fps": 19.5, "counting_version": COUNTING_VERSION,
    }
    (settings.work_dir / "workspace_state.json").write_text(json.dumps({"videos": [saved]}), encoding="utf-8")
    rows = "name,time_s,origin_arm,dest_arm,movement_id,movement_type,category,track_id\n" + "".join(
        f"v,{t}.0,A,B,M1,internal,Car,{t}\n" for t in (3, 10, 1000)
    )
    (settings.work_dir / "od_counts_video50_from0min.csv").write_text(rows, encoding="utf-8")
    hub = PipelineHub(settings)
    assert hub.restore_workspace_from_disk() == 1
    (s,) = hub.streams
    assert s.job["gates"] == video["gates"] and not s.job.get("needs_auto_line")
    found = sheet(hub.streams)
    # the file starts 6 s before 08:00, so the vehicle at second 3 belongs to the hour before
    assert found["movements"][0]["total"] == 2 and found["movements"][0]["bins_counted"] == 4


def test_a_camera_that_was_started_late_is_remarked():
    second = next(m for m in SHOWS[3] if SOURCES[m][0] == 3)
    found = sheet([card(3, 7, [(1, second, "Car"), (1000, second, "Bus")], minutes=1324 / 60), card(3, 8, [(1, second, "Car")])])
    rows = next(t for t in tabs(found["text"]) if t[0][0].startswith(f"J2 {second} "))
    assert rows[3][2:] == rows[4][2:] == [""] * 8
    assert rows[5][4] == "1" and rows[5][9] == "Camera view 3, from 07:37"
    assert rows[6][6] == "1" and rows[6][9] == "Camera view 3"
    assert found["notes"] == ["View 3: the video from 07:00 starts at 07:37."]


def test_the_sheet_of_a_place_by_kind_of_day():
    from fastapi.testclient import TestClient
    from backend.server import create_app

    corridor = card(1, 7, no=5, place="S4")
    corridor.job["name"], corridor.rows = "C14_Lens2_2026-12-19_07-00_to_08-00.mp4", [{"time_s": 1, "dir_key": "in", "category": "Car"}]
    hub = types.SimpleNamespace(streams=[card(3, 7, [(1, SHARED, "Car")]), corridor])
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
