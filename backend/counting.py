"""Trip-based vehicle counting: every vehicle that drives through the view is counted once and given a direction.

Same method as the "Vehicle Count without Counting Lines" notebook, running as a stream:
  1. Track   - boxes are linked into one path per vehicle.
  2. Re-join - a path broken by an occlusion is joined again, so the vehicle keeps its entry road and one count.
  3. Count   - a vehicle must have clearly moved. Parked vehicles and signs stay in place and are ignored.

The gates / yellow line no longer decide WHETHER a vehicle counts, only WHICH direction it gets. A vehicle that
passes beside the end of a gate, first appears inside the junction, or disappears just before its exit gate is
matched to the road it is coming from / heading to instead of being dropped.

The camera views of a junction (J1, J2, ...) count differently: every movement has two lines of its own, and only a vehicle that
drives over both of them, the first one first, is counted (MovementLinesRule).
"""

from __future__ import annotations

import math
from collections import deque
from typing import Any, Callable, Deque, Dict, List, NamedTuple, Optional, Sequence, Tuple

import numpy as np
from scipy.ndimage import median_filter
from scipy.optimize import linear_sum_assignment

from .config import COLUMNS

BIKE = COLUMNS.index("Motorbike")
COUNTING_VERSION = 4  # stored with every run: counts of different versions are never mixed inside one video
MOVEMENT_LINES_VERSION = 5  # the same for the videos of a junction, which are counted by two lines per movement

MOVE_MIN = 0.7        # A vehicle counts after moving 0.7 x its own size
MIN_FRAMES = 5        # ...seen in at least this many frames while moving
JOIN_MOVING_S = 3.0   # Re-join a moving vehicle hidden for up to 3 s
JOIN_STILL_S = 45.0   # Re-join a waiting vehicle hidden for up to 45 s
STILL_SHARE = 0.20    # Box found in the same place in 20% of nearby moments = standing
STILL_OFFSETS_S = (-15, -13, -11, -9, -7, -5, -3, 3, 5, 7, 9, 11, 13, 15)
LOOKAHEAD_S = 15.0    # Counting runs this far behind detection, so it can tell standing from moving vehicles
SETTLE_S = 0.6        # Age at which a new track has a known speed and may continue an older one
TRIM_STEPS = 600      # Standing and already counted vehicles do not keep a longer history than this
HALVES_S = 10.0       # A path lost inside the junction waits this long for its other half before it is counted alone
PARTS_S = 60.0        # A path that met only the first line of a movement is kept this long for its other half
REACH = 1.5           # A vehicle first seen, or lost, this many of its own lengths from a line of its movement drove over it
HIDDEN_S = 2.0        # Hidden between the lines for longer than this, it was waiting: it turns up again where it was lost

Point = Tuple[float, float]
Detections = Tuple[np.ndarray, np.ndarray, np.ndarray]  # boxes (n,4), confidence (n), class index in COLUMNS (n)


class Trip(NamedTuple):
    """One counted vehicle."""

    track: "Track"
    direction: str               # line mode: "in" / "out"; gate mode: movement type
    step: int                    # step at which it left the junction / passed the line
    origin: str = ""
    dest: str = ""
    movement: Optional[Dict[str, str]] = None
    inferred: bool = False       # True when the entry or exit road was worked out from the path, not a gate crossing


# ==================== Box geometry ====================

def overlaps(a: np.ndarray, b: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """IoU, share of the smaller box covered, and area ratio for every pair."""
    wh = np.clip(np.minimum(a[:, None, 2:], b[None, :, 2:]) - np.maximum(a[:, None, :2], b[None, :, :2]), 0, None)
    inter = wh[..., 0] * wh[..., 1]
    aa = ((a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1]))[:, None]
    ab = ((b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1]))[None]
    small, large = np.minimum(aa, ab), np.maximum(aa, ab)
    return inter / (aa + ab - inter + 1e-6), inter / (small + 1e-6), small / (large + 1e-6)


def centre(b: np.ndarray) -> np.ndarray:
    return (b[..., :2] + b[..., 2:]) / 2


def size(b: np.ndarray) -> np.ndarray:
    return np.sqrt(np.maximum((b[..., 2] - b[..., 0]) * (b[..., 3] - b[..., 1]), 1))


def standing_flags(now: Detections, near: Sequence[Detections]) -> np.ndarray:
    """True for boxes that also exist in the same place seconds earlier and later: parked vehicles, signs, shop fronts."""
    box, _, cls = now
    if not len(box) or len(near) < 4:
        return np.zeros(len(box), bool)
    other = np.concatenate([d[0] for d in near])
    if not len(other):
        return np.zeros(len(box), bool)
    other_cls = np.concatenate([d[2] for d in near])
    which = np.repeat(np.arange(len(near)), [len(d[0]) for d in near])
    iou, ios, ratio = overlaps(box, other)
    smaller = size(box)[:, None] <= size(other)[None]  # partly hidden parked vehicle
    same = ((iou > 0.55) | ((ios > 0.85) & (ratio > 0.25) & smaller)) & ((cls == BIKE)[:, None] == (other_cls == BIKE)[None])
    seen = np.zeros((len(box), len(near)), bool)
    r, c = np.nonzero(same)
    seen[r, which[c]] = True
    return seen.mean(1) >= STILL_SHARE


# ==================== One vehicle ====================

class Track:
    """The path of one vehicle, including the parts re-joined after an occlusion."""

    def __init__(self, tid: int) -> None:
        self.id = tid
        self.f: List[int] = []
        self.box: List[np.ndarray] = []
        self.conf: List[float] = []
        self.cls: List[int] = []
        self.still: List[bool] = []
        self.feet: List[Point] = []       # ground contact point per frame
        self.v = np.zeros(2)              # px per step
        self.bike = 0.0
        self.votes = np.zeros(len(COLUMNS))
        self.views: List[Tuple[float, int, np.ndarray]] = []   # best pictures (score, frame, crop)
        self.settled = False              # old enough to be judged
        self.trimmed = False              # the start of the path was dropped
        # position relative to the gates / line
        self.checked = 0                  # path points already tested
        self.path: List[Point] = []       # smoothed ground path
        self.origin = ""
        self.origin_step = 0
        self.exit: Optional[Tuple[str, int, bool]] = None   # (arm or direction, step, inferred), not yet confirmed as a trip
        self.beside: Optional[int] = None  # step at which it drove out beside the end of a gate
        self.deepest = 0.0                # furthest distance from the entry gate (U-turns)
        self.over: Dict[str, int] = {}    # movement -> step at which it drove over the first line of that movement
        self.only_second: Dict[str, int] = {}  # movement -> step at which it met the second line without the first
        self.inside = False
        self.trip: Optional[Trip] = None
        self.duplicate = False
        self.info: Dict[str, Any] = {}    # free for the caller (drawing, table rows)

    @property
    def closed_for_counting(self) -> bool:
        return self.trip is not None or self.duplicate

    def is_bike(self) -> bool:
        return self.votes[BIKE] > 0.5 * self.votes.sum()

    def category(self) -> str:
        return COLUMNS[int(self.votes.argmax())]


