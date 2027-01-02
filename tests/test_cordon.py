"""Cordon points: one camera with one line each (C3 and C7 inbound, C6 and C9 outbound), C5 with an inbound and an outbound line in view 3
and an inbound line for the traffic out of Saunders Place north in view 4, and the sheet of the THRIVE "Cordon" workbook."""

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
    PLACE_OD_SPECS,
    PRESET_FOLDER_VIDEOS,
    counted_movements,
    detect_default_gates_for_camera,
    detect_default_line_for_camera,
    detect_place_from_name,
    get_presets_payload,
    junction_view,
    place_kind,
)
from backend.vision import line_geometry, two_line_geometry

(VIEW,) = JUNCTION_SURVEYS["C3"][0]["views"]
(TUESDAY,) = JUNCTION_SURVEYS["C3"][1]["views"]
VIEW3, VIEW4 = JUNCTION_SURVEYS["C5"][0]["views"]
C3_VIDEOS, J2_VIDEOS = [v for v in JUNCTION_VIDEOS["C3"] if v["date"] == "2026-12-19"], JUNCTION_VIDEOS["J2"]


def card(hour, rows=(), *, date="2026-12-19", no=1, minutes=60.0, way="in", place="C3", camera="C16_Lens1", mode=""):
    name = f"{camera}_{date}_{hour:02d}-00_to_{hour + 1:02d}-00.mp4"
    job = {"no": no, "name": name, "place_code": place, "date": date, "start_time": f"{hour:02d}:00:00", "minutes": minutes, "named_minutes": 60}
    counted = [{"time_s": t, "dir_key": w[0] if w else way, "category": kind} for t, kind, *w in rows]
    return types.SimpleNamespace(
        job=job, state="done", done=0, fps=20.0, rows=counted, od_rows=[], count_mode=mode or f"{way}bound", counting_version=4
    )


def c5(hour, rows=(), *, lens=1, no=1):
    way, mode = ("out", "both") if lens == 1 else ("in", "inbound")
    return card(hour, rows, date="2026-12-17", no=no, way=way, camera=f"C1_Lens{lens}", place="C5", mode=mode)


def sheets(cards, place="C3"):
    (point,) = [p for p in build_junctions(cards, "cordon") if p["place_code"] == place]
    return {s["day_type"]: s for s in point["sheets"]}


def counted_ways(view, corners, box=(140, 150), shift=(0.0, 0.0), rule=None):
    """The directions counted for one vehicle whose feet follow these points of the picture. `box` is its size in a picture of
    2304 x 1296, cut off at the edges of the picture, and `shift` how far the camera has turned since 08:00."""
    W, H, fps = 2304, 1296, 10.0
    points, normals = line_geometry({"line": view["line"], "inbound": view.get("inbound", "down")}, W, H)
    way, normals = ("in", normals) if view["count_mode"] == "inbound" else ("out", -normals)
    at = np.linspace(0, len(corners) - 1, 61)
    x, y = (np.interp(at, range(len(corners)), [c[k] + shift[k] for c in corners]) * size for k, size in ((0, W), (1, H)))
    nothing = (np.zeros((0, 4), np.float32), np.zeros(0, np.float32), np.zeros(0, int))
    steps = []
    for a, b in zip(x, y):
        x1, y1, x2, y2 = max(a - box[0] / 2, 0), max(b - box[1], 0), min(a + box[0] / 2, W), min(b, H)
        seen = x2 - x1 > 20 and y2 - y1 > 20
        steps.append((np.array([[x1, y1, x2, y2]], np.float32), np.array([0.9], np.float32), np.array([0])) if seen else nothing)
    steps += [nothing] * 60
    counter, trips = TripCounter(rule or TwoLineRule([(way, points, normals)], W, H), fps, W, H), []
    for n, det in enumerate(steps):
        near = [steps[n + k] for k in (round(s * fps) for s in STILL_OFFSETS_S) if 0 <= n + k < len(steps)]
        trips += counter.update(n, det, standing_flags(det, near))[1]
    return [t.direction for t in trips + counter.finish()]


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
        assert counted_ways(VIEW, corners) == ["in"] * counted, name


