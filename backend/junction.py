"""Junction sheets (J1, J2, J5, J12): turning movements put together from several camera views, and cordon sheets (C3, C5, C6, C7,
C9): the traffic that enters or leaves the study area. In the layout of the THRIVE "Junction" and "Cordon" data entry workbooks.

One CSV per day type, e.g. J2_Junction_Weekend.csv: the tabs M1, M2, ... and "Junction total" of the workbook, one below
the other. A cordon file, e.g. C3_Cordon_Weekend.csv, ends with "Inbound total" instead (and "Outbound total" where there is
one). A line across the road counts that total, so the movements stay empty there, with the reason as their remark. Where a second
camera has a line for the same direction, its counts get a tab of their own and are not added.

Each quarter of an hour of a movement comes from one camera view. When two views show the same movement the first one in the
"sources" of JUNCTION_SURVEYS is used, and the other one only for quarters the first has not counted. They are never added up,
as both film the same vehicles. A quarter that no view has counted stays empty. A movement that the survey PDF marks in no
camera view has an empty tab with that reason as its remark, and the total of the junction is made of the other movements.
"""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import date as Date
from typing import Any, Dict, Iterable, List, NamedTuple, Optional, Tuple

from .corridor import (
    BINS,
    DAY_START_S,
    SHEET_COLUMNS,
    STEP_S,
    Cells,
    Run,
    best_runs,
    counted_quarters,
    day_type,
    gaps,
    hhmm,
    quarter_of,
    run_of,
    sheet_cells,
)
from .survey_presets import JUNCTION_SURVEYS, PLACE_BY_CODE, PLACE_OD_SPECS, junction_view, place_kind, what_a_view_counts

CATEGORIES = [category for _, category in SHEET_COLUMNS]


class Movement(NamedTuple):
    """One turning movement of one day."""

    id: str
    type: str                        # inbound / outbound / internal / external
    origin: str
    dest: str
    cells: Cells
    views: List[Optional[int]]       # per quarter of an hour: the camera view the counts come from
    by_view: Dict[int, Cells]        # what every view that shows this movement has counted
    not_counted: str                 # why no camera view counts it, or empty

    @property
    def totals(self) -> List[int]:
        return [sum(c[i] for c in self.cells if c is not None) for i in range(len(CATEGORIES))]


class Total(NamedTuple):
    """Movements that are added up in a tab of their own."""

    label: str
    tab: str                         # the heading of that tab, without the day type
    made_of: List[str]
    cells: Cells
    check: List[str]                 # per quarter of an hour: what is missing in it
    bins_counted: int

    @property
    def totals(self) -> List[int]:
        return [sum(c[i] for c in self.cells if c is not None) for i in range(len(CATEGORIES))]


def _added_up(label: str, tab: str, movements: List[Movement]) -> Total:
    cells: Cells = []
    check = []
    for k in range(BINS):
        found = [c for m in movements if (c := m.cells[k]) is not None]
        missing = len(movements) - len(found)
        cells.append([sum(col) for col in zip(*found)] if found else None)
        check.append(f"{missing} movement(s) empty" if missing else "")
    return Total(label, tab, [m.id for m in movements], cells, check, check.count(""))


