"""Cordon point C3: one camera with one inbound line, the sheet of the THRIVE "Cordon" workbook, the videos of 2026-12-19."""

import csv
import io
import types

import numpy as np
import pytest

from backend.counting import STILL_OFFSETS_S, TripCounter, TwoLineRule, standing_flags
from backend.junction import build_junctions
from backend.survey_presets import (
    DATASET_SHARDS,
    JUNCTION_SURVEYS,
    JUNCTION_VIDEOS,
    PRESET_FOLDER_VIDEOS,
    counted_movements,
    detect_default_gates_for_camera,
    detect_default_line_for_camera,
    detect_place_from_name,
    get_presets_payload,
    junction_view,
    place_kind,
)
from backend.vision import line_geometry

(VIEW,) = JUNCTION_SURVEYS["C3"][0]["views"]
C3_VIDEOS, J2_VIDEOS = JUNCTION_VIDEOS["C3"], JUNCTION_VIDEOS["J2"]


def card(hour, rows=(), *, date="2026-12-19", no=1, minutes=60.0, way="in"):
    name = f"C16_Lens1_{date}_{hour:02d}-00_to_{hour + 1:02d}-00.mp4"
    job = {"no": no, "name": name, "place_code": "C3", "date": date, "start_time": f"{hour:02d}:00:00", "minutes": minutes, "named_minutes": 60}
    counted = [{"time_s": t, "dir_key": way, "category": kind} for t, kind in rows]
    return types.SimpleNamespace(
        job=job, state="done", done=0, fps=20.0, rows=counted, od_rows=[], count_mode="inbound", counting_version=4
    )


def sheets(cards):
    (point,) = build_junctions(cards, "cordon")
    return {s["day_type"]: s for s in point["sheets"]}


def tabs(text):
    blocks, rows = [], []
    for row in csv.reader(io.StringIO(text)):
        if row:
            rows.append(row)
        else:
            blocks.append(rows)
            rows = []
    return blocks + [rows]


def test_layout_of_the_workbook():
    found = tabs(sheets([card(9, [(10, "Car")])])["Weekend"]["text"])
    assert len(found) == 8 and all(len(t) == 3 + 48 + 1 and {len(r) for r in t} == {10} for t in found)
    assert [t[0][0] for t in found] == [
        "C3 M1 Turning Movement Count: A to D (Weekend)",
        "C3 M2 Cordon Count: B to D (Weekend)",
        "C3 M3 Cordon Count: B to C (Weekend)",
        "C3 M4 Turning Movement Count: D to A (Weekend)",
        "C3 M5 Turning Movement Count: D to D U-turn (Weekend)",
        "C3 M6 Turning Movement Count: A to A U-turn (Weekend)",
        "C3 M7 Cordon Count: B to A (Weekend)",
        "C3 Cordon Count, inbound total (Weekend)",
    ]
    m2, total = found[1], found[7]
    assert m2[0][6:8] == total[0][6:8] == ["Date", "2026-12-19"]
    assert m2[1] == ["From", "B: W. E. Bastian Mw (LK045)", "", "", "", "To", "D: Olcott Mawatha west (LK044)", "", "", ""]
    heads = ["Start Time", "End Time", "MCL", "TWL", "Car", "Van / SUV / Jeep / Pickup", "Bus", "Freight", "Total"]
    assert m2[2] == [*heads, "Remarks"] and total[2] == [*heads, "Check"]
    assert total[3][:2] == ["07:00", "07:15"] and total[50][:2] == ["18:45", "19:00"] and total[51][0] == "Total"
    assert total[1][:2] == ["Made of", "M2 + M3 + M7"]


def test_the_date_is_a_saturday_so_the_counts_are_in_the_weekend_file():
    found = sheets([card(9, [(10, "Car")])])
    assert [(s["name"], s["date"], s["weekday"]) for s in found.values()] == [
        ("C3_Cordon_Weekday.csv", "", ""), ("C3_Cordon_Weekend.csv", "2026-12-19", "Saturday")
    ]
    assert all(set(row[2:]) == {""} for t in tabs(found["Weekday"]["text"]) for row in t[3:])


