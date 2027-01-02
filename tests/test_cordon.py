"""Cordon point C3: two camera views, the sheet of the THRIVE "Cordon" workbook, and the videos of 2026-12-19."""

import csv
import io
import types

import pytest

from backend.junction import build_junctions
from backend.survey_presets import (
    DATASET_SHARDS,
    JUNCTION_SURVEYS,
    JUNCTION_VIDEOS,
    PLACE_OD_SPECS,
    PRESET_FOLDER_VIDEOS,
    counted_movements,
    detect_default_gates_for_camera,
    detect_default_line_for_camera,
    detect_place_from_name,
    gate_spec,
    get_presets_payload,
    junction_view,
    place_kind,
    video_movement,
)

CAMERA = {1: "C16_Lens1", 2: "C22_Lens1"}
SURVEY = JUNCTION_SURVEYS["C3"][0]
VIEW = {v["view"]: v for v in SURVEY["views"]}
C3_VIDEOS, J2_VIDEOS = JUNCTION_VIDEOS["C3"], JUNCTION_VIDEOS["J2"]
SPECS = {m["id"]: (od, m["type"]) for od, m in PLACE_OD_SPECS["C3"]["od_movements"].items()}


def card(view, hour, rows=(), *, date="2026-12-19", no=1, minutes=60.0):
    name = f"{CAMERA[view]}_{date}_{hour:02d}-00_to_{hour + 1:02d}-00.mp4"
    job = {"no": no, "name": name, "place_code": "C3", "date": date, "start_time": f"{hour:02d}:00:00", "minutes": minutes, "named_minutes": 60}
    od = [{"time_s": t, "movement_id": m, "category": kind} for t, m, kind in rows]
    return types.SimpleNamespace(job=job, state="done", done=0, fps=20.0, rows=[], od_rows=od, count_mode="both", counting_version=3)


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
    found = tabs(sheets([card(1, 9, [(10, "M2", "Car")])])["Weekend"]["text"])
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
    assert m2[0][6:8] == ["Date", "2026-12-19"]
    assert m2[1] == ["From", "B: W. E. Bastian Mw (LK045)", "", "", "", "To", "D: Olcott Mawatha west (LK044)", "", "", ""]
    heads = ["Start Time", "End Time", "MCL", "TWL", "Car", "Van / SUV / Jeep / Pickup", "Bus", "Freight", "Total"]
    assert m2[2] == [*heads, "Remarks"] and total[2] == [*heads, "Check"]
    assert m2[3][:2] == ["07:00", "07:15"] and m2[50][:2] == ["18:45", "19:00"] and m2[51][0] == "Total"
    assert total[1][:2] == ["Made of", "M2 + M3 + M7"]


def test_the_date_is_a_saturday_so_the_counts_are_in_the_weekend_file():
    found = sheets([card(1, 9, [(10, "M2", "Car")])])
    assert [(s["name"], s["date"], s["weekday"]) for s in found.values()] == [
        ("C3_Cordon_Weekday.csv", "", ""), ("C3_Cordon_Weekend.csv", "2026-12-19", "Saturday")
    ]
    assert all(set(row[2:9]) == {""} for t in tabs(found["Weekday"]["text"]) for row in t[3:])


def test_the_total_is_the_inbound_traffic_only():
    rows = [(2, "M2", "Car"), (3, "M3", "Bus"), (4, "M7", "Motorbike"), (901, "M7", "Van")]
    other = [(5, "M4", "Car"), (6, "M5", "Three-wheel"), (7, "M6/M7", "Motorbike")]
    found = sheets([card(1, 9, rows), card(2, 9, other, no=2)])["Weekend"]
    got = tabs(found["text"])
    assert got[7][3 + 8] == ["09:00", "09:15", "1", "0", "1", "0", "1", "0", "3", ""]
    assert got[7][3 + 9] == ["09:15", "09:30", "0", "0", "0", "1", "0", "0", "1", ""] and got[7][51][8] == "4"
    (total,) = found["totals"]
    assert (total["label"], total["made_of"], total["total"]) == ("Cordon count, inbound", ["M2", "M3", "M7"], 4)
    assert {m["id"]: (m["total"], m["views"]) for m in found["movements"]} == {
        "M1": (0, []), "M2": (1, [1]), "M3": (1, [1]), "M4": (1, [2]), "M5": (1, [2]), "M6": (0, []), "M7": (2, [1])
    }
    assert found["bins_counted"] == total["bins_counted"] == 4