def totals_of(
    code: str, movements: List[Movement], survey: Dict[str, Any], by_line: Dict[int, Dict[str, Cells]], partly: Dict[Tuple[int, int], str]
) -> List[Total]:
    """All movements of a junction, or the traffic that crosses a cordon. `by_line` has the counts of the camera views of a cordon
    point that count with a line ("in" / "out"), and `partly` a remark for a (view, quarter of an hour) that a video shows in part."""
    if place_kind(code) == "junction":
        counted = [m for m in movements if not m.not_counted]
        return [_added_up("Junction total", f"{code} Junction Count total, all movements", counted)]
    if not by_line:
        return [
            _added_up(f"Cordon count, {way}", f"{code} Cordon Count, {way} total", found)
            for way in ("inbound", "outbound")
            if (found := [m for m in movements if m.type == way])
        ]
    out = []
    for way in ("in", "out"):
        for n, view in enumerate(v for v in survey["views"] if way in v["counts"]):
            no, camera, cells = view["view"], view["camera"].replace("_", " "), by_line[view["view"]][way]
            what = f"{way}bound line of view {no}" if n else f"{way}bound"
            tab = f"{code} Cordon Count, {what} ({camera}), not part of the total" if n else f"{code} Cordon Count, {what} total"
            check = [partly.get((no, k), "") if c is not None else "" for k, c in enumerate(cells)]
            out.append(Total(f"Cordon count, {what}", tab, view["counts"][way], cells, check, sum(c is not None for c in cells)))
    return sorted(out, key=lambda t: "line of view" in t.label)


def line_notes(movements: List[Movement], survey: Dict[str, Any]) -> List[str]:
    """In which way the lines of a cordon point count something else than the inbound and outbound movements of the workbook."""
    notes = []
    for way in ("in", "out"):
        wanted = [m.id for m in movements if m.type == f"{way}bound"]
        first, *others = [v for v in survey["views"] if way in v["counts"]] or [None]
        if first is None:
            continue
        counted = first["counts"][way]
        if left := [m for m in wanted if m not in counted]:
            notes.append(f"The {way}bound total is without {' + '.join(left)}: the survey document draws no line for it.")
        if extra := [f"{m.id} ({m.type})" for m in movements if m.id in counted and m.id not in wanted]:
            notes.append(f"The {way}bound total includes {' + '.join(extra)}, which drives over the same line.")
        for view in others:
            ids = " + ".join(view["counts"][way])
            notes.append(f"The {way}bound line of view {view['view']} ({ids}) has a tab of its own and is not added to the {way}bound total.")
    return notes


def _heading(code: str, m: Movement) -> str:
    """The title of a tab, for example "C3 M2 Cordon Count: B to D" or "C3 M5 Turning Movement Count: D to D U-turn"."""
    what = "Junction" if place_kind(code) == "junction" else "Cordon" if m.type in ("inbound", "outbound") else "Turning Movement"
    return f"{code} {m.id} {what} Count: {m.origin} to {m.dest}" + (" U-turn" if m.origin == m.dest else "")


def view_cells(runs: Iterable[Run], movements: Iterable[str]) -> Dict[str, Cells]:
    """Movement -> counts per quarter of an hour, from the videos of one camera view."""
    cells: Dict[str, Cells] = {m: [None] * BINS for m in movements}
    for run in runs:
        for k in counted_quarters(run):
            for found in cells.values():
                found[k] = [0] * len(CATEGORIES)
        for row in run.rows:
            k = quarter_of(run, float(row["time_s"]))
            found = cells.get(str(row.get("movement_id")))
            if k is not None and found is not None and found[k] is not None and row.get("category") in CATEGORIES:
                found[k][CATEGORIES.index(row["category"])] += 1
    return cells


def combine(code: str, survey: Dict[str, Any], by_view: Dict[int, Dict[str, Cells]]) -> List[Movement]:
    """Every movement of the junction, each quarter of an hour from the best view that has counted it."""
    out = []
    for od, spec in PLACE_OD_SPECS[code]["od_movements"].items():
        m = spec["id"]
        sources = [v for v in survey["sources"].get(m, []) if v in by_view]
        views = [next((v for v in sources if by_view[v][m][k] is not None), None) for k in range(BINS)]
        cells = [by_view[v][m][k] if v is not None else None for k, v in enumerate(views)]
        origin, dest = od.split("->")
        crosses = spec["type"] in ("inbound", "outbound")
        ways = [(way, ids) for v in survey["views"] for way, ids in v.get("counts", {}).items() if m in ids]
        if lines := [f"one line counts {' + '.join(ids)} together as {way}bound" for way, ids in ways]:
            reason = f"Not counted separately: {', '.join(lines)}"
        elif place_kind(code) == "junction":
            reason = "" if sources else survey["not_counted"]
        else:
            reason = "Not counted: the survey document draws no line for it" if crosses else "Not part of the cordon count"
        out.append(Movement(m, spec["type"], origin, dest, cells, views, {v: by_view[v][m] for v in sources}, reason))
    return out


