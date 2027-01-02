"""Corridor sheets (S1, S2, ...): the 15-minute counts in the layout of the THRIVE "Corridor" data entry workbooks.

One CSV per workbook, e.g. S4_Corridor_Weekend.csv with the tabs "Direction 1" and "Direction 2" one below the other, and
one per tab, e.g. S4_Corridor_Weekend_Direction_1.csv. Direction 1 is the inbound line, Direction 2 the outbound line.
Weekday or Weekend follows from the date of the video. A quarter of an hour that is not counted yet stays empty, so it
cannot be mistaken for "no vehicles".
"""

from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from datetime import date as Date
from typing import Any, Collection, Dict, Iterable, List, NamedTuple, Optional, Tuple

# (heading in the workbook, vehicle category of the counter)
SHEET_COLUMNS = (
    ("MCL", "Motorbike"),
    ("TWL", "Three-wheel"),
    ("Car", "Car"),
    ("Van / SUV / Jeep / Pickup", "Van"),
    ("Bus", "Bus"),
    ("Freight", "Freight"),
)
DAY_START_S, DAY_END_S, STEP_S = 7 * 3600, 19 * 3600, 15 * 60
BINS = (DAY_END_S - DAY_START_S) // STEP_S
SETTLED_S = 60.0  # vehicles are counted up to a minute after they passed: waiting ones may still come back into sight

Cells = List[Optional[List[int]]]  # per quarter of an hour: counts in SHEET_COLUMNS order, or None when not counted


def started_late(start_s: int, span_s: int, length_s: float, hours: Collection[int]) -> bool:
    """True for the first file of a day that is too short: a file ends on the hour, so the recording was started after the
    hour in the file name. `hours` are the start times of all files of this camera and day. Without a file for the next
    hour the recording may as well have been stopped early, and the file is taken to start on the hour."""
    return length_s < span_s - 30 and start_s + span_s in hours and start_s == min(hours)


def lead_seconds(length_s: float, span_s: float, late: bool = False) -> float:
    """The recorder closes a file on the hour and opens it a few seconds early, as the clock in the picture shows.
    Those first seconds are also the last ones of the file before."""
    early = length_s - span_s
    return early if late or -15 <= early <= 30 else 0.0


