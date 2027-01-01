"""Corridor sheets: layout of the THRIVE workbook, quarter hours by the clock in the picture, weekday or weekend."""

import csv
import io
import types

from backend.corridor import best_runs, build_sheets, corridor_codes, day_type, runs_of, workbooks


def card(no, hour, rows=(), *, place="S4", date="2026-12-19", state="done", minutes=60.0, done=0, version=3, mode="both"):
    job = {"no": no, "place_code": place, "date": date, "start_time": f"{hour:02d}:00", "minutes": minutes, "named_minutes": 60}
    rows = [{"time_s": t, "dir_key": way, "category": kind} for t, way, kind in rows]
    return types.SimpleNamespace(job=job, state=state, done=done, fps=20.0, rows=rows, count_mode=mode, counting_version=version)


def table(sheets, direction=1):
    return list(csv.reader(io.StringIO(sheets[0]["files"][direction - 1]["text"])))


def test_layout():
    rows = table(build_sheets([card(1, 7, [(10, "in", "Car")])]))
    assert rows[0] == ["S4 Corridor Count: Direction 1 (Weekend)", "", "", "", "", "", "Date", "2026-12-19", ""]
    assert (rows[1][0], rows[1][5]) == ("From", "To")
    assert rows[2] == ["Start Time", "End Time", "MCL", "TWL", "Car", "Van / SUV / Jeep / Pickup", "Bus", "Freight", "Total"]
    assert len(rows) == 3 + 48 + 1 and rows[3][:2] == ["07:00", "07:15"] and rows[50][:2] == ["18:45", "19:00"]
    assert rows[51][0] == "Total"


def test_day_type_from_the_date():
    assert day_type("2026-12-19") == "Weekend" and day_type("2026-12-18") == "Weekday"
    assert [f["name"] for f in build_sheets([card(1, 7, date="2026-12-18")])[0]["files"]] == [
        "S4_Corridor_Weekday_Direction_1.csv", "S4_Corridor_Weekday_Direction_2.csv"
    ]


def test_columns_quarters_and_totals():
    got = [(1, "in", "Motorbike"), (2, "in", "Three-wheel"), (901, "in", "Van"), (3599, "in", "Freight"), (5, "out", "Bus")]
    sheets = build_sheets([card(1, 7, got)])
    one, two = table(sheets, 1), table(sheets, 2)
    assert one[3] == ["07:00", "07:15", "1", "1", "0", "0", "0", "0", "2"]
    assert one[4] == ["07:15", "07:30", "0", "0", "0", "1", "0", "0", "1"]
    assert one[6][7:] == ["1", "1"] and one[51][2:] == ["1", "1", "0", "1", "0", "1", "4"]
    assert two[3][6] == "1" and two[51][-1] == "1"
    assert one[7][2:] == [""] * 7  # 08:00 has not been counted: empty, not zero


def test_seconds_before_the_hour_belong_to_the_video_before():
    early = 3606 / 60  # the file starts 6 s before 08:00
    eight = card(2, 8, [(3, "in", "Car"), (7, "in", "Car"), (905, "in", "Bus"), (907, "in", "Bus")], minutes=early)
    rows = table(build_sheets([card(1, 7, [(3599, "in", "Car")]), eight]))
    assert rows[6][4] == "1" and rows[7][4] == "1"
    assert rows[7][6] == "1" and rows[8][6] == "1"


def test_running_video_shows_only_complete_quarters():
    run = card(1, 7, [(10, "in", "Car"), (1000, "in", "Car")], state="running", done=int(1500 * 20))
    sheets = build_sheets([run])
    rows = table(sheets)
    assert rows[3][4] == "1" and rows[4][4] == "" and sheets[0]["bins_counted"] == 1


def test_short_last_video_keeps_its_last_quarter_and_is_mentioned():
    sheet = build_sheets([card(12, 18, [(3400, "in", "Car")], minutes=3503 / 60)])[0]
    assert list(csv.reader(io.StringIO(sheet["files"][0]["text"])))[50][4] == "1"
    assert sheet["notes"] == ["The video from 18:00 ends at 18:58."]