def _table(w: Any, cells: Cells, notes: List[str]) -> None:
    for k, counts in enumerate(cells):
        a = DAY_START_S + k * STEP_S
        w.writerow([hhmm(a), hhmm(a + STEP_S), *([*counts, sum(counts)] if counts is not None else [""] * 7), notes[k]])
    counted = [c for c in cells if c is not None]
    totals = [sum(col) for col in zip(*counted)]
    w.writerow(["Total", "", *([*totals, sum(totals)] if counted else [""] * 7), ""])


def sheet_csv(
    code: str, kind: str, day: str, movements: List[Movement], totals: List[Total], partly: Dict[Tuple[int, int], str]
) -> str:
    """The tabs of the workbook one below the other, with the same rows and columns. `partly` has a remark for a (camera
    view, quarter of an hour) that the video shows only in part."""
    labels = PLACE_OD_SPECS[code]["arm_labels"]
    heads = ["Start Time", "End Time", *(head for head, _ in SHEET_COLUMNS), "Total"]
    buf = io.StringIO(newline="")
    w = csv.writer(buf)
    for m in movements:
        w.writerow([f"{_heading(code, m)} ({kind})", "", "", "", "", "", "Date", day, "", ""])
        origin, dest = f"{m.origin}: {labels[m.origin]}", f"{m.dest}: {labels[m.dest]}"
        w.writerow(["From", origin, "", "", "", "To", dest, "", "", ""])
        w.writerow([*heads, "Remarks"])
        remarks = [[f"Camera view {v}", partly.get((v, k), "")] if v else [] for k, v in enumerate(m.views)]
        remarks[0].append(m.not_counted if day else "")
        _table(w, m.cells, [", ".join(filter(None, r)) for r in remarks])
        w.writerow([])

    for n, t in enumerate(totals):
        if n:
            w.writerow([])
        w.writerow([f"{t.tab} ({kind})", "", "", "", "", "", "Date", day, "", ""])
        w.writerow(["Made of", " + ".join(t.made_of), "", "", "", "", "", "", "", ""])
        w.writerow([*heads, "Check"])
        _table(w, t.cells, t.check)
    return buf.getvalue()


def junction_runs(streams: Iterable[Any]) -> Dict[Tuple[str, str], Dict[str, List[Run]]]:
    """(junction or cordon point, date) -> camera -> its videos among the cards of the workspace."""
    found: Dict[Tuple[str, str], Dict[str, List[Run]]] = defaultdict(lambda: defaultdict(list))
    for s in list(streams):
        view = junction_view(str(s.job.get("name") or ""))
        code = str(s.job.get("place_code") or "").strip().upper()
        if view and view[0] == code and (run := run_of(s, s.od_rows if view[1]["gates"] else s.rows)):
            found[(code, run.date)][view[1]["camera"]].append(run)
    return found


def _overlap(m: Movement) -> Optional[Dict[str, Any]]:
    """Two views of one movement side by side, over the quarters of an hour that both have counted."""
    if len(m.by_view) < 2:
        return None
    (v1, a), (v2, b) = list(m.by_view.items())[:2]
    both = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    if not both:
        return None
    return {"views": [v1, v2], "totals": [sum(map(sum, side)) for side in zip(*both)], "bins": len(both)}


def survey_of(code: str, kind: str, cameras: Iterable[str]) -> Dict[str, Any]:
    """The camera views of one day: the survey with most of these cameras. Without videos, the one of that kind of day."""
    used = set(cameras)
    return max(
        JUNCTION_SURVEYS[code], key=lambda s: (sum(v["camera"] in used for v in s["views"]), day_type(s["date"]) == kind)
    )