def _alike(a: Track, b: Track) -> bool:
    """Both tracks show the same kind of vehicle. Cars and vans are easily mixed up while they are partly hidden."""
    cars = ("Car", "Van")
    return a.category() == b.category() or (a.category() in cars and b.category() in cars)


# ==================== Which road did it come from, where did it go ====================

def _toward(p: Point, heading: Point, q: Point) -> float:
    """Cosine between a heading and the direction p -> q."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    n = math.hypot(dx, dy) * math.hypot(*heading)
    return (dx * heading[0] + dy * heading[1]) / n if n > 1e-6 else 0.0


class Boundary:
    """A gate or counting line made of straight segments."""

    def __init__(self, name: str, points: np.ndarray, inside: Point) -> None:
        self.name = name
        pts = [(float(x), float(y)) for x, y in points]
        self.middle: Point = (sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts))
        self.segments: List[Tuple[Point, Point, Point]] = []
        for a, b in zip(pts[:-1], pts[1:]):
            n = (-(b[1] - a[1]), b[0] - a[0])
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if n[0] * (inside[0] - mid[0]) + n[1] * (inside[1] - mid[1]) < 0:
                n = (-n[0], -n[1])
            self.segments.append((a, b, n))

    def crossing(self, p: Point, q: Point) -> Optional[Tuple[float, bool, Point]]:
        """(position along p->q, True when crossing inward, inward direction of that segment), or None."""
        rx, ry = q[0] - p[0], q[1] - p[1]
        best: Optional[Tuple[float, bool, Point]] = None
        for a, b, n in self.segments:
            dx, dy, wx, wy = b[0] - a[0], b[1] - a[1], a[0] - p[0], a[1] - p[1]
            den = rx * dy - ry * dx
            if abs(den) < 1e-9:
                continue
            u, v = (wx * dy - wy * dx) / den, (wx * ry - wy * rx) / den
            if 0 <= u <= 1 and 0 <= v <= 1 and (best is None or u < best[0]):
                best = (u, rx * n[0] + ry * n[1] > 0, n)
        return best

    def nearest(self, p: Point) -> Tuple[float, Point, Optional[Point]]:
        """Distance to the boundary, its closest point, and the outward direction there when p is on the outer side."""
        best: Tuple[float, Point, Optional[Point]] = (math.inf, p, None)
        for a, b, n in self.segments:
            dx, dy = b[0] - a[0], b[1] - a[1]
            t = min(1.0, max(0.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy + 1e-9)))
            c = (a[0] + t * dx, a[1] + t * dy)
            d = math.dist(p, c)
            if d < best[0]:
                best = (d, c, (-n[0], -n[1]) if (p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1] < 0 else None)
        return best


def _convex_hull(points: List[Point]) -> List[Point]:
    pts = sorted(set(points))

    def half(seq: Sequence[Point]) -> List[Point]:
        out: List[Point] = []
        for p in seq:
            while len(out) >= 2 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]

    return half(pts) + half(pts[::-1])


def _heading(path: Sequence[Point], own: float, at_start: bool) -> Point:
    """Direction of travel at one end of a path, measured over about one vehicle length."""
    seq = path if at_start else path[::-1]
    p = seq[0]
    q = next((c for c in seq if math.hypot(c[0] - p[0], c[1] - p[1]) >= own), seq[-1])
    return (q[0] - p[0], q[1] - p[1]) if at_start else (p[0] - q[0], p[1] - q[1])


class GateRule:
    """Origin -> destination by arm gates A..E.

    A vehicle that drives squarely through a gate gets that road. For all others (passing beside a gate, along it, first
    seen or lost inside the junction) the road is the gate that best fits where the path starts or ends and its heading.

    `movement(origin, dest, observed)` gives the survey movement or None. `observed` is True when the vehicle was seen
    entering from that road, which also allows directions the survey table lists as one-way.
    """

    def __init__(
        self,
        gates: List[Tuple[str, np.ndarray, str]],
        movement: Callable[[str, str, bool], Optional[Dict[str, str]]],
        entry_only: Sequence[str],
        exit_only: Sequence[str],
        uturn_arms: Sequence[str],
        fps: float,
        width: int,
        height: int,
    ) -> None:
        mid = np.mean([p.mean(axis=0) for _, p, _ in gates], axis=0)
        inside = (float(mid[0]), float(mid[1]))
        self.gates = [Boundary(arm, pts, inside) for arm, pts, _ in gates]
        self.by_arm = {g.name: g for g in self.gates}
        self.movement = movement
        self.uturn_arms = set(uturn_arms)
        self.fps = fps
        self.scale = float(max(width, height))
        self.hull = _convex_hull([(float(x), float(y)) for _, pts, _ in gates for x, y in pts])
        self.seen: set = set()  # (origin, dest) driven through both gates in this video
        self.no_exit, self.no_entry = self._one_way(entry_only), self._one_way(exit_only)
        arms = list(self.by_arm)
        self.can_enter = {o for o in arms if any(movement(o, d, True) for d in arms)}
        self.can_exit = {d for d in arms if any(movement(o, d, True) for o in arms)}

    def _one_way(self, arms: Sequence[str]) -> Dict[str, List[Boundary]]:
        """Roads closed in one direction, with the open gates that touch theirs: the vehicle really used one of those."""
        ends = {g.name: [p for a, b, _ in g.segments for p in (a, b)] for g in self.gates}
        return {
            arm: [
                g for g in self.gates
                if g.name not in arms and min(math.dist(p, q) for p in ends[arm] for q in ends[g.name]) < 0.05 * self.scale
            ]
            for arm in arms if arm in ends
        }

    def contains(self, p: Point) -> bool:
        return all(
            (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= 0
            for a, b in zip(self.hull, self.hull[1:] + self.hull[:1])
        )

    def _gap(self, g: Boundary, p: Point, heading: Point) -> Tuple[float, float]:
        """How badly a gate fits one end of the path (`heading` points out of the junction), and how much of the way
        between them was not seen. A vehicle that is already past the gate has nothing left to drive."""
        d, at, out = g.nearest(p)
        if d <= 1.0:
            return d, 0.0
        if out and not self.contains(p):
            past = _toward(at, heading, p)
            return d * (3.0 - past - _toward(at, out, p)), max(0.0, d - 0.17 * self.scale) if past > 0.5 else d
        return d * (3.0 - 2.0 * _toward(p, heading, at)), d

    def _roads(self, p: Point, heading: Point, closed: Dict[str, List[Boundary]]) -> Dict[str, Tuple[float, float]]:
        """(cost, distance not seen) of every road for one end of the path."""
        cost: Dict[str, Tuple[float, float]] = {}
        for g in self.gates:
            gap = self._gap(g, p, heading)
            for name in [o.name for o in closed[g.name]] if closed.get(g.name) else [g.name]:
                cost[name] = min(gap, cost.get(name, (math.inf, math.inf)))
        return cost

    def _open(self, arm: str, p: Point, heading: Point, closed: Dict[str, List[Boundary]]) -> str:
        """The road used by a vehicle that crossed the gate of `arm`."""
        near = closed.get(arm)
        return min(near, key=lambda g: self._gap(g, p, heading)).name if near else arm

    def _back(self, t: Track) -> Tuple[Point, Point]:
        """Where the vehicle started to drive, and the direction it came from."""
        k = next((k for k in range(len(t.path) - 3) if not any(t.still[k : k + 3])), 0)  # skip waiting at the start
        x, y = _heading(t.path[k:], float(size(t.box[k])), at_start=True)
        return t.path[k], (-x, -y)

    def _ahead(self, t: Track) -> Point:
        return _heading(t.path, float(size(t.box[-1])), at_start=False)

    def _stood_on(self, g: Boundary, t: Track) -> bool:
        d, _, out = g.nearest(self._back(t)[0])
        return out is None or d < 0.5 * float(size(t.box[0]))

    def start(self, t: Track, p: Point) -> None:
        t.inside = self.contains(p)

    def advance(self, t: Track, p: Point, q: Point, step: int) -> None:
        """Follows one step of the path; sets t.origin on entry and t.exit when the vehicle leaves the junction."""
        hits = sorted((hit[0], g.name, hit[1], hit[2]) for g in self.gates if (hit := g.crossing(p, q)))
        was, t.inside = t.inside, self.contains(q)
        if t.origin in self.uturn_arms:
            t.deepest = max(t.deepest, self.by_arm[t.origin].nearest(q)[0])
        for _, arm, inward, normal in hits:
            ahead = self._ahead(t)
            square = abs(_toward((0.0, 0.0), ahead, normal)) >= 0.5
            if inward:
                if square:
                    arm = self._open(arm, *self._back(t), self.no_entry)
                else:  # slid in along the gate: decided by where it came from
                    roads = self._roads(*self._back(t), self.no_entry)
                    arm = min(roads, key=lambda r: roads[r])
                if arm not in self.can_enter:
                    continue
                t.origin, t.origin_step, t.deepest, t.exit, t.beside = arm, step, 0.0, None, None
                continue
            shut = arm in self.no_exit and not self.no_exit[arm]
            arm = self._open(arm, q, ahead, self.no_exit)
            if not square or arm not in self.can_exit:
                t.beside = step
            elif arm == t.origin:
                if arm in self.uturn_arms and step - t.origin_step >= 2.0 * self.fps and t.deepest >= 0.10 * self.scale:
                    t.exit = t.exit or (arm, step, False)  # U-turn: real travel into the junction, not stop-line jitter
                elif self._stood_on(self.by_arm[arm], t):
                    t.origin, t.exit = "", (arm, step, True)  # waited on the gate line, then left through it
                else:
                    t.beside = step
            elif t.origin or not shut:
                t.exit = t.exit or (arm, step, False)
        if t.inside:
            t.beside = None
        elif was and not hits:
            t.beside = step  # drove out beside the end of a gate; which road it took is judged when it is out of sight

    def _origins(self, t: Track, dest: str) -> List[Tuple[float, float, str, Dict[str, str]]]:
        """Roads the vehicle can have come from, best first."""
        found = []
        for name, (cost, unseen) in self._roads(*self._back(t), self.no_entry).items():
            if name == dest:
                continue
            mv = self.movement(name, dest, False)
            if mv is None and (name, dest) in self.seen:  # against the survey table, but others do drive it here
                cost, mv = 2.0 * cost + 0.05 * self.scale, self.movement(name, dest, True)
            if mv:
                found.append((cost, unseen, name, mv))
        return sorted(found, key=lambda c: c[0])

    def leave(self, t: Track) -> Optional[Trip]:
        """The trip of a vehicle that has left through t.exit."""
        assert t.exit is not None
        arm, step, inferred = t.exit
        if t.origin:
            origin, mv = t.origin, self.movement(t.origin, arm, True)
            if mv and not inferred:
                self.seen.add((origin, arm))
        else:
            best = self._origins(t, arm)
            if not best:
                return None
            _, _, origin, mv = best[0]
            inferred = True
        return Trip(t, mv["type"], step, origin, arm, mv, inferred) if mv else None

    def finish(self, t: Track) -> Optional[Trip]:
        """No clear exit through a gate: the movement that fits the whole path, if at least half of the way was seen."""
        if len(t.path) < 2:
            return None
        p, q = self._back(t)[0], t.path[-1]
        covered = math.dist(p, q)
        best: Optional[Tuple[float, str, str, Dict[str, str]]] = None
        for dest, (left, unseen) in self._roads(t.path[-1], self._ahead(t), self.no_exit).items():
            if dest in self.no_exit:
                continue
            options = self._origins(t, dest)[:1]
            if t.origin and t.origin != dest:
                mv = self.movement(t.origin, dest, True)
                options = [(0.0, 0.0, t.origin, mv)] if mv else []
            for cost, before, origin, mv in options:
                (ax, ay), (bx, by) = self.by_arm[origin].middle, self.by_arm[dest].middle
                onward = (q[0] - p[0]) * (bx - ax) + (q[1] - p[1]) * (by - ay) > 0
                enough = before + unseen <= covered or (unseen == 0 and covered > 0.2 * self.scale)
                if onward and enough and (best is None or cost + left < best[0]):
                    best = (cost + left, origin, dest, mv)
        step = t.f[-1] if t.beside is None else t.beside
        return Trip(t, best[3]["type"], step, best[1], best[2], best[3], True) if best else None


class LineRule:
    """Inbound / outbound by one yellow line. `normals` point to the inbound side."""

    def __init__(self, points: np.ndarray, normals: np.ndarray, width: int, height: int) -> None:
        mid = points.mean(axis=0) + normals.mean(axis=0) * float(max(width, height))
        self.line = Boundary("line", points, (float(mid[0]), float(mid[1])))
        self.scale = float(max(width, height))
        self.length = float(np.linalg.norm(points[-1] - points[0]))

    def start(self, t: Track, p: Point) -> None:
        pass

    def advance(self, t: Track, p: Point, q: Point, step: int) -> None:
        hit = self.line.crossing(p, q)
        if hit:
            t.exit = ("in" if hit[1] else "out", step, False)  # last crossing wins until the vehicle has clearly moved

    def leave(self, t: Track) -> Optional[Trip]:
        assert t.exit is not None
        return Trip(t, t.exit[0], t.exit[1])

    def finish(self, t: Track) -> Optional[Trip]:
        """Seen on one side only (hidden at the line, or line drawn too short): follow its path straight on."""
        if len(t.path) < 2:
            return None
        p, q = t.path[0], t.path[-1]
        dx, dy = q[0] - p[0], q[1] - p[1]
        far = math.hypot(dx, dy)
        reach = min(far, 0.25 * self.scale) / max(far, 1e-6)   # at most as far again as it was seen to drive
        a, b = (p[0] - dx * reach, p[1] - dy * reach), (q[0] + dx * reach, q[1] + dy * reach)
        hit = self.line.crossing(a, b)
        return Trip(t, "in" if hit[1] else "out", t.f[-1], inferred=True) if hit else None


def _past_the_edge(points: np.ndarray, width: int, height: int) -> np.ndarray:
    """A line that ends at the picture edge goes on outside the picture: vehicles cut by the edge still cross it."""
    points = np.array(points, float)
    for end, inner in ((0, 1), (-1, -2)):
        x, y = points[end]
        if min(x, width - x) < 0.01 * width or min(y, height - y) < 0.01 * height:
            out = points[end] - points[inner]
            points[end] += out / np.hypot(*out) * 0.25 * max(width, height)
    return points


class TwoLineRule:
    """Two carriageways, each with its own line: an inbound line and an outbound line.

    A line counts only vehicles that cross it in its own direction. So a line can lie where vehicles on its carriageway are
    seen best, can reach past the kerb, and a box that jumps around on the other carriageway never counts for it.
    `lines` holds (direction "in" / "out", points, normals that point the way the traffic on this line drives).
    """

    EDGE_STEPS = 6  # a vehicle already in sight when the video starts was counted in the video before

    def __init__(self, lines: Sequence[Tuple[str, np.ndarray, np.ndarray]], width: int, height: int) -> None:
        self.scale = float(max(width, height))
        self.lines: List[Tuple[str, Boundary]] = []
        for way, points, normals in lines:
            ahead = points.mean(axis=0) + normals.mean(axis=0) * self.scale
            self.lines.append((way, Boundary(way, _past_the_edge(points, width, height), (float(ahead[0]), float(ahead[1])))))

    def start(self, t: Track, p: Point) -> None:
        pass

    def progress(self, way: str, p: Point) -> float:
        """How far p lies past the middle of a line, along the traffic of that line (negative: still before it)."""
        line = next(b for name, b in self.lines if name == way)
        return sum((p[0] - line.middle[0]) * n[0] + (p[1] - line.middle[1]) * n[1] for _, _, n in line.segments)

    def crossed(self, p: Point, q: Point) -> Optional[str]:
        """Direction of the line that p -> q crosses the right way."""
        hits = [(hit[0], way) for way, line in self.lines if (hit := line.crossing(p, q)) and hit[1]]
        return min(hits)[1] if hits else None

    def advance(self, t: Track, p: Point, q: Point, step: int) -> None:
        way = self.crossed(p, q)
        if way:
            t.exit = (way, step, False)

    def leave(self, t: Track) -> Optional[Trip]:
        assert t.exit is not None
        return Trip(t, t.exit[0], t.exit[1])

    def finish(self, t: Track) -> Optional[Trip]:
        """Hidden behind another vehicle while it passed the line: first seen driving just behind it, or lost just before it.
        One that started from a parking place, or that the start or end of the video cut off, did not pass unseen."""
        for at_start, cut_off in ((True, t.f[0] < self.EDGE_STEPS), (False, bool(t.info.get("video_end")))):
            seq = t.path[:6] if at_start else t.path[-6:]
            if cut_off or len(seq) < 3:
                continue
            (px, py), (qx, qy) = seq[0], seq[-1]
            own = float(np.median(size(np.array(t.box[:6] if at_start else t.box[-6:]))))
            moved = math.hypot(qx - px, qy - py)
            if moved < 0.15 * own:
                continue
            k = 1.5 * own / moved
            a, b = ((px - (qx - px) * k, py - (qy - py) * k), (px, py)) if at_start else ((qx, qy), (qx + (qx - px) * k, qy + (qy - py) * k))
            way = self.crossed(a, b)
            if way:
                t.info["seen_after_line"] = at_start
                return Trip(t, way, t.f[0] if at_start else t.f[-1], inferred=True)
        return None


class MovementLines(NamedTuple):
    """One turning movement of a junction view, with the two lines its vehicles drive over."""

    movement: Dict[str, str]         # as in the survey table: id, type, ...
    origin: str
    dest: str
    first: np.ndarray
    second: np.ndarray


def movement_lines(gates: Sequence[Dict[str, Any]], od_movements: Dict[str, Dict[str, str]], width: int, height: int) -> List[MovementLines]:
    """The two lines of every movement that a camera view of a junction counts. Empty for a video with gates across the roads."""
    lines = {(g["movement"], g.get("end")): np.array(g["line"], float) * (width, height) for g in gates if g.get("movement")}
    return [
        MovementLines(m, *od.split("->"), lines[m["id"], "entry"], lines[m["id"], "exit"])
        for od, m in od_movements.items()
        if (m["id"], "entry") in lines and (m["id"], "exit") in lines
    ]


class MovementLinesRule:
    """Turning movements by two lines each: a vehicle that drives over line 1 and later over line 2 of a movement takes it.

    One that meets only one of the two lines is not counted, nor one that meets line 1 of one movement and line 2 of another.
    So the lines need not lie at the ends of the roads, only across the way of that movement where its vehicles are seen well.
    """

    def __init__(self, lines: Sequence[MovementLines], width: int, height: int, reach: float = REACH) -> None:
        self.reach = reach
        self.movements = {m.movement["id"]: m for m in lines}
        self.lines: List[Tuple[str, int, Boundary]] = []
        for name, m in self.movements.items():
            for no, points, other in ((1, m.first, m.second), (2, m.second, m.first)):
                x, y = np.asarray(other, float).mean(axis=0)
                self.lines.append((name, no, Boundary(f"{name}.{no}", _past_the_edge(points, width, height), (float(x), float(y)))))

    def start(self, t: Track, p: Point) -> None:
        pass

    def _met(self, p: Point, q: Point) -> List[Tuple[str, int, bool]]:
        """The lines between p and q in the order they are met: (movement, line 1 or 2, driven over away from the other line)."""
        hits = sorted((hit[0], no, name, not hit[1]) for name, no, line in self.lines if (hit := line.crossing(p, q)))
        return [(name, no, away) for _, no, name, away in hits]

    def advance(self, t: Track, p: Point, q: Point, step: int) -> None:
        for name, no, away in self._met(p, q):
            if no == 1:
                t.over[name] = step
            elif name in t.over:
                t.exit = t.exit or (name, step, False)
            elif away and self._came_over(t, name):
                t.exit = t.exit or (name, step, True)
            elif away:
                t.only_second.setdefault(name, step)

    def _came_over(self, t: Track, name: str) -> bool:
        """First seen driving just behind line 1: it was hidden, or not recognised yet, while it drove over the line."""
        if t.trimmed or len(t.path) < 3:
            return False
        own = float(size(t.box[0]))
        x, y = _heading(t.path, own, at_start=True)
        k = self.reach * own / max(math.hypot(x, y), 1e-6)
        (px, py) = t.path[0]
        return any((name, 1) == met[:2] for met in self._met((px - x * k, py - y * k), (px, py)))

    def may_join(self, first: Track, t: Track) -> bool:
        """`first` met line 1 of the movement that `t` completes."""
        completes = [t.exit[0]] if t.exit else list(t.only_second)
        return bool(first.over) and (not completes or any(name in first.over for name in completes))

    def join(self, first: Track, t: Track) -> None:
        """`first` is the same vehicle before it was hidden. It can have driven over line 2 while it was hidden."""
        for name, no, away in self._met(first.path[-1], t.path[0]):
            if no == 2 and away and name in first.over:
                t.only_second[name] = t.f[0]
        t.over = {**first.over, **t.over}
        t.votes += first.votes

    def leave(self, t: Track) -> Optional[Trip]:
        """The trip of a vehicle that has driven over both lines."""
        assert t.exit is not None
        name, step, inferred = t.exit
        m = self.movements[name]
        return Trip(t, m.movement["type"], step, m.origin, m.dest, m.movement, inferred)

    def finish(self, t: Track) -> Optional[Trip]:
        """Out of sight without both lines: counted only when its other half turned up, or when it was lost just before line 2."""
        for name, step in t.only_second.items():
            if name in t.over and t.over[name] <= step:
                t.exit = (name, step, True)
        if t.exit is None and t.over and len(t.path) >= 3 and not t.info.get("video_end"):
            own = float(size(t.box[-1]))
            x, y = _heading(t.path, own, at_start=False)
            k = self.reach * own / max(math.hypot(x, y), 1e-6)
            (qx, qy) = t.path[-1]
            ahead = [name for name, no, away in self._met((qx, qy), (qx + x * k, qy + y * k)) if no == 2 and away and name in t.over]
            if ahead:
                t.exit = (ahead[0], t.f[-1], True)
        return self.leave(t) if t.exit else None


# ==================== Tracking + counting ====================

class TripCounter:
    """Feed detections step by step; returns vehicles as soon as their trip is complete."""

    def __init__(self, rule: Any, fps: float, width: int, height: int, conf_high: float = 0.28, first_id: int = 1) -> None:
        self.rule, self.fps, self.w, self.h, self.conf_high = rule, fps, width, height, conf_high
        self.next_id = first_id
        self.live: List[Track] = []
        self.ended: List[Track] = []      # out of sight, may still be re-joined
        self.halves: List[Trip] = []      # lost inside the junction; counted unless the other half turns up
        self.parts: List[Track] = []      # lost after the first line of a movement; counted only when the other half turns up
        self.recent: Deque[Track] = deque(maxlen=60)
        self.max_lost = max(3, round(0.4 * fps))
        self.settle = max(3, round(SETTLE_S * fps))
        self.unassigned = 0               # drove through the junction but fits no movement in the survey table
        self.rejoined = 0
        self.split = 0                    # oncoming vehicles found on the track of a counted one

    # ---------- public ----------
    def update(self, step: int, det: Detections, still: np.ndarray) -> Tuple[List[Track], List[Trip]]:
        """Returns (tracks seen in this step, vehicles counted in this step)."""
        box, conf, cls = det
        hi = conf >= self.conf_high
        lo = ~hi
        B, S, C, Q = box[hi], conf[hi], cls[hi], still[hi]
        hit, left, new = self._link(self.live, B, C, step, False)
        for i, j in hit:
            self._extend(self.live[i], step, B[j], S[j], C[j], Q[j])
        # weak boxes may only continue a track, never start one
        rest = [self.live[i] for i in left if step - self.live[i].f[-1] <= 3]
        Bl, Sl, Cl, Ql = box[lo], conf[lo], cls[lo], still[lo]
        for i, j in self._link(rest, Bl, Cl, step, True)[0]:
            self._extend(rest[i], step, Bl[j], Sl[j], Cl[j], Ql[j])
        for j in new:
            t = Track(self.next_id)
            self.next_id += 1
            t.bike = float(C[j] == BIKE)
            self._extend(t, step, B[j], S[j], C[j], Q[j])
            self.live.append(t)

        trips: List[Trip] = []
        keep: List[Track] = []
        for t in self.live:
            lost = step - t.f[-1]
            # out of view: the next vehicle entering at that edge must get its own track
            if lost > self.max_lost or (lost >= 2 and self._leaving(t.box[-1], t.v * self.fps)):
                self._end(t, trips)
            else:
                keep.append(t)
        self.live = keep
        for k, t in enumerate(self.live):
            if not t.settled and step - t.f[0] >= self.settle and len(t.f) >= 3:
                t = self.live[k] = self._rejoin(t)
            if t.settled and t.f[-1] == step:
                self.live[k] = self._follow(t, trips)
        waiting: List[Track] = []
        for t in self.ended:
            (self._close(t, trips) if step - t.f[-1] > t.info["wait"] else waiting.append(t))
        self.ended = waiting
        for trip in [h for h in self.halves if step - h.step > HALVES_S * self.fps]:
            self.halves.remove(trip)
            self._count(trip, trips, 0.45)
        self.parts = [a for a in self.parts if step - a.f[-1] <= PARTS_S * self.fps]
        return [t for t in self.live if t.f[-1] == step], trips

    def finish(self) -> List[Trip]:
        """End of the video."""
        trips: List[Trip] = []
        for t in self.live:
            t.info["video_end"] = True
            self._end(t, trips)
        self.live = []
        for t in self.ended:
            self._close(t, trips)
        self.ended = []
        for trip in self.halves:
            self._count(trip, trips, 0.45)
        self.halves = []
        return trips

    # ---------- linking boxes frame to frame ----------
    def _link(self, tracks: List[Track], box: np.ndarray, cls: np.ndarray, step: int, low: bool):
        if not tracks or not len(box):
            return [], list(range(len(tracks))), list(range(len(box)))
        gap = np.array([step - t.f[-1] for t in tracks], float)
        last = np.array([t.box[-1] for t in tracks])
        vel = np.array([t.v for t in tracks])
        pred = last + np.tile(vel * np.minimum(gap, 0.8 * self.fps)[:, None], 2)
        iou = overlaps(pred, box)[0]
        sa, sb = size(last)[:, None], size(box)[None]
        ca, cb = centre(pred), centre(box)
        dist = np.hypot(ca[:, None, 0] - cb[None, :, 0], ca[:, None, 1] - cb[None, :, 1]) / np.maximum((sa + sb) / 2, 1)
        n = np.array([len(t.f) for t in tracks])
        slow = np.hypot(vel[:, 0], vel[:, 1]) * self.fps < 0.15 * sa[:, 0]
        # new tracks have no known speed yet: wide gate. Settled still ones: tight gate, so a parked bike never "jumps" to a passing one
        gate = np.where(n < 4, 1.2, np.where(slow & (n > 8), 0.45, 0.75))[:, None]
        bike = np.array([t.bike > 0.5 for t in tracks])[:, None]
        cost = (1 - iou) + 0.5 * dist + 0.5 * (bike != (cls == BIKE)[None])
        bad = (dist > gate) | (np.maximum(sa, sb) > 2.2 * np.minimum(sa, sb))
        if low:
            bad |= iou < 0.3
        cost = np.where(bad, 1e3, cost)
        r, c = linear_sum_assignment(cost)
        hit = [(int(i), int(j)) for i, j in zip(r, c) if cost[i, j] < 1e3]
        ri, cj = {i for i, _ in hit}, {j for _, j in hit}
        return hit, [i for i in range(len(tracks)) if i not in ri], [j for j in range(len(box)) if j not in cj]

    def _vote(self, b: np.ndarray, s: float) -> float:
        """Weight of one box for the vehicle type of the whole trip: big, clear, uncut views weigh most."""
        x1, y1, x2, y2 = (float(v) for v in b)
        cut = x1 <= 3 or y1 <= 3 or x2 >= self.w - 3 or y2 >= self.h - 3
        return float(s) * (0.002 + (x2 - x1) * (y2 - y1) / (self.w * self.h)) * (0.3 if cut else 1.0)

    def _extend(self, t: Track, step: int, b: np.ndarray, s: float, c: int, still: bool) -> None:
        if t.f:
            last = t.box[-1]
            move = ((b[:2] + b[2:]) - (last[:2] + last[2:])) / 2 / (step - t.f[-1])
            t.v = move if len(t.f) == 1 else 0.6 * t.v + 0.4 * move
        t.bike = 0.85 * t.bike + 0.15 * (c == BIKE)
        x1, _, x2, y2 = (float(v) for v in b)
        t.votes[c] += self._vote(b, s)
        t.f.append(step)
        t.box.append(b)
        t.conf.append(float(s))
        t.cls.append(int(c))
        t.still.append(bool(still))
        # kept slightly inside the picture, so vehicles cut by the frame edge still meet gates that reach the edge
        t.feet.append((min(max((x1 + x2) / 2, 2.0), self.w - 3.0), min(max(y2, 2.0), self.h - 4.0)))
        if len(t.f) >= TRIM_STEPS and len(t.f) % 100 == 0:
            self._trim(t)

    def _trim(self, t: Track) -> None:
        """A vehicle parked for an hour needs no path of an hour."""
        cut = min(TRIM_STEPS // 3, t.checked - 1)
        if cut <= 0 or not (t.closed_for_counting or not self._travelled(t, np.arange(TRIM_STEPS // 2))):
            return
        for part in (t.f, t.box, t.conf, t.cls, t.still, t.feet, t.path):
            del part[:cut]
        t.checked -= cut
        t.trimmed = True

    def _leaving(self, box: np.ndarray, v: np.ndarray) -> bool:
        """Box touches the picture edge and is moving out through it (v in px/s), not just driving along it."""
        m, slow = 0.015 * self.h, max(0.05 * float(size(box)), 0.5 * float(np.hypot(*v)))
        return bool(
            (box[0] <= m and v[0] < -slow)
            or (box[2] >= self.w - m and v[0] > slow)
            or (box[1] <= m and v[1] < -slow)
            or (box[3] >= self.h - m and v[1] > slow)
        )

    # ---------- re-joining broken paths ----------
    def _end_state(self, t: Track, tail: bool) -> Tuple[np.ndarray, np.ndarray, float, float]:
        """Position, speed (px/s), size and growth rate (1/s) at one end of a track."""
        k = self.settle
        f, b = (np.array(t.f[-k:]), np.array(t.box[-k:])) if tail else (np.array(t.f[:k]), np.array(t.box[:k]))
        c, m = centre(b), max(1, len(f) // 3)
        dt = max(float(np.median(f[-m:]) - np.median(f[:m])), 1.0) / self.fps
        v = (np.median(c[-m:], 0) - np.median(c[:m], 0)) / dt
        z0, z1 = float(np.median(size(b[:m]))), float(np.median(size(b[-m:])))
        grow = float(np.clip(math.log(z1 / z0) / dt, -1.5, 1.5))
        return (c[-1] if tail else c[0]), v, (z1 if tail else z0), grow

    def _end(self, t: Track, trips: List[Trip]) -> None:
        """The track lost its vehicle: keep it for a while in case the vehicle comes back into sight."""
        if len(t.f) < 3:
            return
        if not t.settled:
            t = self._rejoin(t)
        t = self._follow(t, trips, to_end=True)
        p, v, s, grow = self._end_state(t, True)
        still = bool(np.hypot(*v) < 0.25 * s)
        if not still:  # a waiting vehicle being covered by another one: only its box shrinks
            last = np.array(t.box[-round(1.5 * self.fps):])
            third = len(last) // 3
            if third >= 3:
                a, b = np.median(last[:third], 0), np.median(last[-2 * third : -third], 0)
                if overlaps(a[None], b[None])[0][0, 0] > 0.85:
                    still, p, v, s, grow = True, centre(b), np.zeros(2), float(size(b)), 0.0
        tail = p, v, s, grow
        gone = self._leaving(t.box[-1], v)
        t.info.update(tail=tail, tail_still=still, gone=gone)
        t.info["wait"] = 0.0 if gone else (JOIN_STILL_S if still else JOIN_MOVING_S) * self.fps
        self.ended.append(t)

    def _rejoin(self, t: Track) -> Track:
        """Continues the ended track this new one belongs to, if any."""
        t.settled = True
        q, w, sb, _ = self._end_state(t, False)
        bike = t.is_bike()
        best: Tuple[float, Optional[Track]] = (math.inf, None)
        for a in self.ended:
            steps = t.f[0] - a.f[-1]
            (p, v, sa, grow), still, gap = a.info["tail"], a.info["tail_still"], max(steps, 0) / self.fps
            if steps < -1 or a.is_bike() != bike:
                continue
            if steps > a.info["wait"] and not (steps <= 2 and v @ w > 0):  # out of view, unless its box only changed
                continue
            # perspective: a vehicle coming closer grows and speeds up on screen, one driving off does the opposite
            e = 0.0 if still else float(np.clip(grow * gap, -1.5, 1.5))
            want = sa * math.exp(e)
            if max(want, sb) > 1.8 * min(want, sb):
                continue
            s = (want + sb) / 2
            if still:
                d, lim = float(np.hypot(*(q - p))) / s, 0.45
            else:
                reach = gap * (math.expm1(e) / e if abs(e) > 0.05 else 1.0)
                d, lim = float(np.hypot(*(q - (p + v * reach)))) / s, 0.6 + 0.4 * gap
                if np.hypot(*w) > 0.25 * sb and v @ w < 0:
                    continue  # heading a different way: another vehicle
            cost = d + 0.3 * min(gap, 3)
            if d <= lim and cost < best[0]:
                best = (cost, a)
        a = best[1]
        if a is None:
            return t
        self.rejoined += 1
        self.ended = [o for o in self.ended if o is not a]
        while a.f and a.f[-1] >= t.f[0]:
            for key in ("f", "box", "conf", "cls", "still", "feet"):
                getattr(a, key).pop()
        a.checked = min(a.checked, len(a.f))
        for key in ("f", "box", "conf", "cls", "still", "feet"):
            getattr(a, key).extend(getattr(t, key))
        a.votes += t.votes
        a.views = sorted(a.views + t.views, key=lambda x: -x[0])[:3]
        a.v, a.bike = t.v, t.bike
        return a

    # ---------- counting ----------
    def _follow(self, t: Track, trips: List[Trip], to_end: bool = False) -> Track:
        """Moves the smoothed ground path forward and asks the rule whether the trip is complete.
        Returns the track, or the part of it that belongs to another vehicle."""
        two_lines = isinstance(self.rule, TwoLineRule)
        while t.checked < len(t.feet) - (0 if to_end else 2) and (two_lines or not t.closed_for_counting):
            k = t.checked
            near = t.feet[max(0, k - 2) : k + 3]
            p = (sorted(x for x, _ in near)[len(near) // 2], sorted(y for _, y in near)[len(near) // 2])
            t.path.append(p)
            t.checked += 1
            if len(t.path) == 1:
                self.rule.start(t, p)
                continue
            if t.closed_for_counting:
                way = self.rule.crossed(t.path[-2], p)
                if t.exit and way and way != t.exit[0]:
                    return self._follow(self._split(t, way), trips, to_end)
                continue
            self.rule.advance(t, t.path[-2], p, t.f[k])
            if t.exit and self._is_trip(t):
                self._left(t, trips)
        return t

    def _split(self, t: Track, way: str) -> Track:
        """A counted vehicle drove out of sight in the far queue and its track went on with an oncoming one, which now crosses
        the other line. Cuts the track where it turned round and returns the second part as a vehicle of its own."""
        assert t.exit is not None
        since = next(k for k in range(t.checked) if t.f[k] >= t.exit[1])
        cut = max(1, min(range(since, t.checked), key=lambda k: self.rule.progress(way, t.path[k])))
        new = Track(self.next_id)
        self.next_id += 1
        for key in ("f", "box", "conf", "cls", "still", "feet"):
            setattr(new, key, getattr(t, key)[cut:])
            del getattr(t, key)[cut:]
        del t.path[cut:]
        t.checked = cut
        for b, s, c in zip(new.box, new.conf, new.cls):
            new.votes[c] += self._vote(b, s)
        t.votes = np.maximum(t.votes - new.votes, 0.0)
        new.v, new.bike, new.settled = t.v, t.bike, True
        self.split += 1
        return new

    def _left(self, t: Track, trips: List[Trip]) -> None:
        """The vehicle has clearly moved and has left the junction."""
        assert t.exit is not None
        on_both_lines = isinstance(self.rule, MovementLinesRule) and not t.exit[2]
        first = None if on_both_lines else self._first_half(t)
        if first:
            self._join(first, t)
        trip = self.rule.leave(t)
        if trip:
            self._count(trip, trips)
        else:
            t.duplicate = True
            self.unassigned += 1

    def _join(self, first: Track, t: Track) -> None:
        self.halves = [h for h in self.halves if h.track is not first]
        self.ended = [a for a in self.ended if a is not first]
        self.parts = [a for a in self.parts if a is not first]
        self.rejoined += 1
        first.duplicate = True
        if isinstance(self.rule, MovementLinesRule):
            self.rule.join(first, t)
            return
        before = self.rule.finish(first)
        t.origin = t.origin or first.origin or (before.origin if before else "")

    def _first_half(self, t: Track) -> Optional[Track]:
        """The path that was lost shortly before, close to where this one starts: the same vehicle."""
        if t.trimmed:
            return None
        lines = self.rule if isinstance(self.rule, MovementLinesRule) else None
        waiting = [(a, HALVES_S) for a in (*(h.track for h in self.halves), *self.parts)]
        waiting += [(a, 1.0) for a in self.ended if a.path and not a.closed_for_counting and not a.info["tail_still"] and not a.info["gone"]]
        found = []
        for a, longest in waiting:
            gap = (t.f[0] - a.f[-1]) / self.fps
            if a is t or not -0.5 <= gap <= (1.0 if t.origin else longest) or a.is_bike() != t.is_bike():
                continue
            if lines and not (lines.may_join(a, t) and _alike(a, t)):
                continue
            gap = max(gap, 0.0) if not lines or gap <= HIDDEN_S else 0.0
            sa, sb = float(size(a.box[-1])), float(size(t.box[0]))
            p, q, own = a.path[-1], t.path[0], (sa + sb) / 2
            far = math.hypot(q[0] - p[0], q[1] - p[1])
            speed = max(float(np.hypot(*a.v)), float(np.hypot(*t.v))) * self.fps
            ahead = far < 0.7 * own or _toward(p, _heading(a.path, sa, at_start=False), q) > 0
            if max(sa, sb) <= (3.0 if isinstance(self.rule, TwoLineRule) else 2.2) * min(sa, sb) and ahead and far <= own + 1.5 * speed * gap:
                found.append((far / own + 0.3 * gap, a.id, a))
        return min(found)[2] if found else None

    def _close(self, t: Track, trips: List[Trip]) -> None:
        if t.closed_for_counting or not self._is_trip(t):
            return
        first = self._first_half(t)
        if first:
            self._join(first, t)
        trip = self.rule.finish(t)
        if trip is None:
            if t.over and not t.info["gone"]:
                self.parts.append(t)
            self.unassigned += 1
        elif t.info["gone"]:
            self._count(trip, trips, 0.45)
        else:
            self.halves.append(trip)

    def _count(self, trip: Trip, trips: List[Trip], covered: float = 0.7) -> None:
        t = trip.track
        if isinstance(self.rule, TwoLineRule):
            self._forget_standing(t, trip.step)
        other = self._rides_on_counted(t, covered)
        if other or (t.info.get("seen_after_line") and self._continues_counted(t)):
            if other and isinstance(self.rule, TwoLineRule):
                other.votes += t.votes  # the whole truck decides the type, not the box around its cab
            t.duplicate = True
            return
        t.trip = trip
        self.recent.append(t)
        trips.append(trip)

    def _forget_standing(self, t: Track, crossed: int) -> None:
        """A parked vehicle that a passing one covered can pass its track on to it. Only the part that drove is the counted
        vehicle: the type and the search for double boxes must not use the parked one."""
        end = run = 0
        drive = sum(f <= crossed for f in t.f) + MIN_FRAMES
        for k, still in enumerate(t.still[: drive - MIN_FRAMES]):
            run = run + 1 if still else 0
            if run >= self.fps:
                end = k + 1
        if not end or len(t.f) - end < MIN_FRAMES or np.mean(t.still[end:drive]) > 0.3:
            return
        for part in (t.f, t.box, t.conf, t.cls, t.still, t.feet, t.path):
            del part[:end]
        t.checked = len(t.path)
        t.trimmed = True
        t.votes = np.zeros(len(COLUMNS))
        for b, s, c in zip(t.box, t.conf, t.cls):
            t.votes[c] += self._vote(b, s)

    def _rides_on_counted(self, t: Track, covered: float) -> Optional[Track]:
        """Two tracks on top of each other for most of the shorter one's life are one vehicle with two boxes (front and whole)."""
        for o in self.recent:
            if o.f[-1] < t.f[0] or o.f[0] > t.f[-1] or o.is_bike() != t.is_bike():
                continue
            short, long = (t, o) if t.f[-1] - t.f[0] <= o.f[-1] - o.f[0] else (o, t)
            f, boxes = np.array(short.f), np.array(short.box)
            both = (f >= long.f[0]) & (f <= long.f[-1])
            if isinstance(self.rule, (GateRule, MovementLinesRule)):  # a queue, or a bus passing in front of it, covers the vehicles that wait
                drove = ~np.array(short.still)
                f, boxes, both = f[drove], boxes[drove], both[drove]
                both &= np.interp(f, long.f, np.array(long.still, float)) < 0.5
            if both.sum() < max(3, 0.6 * len(f)):
                continue
            a, lb = boxes[both], np.array(long.box)
            b = np.stack([np.interp(f[both], long.f, lb[:, k]) for k in range(4)], 1)
            wh = np.clip(np.minimum(a[:, 2:], b[:, 2:]) - np.maximum(a[:, :2], b[:, :2]), 0, None)
            if np.median(wh.prod(1) / np.minimum(size(a), size(b)) ** 2) > covered:
                return o
        return None

    def _continues_counted(self, t: Track) -> bool:
        """First seen just behind the line where a counted vehicle was lost moments before: the same one."""
        p, own = centre(t.box[0]), float(size(t.box[0]))
        for o in self.recent:
            gap, last = (t.f[0] - o.f[-1]) / self.fps, float(size(o.box[-1]))
            if o is t or o.info.get("gone") or not -0.5 <= gap <= 1.5 or not _alike(o, t) or max(own, last) > 2.5 * min(own, last):
                continue
            speed = max(float(np.hypot(*o.v)), float(np.hypot(*t.v))) * self.fps
            if float(np.hypot(*(p - centre(o.box[-1])))) <= own + speed * max(gap, 0.0):
                return True
        return False

    def _drove(self, t: Track) -> bool:
        """Drove a long, straight and steady way. In dense traffic the next vehicles pass the same places within seconds,
        so the boxes of a moving vehicle can look like standing ones."""
        b = median_filter(np.array(t.box, float), size=(5, 1), mode="nearest")
        idx = np.unique(np.linspace(0, len(b) - 1, min(len(b), 150)).astype(int))
        p, s = centre(b[idx]), size(b[idx])
        d = np.hypot(p[:, None, 0] - p[None, :, 0], p[:, None, 1] - p[None, :, 1])
        i, j = sorted(np.unravel_index(d.argmax(), d.shape))
        own = float(np.median(s[i : j + 1]))
        if d[i, j] < max(2.0 * own, 0.1 * self.h) or overlaps(b[idx[i]][None], b[idx[j]][None])[1][0, 0] > 0.05:
            return False
        steps = np.hypot(*np.diff(p[i : j + 1], axis=0).T)
        way = p[np.unique(np.linspace(i, j, 7).astype(int))]
        steady = steps[steps < 0.5 * own].sum()  # a track that hops along a row of parked vehicles moves in jumps
        return bool(steady >= 0.7 * steps.sum() and d[i, j] >= 0.8 * np.hypot(*np.diff(way, axis=0).T).sum())

    def _is_trip(self, t: Track) -> bool:
        """The vehicle has clearly left its spot (a parked one, or a sign, never does)."""
        if len(t.f) >= MIN_FRAMES and self._drove(t):
            return True
        go = np.flatnonzero(~np.array(t.still))  # boxes that are not standing in one place
        runs = np.split(go, np.flatnonzero(np.diff(go) > 4) + 1)  # unbroken stretches of driving
        return any(self._travelled(t, run) for run in runs if len(run) >= MIN_FRAMES)

    def _travelled(self, t: Track, run: np.ndarray) -> bool:
        b = median_filter(np.array([t.box[i] for i in run], float), size=(5, 1), mode="nearest")
        idx = np.unique(np.linspace(0, len(b) - 1, min(len(b), 150)).astype(int))
        p, s = centre(b[idx]), size(b[idx])
        d = np.hypot(p[:, None, 0] - p[None, :, 0], p[:, None, 1] - p[None, :, 1])
        i, j = sorted(np.unravel_index(d.argmax(), d.shape))
        far, own = d[i, j], float(np.median(s[i : j + 1]))
        if far < max(MOVE_MIN * own, 0.03 * self.h):
            return False
        # someone walking in front of a parked bike shrinks its box, but the small box still sits inside the old one
        if overlaps(b[idx[i]][None], b[idx[j]][None])[1][0, 0] > 0.5 and max(s[i], s[j]) < 1.8 * min(s[i], s[j]):
            return False
        steps = np.hypot(*np.diff(p[i : j + 1], axis=0).T)
        if far - steps.max() < 0.4 * own:  # one jump between two parked vehicles is not a trip
            return False
        way = p[np.unique(np.linspace(i, j, 7).astype(int))]  # hopping around a parked row goes back and forth
        return bool(far >= 0.6 * np.hypot(*np.diff(way, axis=0).T).sum())
