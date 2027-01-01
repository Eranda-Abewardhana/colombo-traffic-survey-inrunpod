"""Junction sheets: movements put together from several camera views, in the layout of the THRIVE workbook."""

import csv
import io
import json
import types

import pytest

from backend.junction import build_junctions
from backend.survey_presets import (
    DATASET_SHARDS,
    J2_VIDEOS,
    JUNCTION_VIEWS,
    PLACE_OD_SPECS,
    PRESET_FOLDER_VIDEOS,
    counted_movements,
    detect_default_gates_for_camera,
    detect_default_line_for_camera,
    detect_place_from_name,
    get_presets_payload,
    junction_view,
)

CAMERA = {v["view"]: v["camera"] for v in JUNCTION_VIEWS["J2"]["views"]}
SHOWS = {v["view"]: v["movements"] for v in JUNCTION_VIEWS["J2"]["views"]}
SOURCES = JUNCTION_VIEWS["J2"]["sources"]
SHARED = next(m for m, views in SOURCES.items() if len(views) > 1)  # a movement that two cameras film


def card(view, hour, rows=(), *, date="2026-12-12", state="done", done=0, place="J2", no=1, minutes=60.0):
    name = f"{CAMERA[view]}_{date}_{hour:02d}-00_to_{hour + 1:02d}-00.mp4"
    job = {"no": no, "name": name, "place_code": place, "date": date, "start_time": f"{hour:02d}:00:00", "minutes": minutes, "named_minutes": 60}
    od = [{"time_s": t, "movement_id": m, "category": kind} for t, m, kind in rows]
    return types.SimpleNamespace(
        job=job, state=state, done=done, fps=20.0, rows=[], od_rows=od, count_mode="both", counting_version=3
    )


def sheet(cards, kind="Weekend"):
    (junction,) = build_junctions(cards)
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
    (junction,) = build_junctions([card(2, 8, [(1, "M1", "Car")])])
    assert [(s["name"], s["date"]) for s in junction["sheets"]] == [
        ("J2_Junction_Weekday.csv", ""), ("J2_Junction_Weekend.csv", "2026-12-12")
    ]
    empty = tabs(junction["sheets"][0]["text"])  # no weekday videos: the empty form
    assert empty[0][0][0] == "J2 M1 Junction Count: A to B (Weekday)" and empty[0][0][7] == ""
    assert all(set(row[2:9]) == {""} for t in empty for row in t[3:])

    (junction,) = build_junctions([card(2, 8, [(1, "M1", "Car")], date="2026-12-11")])
    assert [(s["name"], s["weekday"]) for s in junction["sheets"]] == [
        ("J2_Junction_Weekday.csv", "Friday"), ("J2_Junction_Weekend.csv", "")
    ]


def test_two_days_of_the_same_kind_get_their_own_files():
    cards = [card(2, 8, [(1, "M1", "Car")], date=d) for d in ("2026-12-12", "2026-12-13")]
    (junction,) = build_junctions(cards)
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
    (junction,) = build_junctions([card(2, 8, [(1, "M1", "Car")], place="C11")])
    assert all(not s["date"] for s in junction["sheets"])


# ---------- the videos of J2 ----------

def test_every_movement_has_a_view_that_shows_it():
    assert list(SOURCES) == [m["id"] for m in PLACE_OD_SPECS["J2"]["od_movements"].values()] == [f"M{n}" for n in range(1, 10)]
    for m, views in SOURCES.items():
        assert views and all(m in SHOWS[v] for v in views)
    assert all(v in SOURCES[m] for v, movements in SHOWS.items() for m in movements)


def test_gates_lie_in_the_picture_and_lead_to_known_roads():
    for view in JUNCTION_VIEWS["J2"]["views"]:
        arms = [g["arm"] for g in view["gates"]]
        assert len(set(arms)) == len(arms) >= 2
        assert all(0 <= c <= 1 for g in view["gates"] for p in g["line"] for c in p)
        for od, m in PLACE_OD_SPECS["J2"]["od_movements"].items():
            if m["id"] in view["movements"]:
                assert set(od.split("->")) <= set(arms), (view["view"], m["id"])


def test_videos_and_folders():
    assert len(J2_VIDEOS) == 47 and len({v["url"] for v in J2_VIDEOS}) == 47
    assert [len(PRESET_FOLDER_VIDEOS[v["folder_id"]]) for v in JUNCTION_VIEWS["J2"]["views"]] == [12, 11, 12, 12]
    assert DATASET_SHARDS["s4_s5_j2"] == DATASET_SHARDS["s4_s5"] + J2_VIDEOS
    payload = get_presets_payload("s4_s5_j2")
    assert [p["place_code"] for p in payload["places"]] == ["S5", "S4", "J2"] and len(payload["folders"]) == 6
    for v in J2_VIDEOS:
        assert detect_place_from_name(v["name"])["place_code"] == "J2"
        assert detect_default_gates_for_camera(v["name"]) == v["gates"] and detect_default_line_for_camera(v["name"]) is None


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


def test_a_counted_card_survives_a_restart_of_the_pod(tmp_path):
    pytest.importorskip("torch")
    pytest.importorskip("gdown")
    from backend.config import Settings
    from backend.counting import COUNTING_VERSION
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
    import numpy as np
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