def _sheet(code: str, kind: str, day: str, runs: Dict[str, List[Run]], name: str) -> Dict[str, Any]:
    survey = survey_of(code, kind, runs)
    views = survey["views"]
    chosen = {v["view"]: best_runs(runs.get(v["camera"], [])) for v in views}
    movements = combine(code, survey, {v["view"]: view_cells(chosen[v["view"]], v["movements"]) for v in views})
    missing = [(view, *gap) for view, found in chosen.items() for run in found for gap in gaps(run)]
    partly = {(view, k): text for view, k, text, _ in missing}
    by_line = {v["view"]: sheet_cells(chosen[v["view"]]) for v in views if "counts" in v and day}
    totals = totals_of(code, movements, survey, by_line, partly)
    if not day and place_kind(code) == "cordon":  # the empty form of the workbook
        totals = [t._replace(check=[""] * BINS) for t in totals]
    return {
        "day_type": kind,
        "date": day,
        "weekday": Date.fromisoformat(day).strftime("%A") if day else "",
        "name": name,
        "bins": BINS,
        "bins_counted": min(t.bins_counted for t in totals),
        "totals": [
            {
                "label": t.label,
                "made_of": t.made_of,
                "counts": dict(zip(CATEGORIES, t.totals)),
                "total": sum(t.totals),
                "bins_counted": t.bins_counted,
            }
            for t in totals
        ],
        "movements": [
            {
                "id": m.id,
                "type": m.type,
                "origin": m.origin,
                "dest": m.dest,
                "counts": dict(zip(CATEGORIES, m.totals)),
                "total": sum(m.totals),
                "bins_counted": sum(c is not None for c in m.cells),
                "views": sorted({v for v in m.views if v is not None}),
                "overlap": _overlap(m),
            }
            for m in movements
            if m.by_view
        ],
        "views": [
            {
                "view": v["view"],
                "camera": v["camera"].replace("_", " "),
                "movements": v["movements"],
                "count_mode": v.get("count_mode", ""),
                "counts": what_a_view_counts(v),
                "hours": [
                    {
                        "video_no": r.no,
                        "hour": hhmm(r.start_s),
                        "state": r.state if r.rows or r.state in ("queued", "running", "throttled") else "not counted",
                        "pct": round(100.0 * min(1.0, r.seen_s / max(r.length_s, 1.0)), 1),
                    }
                    for r in chosen[v["view"]]
                ],
            }
            for v in views
        ],
        "notes": [f"View {view}: {sentence[0].lower()}{sentence[1:]}" for view, _, _, sentence in missing]
        + [
            f"{m.id} ({m.origin} to {m.dest}): {m.not_counted[0].lower()}{m.not_counted[1:]}."
            for m in movements
            if m.not_counted and place_kind(code) == "junction"
        ]
        + (line_notes(movements, survey) if by_line else []),
        "text": sheet_csv(code, kind, day, movements, totals, partly),
    }


def build_junctions(streams: Iterable[Any], kind_of_place: str = "junction") -> List[Dict[str, Any]]:
    """Every junction (or "cordon" point) with a weekday and a weekend sheet. Without videos of that kind of day the sheet is
    the empty form."""
    runs = junction_runs(streams)
    out = []
    for code in JUNCTION_SURVEYS:
        if place_kind(code) != kind_of_place:
            continue
        sheets = []
        for kind in ("Weekday", "Weekend"):
            days = sorted(day for c, day in runs if c == code and day_type(day) == kind)
            for day in days or [""]:
                name = f"{code}_{kind_of_place.capitalize()}_{kind}" + (f"_{day}" if len(days) > 1 else "") + ".csv"
                sheets.append(_sheet(code, kind, day, runs.get((code, day), {}), name))
        out.append(
            {
                "place_code": code,
                "name": PLACE_BY_CODE[code]["name"],
                "arms": PLACE_OD_SPECS[code]["arm_labels"],
                "sheets": sheets,
            }
        )
    return out