# Ways as the arrows of the survey PDFs of 2026-12-17 show them, as feet points in the picture of 08:00
WAYS = {
    "C6": {
        "M1, straight on from New Moor Street west": ([(.86, .18), (.62, .32), (.38, .52), (.20, .72), (.06, .90), (-.06, 1.02)], 1),
        "M3, from Saunders Place north": ([(1.02, .65), (.75, .70), (.52, .77), (.42, .88), (.37, 1.02)], 1),
        "M6, from Saunders Place south": ([(.12, .20), (.25, .27), (.26, .37), (.20, .50), (.10, .68), (-.05, .92)], 1),
        "M6, close to the kerb": ([(.14, .24), (.20, .38), (.12, .50), (.08, .62), (.03, .76), (-.05, .88)], 1),
        "M2, from New Moor Street west to the south": ([(.86, .18), (.60, .28), (.35, .40), (.15, .40), (-.04, .28)], 0),
        "M4, along Saunders Place to the south": ([(1.02, .60), (.70, .60), (.45, .52), (.20, .42), (-.04, .28)], 0),
        "M4, close to the camera": ([(1.02, .86), (.75, .82), (.50, .68), (.25, .50), (.06, .40), (-.04, .34)], 0),
        "M5, along Saunders Place to the north": ([(.03, .25), (.20, .28), (.40, .35), (.65, .38), (1.02, .45)], 0),
        "the wrong way out of New Moor Street east": ([(-.05, .98), (.10, .85), (.30, .60), (.60, .35), (.86, .20)], 0),
    },
    "C7": {
        "M1, along Central Road": ([(.10, .46), (.16, .55), (.28, .75), (.45, 1.02)], 1),
        "M1, close to the left kerb": ([(.035, .46), (.055, .56), (.10, .70), (.20, 1.02)], 1),
        "M1, in the lane beside the houses": ([(.20, .46), (.28, .51), (.42, .62), (.65, .80), (.90, 1.02)], 1),
        "M2, into Saunders Place": ([(.15, .46), (.25, .56), (.45, .62), (.70, .60), (.88, .50)], 1),
        "M3, out of Saunders Place": ([(.93, .55), (.80, .62), (.62, .78), (.50, 1.02)], 0),
        "M3, in a wide turn": ([(.86, .52), (.60, .60), (.40, .75), (.25, 1.02)], 0),
        "the wrong way into Central Road east": ([(.50, .95), (.30, .75), (.17, .57), (.10, .46)], 0),
    },
    "C9": {
        "M1, straight on": ([(.62, .18), (.45, .32), (.30, .48), (.15, .70), (.02, .95)], 1),
        "M1, close to the far kerb": ([(.50, .17), (.32, .28), (.16, .40), (.06, .52), (-.03, .66)], 1),
        "M1, in the lane close to the camera": ([(.70, .22), (.62, .38), (.52, .58), (.40, .80), (.30, 1.02)], 1),
        "M3, out of St Paul's Mawatha": ([(.84, .42), (.72, .46), (.55, .55), (.38, .72), (.20, .98)], 1),
        "M3, close to the pavement": ([(.80, .50), (.68, .55), (.58, .66), (.50, .82), (.44, 1.02)], 1),
        "M2, into St Paul's Mawatha": ([(.62, .18), (.58, .30), (.62, .40), (.72, .45), (.84, .44)], 0),
        "the wrong way up Sir Ratnajothi Mawatha": ([(.02, .95), (.15, .70), (.30, .48), (.45, .32), (.62, .18)], 0),
    },
}


@pytest.mark.parametrize("place, name", [(place, name) for place, ways in WAYS.items() for name in ways])
def test_c6_c7_and_c9_count_the_marked_directions_and_nobody_else(place, name):
    (view,), (corners, counted) = JUNCTION_SURVEYS[place][0]["views"], WAYS[place][name]
    turned = {"C6": (.017, -.025), "C7": (.020, -.007), "C9": (.028, .006)}[place]  # the camera at its furthest from 08:00
    way = {"C6": "out", "C7": "in", "C9": "out"}[place]
    for box in ((90, 150), (190, 210), (420, 380)):  # a motorbike, a three-wheeler or car, a lorry
        for shift in ((0.0, 0.0), turned):
            assert counted_ways(view, corners, box, shift) == [way] * counted, (box, shift)