def test_the_line_gives_the_inbound_total():
    found = sheets([card(9, [(2, "Car"), (3, "Bus"), (4, "Motorbike"), (901, "Van")])])["Weekend"]
    *movements, total = tabs(found["text"])
    assert total[3 + 8] == ["09:00", "09:15", "1", "0", "1", "0", "1", "0", "3", ""]
    assert total[3 + 9] == ["09:15", "09:30", "0", "0", "0", "1", "0", "0", "1", ""] and total[51][8] == "4"
    assert total[3 + 7][2:] == [""] * 8  # an hour without a video is empty, not zero
    (shown,) = found["totals"]
    assert (shown["label"], shown["made_of"], shown["total"]) == ("Cordon count, inbound", ["M2", "M3", "M7"], 4)
    assert shown["counts"]["Van"] == 1 and found["bins_counted"] == shown["bins_counted"] == 4
    assert found["movements"] == [] and all(set(row[2:9]) == {""} for tab in movements for row in tab[3:])
    for n, tab in enumerate(movements, 1):
        assert ("one line counts M2 + M3 + M7" if n in (2, 3, 7) else "Not part of the cordon count") in tab[3][9]


def test_the_camera_that_was_started_late_is_remarked():
    """C16 was started at 07:22:13, and its first file is named 07:00 to 08:00."""
    found = sheets([card(7, [(1000, "Car")], minutes=2267 / 60), card(8, [(5, "Bus")], no=2)])["Weekend"]
    total = tabs(found["text"])[7]
    assert total[3][2:] == [""] * 8 and total[4][8:] == ["0", "from 07:22"] and total[5][8:] == ["1", ""]
    assert found["notes"] == ["View 1: the video from 07:00 starts at 07:22."] and found["bins_counted"] == 7


def test_the_line_counts_who_drives_in_and_nobody_else():
    """Ways that vehicles drove in the footage of 09:00, as feet points in the picture."""
    W, H, fps = 2304, 1296, 10.0
    points, normals = line_geometry({"line": VIEW["line"], "inbound": "down"}, W, H)
    ways = {
        "to Olcott Mawatha west": ([(.25, .20), (.34, .33), (.55, .60), (.77, .88), (.90, 1.0)], 1),
        "to the station": ([(.26, .22), (.46, .36), (.64, .46), (.80, .52), (.96, .56)], 1),
        "to Olcott Mawatha east": ([(.25, .22), (.27, .41), (.22, .51), (.11, .56), (.02, .58)], 1),
        "close to the left kerb": ([(.23, .28), (.232, .38), (.233, .45), (.24, .55), (.30, .80)], 1),
        "close to the right kerb": ([(.42, .25), (.46, .29), (.505, .34), (.60, .39), (.80, .48)], 1),
        "from the station": ([(.96, .59), (.70, .55), (.40, .55), (.18, .58), (.03, .62)], 0),
        "to the station from Olcott Mawatha": ([(.02, .56), (.19, .55), (.45, .54), (.79, .55), (.97, .55)], 0),
        "the wrong way into Bastian Mawatha": ([(.55, .60), (.45, .48), (.37, .37), (.30, .28), (.25, .20)], 0),
    }
    for name, (corners, counted) in ways.items():
        at = np.linspace(0, len(corners) - 1, 61)
        x, y = (np.interp(at, range(5), [c[k] for c in corners]) * size for k, size in ((0, W), (1, H)))
        steps = [
            (np.array([[a - 70, b - 150, a + 70, b]], np.float32), np.array([0.9], np.float32), np.array([0])) for a, b in zip(x, y)
        ]
        steps += [(np.zeros((0, 4), np.float32), np.zeros(0, np.float32), np.zeros(0, int))] * 60
        counter, trips = TripCounter(TwoLineRule([("in", points, normals)], W, H), fps, W, H), []
        for n, det in enumerate(steps):
            near = [steps[n + k] for k in (round(s * fps) for s in STILL_OFFSETS_S) if 0 <= n + k < len(steps)]
            trips += counter.update(n, det, standing_flags(det, near))[1]
        trips += counter.finish()
        assert [t.direction for t in trips] == ["in"] * counted, name