def interval_of(t_s: float, job: Dict[str, Any], late: bool = False, step_s: int = STEP_S) -> int:
    """The interval of the day in which second `t_s` of a video falls. Intervals begin where those of the data entry sheets do
    (07:30, 07:45, ...), also when the recording was started at 07:38. The few seconds that a file has before or after its
    hour belong to its first or last interval. Without a clock time, intervals begin with the video."""
    start = re.match(r"(\d+):(\d\d)(?::(\d\d))?", str(job.get("start_time") or ""))
    if not start:
        return int(t_s // step_s)
    begin, span_s = int(start[1]) * 3600 + int(start[2]) * 60 + int(start[3] or 0), int(job.get("named_minutes") or 0) * 60
    at = begin + t_s
    if span_s:
        at -= lead_seconds(float(job.get("minutes") or 60.0) * 60, span_s, late)
        at = min(max(at, begin), begin + span_s - 1)
    return int(at // step_s)


class Run(NamedTuple):
    """The counts of one video file."""

    no: int
    code: str
    date: str
    start_s: int                  # start of the hour in the file name, seconds of the day
    span_s: int                   # length according to the file name
    length_s: float               # real length of the video
    seen_s: float                 # counted up to this second of the video
    finished: bool
    mode: str                     # both / inbound / outbound
    version: int                  # counting method
    state: str
    rows: List[Dict[str, Any]]
    late: bool = False            # the recording was started after the hour in the file name

    @property
    def lead_s(self) -> float:
        return lead_seconds(self.length_s, self.span_s, self.late)

    def clock_s(self, t: float) -> float:
        return self.start_s + t - self.lead_s


def is_corridor(code: str) -> bool:
    return bool(re.fullmatch(r"S\d+", str(code or "").strip().upper()))


def day_type(day: str) -> str:
    return "Weekend" if Date.fromisoformat(day).weekday() >= 5 else "Weekday"


def run_of(s: Any, rows: List[Dict[str, Any]]) -> Optional[Run]:
    """The counts of one card of the workspace, or None when its file name does not tell the date and the hour."""
    job = s.job
    start = re.match(r"(\d\d):(\d\d)", str(job.get("start_time") or ""))
    if not (job.get("date") and start):
        return None
    length = float(job.get("minutes") or 60.0) * 60
    finished = s.state == "done"
    seen = length if finished else max(0.0, (s.done + 1) / max(s.fps, 1e-6)) if rows else 0.0
    return Run(
        int(job["no"]), str(job.get("place_code") or "").strip().upper(), str(job["date"]),
        int(start[1]) * 3600 + int(start[2]) * 60, int(job.get("named_minutes") or 60) * 60, length, seen, finished,
        s.count_mode, s.counting_version, s.state, list(rows),
    )


def runs_of(streams: Iterable[Any]) -> List[Run]:
    """The corridor videos among the cards of the workspace."""
    return [run for s in list(streams) if is_corridor(s.job.get("place_code")) and (run := run_of(s, s.rows))]


def best_runs(runs: Iterable[Run]) -> List[Run]:
    """One run per hour. Only the newest counting method that produced counts, so one sheet never mixes two methods."""
    runs = list(runs)
    newest = max((r.version for r in runs if r.rows), default=0)
    best: Dict[int, Run] = {}
    for r in sorted(runs, key=lambda r: r.no):
        if r.version != newest or not r.rows:
            r = r._replace(rows=[], seen_s=0.0, finished=False)
        old = best.get(r.start_s)
        if old is None or (r.finished, r.seen_s) > (old.finished, old.seen_s):
            best[r.start_s] = r
    return [
        best[k]._replace(late=started_late(k, best[k].span_s, best[k].length_s, best)) for k in sorted(best)
    ]


def counted_quarters(run: Run) -> List[int]:
    """The quarters of an hour (0 = 07:00) that this video has counted to the end."""
    ends = run.clock_s(run.seen_s) if run.finished else run.clock_s(run.seen_s) - SETTLED_S
    starts = {k: DAY_START_S + k * STEP_S for k in range(BINS)}
    return [
        k for k, a in starts.items()
        if run.start_s <= a < run.start_s + run.span_s and a + STEP_S > run.clock_s(0)
        and ((run.finished and ends > a) or ends >= a + STEP_S)
    ]


def quarter_of(run: Run, t: float) -> Optional[int]:
    """The quarter of an hour of a vehicle counted at second `t` of the video."""
    at = run.clock_s(t)
    if run.finished:
        at = min(at, run.start_s + run.span_s - 1)
    k = int((at - DAY_START_S) // STEP_S)
    return k if at >= run.start_s and 0 <= k < BINS else None


def gaps(run: Run) -> List[Tuple[int, str, str]]:
    """What the video does not show of its hour: (quarter of an hour it starts or ends in, short text, sentence)."""
    found = []
    begin, end = run.clock_s(0), run.clock_s(run.length_s)
    if run.late:
        found.append((begin, "from", "starts"))
    if run.finished and end < run.start_s + run.span_s - 30:
        found.append((end, "until", "ends"))
    return [
        (int((at - DAY_START_S) // STEP_S), f"{word} {hhmm(at)}", f"The video from {hhmm(run.start_s)} {verb} at {hhmm(at)}.")
        for at, word, verb in found
    ]


def sheet_cells(runs: Iterable[Run]) -> Dict[str, Cells]:
    """Direction ("in" / "out") -> counts per quarter of an hour from 07:00 to 19:00."""
    cells: Dict[str, Cells] = {"in": [None] * BINS, "out": [None] * BINS}
    names = [category for _, category in SHEET_COLUMNS]
    for run in runs:
        ways = {"both": ("in", "out"), "inbound": ("in",), "outbound": ("out",)}[run.mode]
        for k in counted_quarters(run):
            for way in ways:
                cells[way][k] = [0] * len(names)
        for row in run.rows:
            k = quarter_of(run, float(row["time_s"]))
            way, category = row.get("dir_key"), row.get("category")
            if k is None or way not in ways or category not in names:
                continue
            if (found := cells[way][k]) is not None:
                found[names.index(category)] += 1
    return cells


def hhmm(seconds: float) -> str:
    return f"{int(seconds) // 3600:02d}:{int(seconds) // 60 % 60:02d}"


def sheet_csv(code: str, kind: str, day: str, direction: int, cells: Cells) -> str:
    """One workbook tab: title and date, From / To (for the surveyor), headings, 48 quarters of an hour, totals."""
    buf = io.StringIO(newline="")
    w = csv.writer(buf)
    w.writerow([f"{code} Corridor Count: Direction {direction} ({kind})", "", "", "", "", "", "Date", day, ""])
    w.writerow(["From", "", "", "", "", "To", "", "", ""])
    w.writerow(["Start Time", "End Time", *(head for head, _ in SHEET_COLUMNS), "Total"])
    for k, counts in enumerate(cells):
        a = DAY_START_S + k * STEP_S
        w.writerow([hhmm(a), hhmm(a + STEP_S), *(counts + [sum(counts)] if counts is not None else [""] * 7)])
    counted = [c for c in cells if c is not None]
    totals = [sum(col) for col in zip(*counted)] if counted else []
    w.writerow(["Total", "", *(totals + [sum(totals)] if totals else [""] * 7)])
    return buf.getvalue()


def build_sheets(streams: Iterable[Any]) -> List[Dict[str, Any]]:
    """Every corridor and date with its two CSV files and how far counting has come."""
    groups: Dict[Tuple[str, str], List[Run]] = defaultdict(list)
    for run in runs_of(streams):
        groups[(run.code, run.date)].append(run)
    same_name = defaultdict(int)
    for code, day in groups:
        same_name[(code, day_type(day))] += 1

    sheets = []
    for (code, day), runs in sorted(groups.items()):
        chosen = best_runs(runs)
        cells = sheet_cells(chosen)
        stem = f"{code}_Corridor_{day_type(day)}" + (f"_{day}" if same_name[(code, day_type(day))] > 1 else "")
        sheets.append(
            {
                "place_code": code,
                "date": day,
                "weekday": Date.fromisoformat(day).strftime("%A"),
                "day_type": day_type(day),
                "hours": [
                    {
                        "video_no": r.no,
                        "hour": hhmm(r.start_s),
                        "state": r.state if r.rows or r.state in ("queued", "running", "throttled") else "not counted",
                        "pct": round(100.0 * min(1.0, r.seen_s / max(r.length_s, 1.0)), 1),
                    }
                    for r in chosen
                ],
                "bins": BINS,
                "bins_counted": sum(a is not None and b is not None for a, b in zip(cells["in"], cells["out"])),
                "notes": [sentence for r in chosen for _, _, sentence in gaps(r)],
                "files": [
                    {
                        "direction": n,
                        "label": label,
                        "name": f"{stem}_Direction_{n}.csv",
                        "total": sum(sum(c) for c in cells[way] if c is not None),
                        "text": sheet_csv(code, day_type(day), day, n, cells[way]),
                    }
                    for n, way, label in ((1, "in", "Inbound"), (2, "out", "Outbound"))
                ],
            }
        )
    return sheets


def corridor_codes(streams: Iterable[Any]) -> List[str]:
    return sorted({r.code for r in runs_of(streams)})


def workbooks(streams: Iterable[Any], code: str) -> List[Dict[str, Any]]:
    """The weekday and the weekend file of one corridor, both directions in each. Without videos of that kind of day the
    file is the empty form."""
    sheets = [s for s in build_sheets(streams) if s["place_code"] == code]
    books = []
    for kind in ("Weekday", "Weekend"):
        found = [s for s in sheets if s["day_type"] == kind]
        for s in found:
            name = s["files"][0]["name"].replace("_Direction_1", "")
            books.append({"day_type": kind, "date": s["date"], "name": name, "text": "\r\n".join(f["text"] for f in s["files"])})
        if not found:
            tabs = [sheet_csv(code, kind, "", n, [None] * BINS) for n in (1, 2)]
            books.append({"day_type": kind, "date": "", "name": f"{code}_Corridor_{kind}.csv", "text": "\r\n".join(tabs)})
    return books