def test_movements_that_no_camera_shows_stay_empty_with_the_reason():
    found = sheets([card(1, 9, [(1, "M2", "Car")]), card(2, 9, [(7, "M6/M7", "Motorbike")], no=2)])
    for movement, why in (("M1", "behind both cameras"), ("M6", "looks the same as M7")):
        tab = tabs(found["Weekend"]["text"])[int(movement[1]) - 1]
        assert why in tab[3][9] and all(set(row[2:9]) == {""} for row in tab[3:]) and not any(row[9] for row in tab[4:])
        assert why in next(m for m in found["Weekend"]["movements"] if m["id"] == movement)["not_visible"]
        assert not any(row[9] for row in tabs(found["Weekday"]["text"])[int(movement[1]) - 1][3:])  # the empty form


def test_the_second_camera_is_not_needed_for_the_inbound_total():
    found = sheets([card(1, 9, [(1, "M2", "Car")])])["Weekend"]
    got = tabs(found["text"])
    assert got[7][3 + 8][8:] == ["1", ""] and got[3][3 + 8][2:] == [""] * 8  # M4 stays empty, not zero
    assert found["bins_counted"] == 0 and found["totals"][0]["bins_counted"] == 4


def test_the_camera_that_was_started_late_is_remarked():
    """C16 was started at 07:22:13, and its first file is named 07:00 to 08:00."""
    found = sheets([card(1, 7, [(1000, "M2", "Car")], minutes=2267 / 60), card(1, 8, no=2)])["Weekend"]
    m2 = tabs(found["text"])[1]
    assert m2[3][2:] == [""] * 8 and m2[4][9] == "Camera view 1, from 07:22" and m2[5][9] == "Camera view 1"


def test_junctions_and_cordon_points_are_listed_apart():
    assert [j["place_code"] for j in build_junctions([])] == ["J2", "J5", "J12"]
    assert [j["place_code"] for j in build_junctions([], "cordon")] == ["C3"]
    assert (place_kind("J2"), place_kind("c3"), place_kind("C5"), place_kind("")) == ("junction", "cordon", "", "")


def test_every_movement_has_one_view_or_a_reason():
    sources = SURVEY["sources"]
    assert list(sources) == list(SPECS) == [f"M{n}" for n in range(1, 8)]
    assert [m for m, views in sources.items() if not views] == list(SURVEY["not_visible"]) == ["M1", "M6"]
    for view in SURVEY["views"]:
        assert view["movements"] == [m for m, views in sources.items() if view["view"] in views]
        arms = [g["arm"] for g in view["gates"]]
        assert len(set(arms)) == len(arms) and all(0 <= c <= 1 for g in view["gates"] for p in g["line"] for c in p)
        assert {a for way in view["paths"] for a in way.split("->")} == set(arms) and all(g["label"] for g in view["gates"])
        assert set(view["movements"]) <= set(view["paths"].values()) and set(view["only_if_seen"]) <= set(view["paths"])
    assert [m for m, (_, kind) in SPECS.items() if kind == "inbound"] == ["M2", "M3", "M7"]


def test_a_view_knows_roads_that_are_not_in_the_survey():
    one, two = (f"{CAMERA[v]}_2026-12-19_09-00_to_10-00.mp4" for v in (1, 2))

    def way(name, od, seen=True):
        return video_movement("C3", name, *od.split("->"), seen)

    assert way(one, "B->A", False) == {"id": "M7", "type": "inbound"} and way(one, "B->D")["id"] == "M2"
    assert way(one, "C->A", False)["id"] == "C->A"  # recognised, so that it is not taken for M7
    assert way(one, "C->D", False) is None and way(one, "C->D")["id"] == "C->D" and way(one, "D->B") is None
    assert way(two, "D->A")["id"] == "M4" and way(two, "D->E")["id"] == "M5" and way(two, "E->A")["id"] == "M6/M7"
    assert way(two, "F->A")["id"] == "F->A" and way(two, "D->F", False) is None
    assert way("other.mp4", "A->D")["id"] == "M1"  # another video of C3: the movements of the survey
    assert gate_spec("C3", two)["arms"] == ["A", "B", "C", "D", "E", "F"] and gate_spec("C3", "other.mp4") == PLACE_OD_SPECS["C3"]
    assert gate_spec("J2", J2_VIDEOS[0]["name"]) == PLACE_OD_SPECS["J2"] and gate_spec("X1", one) == {}