@pytest.mark.parametrize("place, camera, way, made_of, title", [
    ("C6", "C21_Lens2", "out", ["M1", "M3", "M6"], "C6 Cordon Count, outbound total (Weekday)"),
    ("C7", "C18_Lens2", "in", ["M1", "M2"], "C7 Cordon Count, inbound total (Weekday)"),
    ("C9", "C36_Lens2", "out", ["M1", "M3"], "C9 Cordon Count, outbound total (Weekday)"),
])
def test_all_marked_directions_make_one_total(place, camera, way, made_of, title):
    one = card(9, [(2, "Car"), (3, "Bus"), (901, "Van")], date="2026-12-17", way=way, place=place, camera=camera)
    found = sheets([one], place)
    sheet = found["Weekday"]
    assert (sheet["name"], sheet["date"], sheet["weekday"]) == (f"{place}_Cordon_Weekday.csv", "2026-12-17", "Thursday")
    *movements, total = tabs(sheet["text"])
    assert total[0][0] == title and total[1][:2] == ["Made of", " + ".join(made_of)]
    assert total[3 + 8] == ["09:00", "09:15", "0", "0", "1", "0", "1", "0", "2", ""] and total[51][8] == "3"
    (shown,) = sheet["totals"]
    assert (shown["made_of"], shown["total"], shown["bins_counted"]) == (made_of, 3, 4)
    assert all(set(row[2:9]) == {""} for tab in movements for row in tab[3:])
    assert [v["count_mode"] for v in sheet["views"]] == [f"{way}bound"]


@pytest.mark.parametrize("place, camera, mode, inbound", [("C6", "C21_Lens2", "outbound", "up"), ("C7", "C18_Lens2", "inbound", "down"), ("C9", "C36_Lens2", "outbound", "up")])
def test_the_videos_of_c6_c7_and_c9(place, camera, mode, inbound):
    (view,), videos = JUNCTION_SURVEYS[place][0]["views"], JUNCTION_VIDEOS[place]
    assert [v["name"] for v in videos] == [f"{camera}_2026-12-17_{h:02d}-00_to_{h + 1:02d}-00.mp4" for h in range(7, 19)]
    assert len({v["url"] for v in videos}) == 12
    assert DATASET_SHARDS[place.lower()] == PRESET_FOLDER_VIDEOS[view["folder_id"]] == PRESET_FOLDER_VIDEOS[view.get("subfolder_id", view["folder_id"])] == videos
    for v in videos:
        assert (v["place_code"], v["count_mode"], v["inbound"], v["gates"], v["line"]) == (place, mode, inbound, [], view["line"])
        for known_by in (v["name"], v["url"]):
            line = detect_default_line_for_camera(known_by)
            assert (line["line"], line["inbound"], line["count_mode"]) == (view["line"], inbound, mode)
            assert detect_place_from_name(known_by)["place_code"] == place and not detect_default_gates_for_camera(known_by)


def test_c18_and_c21_filmed_other_places_on_other_days():
    assert detect_place_from_name("C18_Lens2_2026-12-19_08-00_to_09-00.mp4")["place_code"] == "C11"
    assert len(detect_default_gates_for_camera("C18_Lens2_2026-12-19_08-00_to_09-00.mp4")) == 3
    assert junction_view("C21_Lens1_2026-12-15_08-00_to_09-00.mp4")[0] == "J2"
    assert junction_view("C21_Lens1_2026-12-17_08-00_to_09-00.mp4") is None  # lens 1 of C6 is not counted


def test_junctions_and_cordon_points_are_listed_apart():
    assert [j["place_code"] for j in build_junctions([])] == ["J1", "J2", "J5", "J12"]
    assert [j["place_code"] for j in build_junctions([], "cordon")] == ["C3", "C5", "C6", "C7", "C9"]
    assert (place_kind("J2"), place_kind("c3"), place_kind("C5"), place_kind("C11"), place_kind("")) == ("junction", "cordon", "cordon", "", "")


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
    videos = DATASET_SHARDS["c3_c6_c7_j1_j12"]
    cordon = C3_VIDEOS + JUNCTION_VIDEOS["C6"] + JUNCTION_VIDEOS["C7"]
    assert videos[:36] == cordon and {v["place_code"] for v in videos[36:]} == {"J1", "J12"} and len(videos) == 36 + 48
    payload = get_presets_payload("c3_c6_c7_j1_j12")
    assert {p["place_code"] for p in payload["places"]} == {f["place_code"] for f in payload["folders"]} == {"C3", "C6", "C7", "J1", "J12"}
    other_pod = DATASET_SHARDS["s4_s5_j2_j5"]
    assert not {v["name"] for v in videos} & {v["name"] for v in other_pod}
    assert {v["name"] for v in videos + other_pod} == {v["name"] for v in cordon + DATASET_SHARDS["s4_s5_j1_j2_j5_j12"]}