def test_one_run_per_hour_and_no_mixed_methods():
    old, new = card(1, 7, [(1, "in", "Car")] * 9, version=2), card(97, 7, [(1, "in", "Car")], version=3)
    half = card(98, 7, [(1, "in", "Car")] * 2, version=3, state="paused", done=100)
    assert [(r.no, len(r.rows)) for r in best_runs(runs_of([old, half, new]))] == [(97, 1)]
    other = best_runs(runs_of([card(2, 8, [(1, "in", "Car")], version=2), new]))
    assert [(r.start_s // 3600, len(r.rows)) for r in other] == [(7, 1), (8, 0)]


def test_one_direction_runs_and_other_places():
    rows = build_sheets([card(1, 7, [(1, "in", "Car")], mode="inbound"), card(2, 7, [(1, "in", "Car")], place="C2")])
    assert len(rows) == 1 and table(rows, 2)[3][2:] == [""] * 7


def test_every_s4_and_s5_video_gets_its_two_lines():
    from backend.survey_presets import CAMERA_DEFAULT_LINES, S4_S5_VIDEOS, detect_default_line_for_camera

    assert len(S4_S5_VIDEOS) == 24
    for v in S4_S5_VIDEOS:
        lines = detect_default_line_for_camera(v["name"])["lines"]
        assert lines == detect_default_line_for_camera(v["url"])["lines"] == CAMERA_DEFAULT_LINES[v["camera_id"]]["lines"]


def test_a_recording_that_started_late_ends_on_the_hour():
    late = card(1, 7, [(1, "in", "Car"), (500, "in", "Bus"), (1298, "in", "Van")], minutes=1299 / 60)  # 07:38:21 - 08:00
    sheet = build_sheets([late, card(2, 8, [(1, "in", "Car")])])[0]
    rows = list(csv.reader(io.StringIO(sheet["files"][0]["text"])))
    assert rows[3][2:] == rows[4][2:] == [""] * 7  # 07:00 and 07:15 were not recorded: empty, not zero
    assert rows[5][2:] == ["0", "0", "1", "0", "0", "0", "1"] and rows[6][2:] == ["0", "0", "0", "1", "1", "0", "2"]
    assert rows[7][4] == "1" and sheet["bins_counted"] == 6
    assert sheet["notes"] == ["The video from 07:00 starts at 07:38."]


def test_only_the_first_video_of_a_day_can_start_late():
    alone = build_sheets([card(1, 7, [(1, "in", "Car")], minutes=20)])[0]
    assert table([alone])[3][4] == "1" and alone["notes"] == ["The video from 07:00 ends at 07:20."]
    later = [card(1, 7, [(1, "in", "Car")]), card(2, 8, [(1, "in", "Car")], minutes=20), card(3, 9, [(1, "in", "Car")])]
    assert table(build_sheets(later))[7][4] == "1"


def test_the_clock_on_the_card_of_a_late_recording():
    from backend.engine import Stream

    def stream(hour, minutes, hub, camera="Camera22_Lens1"):
        s = Stream.__new__(Stream)
        name = f"{camera}_2026-12-12_{hour:02d}-00_to_{hour + 1:02d}-00.mp4"
        s.job = {"name": name, "date": "2026-12-12", "start_time": f"{hour:02d}:00:00", "minutes": minutes, "named_minutes": 60}
        s.hub, s._late_start = hub, (None, None)
        hub.streams.append(s)
        return s

    hub = types.SimpleNamespace(streams=[])
    first = stream(7, 1299 / 60, hub)
    stream(8, 60.1, hub, camera="Camera22_Lens2")
    assert first.start_clock() == "07:00:00"  # the next hour of this camera is not loaded yet
    last = stream(8, 50.0, hub)
    assert first.start_clock() == "07:38:21" and last.start_clock() == "08:00:00"


def test_weekday_and_weekend_file_of_a_corridor():
    cards = [card(1, 7, [(1, "in", "Car"), (1, "out", "Bus")]), card(2, 7, [(1, "in", "Car")], place="S5")]
    assert corridor_codes(cards) == ["S4", "S5"]
    weekday, weekend = workbooks(cards, "S4")
    assert [(b["day_type"], b["date"], b["name"]) for b in (weekday, weekend)] == [
        ("Weekday", "", "S4_Corridor_Weekday.csv"), ("Weekend", "2026-12-19", "S4_Corridor_Weekend.csv")
    ]
    both = list(csv.reader(io.StringIO(weekend["text"])))
    tabs = [list(csv.reader(io.StringIO(f["text"]))) for f in build_sheets(cards)[0]["files"]]
    assert both == [*tabs[0], [], *tabs[1]]
    empty = list(csv.reader(io.StringIO(weekday["text"])))
    assert len(empty) == len(both) and empty[0][0] == "S4 Corridor Count: Direction 1 (Weekday)"
    assert all(set(row[2:]) == {""} for row in empty[3:52] + empty[56:])