def test_gates_sort_the_vehicles_of_both_views():
    """Ways that vehicles drove in the footage of 09:00, as feet points in the picture."""
    import numpy as np
    from backend.counting import GateRule, Track

    W, H, fps = 2304, 1296, 10.0
    ways = {
        1: {
            "B->D": [(.25, .20), (.34, .33), (.55, .60), (.77, .88), (.90, 1.0)],
            "B->C": [(.26, .22), (.46, .36), (.64, .46), (.80, .52), (.96, .56)],
            "B->A": [(.25, .22), (.27, .41), (.22, .51), (.11, .56), (.02, .58)],
            "C->A": [(.96, .59), (.70, .55), (.40, .55), (.18, .58), (.03, .62)],
            "A->C": [(.02, .56), (.19, .55), (.45, .54), (.79, .55), (.97, .55)],
        },
        2: {
            "D->A": [(.14, .57), (.40, .68), (.62, .78), (.80, .84), (.95, .87)],
            "D->E": [(.07, .54), (.08, .59), (.085, .66), (.05, .71), (.01, .72)],
            "E->A": [(.04, 1.0), (.16, 1.0), (.45, 1.0), (.70, 1.0), (.92, 1.0)],
            "F->A": [(.83, .49), (.77, .60), (.76, .72), (.83, .80), (.95, .90)],
        },
    }
    for view, driven in ways.items():
        name = f"{CAMERA[view]}_2026-12-19_09-00_to_10-00.mp4"
        spec = gate_spec("C3", name)
        gates = [(g["arm"], np.array(g["line"]) * (W, H), "") for g in VIEW[view]["gates"]]
        rule = GateRule(
            gates, lambda o, d, seen: video_movement("C3", name, o, d, seen), spec["entry_only_arms"], spec["exit_only_arms"], [], fps, W, H,
        )
        for od, corners in driven.items():
            at = np.linspace(0, len(corners) - 1, 41)
            path = [(float(np.interp(k, range(5), [x for x, _ in corners])) * W, float(np.interp(k, range(5), [y for _, y in corners])) * H) for k in at]
            t = Track(1)
            for n, (x, y) in enumerate(path):
                t.f.append(n)
                t.box.append(np.array([x - 60, y - 120, x + 60, y], np.float32))
                t.still.append(False)
                t.path.append((x, y))
                if n == 0:
                    rule.start(t, t.path[0])
                else:
                    rule.advance(t, t.path[-2], t.path[-1], n)
            trip = rule.leave(t)
            assert trip and (f"{trip.origin}->{trip.dest}", trip.inferred) == (od, False), (view, od, trip and (trip.origin, trip.dest))
            assert trip.movement["id"] == (VIEW[view]["paths"][od] or od)


def test_videos_and_folders():
    assert len(C3_VIDEOS) == 24 == len({v["url"] for v in C3_VIDEOS}) and DATASET_SHARDS["c3"] == C3_VIDEOS
    for view in SURVEY["views"]:
        for key in ("folder_id", "subfolder_id"):
            assert [v["name"] for v in PRESET_FOLDER_VIDEOS[view[key]]] == [
                f"{view['camera']}_2026-12-19_{h:02d}-00_to_{h + 1:02d}-00.mp4" for h in range(7, 19)
            ]
    payload = get_presets_payload("c3")
    assert [p["place_code"] for p in payload["places"]] == ["C3"] and len(payload["folders"]) == 2
    for v in C3_VIDEOS:
        assert detect_place_from_name(v["name"])["place_code"] == "C3" and v["place_code"] == "C3"
        assert detect_default_gates_for_camera(v["name"]) == v["gates"] and detect_default_line_for_camera(v["name"]) is None
        assert counted_movements("C3", v["name"]) == (
            {"M4", "M5", "M6/M7"} if v["name"].startswith("C22") else {"M2", "M3", "M7"}
        )


def test_the_same_cameras_on_other_days_are_not_c3_views():
    assert junction_view("C22_Lens1_2026-12-12_07-00_to_08-00.mp4") is None
    assert junction_view("C22_Lens2_2026-12-19_07-00_to_08-00.mp4") is None
    assert junction_view(J2_VIDEOS[0]["name"])[0] == "J2"


def test_cordon_sheets_on_the_server():
    pytest.importorskip("torch")
    from fastapi.testclient import TestClient
    from backend.server import create_app

    client = TestClient(create_app(types.SimpleNamespace(streams=[card(1, 9, [(10, "M2", "Car")])])))
    (point,) = client.get("/api/cordons").json()["cordons"]
    assert point["place_code"] == "C3" and [s["name"] for s in point["sheets"]] == ["C3_Cordon_Weekday.csv", "C3_Cordon_Weekend.csv"]
    got = client.get("/api/cordons/C3_Cordon_Weekend.csv")
    assert got.status_code == 200 and "C3 M2 Cordon Count: B to D (Weekend)" in got.text
    assert client.get("/api/sheets/c3/weekend.csv").text == got.text
    assert client.get("/api/cordons/C3_Cordon_Sunday.csv").status_code == 404
    assert [j["place_code"] for j in client.get("/api/junctions").json()["junctions"]] == ["J2", "J5", "J12"]