def test_c3_of_tuesday_goes_to_the_weekday_file():
    found = sheets([card(9, [(10, "Car")]), card(8, [(5, "Bus"), (6, "Van")], no=2, date="2026-12-15", camera="C12_Lens2")])
    assert {k: (s["name"], s["date"], s["totals"][0]["total"]) for k, s in found.items()} == {
        "Weekday": ("C3_Cordon_Weekday.csv", "2026-12-15", 2), "Weekend": ("C3_Cordon_Weekend.csv", "2026-12-19", 1)
    }
    assert [(v["view"], v["camera"], v["counts"]) for v in found["Weekday"]["views"]] == [(4, "C12 Lens2", "inbound line (M2 + M3 + M7)")]
    assert not found["Weekday"]["notes"]


def test_c5_has_an_inbound_and_an_outbound_total_from_view_3():
    rows = [(5, "Car", "in"), (6, "Bus"), (7, "Van"), (901, "Motorbike", "in")]
    found = sheets([c5(7, rows), c5(7, [(5, "Car"), (6, "Freight"), (1000, "Bus")], lens=2, no=2)], "C5")["Weekday"]
    assert found["name"] == "C5_Cordon_Weekday.csv" and found["weekday"] == "Thursday"
    assert [(t["label"], t["made_of"], t["total"], t["bins_counted"]) for t in found["totals"]] == [
        ("Cordon count, inbound", ["M9", "M10"], 2, 4),
        ("Cordon count, outbound", ["M2", "M4", "M7", "M12"], 2, 4),
        ("Cordon count, inbound line of view 4", ["M4", "M5"], 3, 4),  # M4 is in the outbound total: never added
    ]
    *movements, inbound, outbound, view4 = tabs(found["text"])
    assert [t[0][0] for t in (inbound, outbound, view4)] == [
        "C5 Cordon Count, inbound total (Weekday)",
        "C5 Cordon Count, outbound total (Weekday)",
        "C5 Cordon Count, inbound line of view 4 (C1 Lens2), not part of the total (Weekday)",
    ]
    assert inbound[3][2:] == ["0", "0", "1", "0", "0", "0", "1", ""] and inbound[4][2] == "1" and outbound[3][8] == "2" and view4[4][8] == "1"
    assert len(movements) == 12 and all(set(row[2:9]) == {""} for tab in movements for row in tab[3:])
    remarks = {m["id"]: tab[3][9] for m, tab in zip(PLACE_OD_SPECS["C5"]["od_movements"].values(), movements)}
    assert remarks["M6"] == remarks["M8"] == "Not counted: the survey document draws no line for it"
    assert remarks["M9"] == "Not counted separately: one line counts M9 + M10 together as inbound"
    assert "M2 + M4 + M7 + M12 together" in remarks["M4"] and "M4 + M5 together as inbound" in remarks["M4"] and remarks["M1"] == "Not part of the cordon count"
    assert found["notes"] == [
        "The inbound total is without M6 + M8: the survey document draws no line for it.",
        "The inbound line of view 4 (M4 + M5) has a tab of its own and is not added to the inbound total.",
        "The outbound total includes M7 (external), which drives over the same line.",
    ]


def test_a_view_of_c5_that_is_not_counted_yet_stays_empty():
    found = sheets([c5(8, [(5, "Car")])], "C5")["Weekday"]
    assert [t["bins_counted"] for t in found["totals"]] == [4, 4, 0] and tabs(found["text"])[-1][51][2:9] == [""] * 7
    empty = sheets([], "C5")
    assert all(set(row[2:]) == {""} for s in empty.values() for t in tabs(s["text"]) for row in t[3:])
    assert [t["made_of"] for t in empty["Weekend"]["totals"]] == [["M6", "M8", "M9", "M10"], ["M2", "M4", "M12"]]