def test_junctions_and_cordon_points_are_listed_apart():
    assert [j["place_code"] for j in build_junctions([])] == ["J1", "J2", "J5", "J12"]
    assert [j["place_code"] for j in build_junctions([], "cordon")] == ["C3"]
    assert (place_kind("J2"), place_kind("c3"), place_kind("C5"), place_kind("")) == ("junction", "cordon", "", "")


def test_only_the_videos_of_c16_with_one_inbound_line():
    names = [f"C16_Lens1_2026-12-19_{h:02d}-00_to_{h + 1:02d}-00.mp4" for h in range(7, 19)]
    assert [v["name"] for v in C3_VIDEOS] == names and len({v["url"] for v in C3_VIDEOS}) == 12
    assert DATASET_SHARDS["c3"] == PRESET_FOLDER_VIDEOS[VIEW["folder_id"]] == PRESET_FOLDER_VIDEOS[VIEW["subfolder_id"]] == C3_VIDEOS
    payload = get_presets_payload("c3")
    assert [p["place_code"] for p in payload["places"]] == ["C3"] and [f["count_mode"] for f in payload["folders"]] == ["inbound"]
    for v in C3_VIDEOS:
        assert (v["place_code"], v["count_mode"], v["inbound"], v["gates"]) == ("C3", "inbound", "down", [])
        assert detect_place_from_name(v["name"])["place_code"] == "C3" and not detect_default_gates_for_camera(v["name"])
        line = detect_default_line_for_camera(v["name"])
        assert line["line"] == v["line"] == VIEW["line"] and line["count_mode"] == "inbound" and not line.get("lines")
        assert counted_movements("C3", v["name"]) is None


def test_the_pod_of_the_cordon_points_counts_j1_and_j12_too():
    videos = DATASET_SHARDS["c3_j1_j12"]
    assert videos[:12] == C3_VIDEOS and {v["place_code"] for v in videos[12:]} == {"J1", "J12"} and len(videos) == 12 + 48
    payload = get_presets_payload("c3_j1_j12")
    assert {p["place_code"] for p in payload["places"]} == {f["place_code"] for f in payload["folders"]} == {"C3", "J1", "J12"}
    other_pod = DATASET_SHARDS["s4_s5_j2_j5"]
    assert not {v["name"] for v in videos} & {v["name"] for v in other_pod}
    assert {v["name"] for v in videos + other_pod} == {v["name"] for v in C3_VIDEOS + DATASET_SHARDS["s4_s5_j1_j2_j5_j12"]}


def test_other_cameras_and_days_are_not_c3_videos():
    assert junction_view("C22_Lens1_2026-12-19_07-00_to_08-00.mp4") is None
    assert junction_view("C16_Lens1_2026-12-12_07-00_to_08-00.mp4") is None
    assert junction_view(J2_VIDEOS[0]["name"])[0] == "J2"


def test_cordon_sheets_on_the_server():
    pytest.importorskip("torch")
    from fastapi.testclient import TestClient
    from backend.server import create_app

    client = TestClient(create_app(types.SimpleNamespace(streams=[card(9, [(10, "Car")])])))
    (point,) = client.get("/api/cordons").json()["cordons"]
    assert point["place_code"] == "C3" and [s["name"] for s in point["sheets"]] == ["C3_Cordon_Weekday.csv", "C3_Cordon_Weekend.csv"]
    got = client.get("/api/cordons/C3_Cordon_Weekend.csv")
    assert got.status_code == 200 and "C3 Cordon Count, inbound total (Weekend)" in got.text
    assert client.get("/api/sheets/c3/weekend.csv").text == got.text
    assert client.get("/api/cordons/C3_Cordon_Sunday.csv").status_code == 404
    assert [j["place_code"] for j in client.get("/api/junctions").json()["junctions"]] == ["J1", "J2", "J5", "J12"]