def test_the_videos_of_c5_and_of_c3_on_tuesday_have_the_lines_of_the_survey_documents():
    tuesday = [v for v in JUNCTION_VIDEOS["C3"] if v["date"] == "2026-12-15"]
    assert DATASET_SHARDS["c3_weekday"] == PRESET_FOLDER_VIDEOS[TUESDAY["folder_id"]] == tuesday and len(tuesday) == 12
    assert [(v["name"][:9], v["time_slot"][:2]) for v in JUNCTION_VIDEOS["C5"][:3]] == [("C1_Lens1_", "06"), ("C1_Lens2_", "06"), ("C1_Lens1_", "07")]
    assert DATASET_SHARDS["c5_c9_c3_weekday"] == JUNCTION_VIDEOS["C5"] + JUNCTION_VIDEOS["C9"] + tuesday and len(JUNCTION_VIDEOS["C5"]) == 28
    for view, place, mode, inbound in ((VIEW3, "C5", "both", "down"), (VIEW4, "C5", "inbound", "down"), (TUESDAY, "C3", "inbound", "down")):
        videos = PRESET_FOLDER_VIDEOS[view["folder_id"]]
        assert len(videos) == len(view["videos"]) and all(v["name"].startswith(view["camera"]) for v in videos)
        for v in videos:
            for key in (v["name"], v["url"]):
                line = detect_default_line_for_camera(key)
                assert (line["line"], line.get("lines"), line["count_mode"], line["inbound"]) == (view["line"], view.get("lines"), mode, inbound)
                assert detect_place_from_name(key)["place_code"] == place and detect_default_gates_for_camera(key) == []
    payload = get_presets_payload("s4_s5_j2_j5_c5_c9_c3_weekday")
    assert [p["place_code"] for p in payload["places"] if p["place_code"][0] == "C"] == ["C3", "C5", "C9"]
    assert [f["camera_id"] for f in payload["folders"] if f["place_code"][0] == "C"] == ["C12", "C1", "C1", "C36"] and len(payload["videos"]) == 167 + 52
    assert [f["camera_id"] for f in get_presets_payload("c3")["folders"]] == ["C16"]


@pytest.mark.parametrize(
    "view, way, seen, size",
    [
        (VIEW3, "in", [(.79, .47), (.77, .50), (.74, .56), (.69, .64), (.60, .76)], 90),
        (VIEW3, "in", [(.71, .46), (.66, .49), (.62, .52), (.57, .58), (.50, .66)], 90),  # cuts the corner
        (VIEW3, "out", [(.52, .58), (.57, .51), (.61, .46), (.64, .42), (.66, .39)], 90),
        (VIEW4, "in", [(.60, .44), (.62, .47), (.65, .51), (.72, .58), (.82, .70)], 70),
        (VIEW4, None, [(.82, .70), (.72, .58), (.65, .51), (.62, .47), (.60, .44)], 70),  # into Saunders Place north
        (TUESDAY, "in", [(.24, .55), (.29, .62), (.34, .72), (.41, .82), (.55, .95)], 130),
        (TUESDAY, None, [(.55, .95), (.41, .82), (.34, .72), (.29, .62), (.24, .55)], 130),
    ],
)
def test_who_the_lines_of_the_survey_documents_count(view, way, seen, size):
    box = (size, size)
    if view["count_mode"] != "both":
        assert counted_ways(view, seen, box) == [way] * bool(way)
        return
    rule = TwoLineRule(two_line_geometry({"line": view["line"], "lines": view["lines"], "inbound": "down"}, 2304, 1296), 2304, 1296)
    assert counted_ways(view, seen, box, rule=rule) == [way]


def test_other_cameras_and_days_are_not_c3_videos():
    assert junction_view("C22_Lens1_2026-12-19_07-00_to_08-00.mp4") is None
    assert junction_view("C16_Lens1_2026-12-12_07-00_to_08-00.mp4") is None
    assert junction_view(J2_VIDEOS[0]["name"])[0] == "J2"


def test_cordon_sheets_on_the_server():
    pytest.importorskip("torch")
    from fastapi.testclient import TestClient
    from backend.server import create_app

    client = TestClient(create_app(types.SimpleNamespace(streams=[card(9, [(10, "Car")])])))
    point, *others = client.get("/api/cordons").json()["cordons"]
    assert point["place_code"] == "C3" and [p["place_code"] for p in others] == ["C5", "C6", "C7", "C9"] and [s["name"] for s in point["sheets"]] == ["C3_Cordon_Weekday.csv", "C3_Cordon_Weekend.csv"]
    got = client.get("/api/cordons/C3_Cordon_Weekend.csv")
    assert got.status_code == 200 and "C3 Cordon Count, inbound total (Weekend)" in got.text
    assert client.get("/api/sheets/c3/weekend.csv").text == got.text
    assert client.get("/api/cordons/C3_Cordon_Sunday.csv").status_code == 404
    assert [j["place_code"] for j in client.get("/api/junctions").json()["junctions"]] == ["J1", "J2", "J5", "J12"]
