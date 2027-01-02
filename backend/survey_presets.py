"""Colombo Traffic Survey (C5-C11 / S6) place-to-camera mapping, direction modes & all 78 default video links."""

from __future__ import annotations

import html
import itertools
import os
from pathlib import Path
import re
from typing import Any, Dict, FrozenSet, List, Optional, Tuple
import urllib.request

# Pre-calibrated kerb-to-kerb stop line & 5-Arm O-D Gates on C1_Lens1 (Old Moor St / Dam St junction) ONLY.
# C11/C18/C36/C2 are different camera angles, so they use YOLO26n auto-detection (+ manual drag in UI).
_C1_LINE = [[0.395, 0.580], [0.895, 0.632]]
_C1_INBOUND = "down"

_C12_LINE = [[0.068, 0.456], [0.535, 0.428]]
_C12_INBOUND = "down"

_C16_LINE = [[0.240, 0.395], [0.555, 0.365]]
_C16_INBOUND = "down"

_C15_LINE = [[0.008, 0.845], [0.445, 0.655]]
_C15_INBOUND = "down"

_C4_LINE = [[0.135, 0.555], [0.165, 0.998]]
_C4_INBOUND = "right"

_C18_LINE = [[0.060, 0.610], [0.555, 0.535]]
_C18_INBOUND = "down"

_C36_LINE = [[0.025, 0.720], [0.555, 0.895]]
_C36_INBOUND = "up"

_C2_LINE = [[0.120, 0.712], [0.195, 0.998]]
_C2_INBOUND = "right"

_C2_DEC12_LINE = [[0.130, 0.525], [0.390, 0.535]]
_C2_DEC12_INBOUND = "down"

_C18_DEC19_LINE = [[0.018, 0.555], [0.302, 0.382]]
_C18_DEC19_INBOUND = "down"

_C20_LINE = [[0.045, 0.585], [0.965, 0.615]]
_C20_INBOUND = "down"

_C25_LINE = [[0.040, 0.575], [0.955, 0.575]]
_C25_INBOUND = "down"

# Two counting lines for the corridor cameras, one per carriageway. Each runs from the median to past the kerb, square to
# its own traffic, where vehicles are seen whole: motorbikes at the kerb enter the picture above the old single line.
_C20_LINES = {"in": [[0.565, 0.620], [1.000, 0.560]], "out": [[0.050, 0.440], [0.460, 0.540]]}
_C25_LINES = {"in": [[0.610, 0.640], [1.000, 0.540]], "out": [[0.000, 0.580], [0.540, 0.630]]}

MOVEMENT_TYPES = ("inbound", "outbound", "internal", "external")
MOVEMENT_COLORS = {
    "inbound": "#22C55E",   # Green (outside -> inside)
    "outbound": "#F97316",  # Orange (inside -> outside)
    "internal": "#3B82F6",  # Blue (inside -> inside)
    "external": "#A855F7",  # Purple (outside -> outside)
}

# Universal Colombo Study-Area Cordon Rule:
#   outside -> inside  = inbound
#   inside  -> outside = outbound
#   inside  -> inside  = internal
#   outside -> outside = external
ZONE_PAIR_TO_TYPE: Dict[ tuple, str ] = {
    ("outside", "inside"): "inbound",
    ("inside", "outside"): "outbound",
    ("inside", "inside"): "internal",
    ("outside", "outside"): "external",
}

# Exact Origin -> Destination movement matrices & study-area arm zones (C3-C11 / S6).
PLACE_OD_SPECS: Dict[str, Dict[str, Any]] = {
    "C3": {
        "arms": ["A", "B", "C", "D"],
        "arm_labels": {
            "A": "Olcott Mawatha east (LK027)",
            "B": "W. E. Bastian Mw (LK045)",
            "C": "Road to Fort Railway Station (no link ID)",
            "D": "Olcott Mawatha west (LK044)",
        },
        # Bastian Mw is the outside cordon road (inbound only); M5 / M6 are same-arm U-turns.
        "arm_zones": {"A": "inside", "B": "outside", "C": "inside", "D": "inside"},
        "entry_only_arms": ["B"],
        "exit_only_arms": ["C"],
        # Survey table lists every valid movement at C3 — never infer extra movements from zones.
        "strict_movements": True,
        "od_movements": {
            "A->D": {"id": "M1", "type": "internal"},
            "B->D": {"id": "M2", "type": "inbound"},
            "B->C": {"id": "M3", "type": "inbound"},
            "D->A": {"id": "M4", "type": "internal"},
            "D->D": {"id": "M5", "type": "internal"},
            "A->A": {"id": "M6", "type": "internal"},
            "B->A": {"id": "M7", "type": "inbound"},
        },
    },
    "C4": {
        "arms": ["A", "B", "C", "D"],
        "arm_labels": {
            "A": "Olcott Mw west (LK023)",
            "B": "Saunders Pl (LK024)",
            "C": "Olcott Mw east (LK025)",
            "D": "Mihindu Mw (LK026)",
        },
        "arm_zones": {"A": "inside", "B": "inside", "C": "outside", "D": "outside"},
        "entry_only_arms": [],
        "exit_only_arms": [],
        "od_movements": {
            "A->B": {"id": "M1", "type": "internal"},
            "A->C": {"id": "M2", "type": "outbound"},
            "C->A": {"id": "M3", "type": "inbound"},
            "C->B": {"id": "M4", "type": "inbound"},
            "B->C": {"id": "M5", "type": "outbound"},
            "A->D": {"id": "M6", "type": "outbound"},
            "B->D": {"id": "M7", "type": "outbound"},
            "C->D": {"id": "M8", "type": "external"},
        },
    },
    "C5": {
        "arms": ["A", "B", "C", "D", "E"],
        "arm_labels": {
            "A": "Dam St west (LK050)",
            "B": "Saunders Pl north (LK047)",
            "C": "Old Moor St (LK048)",
            "D": "Dam St east (LK049)",
            "E": "Saunders Pl south (LK046)",
        },
        # A, B, E are inside study area; C, D are outside cordon roads. A and C are one-way into junction.
        "arm_zones": {"A": "inside", "B": "inside", "C": "outside", "D": "outside", "E": "inside"},
        "entry_only_arms": ["A", "C"],
        "exit_only_arms": [],
        "od_movements": {
            "A->B": {"id": "M1", "type": "internal"},
            "A->D": {"id": "M2", "type": "outbound"},
            "A->E": {"id": "M3", "type": "internal"},
            "B->D": {"id": "M4", "type": "outbound"},
            "B->E": {"id": "M5", "type": "internal"},
            "C->B": {"id": "M6", "type": "inbound"},
            "C->D": {"id": "M7", "type": "external"},
            "C->E": {"id": "M8", "type": "inbound"},
            "D->B": {"id": "M9", "type": "inbound"},
            "D->E": {"id": "M10", "type": "inbound"},
            "E->B": {"id": "M11", "type": "internal"},
            "E->D": {"id": "M12", "type": "outbound"},
        },
    },
    "C6": {
        "arms": ["A", "B", "C", "D"],
        "arm_labels": {
            "A": "New Moor St west (LK053)",
            "B": "Saunders Pl north (LK051)",
            "C": "New Moor St east (LK052)",
            "D": "Saunders Pl south (LK047)",
        },
        "arm_zones": {"A": "inside", "B": "inside", "C": "outside", "D": "inside"},
        "entry_only_arms": ["A"],
        "exit_only_arms": ["C"],
        "od_movements": {
            "A->C": {"id": "M1", "type": "outbound"},
            "A->D": {"id": "M2", "type": "internal"},
            "B->C": {"id": "M3", "type": "outbound"},
            "B->D": {"id": "M4", "type": "internal"},
            "D->B": {"id": "M5", "type": "internal"},
            "D->C": {"id": "M6", "type": "outbound"},
        },
    },
    "C7": {
        "arms": ["A", "B", "C"],
        "arm_labels": {
            "A": "Central Rd east (LK054)",
            "B": "Saunders Pl (LK051)",
            "C": "Central Rd west (LK033)",
        },
        "arm_zones": {"A": "outside", "B": "inside", "C": "inside"},
        "entry_only_arms": ["A"],
        "exit_only_arms": ["C"],
        "od_movements": {
            "A->C": {"id": "M1", "type": "inbound"},
            "A->B": {"id": "M2", "type": "inbound"},
            "B->C": {"id": "M3", "type": "internal"},
        },
    },
    "C9": {
        "arms": ["A", "B", "C"],
        "arm_labels": {
            "A": "Sir Ratnajothi Mw west (LK034)",
            "B": "St Paul's Mw (LK055)",
            "C": "Sir Ratnajothi Mw east (LK056)",
        },
        "arm_zones": {"A": "inside", "B": "inside", "C": "outside"},
        "entry_only_arms": ["A"],
        "exit_only_arms": ["C"],
        "od_movements": {
            "A->C": {"id": "M1", "type": "outbound"},
            "A->B": {"id": "M2", "type": "internal"},
            "B->C": {"id": "M3", "type": "outbound"},
        },
    },
    "C10": {
        "arms": ["A", "B", "C", "D"],
        "arm_labels": {
            "A": "St Paul's Mw west (LK067)",
            "B": "Sri Kathiresan St north (LK068)",
            "C": "St Paul's Mw east (LK055)",
            "D": "Sri Kathiresan St south (LK036)",
        },
        "arm_zones": {"A": "inside", "B": "outside", "C": "inside", "D": "inside"},
        "entry_only_arms": ["B"],
        "exit_only_arms": ["D"],
        "od_movements": {
            "A->C": {"id": "M1", "type": "internal"},
            "A->D": {"id": "M2", "type": "internal"},
            "B->C": {"id": "M3", "type": "inbound"},
            "B->D": {"id": "M4", "type": "inbound"},
            "B->A": {"id": "M5", "type": "inbound"},
            "C->D": {"id": "M6", "type": "internal"},
            "C->A": {"id": "M7", "type": "internal"},
        },
    },
    "C11": {
        "arms": ["A", "B", "C"],
        "arm_labels": {
            "A": "Sea St south (LK066)",
            "B": "Sea St north (LK069)",
            "C": "St Paul's Mw (LK067)",
        },
        "arm_zones": {"A": "inside", "B": "outside", "C": "inside"},
        "entry_only_arms": ["A"],
        "exit_only_arms": ["B", "C"],
        "od_movements": {
            "A->B": {"id": "M1", "type": "outbound"},
            "A->C": {"id": "M2", "type": "internal"},
        },
    },
    "J2": {
        "arms": ["A", "B", "C", "D"],
        "arm_labels": {
            "A": "York Street north (LK006)",
            "B": "Sir Baron Jayathilake Mw east (LK007)",
            "C": "York Street south (LK001)",
            "D": "Sir Baron Jayathilake Mw west (LK005)",
        },
        "arm_zones": {"A": "inside", "B": "inside", "C": "inside", "D": "inside"},
        "entry_only_arms": [],
        "exit_only_arms": [],
        # Numbered as in "J2 with Movements.pdf" and the J2_Junction workbooks. D->C and U-turns are not in the survey.
        "strict_movements": True,
        "od_movements": {
            "A->B": {"id": "M1", "type": "internal"},
            "B->C": {"id": "M2", "type": "internal"},
            "B->D": {"id": "M3", "type": "internal"},
            "B->A": {"id": "M4", "type": "internal"},
            "C->D": {"id": "M5", "type": "internal"},
            "C->A": {"id": "M6", "type": "internal"},
            "C->B": {"id": "M7", "type": "internal"},
            "D->A": {"id": "M8", "type": "internal"},
            "D->B": {"id": "M9", "type": "internal"},
        },
    },
    "J5": {
        "arms": ["A", "B", "C", "D"],
        "arm_labels": {
            "A": "Lotus Road north (Olcott Mw side) (LK016)",
            "B": "D. R. Wijewardena Mw (LK017)",
            "C": "Lotus Road south (LK011)",
            "D": "York Street (N025 side) (LK018)",
        },
        "arm_zones": {"A": "inside", "B": "outside", "C": "outside", "D": "inside"},
        "entry_only_arms": [],
        "exit_only_arms": ["D"],
        # Numbered as in the "J5_C2 Movements" PDFs and the J5_Junction workbooks. Also cordon station C2.
        "strict_movements": True,
        "od_movements": {
            "A->D": {"id": "M1", "type": "internal"},
            "A->C": {"id": "M2", "type": "outbound"},
            "A->B": {"id": "M3", "type": "outbound"},
            "B->D": {"id": "M4", "type": "inbound"},
            "B->C": {"id": "M5", "type": "external"},
            "C->D": {"id": "M6", "type": "inbound"},
        },
    },
    "J12": {
        "arms": ["A", "B", "C"],
        "arm_labels": {
            "A": "Sea Beach Road north (LK042)",
            "B": "Beach Street (LK041)",
            "C": "Sea Beach Road south (LK043)",
        },
        "arm_zones": {"A": "outside", "B": "inside", "C": "inside"},
        "entry_only_arms": [],
        "exit_only_arms": ["B"],
        # Numbered as in "J12 Movements.pdf" and the J12_Junction workbooks.
        "strict_movements": True,
        "od_movements": {
            "A->C": {"id": "M1", "type": "inbound"},
            "A->B": {"id": "M2", "type": "inbound"},
            "C->A": {"id": "M3", "type": "outbound"},
            "C->B": {"id": "M4", "type": "internal"},
        },
    },
}

CAMERA_DEFAULT_LINES: Dict[str, Dict[str, Any]] = {
    "C1": {
        "line": _C1_LINE,
        "inbound": _C1_INBOUND,
        "line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
    },
    "C12": {
        "line": _C12_LINE,
        "inbound": _C12_INBOUND,
        "line_source": "C5 / C12_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
    },
    "C15": {
        "line": _C15_LINE,
        "inbound": _C15_INBOUND,
        "count_mode": "both",
        "line_source": "C6 / C15_Lens1 Calibrated New Moor St Corridor Boundary (Kerb-to-Kerb)",
    },
    "C4": {
        "line": _C4_LINE,
        "inbound": _C4_INBOUND,
        "line_source": "C7 / C4_Lens1 3-Arm O-D Gates (Inbound/Internal)",
    },
    "C18": {
        "line": _C18_LINE,
        "inbound": _C18_INBOUND,
        "line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
    },
    "C36": {
        "line": _C36_LINE,
        "inbound": _C36_INBOUND,
        "line_source": "C9 / C36_Lens2 3-Arm O-D Gates (Outbound/Internal)",
    },
    "C14": {
        "line": _C36_LINE,
        "inbound": _C36_INBOUND,
        "line_source": "C9 / C14_Lens2 3-Arm O-D Gates (Outbound/Internal)",
    },
    "C16": {
        "line": _C16_LINE,
        "inbound": _C16_INBOUND,
        "line_source": "C3 / C16_Lens1 4-Arm O-D Gates (Inbound/Internal + U-turns)",
    },
    "C2": {
        "line": _C2_LINE,
        "inbound": _C2_INBOUND,
        "line_source": "C11 / C2_Lens2 3-Arm O-D Gates (Outbound/Internal)",
    },
    "C20": {
        "line": _C20_LINE,
        "lines": _C20_LINES,
        "inbound": _C20_INBOUND,
        "count_mode": "both",
        "line_source": "S5 / C20_Lens1 inbound line + outbound line, one per carriageway",
    },
    "C25": {
        "line": _C25_LINE,
        "lines": _C25_LINES,
        "inbound": _C25_INBOUND,
        "count_mode": "both",
        "line_source": "S4 / C25_Lens2 inbound line + outbound line, one per carriageway",
    },
}

# Default Multi-Arm O-D Gates per camera frame (normalized 0..1 frame coordinates).
_C5_ARM_LABELS = PLACE_OD_SPECS["C5"]["arm_labels"]
_C7_ARM_LABELS = PLACE_OD_SPECS["C7"]["arm_labels"]
_C9_ARM_LABELS = PLACE_OD_SPECS["C9"]["arm_labels"]
_C11_ARM_LABELS = PLACE_OD_SPECS["C11"]["arm_labels"]
# Roads that vehicles use in a camera view of C3 but that are not arms of the survey
_C3_VIEW_ROADS: Dict[int, Dict[str, str]] = {
    1: {},
    2: {"E": "Opening in the median of Olcott Mawatha", "F": "1st Cross Street (not in the survey)"},
}
_C3_GATES: Dict[int, List[Dict[str, Any]]] = {
    view: [
        {"arm": arm, "line": line, "label": {**PLACE_OD_SPECS["C3"]["arm_labels"], **_C3_VIEW_ROADS[view]}[arm]}
        for arm, line in gates.items()
    ]
    for view, gates in {
        1: {
            # its end keeps away from B: gates that touch are taken as one road mouth, and nobody leaves through B
            "A": [[0.165, 0.490], [0.235, 0.740]],
            "B": [[0.239, 0.423], [0.474, 0.341], [0.555, 0.365]],
            # a yellow kerb at the right edge divides the two roads: C runs above it along the shops, D below it
            "C": [[0.800, 0.430], [0.925, 0.665]],
            "D": [[0.925, 0.675], [0.830, 0.900], [0.310, 0.920]],
        },
        2: {
            "A": [[0.930, 0.670], [0.780, 0.800], [0.680, 1.000]],
            # the ends of D and E keep apart too: people and vehicles that wait on D do not leave through E
            "D": [[0.045, 0.595], [0.120, 0.600], [0.420, 0.550]],
            "E": [[0.045, 0.692], [0.055, 0.800], [0.160, 1.000]],
            "F": [[0.690, 0.560], [0.870, 0.590]],
        },
    }.items()
}

CAMERA_DEFAULT_GATES: Dict[str, List[Dict[str, Any]]] = {
    "C16": _C3_GATES[1],
    "C1": [
        {"arm": "A", "line": [[0.065, 0.572], [0.265, 0.592]], "label": _C5_ARM_LABELS["A"]},
        {"arm": "B", "line": [[0.395, 0.580], [0.895, 0.632]], "label": _C5_ARM_LABELS["B"]},
        {"arm": "C", "line": [[0.895, 0.640], [0.920, 0.795]], "label": _C5_ARM_LABELS["C"]},
        {"arm": "D", "line": [[0.920, 0.805], [0.715, 0.925]], "label": _C5_ARM_LABELS["D"]},
        {"arm": "E", "line": [[0.095, 0.610], [0.115, 0.905], [0.695, 0.925]], "label": _C5_ARM_LABELS["E"]},
    ],
    "C12": [
        {"arm": "A", "line": [[0.988, 0.760], [0.955, 0.932], [0.655, 0.935]], "label": _C5_ARM_LABELS["A"]},
        {"arm": "B", "line": [[0.024, 0.692], [0.055, 0.930], [0.630, 0.935]], "label": _C5_ARM_LABELS["B"]},
        {"arm": "C", "line": [[0.062, 0.465], [0.022, 0.675]], "label": _C5_ARM_LABELS["C"]},
        {"arm": "D", "line": [[0.068, 0.456], [0.535, 0.428]], "label": _C5_ARM_LABELS["D"]},
        {"arm": "E", "line": [[0.565, 0.422], [0.994, 0.744]], "label": _C5_ARM_LABELS["E"]},
    ],
    "C18": [
        {"arm": "A", "line": [[0.060, 0.610], [0.555, 0.535]], "label": _C7_ARM_LABELS["A"]},
        {"arm": "B", "line": [[0.790, 0.488], [0.985, 0.642]], "label": _C7_ARM_LABELS["B"]},
        {"arm": "C", "line": [[0.125, 0.905], [0.980, 0.765]], "label": _C7_ARM_LABELS["C"]},
    ],
    "C4": [
        {"arm": "A", "line": [[0.135, 0.555], [0.165, 0.998]], "label": _C7_ARM_LABELS["A"]},
        {"arm": "B", "line": [[0.148, 0.542], [0.785, 0.518]], "label": _C7_ARM_LABELS["B"]},
        {"arm": "C", "line": [[0.815, 0.530], [0.855, 0.998]], "label": _C7_ARM_LABELS["C"]},
    ],
    "C36": [
        {"arm": "A", "line": [[0.195, 0.315], [0.735, 0.355]], "label": _C9_ARM_LABELS["A"]},
        {"arm": "B", "line": [[0.755, 0.375], [0.655, 0.685]], "label": _C9_ARM_LABELS["B"]},
        {"arm": "C", "line": [[0.025, 0.720], [0.555, 0.895]], "label": _C9_ARM_LABELS["C"]},
    ],
    "C14": [
        {"arm": "A", "line": [[0.195, 0.315], [0.735, 0.355]], "label": _C9_ARM_LABELS["A"]},
        {"arm": "B", "line": [[0.755, 0.375], [0.655, 0.685]], "label": _C9_ARM_LABELS["B"]},
        {"arm": "C", "line": [[0.025, 0.720], [0.555, 0.895]], "label": _C9_ARM_LABELS["C"]},
    ],
    "C2": [
        {"arm": "A", "line": [[0.680, 0.675], [0.745, 0.998]], "label": _C11_ARM_LABELS["A"]},
        {"arm": "B", "line": [[0.120, 0.712], [0.195, 0.998]], "label": _C11_ARM_LABELS["B"]},
        {"arm": "C", "line": [[0.255, 0.575], [0.620, 0.585]], "label": _C11_ARM_LABELS["C"]},
    ],
}

_C2_DEC12_LINE_INFO: Dict[str, Any] = {
    "line": _C2_DEC12_LINE,
    "inbound": _C2_DEC12_INBOUND,
    "line_source": "C11 / C2_Lens2 (Dec 12) 3-Arm O-D Gates (Outbound/Internal)",
}

_C2_DEC12_GATES: List[Dict[str, Any]] = [
    {"arm": "A", "line": [[0.350, 0.685], [0.965, 0.730]], "label": "Approach (Entry)"},
    {"arm": "B", "line": [[0.130, 0.525], [0.390, 0.535]], "label": "York St Exit (Outbound)"},
    {"arm": "C", "line": [[0.680, 0.435], [0.730, 0.528]], "label": "Roundabout Branch (Internal)"},
]

_C18_DEC19_LINE_INFO: Dict[str, Any] = {
    "line": _C18_DEC19_LINE,
    "inbound": _C18_DEC19_INBOUND,
    "line_source": "C11 / C18_Lens2 (Dec 19) 3-Arm O-D Gates (Outbound/Internal)",
}

_C18_DEC19_GATES: List[Dict[str, Any]] = [
    {"arm": "A", "line": [[0.145, 0.740], [0.830, 0.585]], "label": _C11_ARM_LABELS["A"]},
    {"arm": "B", "line": [[0.018, 0.555], [0.302, 0.382]], "label": _C11_ARM_LABELS["B"]},
    {"arm": "C", "line": [[0.322, 0.378], [0.785, 0.540]], "label": _C11_ARM_LABELS["C"]},
]

# Junctions filmed by several cameras. No camera sees every movement, so each video is counted for the movements listed for
# its view only. A movement that two views show is taken from the first of its "sources", never added up (see junction.py).
# The views are numbered as in the survey PDF; "camera" is how the file names start.
def _arm_gates(code: str, views: Dict[int, Dict[str, List[List[float]]]]) -> Dict[int, List[Dict[str, Any]]]:
    """The gates of every camera view of a junction: arm -> line."""
    labels = PLACE_OD_SPECS[code]["arm_labels"]
    return {view: [{"arm": arm, "line": line, "label": labels[arm]} for arm, line in gates.items()] for view, gates in views.items()}


_J2_GATES = _arm_gates(
    "J2",
    {
        1: {
            "A": [[0.030, 0.600], [0.030, 0.690]],
            "B": [[0.270, 0.500], [0.405, 0.450], [0.430, 0.475], [0.540, 0.475], [0.600, 0.410]],
            "C": [[0.900, 0.440], [0.940, 0.900]],
            "D": [[0.035, 0.700], [0.045, 0.960], [0.900, 0.960]],
        },
        2: {
            "A": [[0.985, 0.585], [0.600, 0.985]],
            "B": [[0.125, 0.430], [0.150, 0.500], [0.215, 0.520], [0.235, 0.620]],
            "C": [[0.200, 0.425], [0.420, 0.425]],
            "D": [[0.600, 0.400], [0.740, 0.460]],
        },
        3: {
            "A": [[0.000, 0.400], [0.200, 0.450], [0.420, 0.970]],
            "B": [[0.125, 0.140], [0.125, 0.270]],
            "C": [[0.150, 0.135], [0.420, 0.120]],
            "D": [[0.675, 0.130], [0.900, 0.620]],
        },
        4: {
            "A": [[0.045, 0.550], [0.200, 0.970]],
            "B": [[0.045, 0.280], [0.045, 0.520]],
            "C": [[0.330, 0.255], [0.800, 0.560], [0.830, 0.690]],
            "D": [[0.230, 0.970], [0.330, 0.750], [0.820, 0.720]],
        },
    },
)

# Weekday: two cameras, each with two lenses, on the corners of Lotus Road.
_J5_TUESDAY_GATES = _arm_gates(
    "J5",
    {
        1: {
            "A": [[0.300, 0.365], [0.400, 0.425], [0.550, 0.385]],
            "B": [[0.470, 0.450], [0.450, 0.720]],
            "C": [[0.900, 0.750], [0.900, 0.930], [0.200, 0.930]],
            "D": [[0.140, 0.390], [0.140, 0.900]],
        },
        2: {
            "A": [[0.420, 0.455], [0.500, 0.470], [0.620, 0.450]],
            "B": [[0.930, 0.460], [0.930, 0.930]],
            "C": [[0.060, 0.570], [0.060, 0.950]],
            "D": [[0.060, 0.420], [0.060, 0.550]],
        },
        3: {
            "A": [[0.040, 0.430], [0.040, 0.540]],
            "B": [[0.060, 0.405], [0.300, 0.410]],
            "C": [[0.870, 0.430], [0.870, 0.560], [0.720, 0.620], [0.580, 0.950]],
            "D": [[0.040, 0.600], [0.200, 0.680], [0.200, 0.900], [0.500, 0.900]],
        },
        4: {
            "A": [[0.925, 0.360], [0.925, 0.525]],
            "B": [[0.925, 0.540], [0.900, 0.930], [0.450, 0.930]],
            "C": [[0.080, 0.460], [0.100, 0.800]],
            "D": [[0.210, 0.400], [0.250, 0.460], [0.410, 0.462], [0.470, 0.390]],
        },
    },
)

# Weekend: one camera with two lenses on the corner of York Street.
_J5_SATURDAY_GATES = _arm_gates(
    "J5",
    {
        1: {
            "A": [[0.060, 0.400], [0.140, 0.385], [0.280, 0.375], [0.310, 0.330]],
            "B": [[0.660, 0.370], [0.670, 0.475], [0.930, 0.475]],
            "C": [[0.940, 0.500], [0.940, 0.930], [0.400, 0.930]],
            "D": [[0.050, 0.390], [0.060, 0.490], [0.180, 0.530], [0.200, 0.740], [0.140, 0.950]],
        },
        2: {
            "A": [[0.040, 0.470], [0.040, 0.600]],
            "B": [[0.050, 0.440], [0.160, 0.455]],
            "C": [[0.760, 0.450], [0.750, 0.585], [0.600, 0.610], [0.570, 0.950]],
            "D": [[0.040, 0.630], [0.240, 0.680], [0.240, 0.900], [0.470, 0.900]],
        },
    },
)

_J12_GATES = _arm_gates(
    "J12",
    {
        1: {
            "A": [[0.060, 0.440], [0.060, 0.950]],
            "B": [[0.200, 0.505], [0.460, 0.495]],
            "C": [[0.930, 0.440], [0.930, 0.950]],
        },
        2: {
            "A": [[0.000, 0.320], [0.050, 0.500], [0.200, 0.960]],
            "B": [[0.730, 0.430], [0.980, 0.500]],
            "C": [[0.940, 0.500], [0.870, 0.920], [0.300, 0.920]],
        },
    },
)

# A junction can be filmed on several days, from other places: every survey has its own camera views.
JUNCTION_SURVEYS: Dict[str, List[Dict[str, Any]]] = {
    "J2": [
        {
            "date": "2026-12-12",
            "views": [
                {
                    "view": 1,
                    "camera": "Camera22_Lens1",
                    "folder_id": "1rMo2mhILvUCafN7jGI5dcsD4wIVfZOJH",
                    "movements": ["M2", "M7"],
                    "gates": _J2_GATES[1],
                    "videos": {  # 2026-12-12, hour -> file
                        7: "17PhOlb6Zv27BZg-VvRUSFMbZOYSI2JxR",
                        8: "1geOVVVIBUrv2BSv5T2YnER01aZy6jIVA",
                        9: "1iwEoeUaD_2AciOomo9txpMibf2Ch1DGR",
                        10: "1uAbpwVqlKSiU9LJ7gBpZ0FLMK1_K7ZmB",
                        11: "1-fZPRSKuJ7p9y99R9oZ1ISvVd-i09d_v",
                        12: "1s85KVEv-JrUgjvBo_iebnyK0550ZFDG5",
                        13: "1Zbk89pIMuegaV9pg2ifHUYq9ns3fLDag",
                        14: "10q8RZIzhlPyz_FrGq123Q8aOriDp0c_W",
                        15: "1wA6jqgmy8pXE2ESmC65Xqe2T_iqJoX7Y",
                        16: "1lmkQuWrVxQss_FqpccjonWVhc6gjy6uv",
                        17: "13DOrOmr1C2hio3ym7hlAqsZ_FZhPdzgJ",
                        18: "1g2HuRcOY1yY0mNwAidZ3c1bM_tgFmQ6U",
                    },
                },
                {
                    "view": 2,
                    "camera": "Camera2_Lens2",
                    "folder_id": "1_M4ZsYBr59UDxKF8cQSRy4ZnSghhda77",
                    "movements": ["M1"],
                    "gates": _J2_GATES[2],
                    "videos": {  # 2026-12-12, hour -> file
                        8: "1FPCq7E431ICh4VV51VhoEwo6eDOJhe0z",
                        9: "1eW-i3xHPjrcunsT8LSa3_9-_a92I_uSn",
                        10: "1onnxXXI6ASnmJg5re8ukTcA_kIdARPkE",
                        11: "1YVHg_z0mkeE2ZeBCRjANH1HDTyEqvIjn",
                        12: "1_-U1uenlL4ji9-k8KZU3ovS5uLjw4M7s",
                        13: "1kd2XSvgceiTST9UPFFI4WdHnJe6Io0w_",
                        14: "1KdAhsrVQpFP6726GC95VX8NDUoasr8Q1",
                        15: "1UjkCRY-R0IYcUghzibHp_pAfVXlPnrtW",
                        16: "1IGxzHw2mikvXszXSPU3fMD1yJGZQbX57",
                        17: "1J8mbtVoitzZfoMkWhibj54LXbm-b8xIU",
                        18: "1YZ28jFC526LNwy4fqauAFYuZiIn-vcQb",
                    },
                },
                {
                    "view": 3,
                    "camera": "Camera14_Lens2",
                    "folder_id": "10_6eCc4mfWCVUknMJSGXI3uf6s9Kk2qk",
                    "movements": ["M3", "M4", "M5", "M6", "M7", "M8", "M9"],
                    "gates": _J2_GATES[3],
                    "videos": {  # 2026-12-12, hour -> file
                        7: "1VwPoVtlsAYlm8p55ntaE9PyCcwAyPwHt",
                        8: "1YL1OLQJuF-3k1DEOTR5PxYpgtnxq4QVa",
                        9: "1yEJFoM8wjY2Dx9jBUvoezciHu1p-MtOR",
                        10: "1WU8vXknOxqPFSScSmaWnylNiMIMmyTfi",
                        11: "1SF4mCw0yhCIC_Ye7BPZNl9FUN7dWWIKk",
                        12: "1uW2Oc3KBgUYcwxBag7a1Ba48VoycpKY3",
                        13: "1ab42LGeUTU5IRzld2Cd_I1FHB1nDwpIl",
                        14: "1eJSZ_QHPCEPNXAzecERReugZEWaWF4wq",
                        15: "1a9rebJHI9sNgAF5ouluma16idOinXry1",
                        16: "1O0TSshA9Q7Ph1w51dpImcSmm-QHaB4DB",
                        17: "1r921vUlIWBgYvPBpLmP9TGiTNRF2xOT0",
                        18: "1i2O3brNUC5U_RmSIyrB4r-G1Oz8pUGUL",
                    },
                },
                {
                    "view": 4,
                    "camera": "Camera22_Lens2",
                    "folder_id": "100MlCIdRnEtnD3MAMoH6DIHZsAPoBLRQ",
                    "movements": ["M2", "M5", "M6", "M7"],
                    "gates": _J2_GATES[4],
                    "videos": {  # 2026-12-12, hour -> file
                        7: "105eNpQvxPnAtnU34yDlV-zXOBXr9W_ol",
                        8: "1Gkd5WHTbpUUJjZtNcnl6pEhcYSpyhHj2",
                        9: "1eQJxG7Z0_c1bSJDg-uzfBDXqTK9nrWrw",
                        10: "1wzoLx4IcnymucWTHRQe-lT4cnLpCwqFK",
                        11: "1lfS2rCXwQ_o3DjrK4Vgwm4iki7CZnJqY",
                        12: "1q-3zWr8VCVrHunJKwO763ndUDZh1Regi",
                        13: "1xl4NVfaBz1PNjQahpoqPowg9epKFlXCi",
                        14: "1ZFvaX_C9JPw3ZQ30ue21EQXvN5dhVHPg",
                        15: "14XFc49AaQFsCKzwkYnr866iGTo2fVIG3",
                        16: "1dniMi3ey2QBt6RRHt1c91dPVr3WgAceF",
                        17: "1MZ1iEC7aixiUgXUtReaqY2r4z9Ca3V2o",
                        18: "1xGYEKoJkW9ZwOE5OXtRBphzxtOeP56Q-",
                    },
                },
            ],
            "sources": {
                "M1": [2], "M2": [1, 4], "M3": [3], "M4": [3], "M5": [3, 4], "M6": [3, 4], "M7": [1, 3, 4], "M8": [3], "M9": [3],
            },
        },
    ],
    "J5": [
        {
            "date": "2026-12-15",
            "views": [
                {
                    "view": 1,
                    "camera": "C32_Lens1",
                    "folder_id": "1VNlQEDMUQzRBZxySsQOwOfYToL3NoW4Q",
                    "movements": ["M1", "M4"],
                    "gates": _J5_TUESDAY_GATES[1],
                    "videos": {  # 2026-12-15, hour -> file
                        7: "1D4VqoqUBVUI03Do5COWJODCdpqaOn--z",
                        8: "1G_8W6xbxaVuhrlNPzjH5t17NFfL28eFv",
                        9: "1DJdNVJfsn1rK3FfLR2gFu-n2xRdepqZh",
                        10: "1GoWeeTDZxoGlzgF5fx4-ogAnZ2cSFvf7",
                        11: "1cddzJo4TxEWAV9yA-OYcIr-eXZAhAj0G",
                        12: "1K8OdeP8mSEMalcohYhhuzb6f05WMFJ17",
                        13: "1qeixN7ctlaswFGqdfha7B2Kc_1ohRtrr",
                        14: "1PBaD7-Pb3_ARya0w8-C0Fc_y8NLqOKIy",
                        15: "1l3RagVr8ODVeeCF1Ylj_zhmmaLMpcmOw",
                        16: "1ee1pFiuAcgTDjUCxH8vZR1nGfSuPauBh",
                        17: "1GRPOeXooXbWUnhC-zTJvFaaPH55mR6OW",
                        18: "1_8yHdEZWJBOX2hFOnVzo3NNGwnXvse5R",
                    },
                },
                {
                    "view": 2,
                    "camera": "C9_Lens1",
                    "folder_id": "1tlI0sEFb0jhkWKJDHXmjTGoplFxgqsFE",
                    "movements": ["M3"],
                    "gates": _J5_TUESDAY_GATES[2],
                    "videos": {  # 2026-12-15, hour -> file
                        7: "11anbYXHP2P8Hue8z1CC6rWsSCggSaa8t",
                        8: "15LcJ2RZt-_7DbAgDm_2Glgn1OIQM6AEz",
                        9: "1uDz3lGNIyEafaD_EIEDpysrL69EMRvXW",
                        10: "1ryl-3bb-vTNkAtvJFXy2MVgA1ErM04zu",
                        11: "1UvSxmAqRaNvoqNE4-9MrNtKmPfD1Yd-z",
                        12: "14B-AcMVe94X7DN7VrZToo4W6kEWjW9d7",
                        13: "13CJ-gIatBYXYd1A5w_Zpe4p5WAITFLSm",
                        14: "1tO8n0fVT3jTpmpoSRMmRd6xrzeThnvs4",
                        15: "1Ct0WnLLaLB8XnLEyVhZjy3I-Mmox6VTN",
                        16: "18UF24aLE2AKlwrbrxhvFOWxMtzltVNUp",
                        17: "1opg72Mdzsemyesi2Y4oU248K7K1bltKi",
                        18: "1a2TVZqbAGPoas2G3SvGRbEHHSQh9Doqq",
                    },
                },
                {
                    "view": 3,
                    "camera": "C32_Lens2",
                    "folder_id": "16wLLCEWiIf3fZixC6A-SAl5EE36EBLkd",
                    "movements": ["M6"],
                    "gates": _J5_TUESDAY_GATES[3],
                    "videos": {  # 2026-12-15, hour -> file
                        7: "1IKLYxFubi-4dsZ0Hm1n1ID3M0RW555YA",
                        8: "1ZYyyuM8i3QDyKv61piI6y9Ptnh9II7rc",
                        9: "1x3MApSznXrCpptcGKMKdQtqrJWK8fO9U",
                        10: "1AUuve5rTBE7099CwNLSCUgbscpt0S1xf",
                        11: "1GeNRRp5fpAdO9bqzSCJXgIA1diwOtB3e",
                        12: "1ChZ0UgNDUsihOFiVWNz0ug95wlsN0C4u",
                        13: "1GAaupJAH3NoGG07GLyk2-EKn7PE33NWN",
                        14: "1qx0HkbtbJVTzbfVZqc5GRHxIO_DA8FM0",
                        15: "1jVrb4FD7TPavqGvplBiU3Xnpjo9tpM7q",
                        16: "1BlGpUD4WrvB6ul-aI27_zKk9T3RPnhkA",
                        17: "1ZwMOtiqrUUGxJVugIQB3xQQ4_Dg4yJ5R",
                        18: "17spdcA55uTic-EGDJju4e2igsofJv11C",
                    },
                },
                {
                    "view": 4,
                    "camera": "C9_Lens2",
                    "folder_id": "1QdkUzB3-Z5K4N8atITpsC2pbg1XywV5t",
                    "movements": ["M2", "M4", "M5"],
                    "gates": _J5_TUESDAY_GATES[4],
                    "videos": {  # 2026-12-15, hour -> file
                        7: "1ucPUh-ATwy29VKqoxItv_LbD8S9y8-nK",
                        8: "1nDzBmfyzU5WRp9Z1jKDorVZKc-CySwOg",
                        9: "1y7tsYjgh3fKaCf8SXg8nRVDsdvZbLNpw",
                        10: "1k4sdl2BJ3Zh6Vs6vJAnWV5zEBO6iHPPF",
                        11: "1hUOqrm_ITCgxYATvWDkoin2oGnxScHpg",
                        12: "1DLgC-U3HSTzRkR-1KxuaxhcSeMEid8qQ",
                        13: "1xt3q-8mxlSWsmKBBF7mhKwQETrQrdgf7",
                        14: "1u7cv5RR5psWBeRt1YyLjc0Lp_KJnblhr",
                        15: "1ssHZxB5Yl-HkumvvrwbSbDkxyVq2v-xy",
                        16: "1c-kTF6hLlXTH4VsguezGXdAxj-S7GQT3",
                        17: "1pqbu0FBi2-OYF5Be_pJwJDZl9XDNS0aG",
                        18: "1dbD4_fRW_YwDweVX_eqdeJDkna5v0AHB",
                    },
                },
            ],
            "sources": {"M1": [1], "M2": [4], "M3": [2], "M4": [4, 1], "M5": [4], "M6": [3]},
        },
        {
            "date": "2026-12-12",
            "views": [
                {
                    "view": 1,
                    "camera": "Camera28_Lens1",
                    "folder_id": "1JObK6KSzIdvxzUmywl4ywScyee_rBk_r",
                    "movements": ["M1", "M2", "M3", "M4", "M5"],
                    "gates": _J5_SATURDAY_GATES[1],
                    "videos": {  # 2026-12-12, hour -> file
                        7: "1eOptGyEAwRLro6mag7y6N6bGonAYV6k3",
                        8: "1650--3RI8LM78b_CRqGM-uJmvmp3sFbh",
                        9: "1Q6FkVGYR7FXrIh_hpGLvJdex0ERj4u8l",
                        10: "1uYK7DsJOjK7JKOUZeNDx_2xjR1HIstgu",
                        11: "1lw8_OsKCfzvHjGjlEPIJrwOc6FtnCklO",
                        12: "1hWklKIGJGrtX5KC1T5UNe7gJX6w76j79",
                        13: "1p38EY8KTtZeLbUXvk45IjtpQ6P0375n6",
                        14: "1SHF6-5K4E_c67AyhG1nJg7Lk1thytF1j",
                        15: "1n6AqUI1G_Le03RpsC9tmbwFHmUpQ-vFW",
                        16: "1BjGqk4YvFsmly8DxlUnJ3ZSOKGk07Kqf",
                        17: "1mZJONQ-s3cC32STxTtG8Yeg0QFe6yTwR",
                        18: "1Ml7Qsi-z4uz57Lk0B7gNTz2vY7zPly1x",
                    },
                },
                {
                    "view": 2,
                    "camera": "Camera28_Lens2",
                    "folder_id": "11GkhCHQcF8u50dauZNgQr9cWs5czBA9U",
                    "movements": ["M6"],
                    "gates": _J5_SATURDAY_GATES[2],
                    "videos": {  # 2026-12-12, hour -> file
                        7: "1u_qZo_RnrGPHpG3GYtXU3T2mPn2NgP1b",
                        8: "1300Mx-4t_ASlUlvrb0WNFLCXaKaGruvV",
                        9: "1VH28YZsB9FgtqVKG1wcXHruMnpQfuXDg",
                        10: "1j2KS4z3gcq5diuChm9ffhwzNhdxGfbrL",
                        11: "1AmqulYkiZsEIv1V1uv_yQ9Y7KkRt59Uq",
                        12: "1CoaKHIUX4cEvkBYO-1jhmuPAnQNJ2zoe",
                        13: "1pAfOYpDsYB2DyGCONE2qpLmS-rQTBkyI",
                        14: "1iRhuRrUn1vcAOOEAkaS0gulN7U6FoV38",
                        15: "1ZrsvA_YhxR6JxYZpU3VIpK4TPetSBMZs",
                        16: "16v7TSdyzF2nN1hXEf4Cxks3d4Uquxf68",
                        17: "1icdGKw33LdqPVxf9Y1Fr3nkCiRGspjdX",
                        18: "1dphbww4d0TEibT-vfpueMqyksGxxN4MP",
                    },
                },
            ],
            "sources": {"M1": [1], "M2": [1], "M3": [1], "M4": [1], "M5": [1], "M6": [2]},
        },
    ],
    "J12": [
        {
            "date": "2026-12-19",
            "views": [
                {
                    "view": 1,
                    "camera": "C38_Lens1",
                    "folder_id": "1yzT6cK3EvZb-O0renDAGU6C3YHPMjL-G",
                    "movements": ["M1", "M4"],
                    "gates": _J12_GATES[1],
                    "videos": {  # 2026-12-19, hour -> file
                        7: "1ds3rufR8CgxF-SaWIyhP83V-ZpLK_vq3",
                        8: "1SO_u0PSkLwJUkVJjgug1BsWzqFInoqhg",
                        9: "1OMYNZharijQVWHUrAdQk_9NkvMIS_MgJ",
                        10: "1pkv7VsfFGh6jismfLCmWXS6Z6vX3zvKN",
                        11: "1iRoi1mwOZmhPgWyMbRB5DxIJjUjwnCmb",
                        12: "156qFdkBhpePw-4znsLHtGMzpIk_atLut",
                        13: "1PXk3YXDgcmcD-zM-AVfdy5eXf40FaDf9",
                        14: "1cMW0xlN41d_xGc1b7nPMRCQwWQH4cpDw",
                        15: "1v4q86LhPo529SH313XjM7Q35FOMAMe-v",
                        16: "1PVCqOezV9VVhCjReSAll3NIDeEcEa5ZY",
                        17: "14rYiE_aKAD07a_auD_KAzVNP9M25uXXd",
                        18: "1sVweKQszl2wAP1rMRLBPq9QJMfGRbbBF",
                    },
                },
                {
                    "view": 2,
                    "camera": "C38_Lens2",
                    "folder_id": "1kdAXOwgma3YeL4sQiATY3bCeJS5b6hYw",
                    "movements": ["M2", "M3"],
                    "gates": _J12_GATES[2],
                    "videos": {  # 2026-12-19, hour -> file
                        7: "1b9-m9QNyE7IVseH7gSzzI44uN1MD6EcZ",
                        8: "177IdVnCip9gH-5X9_fCtzpK3ooPd4ZS5",
                        9: "1XlW-_IZxv7uGbB2z_hPRN7AkLRpzjGRK",
                        10: "1R7LZ19oAuyFb18YfYFcC6LuSLq1g-WxX",
                        11: "13_WTFndynE7oQJicacg_0WkRYvxT0rSK",
                        12: "1CNyqSDAUkA6vn7V3Qf8HhDTtN7sUR12T",
                        13: "16XBve5B07092M5Ecc7cosQHJ5DgOkV9A",
                        14: "1P6VI45Vhh2lIjThT3vMD7LGaOS8nadyh",
                        15: "1z_6oZLllMNcH0DljnGnvrG39JevCp9I1",
                        16: "1IFiHfqkJEE6BL8YLm_Bw-SqYDa_Lu4uL",
                        17: "1tSML3YPJgSegfNnDdkSECuRs5XTjbPSp",
                        18: "1tAGGhodf8TXvG0n1Sbv2A1u5faXnmrW8",
                    },
                },
            ],
            "sources": {"M1": [1], "M2": [2], "M3": [2], "M4": [1]},
        },
    ],
    "C3": [
        {
            "date": "2026-12-19",
            "other_days_elsewhere": True,  # C16 and C22 filmed other places on other days
            "views": [
                {
                    "view": 1,
                    "camera": "C16_Lens1",
                    "folder_id": "181a9sBQndyrSdGhxWeDP7WT1BkViu3Ma",
                    "subfolder_id": "1C65p9rsRlbgaFVHdsasq-Shtdr2zrH_1",
                    "movements": ["M2", "M3", "M7"],
                    "gates": _C3_GATES[1],
                    # Vehicles also drive between the station road (C) and the opening in the median: not in the survey
                    "paths": {"B->D": "M2", "B->C": "M3", "B->A": "M7", "C->A": "", "A->C": "", "C->D": "", "A->D": ""},
                    "only_if_seen": ["C->D", "A->D"],
                    "videos": {  # 2026-12-19, hour -> file
                        7: "1FTZ7vNUeqGNkDDvnn6LD6zbvodaIeLVj",
                        8: "1HXcA0EezTVZVw9YTFl9XljHiwOXAvNhU",
                        9: "11w2Rr6hlaOLM8C1ckoJxCx7uPOgkq9zp",
                        10: "1aGGY-1dzp9WhRlI--AkPWNDKQKa-7fjy",
                        11: "1bOCmiBRxybg8E8QEH-3tNCXwdLj-lAjH",
                        12: "1lEOXriuV34zWuFn1PBUwIRe6quB3exbd",
                        13: "1o4oPoyX0PcWZJKiVkU6lGLfmyFXrx_hZ",
                        14: "1fZPb1LN-WKDi520eIZDYDmiP8xRxjvfi",
                        15: "1Fwn_t_eON_6T025ZlW9yZxxV1KWYatw2",
                        16: "14wW2v7ZGIskZdNgaaQFEQfGmMAz-PSPh",
                        17: "1hSNjP3vQAw-XnU2WrjwJHNr-blzW9_Rx",
                        18: "1Yeb05KgaHGuiexYLk0n9tlE5jU4Xacx6",
                    },
                },
                {
                    "view": 2,
                    "camera": "C22_Lens1",
                    "folder_id": "1SVGPvO4BwCaPZI3HjNibxC5G1kCidFJr",
                    "subfolder_id": "1HkpZNJY4H7BYF8X-tnMe3bk084laft0Y",
                    "movements": ["M4", "M5"],
                    "gates": _C3_GATES[2],
                    "roads": _C3_VIEW_ROADS[2],
                    "paths": {"D->A": "M4", "D->E": "M5", "E->A": "M6/M7", "F->A": "", "F->E": "", "D->F": "", "E->F": ""},
                    "only_if_seen": ["F->E", "D->F", "E->F"],
                    "also_counted": ["M6/M7"],  # kept in the files of the video, but in no tab of the sheet
                    "videos": {  # 2026-12-19, hour -> file
                        7: "1txmC1k4G5q6-Mbm1j2xi4qhgfNRAmqDv",
                        8: "1ShUFTBL0QrO5rZzRpn2E_UK4WFyzPvq9",
                        9: "1ABjtsha_6yBWEdgMmWmZrAv4QqLROrNX",
                        10: "1JoKRT1VufLgbCh1B479xBenTkr1ZmEKg",
                        11: "1Zt69mpCTw1UWaCR6Q2fx8VFTZN5WhEu9",
                        12: "1Sg4F4t63GIsDAUBibIgjrvvTWc57ulyf",
                        13: "1zZII5juR8y69SCQmlV3UeNb_QV-CumoH",
                        14: "1rbGJOIEIHR07Y0F8c06UqFloRFpk_D7g",
                        15: "1wx-mNXuCEsjezFC0dvAHyxW_7YrFSDVu",
                        16: "15uRYfcsQ12yj9jFKGpaYa2BWqCvHpflk",
                        17: "1PMJwkTYVyxil65_99w96cFT2_01BrEyd",
                        18: "1Xt2hkhQfcClpMm9q-5tub0EjxgAFwVuC",
                    },
                },
            ],
            "sources": {"M1": [], "M2": [1], "M3": [1], "M4": [2], "M5": [2], "M6": [], "M7": [1]},
            "not_visible": {
                "M1": "Not filmed: this carriageway of Olcott Mawatha is behind both cameras",
                "M6": "Not counted: looks the same as M7 in camera view 2, both come through the opening in the median",
            },
        },
    ],
}


def junction_view(name_or_url: str) -> Optional[Tuple[str, Dict[str, Any]]]:
    """(junction, camera view) of a file name such as Camera22_Lens1_2026-12-12_07-00_to_08-00.mp4."""
    name = Path(name_or_url or "").name.lower()
    for code, surveys in JUNCTION_SURVEYS.items():
        for survey in surveys:
            if survey.get("other_days_elsewhere") and survey["date"] not in name:
                continue
            for view in survey["views"]:
                if name.startswith(view["camera"].lower() + "_"):
                    return code, view
    return None


def place_kind(place_code: str) -> str:
    """What a place filmed by several cameras is: "junction" (J2) or "cordon" (C3). Empty for every other place."""
    code = place_code.strip().upper()
    return "" if code not in JUNCTION_SURVEYS else "cordon" if code.startswith("C") else "junction"


def counted_movements(place_code: str, name: str) -> Optional[FrozenSet[str]]:
    """The movements a video is counted for, or None for all of them."""
    found = junction_view(name)
    if not found or found[0] != (place_code or "").upper():
        return None
    return frozenset(found[1]["movements"] + found[1].get("also_counted", []))


def gate_spec(place_code: str, name: str) -> Dict[str, Any]:
    """Arms and movements that the gates of a video stand for: those of the place, or of this camera view when it shows roads
    of its own ("paths" in JUNCTION_SURVEYS)."""
    spec = PLACE_OD_SPECS.get((place_code or "").upper(), {})
    found = junction_view(name)
    if not found or found[0] != (place_code or "").upper() or "paths" not in found[1]:
        return spec
    view = found[1]
    types = {m["id"]: m["type"] for m in spec["od_movements"].values()}
    pairs = [od.split("->") for od in view["paths"]]
    roads = view.get("roads", {})
    arms = [*spec["arms"], *roads]
    return {
        **spec,
        "arms": arms,
        "arm_labels": {**spec["arm_labels"], **roads},
        "entry_only_arms": [a for a in arms if a in {o for o, _ in pairs} - {d for _, d in pairs}],
        "exit_only_arms": [a for a in arms if a in {d for _, d in pairs} - {o for o, _ in pairs}],
        # a way without a movement of the survey is named by its arms: the vehicle is recognised, and not counted
        "od_movements": {od: {"id": m or od, "type": types.get(m, "internal")} for od, m in view["paths"].items()},
        "only_if_seen": view.get("only_if_seen", []),
    }


# Mapped strictly from the survey spreadsheet (Place -> Camera ID) and junction movement diagrams (C4-C11).
SURVEY_PLACES: List[Dict[str, Any]] = [
    {
        "place_code": "C3",
        "name": "Bastian Mawatha / Olcott Mawatha",
        "camera_ids": ["C16"],  # C22 also filmed other places: its C3 videos are known by their file names
        "camera_label": "C16 Lens 1, C22 Lens 1",
        "default_count_mode": "both",
        "inbound_movements": [
            "M2: B to D — W. E. Bastian Mw (LK045) -> Olcott Mw west (LK044)",
            "M3: B to C — W. E. Bastian Mw (LK045) -> Road to Fort Railway Station",
            "M7: B to A — W. E. Bastian Mw (LK045) -> Olcott Mw east (LK027)",
        ],
        "outbound_movements": [],
        "internal_movements": ["M1 (A->D)", "M4 (D->A)", "M5 (D->D U-turn)", "M6 (A->A U-turn)"],
        "external_movements": [],
        "note": "Only M2, M3, M7 (from Bastian Mw) form the cordon / S3 count. No outbound movement. The two cameras show M2, M3, M4, M5 and M7; M1 and M6 cannot be counted from them.",
        "default_line": _C16_LINE,
        "default_inbound": _C16_INBOUND,
        "default_line_source": "C3 / C16_Lens1 4-Arm O-D Gates (Inbound/Internal + U-turns)",
        "default_gates": CAMERA_DEFAULT_GATES["C16"],
    },
    {
        "place_code": "C4",
        "name": "Olcott Mawatha east / Saunders Place / Mihindu Mawatha",
        "camera_ids": [],
        "camera_label": "C4 Cordon",
        "default_count_mode": "both",
        "inbound_movements": [
            "M3: C to A — Olcott Mw east (LK025) -> Olcott Mw west (LK023)",
            "M4: C to B — Olcott Mw east (LK025) -> Saunders Pl (LK024)",
        ],
        "outbound_movements": [
            "M2: A to C — Olcott Mw west (LK023) -> Olcott Mw east (LK025)",
            "M5: B to C — Saunders Pl (LK024) -> Olcott Mw east (LK025)",
            "M6: A to D — Olcott Mw west (LK023) -> Mihindu Mw (LK026)",
            "M7: B to D — Saunders Pl (LK024) -> Mihindu Mw (LK026)",
        ],
        "internal_movements": ["M1 (A->B)"],
        "external_movements": ["M8 (C->D)"],
        "note": "Olcott Mw east (LK025) and Mihindu Mw (LK026) are outside roads.",
        "default_line": None,
        "default_inbound": "left",
        "default_line_source": "",
    },
    {
        "place_code": "C5",
        "name": "Old Moor Street / Dam Street",
        "camera_ids": ["C1", "C11", "C12"],
        "camera_label": "C1 / C11 / C12 Camera",
        "default_count_mode": "both",
        "inbound_movements": [
            "M6: C to B — Old Moor St (LK048) -> Saunders Pl north (LK047)",
            "M8: C to E — Old Moor St (LK048) -> Saunders Pl south (LK046)",
            "M9: D to B — Dam St east (LK049) -> Saunders Pl north (LK047)",
            "M10: D to E — Dam St east (LK049) -> Saunders Pl south (LK046)",
        ],
        "outbound_movements": [
            "M2: A to D — Dam St west (LK050) -> Dam St east (LK049)",
            "M4: B to D — Saunders Pl north (LK047) -> Dam St east (LK049)",
            "M12: E to D — Saunders Pl south (LK046) -> Dam St east (LK049)",
        ],
        "internal_movements": ["M1 (A->B)", "M3 (A->E)", "M5 (B->E)", "M11 (E->B)"],
        "external_movements": ["M7 (C->D)"],
        "note": "Old Moor Street and Dam Street west are one-way towards the junction.",
        "default_line": _C1_LINE,
        "default_inbound": _C1_INBOUND,
        "default_line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
        "default_gates": CAMERA_DEFAULT_GATES["C1"],
    },
    {
        "place_code": "C6",
        "name": "New Moor Street / Saunders Place",
        "camera_ids": ["C21", "C15"],
        "camera_label": "C21 / C15 Camera",
        "default_count_mode": "outbound",
        "inbound_movements": [],
        "outbound_movements": [
            "M1: A to C — New Moor St west (LK053) -> New Moor St east (LK052)",
            "M3: B to C — Saunders Pl north (LK051) -> New Moor St east (LK052)",
            "M6: D to C — Saunders Pl south (LK047) -> New Moor St east (LK052)",
        ],
        "internal_movements": ["M2 (A->D)", "M4 (B->D)", "M5 (D->B)"],
        "external_movements": [],
        "note": "There is no inbound movement at this point.",
        "default_line": None,
        "default_inbound": "right",
        "default_line_source": "",
    },
    {
        "place_code": "C7",
        "name": "Central Road / Saunders Place",
        "camera_ids": ["C18", "C4"],
        "camera_label": "C18 / C4 Camera",
        "default_count_mode": "inbound",
        "inbound_movements": [
            "M1: A to C — Central Rd east (LK054) -> Central Rd west (LK033)",
            "M2: A to B — Central Rd east (LK054) -> Saunders Pl (LK051)",
        ],
        "outbound_movements": [],
        "internal_movements": ["M3 (B->C)"],
        "external_movements": [],
        "note": "There is no outbound movement at this point.",
        "default_line": _C18_LINE,
        "default_inbound": _C18_INBOUND,
        "default_line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
        "default_gates": CAMERA_DEFAULT_GATES["C18"],
    },
    {
        "place_code": "C9",
        "name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
        "camera_ids": ["C36", "C14"],
        "camera_label": "C36 / C14 Camera",
        "default_count_mode": "outbound",
        "inbound_movements": [],
        "outbound_movements": [
            "M1: A to C — Sir Ratnajothi Mw west (LK034) -> east (LK056) [also S6]",
            "M3: B to C — St Paul's Mw (LK055) -> Sir Ratnajothi Mw east (LK056) [also S6]",
        ],
        "internal_movements": ["M2 (A->B)"],
        "external_movements": [],
        "note": "There is no inbound movement at this point. M1 and M3 are also corridor count S6 on LK056.",
        "default_line": _C36_LINE,
        "default_inbound": _C36_INBOUND,
        "default_line_source": "C9 / C36_Lens2 3-Arm O-D Gates (Outbound/Internal)",
        "default_gates": CAMERA_DEFAULT_GATES["C36"],
    },
    {
        "place_code": "C10",
        "name": "Sri Kathiresan Street / St Paul's Mawatha",
        "camera_ids": ["C24"],
        "camera_label": "C24 Camera",
        "default_count_mode": "inbound",
        "inbound_movements": [
            "M3: B to C — Sri Kathiresan St north (LK068) -> St Paul's Mw east (LK055)",
            "M4: B to D — Sri Kathiresan St north (LK068) -> Sri Kathiresan St south (LK036)",
            "M5: B to A — Sri Kathiresan St north (LK068) -> St Paul's Mw west (LK067)",
        ],
        "outbound_movements": [],
        "internal_movements": ["M1 (A->C)", "M2 (A->D)", "M6 (C->D)", "M7 (C->A)"],
        "external_movements": [],
        "note": "There is no outbound movement at this point.",
        "default_line": None,
        "default_inbound": "down",
        "default_line_source": "",
    },
    {
        "place_code": "C11",
        "name": "Sea Street / St Paul's Mawatha",
        "camera_ids": ["C2"],
        "camera_label": "C2 Camera",
        "default_count_mode": "outbound",
        "inbound_movements": [],
        "outbound_movements": [
            "M1: A to B — Sea St south (LK066) -> Sea St north (LK069)",
        ],
        "internal_movements": ["M2 (A->C)"],
        "external_movements": [],
        "note": "There is no inbound movement at this point. M2 goes into St Paul's Mawatha (LK067).",
        "default_line": _C2_LINE,
        "default_inbound": _C2_INBOUND,
        "default_line_source": "C11 / C2_Lens2 3-Arm O-D Gates (Outbound/Internal)",
        "default_gates": CAMERA_DEFAULT_GATES["C2"],
    },
]

S5_FOLDER_ID = "1FcuViZwjgU9T2mDPLFGxfTTg39Krznh0"
S4_FOLDER_ID = "1BgLltgha-4lZFQS54KyhOBZIkRtxt1Ax"
S5_FOLDER_URL = f"https://drive.google.com/drive/folders/{S5_FOLDER_ID}"
S4_FOLDER_URL = f"https://drive.google.com/drive/folders/{S4_FOLDER_ID}"

# Isolated Screenline S5 & S4 Places for RunPod pod underground_rose_chimpanzee (wz8nwzmdjq11ah)
S4_S5_PLACES: List[Dict[str, Any]] = [
    {
        "place_code": "S5",
        "name": "Screenline S5 Corridor",
        "camera_ids": ["C20"],
        "camera_label": "C20 Camera (Lens 1)",
        "default_count_mode": "both",
        "inbound_movements": [
            "S5 Direction 1 — approaching carriageway",
        ],
        "outbound_movements": [
            "S5 Direction 2 — receding carriageway",
        ],
        "internal_movements": [],
        "external_movements": [],
        "note": "Google Drive folder with 12 hourly MP4s, 07:00–19:00 on 2026-12-19. Weekday or weekend sheet is chosen from the date of each video.",
        "default_line": _C20_LINE,
        "default_inbound": _C20_INBOUND,
        "default_line_source": CAMERA_DEFAULT_LINES["C20"]["line_source"],
    },
    {
        "place_code": "S4",
        "name": "Screenline S4 Corridor",
        "camera_ids": ["C25"],
        "camera_label": "C25 Camera (Lens 2)",
        "default_count_mode": "both",
        "inbound_movements": [
            "S4 Direction 1 — approaching carriageway",
        ],
        "outbound_movements": [
            "S4 Direction 2 — receding carriageway",
        ],
        "internal_movements": [],
        "external_movements": [],
        "note": "Google Drive folder with 12 hourly MP4s, 07:00–19:00 on 2026-12-19. Weekday or weekend sheet is chosen from the date of each video.",
        "default_line": _C25_LINE,
        "default_inbound": _C25_INBOUND,
        "default_line_source": CAMERA_DEFAULT_LINES["C25"]["line_source"],
    },
]

def _junction_place(code: str, name: str) -> Dict[str, Any]:
    """The place of a junction. Its cameras also film other places, so its videos are known by their file names."""
    by_type: Dict[str, List[str]] = {"inbound": [], "outbound": [], "internal": [], "external": []}
    for od, m in PLACE_OD_SPECS[code]["od_movements"].items():
        by_type[m["type"]].append(f"{m['id']} ({od})")
    views = [view for survey in JUNCTION_SURVEYS[code] for view in survey["views"]]
    return {
        "place_code": code,
        "name": name,
        "camera_ids": [],
        "camera_label": ", ".join(v["camera"].replace("Camera", "C").replace("_Lens", " Lens ") for v in views),
        "default_count_mode": "both",
        **{f"{kind}_movements": found for kind, found in by_type.items()},
        "note": f"{len(views)} camera views, put together into the turning movements. Weekday or weekend sheet is chosen from the date of each video.",
        "default_line": None,
        "default_inbound": "down",
        "default_line_source": f"{code} arm gates, one set per camera view",
    }


JUNCTION_PLACES: List[Dict[str, Any]] = [
    _junction_place("J2", "York Street / Sir Baron Jayathilake Mawatha"),
    _junction_place("J5", "York Street corner D. R. Wijewardena Mawatha"),
    _junction_place("J12", "Sea Beach Road / Beach Street"),
]

CAMERA_TO_PLACE: Dict[str, Dict[str, Any]] = {}
PLACE_BY_CODE: Dict[str, Dict[str, Any]] = {}
for _place in SURVEY_PLACES + S4_S5_PLACES + JUNCTION_PLACES:
    _od = PLACE_OD_SPECS.get(_place["place_code"], {})
    _place["arms"] = _od.get("arms", ["A", "B", "C", "D", "E"])
    _place["arm_labels"] = _od.get("arm_labels", {})
    _place["arm_zones"] = _od.get("arm_zones", {})
    _place["entry_only_arms"] = _od.get("entry_only_arms", [])
    _place["exit_only_arms"] = _od.get("exit_only_arms", [])
    _place["od_movements"] = _od.get("od_movements", {})
    PLACE_BY_CODE[_place["place_code"]] = _place
    for _cam in _place["camera_ids"]:
        CAMERA_TO_PLACE[_cam.upper()] = _place


def classify_od_movement(
    place_code: str, origin_arm: str, dest_arm: str, observed: bool = False
) -> Optional[Dict[str, str]]:
    """
    Maps (place_code, origin_arm, dest_arm) -> {'id': 'M6', 'type': 'inbound'|'outbound'|'internal'|'external'}.
    Uses exact survey diagram movement IDs first, then applies the universal Colombo study-area cordon rule
    (outside->inside = inbound, inside->outside = outbound, inside->inside = internal, outside->outside = external)
    while rejecting origins from one-way exit-only arms and exits into one-way entry-only arms.
    With observed=True (the vehicle was really seen driving that way) the one-way rejection is skipped and the cordon
    rule applies, e.g. St Paul's Mw -> Sea St north at C11 is outbound with id 'C->B'.
    """
    spec = PLACE_OD_SPECS.get((place_code or "").upper())
    if not spec:
        return None
    o_arm = origin_arm.upper().strip()
    d_arm = dest_arm.upper().strip()
    if not o_arm or not d_arm:
        return None
    if o_arm == d_arm:
        # Same-arm U-turns are only valid when explicitly listed in the survey movement table (e.g. C3 M5 / M6).
        return spec["od_movements"].get(f"{o_arm}->{d_arm}")
    if not observed and (o_arm in (spec.get("exit_only_arms") or []) or d_arm in (spec.get("entry_only_arms") or [])):
        return None
    key = f"{o_arm}->{d_arm}"
    exact = spec["od_movements"].get(key)
    if exact:
        return exact
    if spec.get("strict_movements"):
        return None
    zones = spec.get("arm_zones") or {}
    if o_arm in zones and d_arm in zones:
        mtype = ZONE_PAIR_TO_TYPE.get((zones[o_arm], zones[d_arm]))
        if mtype:
            return {"id": f"{o_arm}->{d_arm}", "type": mtype}
    return None


def video_movement(place_code: str, name: str, origin: str, dest: str, observed: bool) -> Optional[Dict[str, str]]:
    """What a vehicle of this video did that drove from one gate to another, or None when it cannot have."""
    spec = gate_spec(place_code, name)
    if "only_if_seen" not in spec:
        return classify_od_movement(place_code, origin, dest, observed)
    way = f"{origin}->{dest}"
    return spec["od_movements"].get(way) if observed or way not in spec["only_if_seen"] else None


def describe_arm_role(place_code: str, arm: str) -> Dict[str, str]:
    """
    Returns diagram-accurate visual metadata for an O-D arm gate:
      - role_tag: e.g. 'ENTRY', 'OUTBOUND M1', 'INTERNAL M2', 'INBOUND ENTRY'
      - movement_type: 'inbound' | 'outbound' | 'internal' | 'external' | 'entry' | 'mixed'
      - color_hex: hex color matching the survey diagram legend
      - arrow_dir: 'inward' | 'outward' | 'both'
    """
    a_up = (arm or "").upper().strip()
    spec = PLACE_OD_SPECS.get((place_code or "").upper())
    if not spec or not a_up:
        return {
            "role_tag": "",
            "movement_type": "mixed",
            "color_hex": "#FFD600",
            "arrow_dir": "inward",
        }

    entry_only = a_up in (spec.get("entry_only_arms") or [])
    exit_only = a_up in (spec.get("exit_only_arms") or [])
    od_mvs: Dict[str, Dict[str, str]] = spec.get("od_movements") or {}

    exits_here: List[Dict[str, str]] = []
    enters_here: List[Dict[str, str]] = []
    for pair, mv in od_mvs.items():
        if "->" not in pair:
            continue
        o_a, d_a = pair.split("->", 1)
        if d_a.strip().upper() == a_up:
            exits_here.append(mv)
        if o_a.strip().upper() == a_up:
            enters_here.append(mv)

    if exit_only or (exits_here and not enters_here and not entry_only):
        types_ord = list(dict.fromkeys(m["type"] for m in exits_here))
        ids_str = "/".join(m["id"] for m in exits_here[:3])
        if len(types_ord) == 1:
            mtype = types_ord[0]
            return {
                "role_tag": f"{mtype.upper()} {ids_str}".strip(),
                "movement_type": mtype,
                "color_hex": MOVEMENT_COLORS.get(mtype, "#FFD600"),
                "arrow_dir": "outward",
            }
        primary = types_ord[0] if types_ord else "inbound"
        short_map = {"inbound": "IN", "outbound": "OUT", "internal": "INT", "external": "EXT"}
        combo = "/".join(f"{m['id']}({short_map.get(m['type'], m['type'][:3].upper())})" for m in exits_here[:3])
        return {
            "role_tag": f"EXIT {combo}".strip(),
            "movement_type": primary,
            "color_hex": MOVEMENT_COLORS.get(primary, "#FFD600"),
            "arrow_dir": "outward",
        }

    if entry_only or (enters_here and not exits_here):
        enter_types = list(dict.fromkeys(m["type"] for m in enters_here))
        ids_str = "/".join(m["id"] for m in enters_here[:3])
        if len(enter_types) == 1 and enter_types[0] == "inbound":
            return {
                "role_tag": f"INBOUND ENTRY {ids_str}".strip(),
                "movement_type": "inbound",
                "color_hex": MOVEMENT_COLORS["inbound"],
                "arrow_dir": "inward",
            }
        zone_here = (spec.get("arm_zones") or {}).get(a_up, "")
        if zone_here == "outside":
            return {
                "role_tag": f"CORDON ENTRY {ids_str}".strip(),
                "movement_type": "inbound",
                "color_hex": MOVEMENT_COLORS["inbound"],
                "arrow_dir": "inward",
            }
        return {
            "role_tag": f"ENTRY {ids_str}".strip(),
            "movement_type": "entry",
            "color_hex": "#FFD600",
            "arrow_dir": "inward",
        }

    # Two-way arm (vehicles both enter from and exit into this road)
    exit_types = list(dict.fromkeys(m["type"] for m in exits_here))
    if len(exits_here) == 1 and len(enters_here) == 1:
        ex_m, en_m = exits_here[0], enters_here[0]
        short_map = {"inbound": "IN", "outbound": "OUT", "internal": "INT", "external": "EXT"}
        p_type = ex_m["type"]
        return {
            "role_tag": f"{short_map.get(ex_m['type'], 'EX')} {ex_m['id']} / {short_map.get(en_m['type'], 'EN')} {en_m['id']}",
            "movement_type": p_type,
            "color_hex": MOVEMENT_COLORS.get(p_type, "#3B82F6"),
            "arrow_dir": "both",
        }
    zone = (spec.get("arm_zones") or {}).get(a_up, "")
    if zone == "outside":
        return {
            "role_tag": "IN/OUT CORDON",
            "movement_type": "outbound",
            "color_hex": MOVEMENT_COLORS["outbound"],
            "arrow_dir": "both",
        }
    fallback_type = exit_types[0] if len(exit_types) == 1 else "mixed"
    arm_palette = {"A": "#38BDF8", "B": "#22C55E", "C": "#FFD600", "D": "#F97316", "E": "#A855F7"}
    return {
        "role_tag": "2-WAY",
        "movement_type": fallback_type,
        "color_hex": MOVEMENT_COLORS.get(fallback_type, arm_palette.get(a_up, "#FFD600")),
        "arrow_dir": "both",
    }

DEFAULT_FOLDERS: List[Dict[str, Any]] = [
    {
        "place_code": "C5",
        "camera_id": "C1",
        "label": "C5 — Lens 1 (C1 & C11)",
        "url": "https://drive.google.com/drive/folders/1BF1BZlSyTeSqZAwfr9StTO3lpUMuMlAb",
        "count_mode": "both",
    },
    {
        "place_code": "C7",
        "camera_id": "C18",
        "label": "C7 — Lens 2 (C18)",
        "url": "https://drive.google.com/drive/folders/1I3sP9IAz3dzwJRcHMBe3naXoAwFkY0aq",
        "count_mode": "inbound",
    },
    {
        "place_code": "C9",
        "camera_id": "C36",
        "label": "C9/S6 — Lens 2 (C36)",
        "url": "https://drive.google.com/drive/folders/1Ibp-cBh5nWHn5xEzR-NWnR6HLK1buHuE",
        "count_mode": "outbound",
    },
    {
        "place_code": "C11",
        "camera_id": "C2",
        "label": "C11 — Lens 2 (C2)",
        "url": "https://drive.google.com/drive/folders/10hAvpPmpdBDom06GAPwmY_mp6si8nanN",
        "count_mode": "outbound",
    },
]


S4_S5_FOLDERS: List[Dict[str, Any]] = [
    {
        "place_code": "S5",
        "camera_id": "C20",
        "label": "S5 Folder — Direction 1 & 2 · C20",
        "url": S5_FOLDER_URL,
        "count_mode": "both",
    },
    {
        "place_code": "S4",
        "camera_id": "C25",
        "label": "S4 Folder — Direction 1 & 2 · C25",
        "url": S4_FOLDER_URL,
        "count_mode": "both",
    },
]


JUNCTION_FOLDERS: List[Dict[str, Any]] = [
    {
        "place_code": code,
        "camera_id": view["camera"].split("_")[0].replace("Camera", "C"),
        "label": f"{code} {survey['date']} View {view['view']} — {', '.join(view['movements'])} · {view['camera'].replace('_', ' ')}",
        "url": f"https://drive.google.com/drive/folders/{view['folder_id']}",
        "count_mode": "both",
    }
    for code, surveys in JUNCTION_SURVEYS.items()
    for survey in surveys
    for view in survey["views"]
]


def _make_s4_s5_video(
    place_code: str,
    camera_id: str,
    lens: str,
    date: str,
    hour_start: int,
    file_id: str,
) -> Dict[str, Any]:
    place = PLACE_BY_CODE[place_code]
    h1 = f"{hour_start:02d}"
    h2 = f"{hour_start + 1:02d}"
    cam_line = CAMERA_DEFAULT_LINES.get(camera_id.upper())
    return {
        "id": f"s4s5_{place_code.lower()}_{camera_id.lower()}_{date.replace('-', '')}_{h1}_{h2}",
        "dataset": "s4_s5",
        "gpu_shard": "s4_s5",
        "place_code": place_code,
        "place_name": place["name"],
        "camera_id": camera_id,
        "lens": lens,
        "date": date,
        "name": f"{camera_id}_{lens}_{date}_{h1}-00_to_{h2}-00.mp4",
        "time_slot": f"{h1}:00 – {h2}:00",
        "url": f"https://drive.google.com/file/d/{file_id}/view",
        "count_mode": "both",
        "line": cam_line["line"] if cam_line else place["default_line"],
        "lines": cam_line.get("lines") if cam_line else None,
        "inbound": cam_line["inbound"] if cam_line else place["default_inbound"],
        "line_source": cam_line["line_source"] if cam_line else place["default_line_source"],
        "gates": [],
    }


def _make_junction_videos(place_code: str) -> List[Dict[str, Any]]:
    """The videos of all camera views, hour by hour, so that every hour is complete as early as possible."""
    place = PLACE_BY_CODE[place_code]
    videos = []
    for survey, hour in itertools.product(JUNCTION_SURVEYS[place_code], range(24)):
        date = survey["date"]
        for view in survey["views"]:
            if hour not in view["videos"]:
                continue
            camera, lens = view["camera"].split("_")
            h1, h2 = f"{hour:02d}", f"{hour + 1:02d}"
            videos.append(
                {
                    "id": f"{place_code.lower()}_view{view['view']}_{date.replace('-', '')}_{h1}_{h2}",
                    "dataset": place_code.lower(),
                    "gpu_shard": place_code.lower(),
                    "place_code": place_code,
                    "place_name": place["name"],
                    "camera_id": camera.replace("Camera", "C"),
                    "lens": lens,
                    "date": date,
                    "name": f"{view['camera']}_{date}_{h1}-00_to_{h2}-00.mp4",
                    "time_slot": f"{h1}:00 – {h2}:00",
                    "url": f"https://drive.google.com/file/d/{view['videos'][hour]}/view",
                    "count_mode": "both",
                    "line": None,
                    "inbound": "down",
                    "line_source": f"{place_code} view {view['view']}: {', '.join(view['movements'])}",
                    "gates": [dict(g, line=[list(p) for p in g["line"]]) for g in view["gates"]],
                }
            )
    return videos


def _make_video(
    place_code: str,
    camera_id: str,
    lens: str,
    date: str,
    hour_start: int,
    file_id: str,
) -> Dict[str, Any]:
    place = PLACE_BY_CODE[place_code]
    h1 = f"{hour_start:02d}"
    h2 = f"{hour_start + 1:02d}"
    # Note: On 2026-12-12 DVR C2 recorded Colombo Fort (York St roundabout); on 2026-12-17 DVR C2 recorded Place C11 (Sea St / St Paul's Mw).
    is_c2_fort_dec12 = camera_id.upper() == "C2" and date == "2026-12-12"
    cam_line = _C2_DEC12_LINE_INFO if is_c2_fort_dec12 else CAMERA_DEFAULT_LINES.get(camera_id.upper())
    cam_gates = _C2_DEC12_GATES if is_c2_fort_dec12 else CAMERA_DEFAULT_GATES.get(camera_id.upper())
    return {
        "id": f"{place_code.lower()}_{camera_id.lower()}_{date.replace('-', '')}_{h1}_{h2}",
        "dataset": "day1_3",
        "place_code": place_code,
        "place_name": place["name"],
        "camera_id": camera_id,
        "lens": lens,
        "date": date,
        "name": f"{camera_id}_{lens}_{date}_{h1}-00_to_{h2}-00.mp4",
        "time_slot": f"{h1}:00 – {h2}:00",
        "url": f"https://drive.google.com/file/d/{file_id}/view",
        "count_mode": place["default_count_mode"],
        "line": cam_line["line"] if cam_line else None,
        "inbound": cam_line["inbound"] if cam_line else place["default_inbound"],
        "line_source": cam_line["line_source"] if cam_line else "",
        "gates": [dict(g, line=[list(p) for p in g["line"]]) for g in cam_gates] if cam_gates else [],
    }


DAY4_CALIBRATED_CAMERAS: Dict[str, str] = {
    "C12": "C5",
    "C15": "C6",
    "C4": "C7",
    "C14": "C9",
    "C18": "C11",
    "C16": "C3",
    "C20": "S5",
    "C25": "S4",
}


def _make_day4_video(
    camera_id: str,
    lens: str,
    date: str,
    hour_start: int,
    file_id: str,
    gpu_shard: str = "day4_a40",
    place_code: str = "",
) -> Dict[str, Any]:
    h1 = f"{hour_start:02d}"
    h2 = f"{hour_start + 1:02d}"
    resolved_pcode = (place_code or DAY4_CALIBRATED_CAMERAS.get(camera_id.upper(), "")).upper()
    place = PLACE_BY_CODE.get(resolved_pcode)
    is_c18_dec19 = camera_id.upper() == "C18" and date == "2026-12-19"
    cam_line = _C18_DEC19_LINE_INFO if is_c18_dec19 else (CAMERA_DEFAULT_LINES.get(camera_id.upper()) if place else None)
    cam_gates = _C18_DEC19_GATES if is_c18_dec19 else (CAMERA_DEFAULT_GATES.get(camera_id.upper()) if place else None)
    return {
        "id": f"day4_{camera_id.lower()}_{lens.lower()}_{date.replace('-', '')}_{h1}_{h2}",
        "dataset": "day4",
        "gpu_shard": gpu_shard,
        "place_code": resolved_pcode,
        "place_name": place["name"] if place else f"Day 4 Survey · {camera_id} ({lens})",
        "camera_id": camera_id,
        "lens": lens,
        "date": date,
        "name": f"{camera_id}_{lens}_{date}_{h1}-00_to_{h2}-00.mp4",
        "time_slot": f"{h1}:00 – {h2}:00",
        "url": f"https://drive.google.com/file/d/{file_id}/view",
        "count_mode": (cam_line.get("count_mode") if cam_line and cam_line.get("count_mode") else (place["default_count_mode"] if place else "both")),
        "line": cam_line["line"] if cam_line else None,
        "inbound": cam_line["inbound"] if cam_line else (place["default_inbound"] if place else "down"),
        "line_source": cam_line["line_source"] if cam_line else "",
        "gates": [dict(g, line=[list(p) for p in g["line"]]) for g in cam_gates] if cam_gates else [],
    }


DEFAULT_VIDEOS: List[Dict[str, Any]] = [
    # 1. Lens 1 – C1 (14 Videos) -> Place C5: Old Moor Street / Dam Street (BOTH, pre-calibrated yellow line)
    _make_video("C5", "C1", "Lens1", "2026-12-17", 6, "1MwcwzyAF7hR71gpEF3tuLPk-FEqTcKsq"),
    _make_video("C5", "C1", "Lens1", "2026-12-17", 7, "147jTNt5ZY4rGkfPx78f7pDYgeH7FdzXa"),
    _make_video("C5", "C1", "Lens1", "2026-12-17", 8, "1y2Zk8NQ56v2pQ8lEgM0RQV_wg72GPvfO"),
    _make_video("C5", "C1", "Lens1", "2026-12-17", 9, "1VxmoCdcv3WyVp-7vtykGDZ97CayNYhMk"),
    _make_video("C5", "C1", "Lens1", "2026-12-17", 10, "1ki22EnMmYohfppA8V1i8CktPvRa6Fazg"),
    _make_video("C5", "C1", "Lens1", "2026-12-17", 11, "1igbEisb3vaFzCEA6DPu6Y6lZpgLjiCA6"),
    _make_video("C5", "C1", "Lens1", "2026-12-17", 12, "1LKaEhK1QqYCwbyuY0a_9yDiM-AhdQ41X"),
    _make_video("C5", "C1", "Lens1", "2026-12-17", 13, "1DD0Rq_XpY0UydX8y1qnObCnRMDaNSxLv"),
    _make_video("C5", "C1", "Lens1", "2026-12-17", 14, "14oEukbXPEXuOr7U6tzjvgGFeoDFuSQHa"),
    _make_video("C5", "C1", "Lens1", "2026-12-17", 15, "1HRscF2NVmxn_Y-CdWaxhfiziXImE4qAO"),
    _make_video("C5", "C1", "Lens1", "2026-12-17", 16, "1CLj0ev0tEZ3s0sEFeq4_YH5VW4FMaTHQ"),
    _make_video("C5", "C1", "Lens1", "2026-12-17", 17, "1oDnxDYMdR8TeKWGJr6bNwDJoWAqtF3o8"),
    _make_video("C5", "C1", "Lens1", "2026-12-17", 18, "1WW7X64ySozkniLz_JzU7I-7xZl8j5xfh"),
    _make_video("C5", "C1", "Lens1", "2026-12-17", 19, "1i9q310IsXT_RNLf_ZUmoytLKDMGdoEit"),
    # 2. Lens 1 – C11 (13 Videos) -> Place C5: Old Moor Street / Dam Street (BOTH, auto-detect line)
    _make_video("C5", "C11", "Lens1", "2026-12-17", 6, "13ZyacBfHxmkdjZ9DU1HAuqoYc2IAvFNr"),
    _make_video("C5", "C11", "Lens1", "2026-12-17", 7, "1cMRQo0aX-v1fAvILktDxyqEf7iso1HTF"),
    _make_video("C5", "C11", "Lens1", "2026-12-17", 8, "1nwvKbhRqoKlQAtTtkMlfwMr-_xTSNXZu"),
    _make_video("C5", "C11", "Lens1", "2026-12-17", 9, "1wlz18Eon_CVe89YJBYsuA3wwm-nlTyW2"),
    _make_video("C5", "C11", "Lens1", "2026-12-17", 10, "18hsEZdfxoJELdQtCLVrY1DOIWPz1pXCY"),
    _make_video("C5", "C11", "Lens1", "2026-12-17", 11, "1GOk6HA2TrPu3Vz7f1CE5LjKnBj6b61N2"),
    _make_video("C5", "C11", "Lens1", "2026-12-17", 12, "1apxXpWAEOzG2L_6p0sj3yoTuQBCSSMGz"),
    _make_video("C5", "C11", "Lens1", "2026-12-17", 13, "1HPTs2y5MvHTGPsO1bN5ZYa0m-inx84nE"),
    _make_video("C5", "C11", "Lens1", "2026-12-17", 14, "1SiSeuqSh0wqYl6kypwYSYzgtAt4jbShy"),
    _make_video("C5", "C11", "Lens1", "2026-12-17", 15, "1FArEdt70QXLXVjSedjZfyYulk5ygQkb3"),
    _make_video("C5", "C11", "Lens1", "2026-12-17", 16, "1xg6iI3F7-Y7p0tpf2-ZASFryj_oxbgAZ"),
    _make_video("C5", "C11", "Lens1", "2026-12-17", 17, "1mAyLpMZwCacNCg1JhO5qJ4wiBz36-K5Y"),
    _make_video("C5", "C11", "Lens1", "2026-12-17", 18, "1lbSWsyRtnut63N7wgvxx6ktRpihPZmyy"),
    # 3. Lens 2 – C18 (14 Videos) -> Place C7: Central Road / Saunders Place (INBOUND ONLY, auto-detect line)
    _make_video("C7", "C18", "Lens2", "2026-12-17", 6, "1d-x1HjDgy5mTbq7HHLvNvQ_VDDkIXue9"),
    _make_video("C7", "C18", "Lens2", "2026-12-17", 7, "1wgBz1XA8nrcPP5uGxaEejKZuKqDYKwwX"),
    _make_video("C7", "C18", "Lens2", "2026-12-17", 8, "1CnL07qhsPdhsuyeHeWlQbC5kbEEeQ4dN"),
    _make_video("C7", "C18", "Lens2", "2026-12-17", 9, "14CN3yV-mgYDb1R8yhC7ZP_7cRqfzm1q_"),
    _make_video("C7", "C18", "Lens2", "2026-12-17", 10, "1eJKtO8eRDCDoAl5y9SbSBe1sYKOujDtR"),
    _make_video("C7", "C18", "Lens2", "2026-12-17", 11, "1bPJTmjiSNFDN1FBPxDSud6BXeu1rjuvG"),
    _make_video("C7", "C18", "Lens2", "2026-12-17", 12, "1XYKuNpwBEmSOQMaAYjlEuyQ-ZSNm84Lz"),
    _make_video("C7", "C18", "Lens2", "2026-12-17", 13, "103dSmjO1O2xrcwpQaHDWT8Q71J47W3WJ"),
    _make_video("C7", "C18", "Lens2", "2026-12-17", 14, "1yidq0P7ZXdvCLZ7z4WDkluaOyDAR3H60"),
    _make_video("C7", "C18", "Lens2", "2026-12-17", 15, "1hwLfw337j8YXEpOrrjGtWIsAF_PiTXwQ"),
    _make_video("C7", "C18", "Lens2", "2026-12-17", 16, "1DxmtIVrKElVAky9BbGX9OBW_q_qmYrQu"),
    _make_video("C7", "C18", "Lens2", "2026-12-17", 17, "16jHEdE33nrAy3ENPESihnHmZHMYV2A9b"),
    _make_video("C7", "C18", "Lens2", "2026-12-17", 18, "18GY7HlzQ_07duzR8J5u7C58QOFAzYVbJ"),
    _make_video("C7", "C18", "Lens2", "2026-12-17", 19, "1pKEdinJqq4rbQw844ERj97g-vFBzLi5_"),
    # 4. Lens 2 – C36 (12 Videos) -> Place C9 / S6: Sir Ratnajothi Mw / St Paul's Mw (OUTBOUND ONLY, auto-detect line)
    _make_video("C9", "C36", "Lens2", "2026-12-17", 7, "14AL1qKgHlaCKp0Vl403cNIDMf6ije70m"),
    _make_video("C9", "C36", "Lens2", "2026-12-17", 8, "1FA_eilkXVpQdefjxABbq9Tcy-9FJ9wEa"),
    _make_video("C9", "C36", "Lens2", "2026-12-17", 9, "1vw9b0ho9976YY5oIzASZIOpkIWWSTd03"),
    _make_video("C9", "C36", "Lens2", "2026-12-17", 10, "1foTBmw6AIEw5HHgfw7U_K7nNWGOn4fJu"),
    _make_video("C9", "C36", "Lens2", "2026-12-17", 11, "1DQisZ7DQVyIJdFox3TKaiqgnt49W1DNT"),
    _make_video("C9", "C36", "Lens2", "2026-12-17", 12, "1nZy8Uw1Ll7ptkgyQmSwASKSC29zohYiG"),
    _make_video("C9", "C36", "Lens2", "2026-12-17", 13, "1Awfr3AIj-QAzX-BJhbPCQ4UKu0BsNGJD"),
    _make_video("C9", "C36", "Lens2", "2026-12-17", 14, "13Dz24QAo2aiMwCYWnkQOw3YbRJUxSwFt"),
    _make_video("C9", "C36", "Lens2", "2026-12-17", 15, "1MlMVIRvgdZ5QQUttUtQFy6D7or3cpLt-"),
    _make_video("C9", "C36", "Lens2", "2026-12-17", 16, "1ByWIJfcL5UoPsCZp4OQOtyp-YD_cQbWZ"),
    _make_video("C9", "C36", "Lens2", "2026-12-17", 17, "1HQWP5OexydzXqA6ne73tueiaQnjGuRSA"),
    _make_video("C9", "C36", "Lens2", "2026-12-17", 18, "1lqs_7giOH5RBzC8E-ZT-DpeoEW2gwtlr"),
    # 5a. Lens 2 – C2, December 12, 2026 (12 Videos) -> Place C11: Sea Street / St Paul's Mw (OUTBOUND ONLY)
    _make_video("C11", "C2", "Lens2", "2026-12-12", 8, "12j5di6ldgeIM_Qjdq8OEoIGS5n6Uw6OD"),
    _make_video("C11", "C2", "Lens2", "2026-12-12", 9, "1lOhH8WCwQWFM66z84UAYE0siBnsdzUGn"),
    _make_video("C11", "C2", "Lens2", "2026-12-12", 10, "18-UtxC9wUr5JJNQn-QbXWBSgATisuB2s"),
    _make_video("C11", "C2", "Lens2", "2026-12-12", 11, "1TRh3GbHsgDtpn_b05nEONq8Pvp3KRLoR"),
    _make_video("C11", "C2", "Lens2", "2026-12-12", 12, "1ng1w4FKD-h1wJFSXPyVXhsBaOGJPcvUA"),
    _make_video("C11", "C2", "Lens2", "2026-12-12", 13, "1vTjXiOG28m4NsA5Z9qpIY8tgbTG31CHi"),
    _make_video("C11", "C2", "Lens2", "2026-12-12", 14, "1nRUZZ74PQuKeCxrFmNm6K443BPkLhKP4"),
    _make_video("C11", "C2", "Lens2", "2026-12-12", 15, "1U9ci0Hv9aeEeuRjip5ngET77kDd8fu3P"),
    _make_video("C11", "C2", "Lens2", "2026-12-12", 16, "1Fi1-bXjh-2lXlTbaF1d0qC36kN23nVMb"),
    _make_video("C11", "C2", "Lens2", "2026-12-12", 17, "1ZkP5ai-bjwkXbSzQXwq9xoTbyGeS8rai"),
    _make_video("C11", "C2", "Lens2", "2026-12-12", 18, "11mwLKtf78u4BleEqxgFhKWeWxFDkwxfh"),
    _make_video("C11", "C2", "Lens2", "2026-12-12", 19, "16vBozRTvqe2roQScexKTscZzFh6WpDXS"),
    # 5b. Lens 2 – C2, December 17, 2026 (13 Videos) -> Place C11: Sea Street / St Paul's Mw (OUTBOUND ONLY)
    _make_video("C11", "C2", "Lens2", "2026-12-17", 7, "1l3Cu3shy6kvORf62TNCORfowh82wipn4"),
    _make_video("C11", "C2", "Lens2", "2026-12-17", 8, "1bQj8QY82xxh_hpSxjxS2PhivfcPHHIid"),
    _make_video("C11", "C2", "Lens2", "2026-12-17", 9, "1TRX_YmGDgHGK_ugzp5SrIa7LECy53D5b"),
    _make_video("C11", "C2", "Lens2", "2026-12-17", 10, "1bcuVw-l8g50mS1tDUTNr_MvSfaLcxcXy"),
    _make_video("C11", "C2", "Lens2", "2026-12-17", 11, "19zrxiBWW-DsRJuMxBrQmnb5UtoEHHh1w"),
    _make_video("C11", "C2", "Lens2", "2026-12-17", 12, "1ywYdi0N4w2MFfed_X-EbjktI8LvRzB6R"),
    _make_video("C11", "C2", "Lens2", "2026-12-17", 13, "1ogJuxK9IZWF5P15C_F2mvlAavf_AUPRw"),
    _make_video("C11", "C2", "Lens2", "2026-12-17", 14, "1vGtcoxko4J5BOQkwuJGegt-PygK2X7OY"),
    _make_video("C11", "C2", "Lens2", "2026-12-17", 15, "1aPw7vmSJQ_67sGk2GmbQ6FLgtFhj8qIB"),
    _make_video("C11", "C2", "Lens2", "2026-12-17", 16, "1GD49KbWulLeqAW-brxy7g8RDwWu32lKR"),
    _make_video("C11", "C2", "Lens2", "2026-12-17", 17, "1Ro2v9e6I30v6KGeWmB7m6Sdn_2d0Qy3m"),
    _make_video("C11", "C2", "Lens2", "2026-12-17", 18, "1SN9bUd2IIfr-ViKBgb4jzx4wERVNxVD_"),
    _make_video("C11", "C2", "Lens2", "2026-12-17", 19, "1TxphLQUWrLkqQ-Dr5oHaSU3bXgzXW7-i"),
]

# Day 4 Survey Dataset (2026-12-19) — 71 MP4 videos across C12, C15, C4, C14, C18, and C16
DAY4_VIDEOS: List[Dict[str, Any]] = [
    # 1. C12 — Lens 1 (12 files, 07:00 to 19:00)
    _make_day4_video("C12", "Lens1", "2026-12-19", 7, "1lPEG2G_M9LEQSwhTcvPPsjZjEeUt28YA"),
    _make_day4_video("C12", "Lens1", "2026-12-19", 8, "1aCzzhhWfI29Bs8e_uuLnjWSsv1zzNl3p"),
    _make_day4_video("C12", "Lens1", "2026-12-19", 9, "1RbDCFK7vc4iN5nNQyWCGQr5bj73lIE1Q"),
    _make_day4_video("C12", "Lens1", "2026-12-19", 10, "17sO56CneO-X8pTbberFMjfyXjWZruRWi"),
    _make_day4_video("C12", "Lens1", "2026-12-19", 11, "1aBLa3PXuQMEAceuoExHFmnApdpIAVL2P"),
    _make_day4_video("C12", "Lens1", "2026-12-19", 12, "1ksHX0AlWAy_oObanbGK46Ny6ihBanrx8"),
    _make_day4_video("C12", "Lens1", "2026-12-19", 13, "1eCsbyJuKNg_bG41Z9d34-AcaSOgl5U_r"),
    _make_day4_video("C12", "Lens1", "2026-12-19", 14, "131jd6fyqtKFVEfU4Po40aA9csC8fifNz"),
    _make_day4_video("C12", "Lens1", "2026-12-19", 15, "1hd9xIdp0Xdz0NOWBXf8_HOq6-uYEhULF"),
    _make_day4_video("C12", "Lens1", "2026-12-19", 16, "16aIYHwlUfBj26-_S8-AtYQVU4PhGjZOD"),
    _make_day4_video("C12", "Lens1", "2026-12-19", 17, "1ihj54Px3HD8HMNb44hd51uYIv_wtJlMF"),
    _make_day4_video("C12", "Lens1", "2026-12-19", 18, "1JcqTD360DCURK8u9Wvf9g9lJ4neLav__"),
    # 2. C15 — Lens 1 (12 files, 07:00 to 19:00)
    _make_day4_video("C15", "Lens1", "2026-12-19", 7, "18KIhd2C_bWSuD6N8e5o5KQTC1g8t_l4h"),
    _make_day4_video("C15", "Lens1", "2026-12-19", 8, "1WrePK3QWHjuNmB14LD1DhRpHCRBGE_01"),
    _make_day4_video("C15", "Lens1", "2026-12-19", 9, "1hDPkVVmFX6klkDqmIHWUaBH7Kq7AR3eD"),
    _make_day4_video("C15", "Lens1", "2026-12-19", 10, "1aimeQjF0a3W1EDl96mcrOEKhd5lDBzUR"),
    _make_day4_video("C15", "Lens1", "2026-12-19", 11, "15tM8Jyv822Lt_z3zqualLb_8gP1Qc3jr"),
    _make_day4_video("C15", "Lens1", "2026-12-19", 12, "1JLGMR4HNz8DQft9mH4GrpbVT2zWwGzk0"),
    _make_day4_video("C15", "Lens1", "2026-12-19", 13, "1PhLVV90ypxERIfC1Sp22Eq5td6oDRktH"),
    _make_day4_video("C15", "Lens1", "2026-12-19", 14, "1azk7bqsN9THkCB5JbF7yDdwREvtHQN1a"),
    _make_day4_video("C15", "Lens1", "2026-12-19", 15, "1E_luUjThJl1SpSkUcqZfD-Ey4SY_rD-I"),
    _make_day4_video("C15", "Lens1", "2026-12-19", 16, "1rzo_jRIniLXudDZfKRr67d13OMtsNuxy"),
    _make_day4_video("C15", "Lens1", "2026-12-19", 17, "1NUvz_HvYOTXpmDs0yr6r214UEslop1xY"),
    _make_day4_video("C15", "Lens1", "2026-12-19", 18, "1_vQ6v8Upmoly1E7cAzrZ4ig3Kd3wnrdP"),
    # 3. C4 — Lens 1 (11 files, 07:00 to 18:00)
    _make_day4_video("C4", "Lens1", "2026-12-19", 7, "1eGOoHy8BOtQfzYbRjPArMhsbkcPpJaUV"),
    _make_day4_video("C4", "Lens1", "2026-12-19", 8, "1E_gXmpMKueBrJhxrohm1TbBukhqA76K1"),
    _make_day4_video("C4", "Lens1", "2026-12-19", 9, "1OEmNXuFDYL9uiRaHuJCwL2knIlRcm40k"),
    _make_day4_video("C4", "Lens1", "2026-12-19", 10, "1tc4bMmki1iklVInIBjuomH61jdXqEVEo"),
    _make_day4_video("C4", "Lens1", "2026-12-19", 11, "1pvmLX5MppgdqVQSt4LFnhZgazV18367r"),
    _make_day4_video("C4", "Lens1", "2026-12-19", 12, "1wILD5MNlVsvAs_gsGxZ06euZ80O-c2Mg"),
    _make_day4_video("C4", "Lens1", "2026-12-19", 13, "1VrmBwow2H-Oorhv6UPPc8raF-AuulXQJ"),
    _make_day4_video("C4", "Lens1", "2026-12-19", 14, "1mzC1vc2KPcXaD-ZpvYQtLqofgCm7fqLg"),
    _make_day4_video("C4", "Lens1", "2026-12-19", 15, "1_GQoLdf3TklmPahWiuP3IW1TKnqLLBIJ"),
    _make_day4_video("C4", "Lens1", "2026-12-19", 16, "1YZqSyxdGlyL_q7E9l7SIFqgraMbFISrQ"),
    _make_day4_video("C4", "Lens1", "2026-12-19", 17, "1fJUWGZnLLetXXdN_L3YaYqYImbNbXpuS"),
    # 4. C14 — Lens 2 (12 files, 07:00 to 19:00)
    _make_day4_video("C14", "Lens2", "2026-12-19", 7, "1a4Yntj3QNxeL_CUTgid598FhVIg7k3Dt"),
    _make_day4_video("C14", "Lens2", "2026-12-19", 8, "14ONRwvMZ-FJeQY48CaNqHtzmDjCQNMTT"),
    _make_day4_video("C14", "Lens2", "2026-12-19", 9, "14eGVLC6qOpSmXU3mG4zs6Pg8FYlNSofY"),
    _make_day4_video("C14", "Lens2", "2026-12-19", 10, "1SfEv0lK-04VWP3wobn8zDlhJF6SsKRay"),
    _make_day4_video("C14", "Lens2", "2026-12-19", 11, "1L_XBtCicnvXyG2qFxM5mjQBmy2Agc8TQ"),
    _make_day4_video("C14", "Lens2", "2026-12-19", 12, "11KwcUdYil-py6L311FwaiTb8IrRDrtnz"),
    _make_day4_video("C14", "Lens2", "2026-12-19", 13, "1iXarnCGPJ7UIGY3TRk_GN2z14Y9UkOJT"),
    _make_day4_video("C14", "Lens2", "2026-12-19", 14, "19veLbUWdXK82xolhjEiiS_BS-i8RmZp-"),
    _make_day4_video("C14", "Lens2", "2026-12-19", 15, "17tPvnejIiELt-baysd1CyVBbi4QfoXdW"),
    _make_day4_video("C14", "Lens2", "2026-12-19", 16, "15wN9Qk3tL4ogAWj7oreNIM9pzFRLeQcB"),
    _make_day4_video("C14", "Lens2", "2026-12-19", 17, "1gN9gQF82KZcohKxRARaQdymlnI1-lHBE"),
    _make_day4_video("C14", "Lens2", "2026-12-19", 18, "1QnNvyvkfuFILGuM1yqjym0Gh-9p67NNf"),
    # 5. C18 — Lens 2 (12 files, 07:00 to 19:00)
    _make_day4_video("C18", "Lens2", "2026-12-19", 7, "1bcL8qtfOhbWFNpnFFxkSBaGF1zsPiZDj"),
    _make_day4_video("C18", "Lens2", "2026-12-19", 8, "1hjDtzd2sjYJb45ZytmvVzLbXq5KeZfTS"),
    _make_day4_video("C18", "Lens2", "2026-12-19", 9, "1S9r86-s1XdLitXdpNO8U7DA8fF1B40-2"),
    _make_day4_video("C18", "Lens2", "2026-12-19", 10, "1PgGffnj5SORtl9mC-83P4mlzQMD15NlZ"),
    _make_day4_video("C18", "Lens2", "2026-12-19", 11, "1BoCsFOIfD038fyDDp48QlRX2VbvjjsTv"),
    _make_day4_video("C18", "Lens2", "2026-12-19", 12, "1mRe0Vgpnr-GrbDpkKs_yCGmjyFPLSBUB"),
    _make_day4_video("C18", "Lens2", "2026-12-19", 13, "1jieHveUytcUBF7RB_Q9RIhqWLUgnVt-V"),
    _make_day4_video("C18", "Lens2", "2026-12-19", 14, "1t3XdfSbMa2NcO7aCYCWhLagTqc4Mz5cU"),
    _make_day4_video("C18", "Lens2", "2026-12-19", 15, "1iNFD68KImEuyZ90xPh3y4BrbzKi7G-Z9"),
    _make_day4_video("C18", "Lens2", "2026-12-19", 16, "1Q8SOdpA6cwy6McJS8m22--Nflcl-VFe1"),
    _make_day4_video("C18", "Lens2", "2026-12-19", 17, "1a7VNCuDkiOIFLBQGezrhsfySEKZcQM80"),
    _make_day4_video("C18", "Lens2", "2026-12-19", 18, "1GRkOemksFp_XvAapZMwFQohv_mAY3uiK"),
    # 6. C16 — Lens 1 (12 files, 07:00 to 19:00)
    _make_day4_video("C16", "Lens1", "2026-12-19", 7, "1FTZ7vNUeqGNkDDvnn6LD6zbvodaIeLVj"),
    _make_day4_video("C16", "Lens1", "2026-12-19", 8, "1HXcA0EezTVZVw9YTFl9XljHiwOXAvNhU"),
    _make_day4_video("C16", "Lens1", "2026-12-19", 9, "11w2Rr6hlaOLM8C1ckoJxCx7uPOgkq9zp"),
    _make_day4_video("C16", "Lens1", "2026-12-19", 10, "1aGGY-1dzp9WhRlI--AkPWNDKQKa-7fjy"),
    _make_day4_video("C16", "Lens1", "2026-12-19", 11, "1bOCmiBRxybg8E8QEH-3tNCXwdLj-lAjH"),
    _make_day4_video("C16", "Lens1", "2026-12-19", 12, "1lEOXriuV34zWuFn1PBUwIRe6quB3exbd"),
    _make_day4_video("C16", "Lens1", "2026-12-19", 13, "1o4oPoyX0PcWZJKiVkU6lGLfmyFXrx_hZ"),
    _make_day4_video("C16", "Lens1", "2026-12-19", 14, "1fZPb1LN-WKDi520eIZDYDmiP8xRxjvfi"),
    _make_day4_video("C16", "Lens1", "2026-12-19", 15, "1Fwn_t_eON_6T025ZlW9yZxxV1KWYatw2"),
    _make_day4_video("C16", "Lens1", "2026-12-19", 16, "14wW2v7ZGIskZdNgaaQFEQfGmMAz-PSPh"),
    _make_day4_video("C16", "Lens1", "2026-12-19", 17, "1hSNjP3vQAw-XnU2WrjwJHNr-blzW9_Rx"),
    _make_day4_video("C16", "Lens1", "2026-12-19", 18, "1Yeb05KgaHGuiexYLk0n9tlE5jU4Xacx6"),
]

# Capacity-proportional GPU split across the 71 Day 4 (2026-12-19) videos:
# - Pod 2 (scattered_indigo_goose / czwmhtrr6ivvk2: NVIDIA A40 48GB, 96 vCPUs -> ~43.7% share = 31 videos)
#     C12_Lens1 (12) + C15_Lens1 (12) + C4_Lens1 07:00-14:00 (7) = 31 videos
# - Pod 1 (alert_amber_deer / 3q71awa0qy8bbg: NVIDIA GeForce RTX 4090 25GB, 128 vCPUs -> ~56.3% share = 40 videos)
#     C4_Lens1 14:00-18:00 (4) + C14_Lens2 (12) + C18_Lens2 (12) + C16_Lens1 (12) = 40 videos
for _idx, _dv in enumerate(DAY4_VIDEOS):
    _dv["gpu_shard"] = "day4_a40" if _idx < 31 else "day4_rtx4090"

DAY4_POD_A40_VIDEOS: List[Dict[str, Any]] = DAY4_VIDEOS[:31]
DAY4_POD_RTX4090_VIDEOS: List[Dict[str, Any]] = DAY4_VIDEOS[31:]

# Isolated Screenline S5 & S4 Folder Videos (24 MP4s) for RunPod Pod underground_rose_chimpanzee (wz8nwzmdjq11ah)
# Source Folder S5: https://drive.google.com/drive/folders/1FcuViZwjgU9T2mDPLFGxfTTg39Krznh0
S5_VIDEOS: List[Dict[str, Any]] = [
    _make_s4_s5_video("S5", "C20", "Lens1", "2026-12-19", 7, "1XKtrM2wVNUJtMjByzysKdeab54SNymXo"),
    _make_s4_s5_video("S5", "C20", "Lens1", "2026-12-19", 8, "1h5PS7ou2k6NRmxWATO1n093WxNmA3Umg"),
    _make_s4_s5_video("S5", "C20", "Lens1", "2026-12-19", 9, "1eDcIft6jmQdlWX21WHXqE4lE_EHD_ntH"),
    _make_s4_s5_video("S5", "C20", "Lens1", "2026-12-19", 10, "1ST4W0qKuG77O_fin-iQJFYbLEHqu4pKb"),
    _make_s4_s5_video("S5", "C20", "Lens1", "2026-12-19", 11, "1yJIEkxUOBP1FFeB3ONQyLBSYAY30r6jv"),
    _make_s4_s5_video("S5", "C20", "Lens1", "2026-12-19", 12, "1Dq2irvfaT9YuB7KUFCyqbQ_t5c9UHg81"),
    _make_s4_s5_video("S5", "C20", "Lens1", "2026-12-19", 13, "1486E36_WdMzHzZd9XZST5kfcm5-w8GkS"),
    _make_s4_s5_video("S5", "C20", "Lens1", "2026-12-19", 14, "1w-GZ-N2DNsfa84YEs3ItX6EVcyy_SSiY"),
    _make_s4_s5_video("S5", "C20", "Lens1", "2026-12-19", 15, "1xL0UcSbit1g830s7tt1eD2F_tj1VaX45"),
    _make_s4_s5_video("S5", "C20", "Lens1", "2026-12-19", 16, "194AoEBltXmwk8Udc1bnf1I6Ezfq_AXe1"),
    _make_s4_s5_video("S5", "C20", "Lens1", "2026-12-19", 17, "1AFX3HF_qLHw6uzNUnaXHNN451J7zzILN"),
    _make_s4_s5_video("S5", "C20", "Lens1", "2026-12-19", 18, "1CjaNuLcctWMzODa0XWlLCaypOq2j7FYK"),
]

# Source Folder S4: https://drive.google.com/drive/folders/1BgLltgha-4lZFQS54KyhOBZIkRtxt1Ax
S4_VIDEOS: List[Dict[str, Any]] = [
    _make_s4_s5_video("S4", "C25", "Lens2", "2026-12-19", 7, "11G74lCLgmLnawNc-_JXwP2SG3JGOzhFF"),
    _make_s4_s5_video("S4", "C25", "Lens2", "2026-12-19", 8, "1e6l54AEymBkGKK10p_x4FI8CUtwzC7xp"),
    _make_s4_s5_video("S4", "C25", "Lens2", "2026-12-19", 9, "1QSSz-VV92WaY2SJMadw6IwngvxdWK8ck"),
    _make_s4_s5_video("S4", "C25", "Lens2", "2026-12-19", 10, "1-TZ10GtTpW2Ew3Q2B4O0gD6bwksFDI2G"),
    _make_s4_s5_video("S4", "C25", "Lens2", "2026-12-19", 11, "16T8vwCJw7Z6_WA5NtO5VytKETHYSXkoS"),
    _make_s4_s5_video("S4", "C25", "Lens2", "2026-12-19", 12, "1iQsWnKvFGKrETBimWzBBdt6WgTYZdVCw"),
    _make_s4_s5_video("S4", "C25", "Lens2", "2026-12-19", 13, "1-reACujsw6sjbMBcMnU_BSXKzBkS1VAg"),
    _make_s4_s5_video("S4", "C25", "Lens2", "2026-12-19", 14, "1jX-CjJb8J6UedMPC9_WatepShIrEk5CU"),
    _make_s4_s5_video("S4", "C25", "Lens2", "2026-12-19", 15, "1bYXQvj5tEpE-ThRRlTYe9cOdR9Rogqbx"),
    _make_s4_s5_video("S4", "C25", "Lens2", "2026-12-19", 16, "1ENCKlRTVwiIBHDEnWqq0-_CxXmaXRYJv"),
    _make_s4_s5_video("S4", "C25", "Lens2", "2026-12-19", 17, "1vvAL-CeP-zv9iU35C_DvZGu4SacN6Me4"),
    _make_s4_s5_video("S4", "C25", "Lens2", "2026-12-19", 18, "16cyWYrpS-oDpVFojhiH_djzocTsfSg0t"),
]

S4_S5_VIDEOS: List[Dict[str, Any]] = S5_VIDEOS + S4_VIDEOS

JUNCTION_VIDEOS: Dict[str, List[Dict[str, Any]]] = {code: _make_junction_videos(code) for code in JUNCTION_SURVEYS}

# The folders of the corridors, junctions and cordon points: a dataset is one of these names or several, joined by "_", e.g. "j5_j12".
FOLDER_DATASETS: Dict[str, Tuple[str, ...]] = {
    "s4_s5": ("S5", "S4"),
    "s5": ("S5",),
    "s4": ("S4",),
    "j2": ("J2",),
    "j5": ("J5",),
    "j12": ("J12",),
    "j5_j12": ("J5", "J12"),
    "j2_j5_j12": ("J2", "J5", "J12"),
    "s4_s5_j2": ("S5", "S4", "J2"),
    "s4_s5_j2_j5_j12": ("S5", "S4", "J2", "J5", "J12"),
    "c3": ("C3",),
}
_FOLDER_VIDEOS: Dict[str, List[Dict[str, Any]]] = {"S5": S5_VIDEOS, "S4": S4_VIDEOS, **JUNCTION_VIDEOS}

DATASET_SHARDS: Dict[str, List[Dict[str, Any]]] = {
    "day4": DAY4_VIDEOS,
    "day4_a40": DAY4_POD_A40_VIDEOS,
    "day4_rtx4090": DAY4_POD_RTX4090_VIDEOS,
    "day1_3": DEFAULT_VIDEOS,
    "day1": DEFAULT_VIDEOS,
    "cordon": DEFAULT_VIDEOS,
    **{name: [v for code in codes for v in _FOLDER_VIDEOS[code]] for name, codes in FOLDER_DATASETS.items()},
}

ALL_PRESET_VIDEOS: List[Dict[str, Any]] = DEFAULT_VIDEOS + DAY4_VIDEOS + DATASET_SHARDS["s4_s5_j2_j5_j12"] + JUNCTION_VIDEOS["C3"]

PRESET_FOLDER_VIDEOS: Dict[str, List[Dict[str, Any]]] = {
    S5_FOLDER_ID: S5_VIDEOS,
    S4_FOLDER_ID: S4_VIDEOS,
    **{
        view[key]: [v for v in JUNCTION_VIDEOS[code] if v["name"].startswith(view["camera"] + "_")]
        for code, surveys in JUNCTION_SURVEYS.items()
        for survey in surveys
        for view in survey["views"]
        for key in ("folder_id", "subfolder_id")  # the shared C3 folders hold the videos in a folder "Lens 1"
        if key in view
    },
    "1BF1BZlSyTeSqZAwfr9StTO3lpUMuMlAb": [v for v in DEFAULT_VIDEOS if v["place_code"] == "C5"],
    "1I3sP9IAz3dzwJRcHMBe3naXoAwFkY0aq": [v for v in DEFAULT_VIDEOS if v["place_code"] == "C7"],
    "1Ibp-cBh5nWHn5xEzR-NWnR6HLK1buHuE": [v for v in DEFAULT_VIDEOS if v["place_code"] == "C9"],
    "10hAvpPmpdBDom06GAPwmY_mp6si8nanN": [v for v in DEFAULT_VIDEOS if v["place_code"] == "C11"],
}

_GDRIVE_FOLDER_RE = re.compile(r"drive\.google\.com/drive/(?:u/\d+/)?folders/([a-zA-Z0-9_\-]+)", re.I)


def extract_gdrive_folder_id(url: str) -> Optional[str]:
    if not url:
        return None
    m = _GDRIVE_FOLDER_RE.search(url)
    return m.group(1) if m else None


def _clone_preset_video_item(
    v: Dict[str, Any],
    count_mode: str = "",
    inbound: str = "",
) -> Dict[str, Any]:
    cm = count_mode.lower() if count_mode.lower() in ("both", "inbound", "outbound") else str(v.get("count_mode") or "both")
    ib = inbound.lower() if inbound.lower() in ("left", "right", "up", "down") else str(v.get("inbound") or "down")
    raw_line = v.get("line")
    raw_gates = v.get("gates") or []
    return {
        "url": str(v["url"]),
        "name": str(v.get("name") or ""),
        "place_code": str(v.get("place_code") or ""),
        "place_name": str(v.get("place_name") or ""),
        "camera_id": str(v.get("camera_id") or ""),
        "count_mode": cm,
        "inbound": ib,
        "line": [list(p) for p in raw_line] if isinstance(raw_line, list) and len(raw_line) >= 2 else None,
        "line_source": str(v.get("line_source") or ""),
        "gates": [dict(g, line=[list(p) for p in g["line"]]) for g in raw_gates],
    }


def expand_folder_url_to_items(
    url: str,
    count_mode: str = "",
    inbound: str = "",
) -> Optional[List[Dict[str, Any]]]:
    """
    Expands a Google Drive folder link (/drive/folders/<ID>) into individual rolling-cache video items
    so RunPod Pods never exhaust disk eagerly downloading an entire 10-25 GB folder at once.
    """
    folder_id = extract_gdrive_folder_id(url)
    if not folder_id:
        return None

    if folder_id in PRESET_FOLDER_VIDEOS:
        return [_clone_preset_video_item(v, count_mode=count_mode, inbound=inbound) for v in PRESET_FOLDER_VIDEOS[folder_id]]

    # Fallback: dynamically list public Google Drive folder HTML for .mp4/.mkv/.mov/.avi/.webm files
    try:
        req = urllib.request.Request(
            f"https://drive.google.com/drive/folders/{folder_id}",
            headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"},
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            page = html.unescape(resp.read().decode("utf-8", errors="ignore"))
        seen_ids: Dict[str, str] = {}
        for m in re.finditer(
            r'"([A-Za-z0-9_\-]{25,50})"(?:(?!"[A-Za-z0-9_\-]{25,50}").){0,420}?"([^"\\/\r\n<>]+?\.(?:mp4|mkv|mov|avi|webm|m4v))"',
            page,
            flags=re.I | re.S,
        ):
            fid, fname = m.group(1), m.group(2).strip()
            if fid != folder_id and fid not in seen_ids:
                seen_ids[fid] = fname
        if not seen_ids:
            return None
        items: List[Dict[str, Any]] = []
        for fid, fname in sorted(seen_ids.items(), key=lambda kv: kv[1].lower()):
            file_url = f"https://drive.google.com/file/d/{fid}/view"
            known = _lookup_default_video(file_url) or _lookup_default_video(fname)
            if known is not None:
                items.append(_clone_preset_video_item(known, count_mode=count_mode, inbound=inbound))
                continue
            place = detect_place_from_name(fname)
            cam_line = detect_default_line_for_camera(fname)
            cm = (
                count_mode.lower()
                if count_mode.lower() in ("both", "inbound", "outbound")
                else (cam_line.get("count_mode") if cam_line and cam_line.get("count_mode") else (place["default_count_mode"] if place else "both"))
            )
            ib = (
                inbound.lower()
                if inbound.lower() in ("left", "right", "up", "down")
                else (cam_line["inbound"] if cam_line else (place["default_inbound"] if place else "down"))
            )
            items.append(
                {
                    "url": file_url,
                    "name": fname,
                    "place_code": str(place.get("place_code") or "") if place else "",
                    "place_name": str(place.get("name") or "") if place else "",
                    "camera_id": detect_camera_id(fname) or "",
                    "count_mode": cm,
                    "inbound": ib,
                    "line": [list(p) for p in cam_line["line"]] if cam_line and cam_line.get("line") else None,
                    "line_source": str(cam_line.get("line_source") or "") if cam_line else "",
                    "gates": detect_default_gates_for_camera(fname),
                }
            )
        return items
    except Exception:
        return None

_DEFAULT_BY_URL = {v["url"]: v for v in ALL_PRESET_VIDEOS}
_DEFAULT_BY_ID = {
    m.group(1): v
    for v in ALL_PRESET_VIDEOS
    if (m := re.search(r"/d/([a-zA-Z0-9_\-]+)", v["url"]))
}


def detect_camera_id(name_or_url: str) -> Optional[str]:
    if not name_or_url:
        return None
    if name_or_url in _DEFAULT_BY_URL:
        return _DEFAULT_BY_URL[name_or_url]["camera_id"]
    m_id = re.search(r"/d/([a-zA-Z0-9_\-]+)", name_or_url)
    if m_id and m_id.group(1) in _DEFAULT_BY_ID:
        return _DEFAULT_BY_ID[m_id.group(1)]["camera_id"]

    # Match explicit Camera ID tokens (e.g. C1, C2, C4, C11, C12, C14, C15, C16, C18, C21, C24, C36)
    m = re.search(
        r"(?:^|[_\-\s/])(?:cam(?:era)?[_\-\s]*|c)0*(\d{1,3})(?:[_\-\s.]|$)",
        name_or_url,
        re.I,
    )
    if m:
        return f"C{int(m.group(1))}"
    return None


def _lookup_default_video(name_or_url: str) -> Optional[Dict[str, Any]]:
    if not name_or_url:
        return None
    if name_or_url in _DEFAULT_BY_URL:
        return _DEFAULT_BY_URL[name_or_url]
    m_id = re.search(r"/d/([a-zA-Z0-9_\-]+)", name_or_url)
    if m_id and m_id.group(1) in _DEFAULT_BY_ID:
        return _DEFAULT_BY_ID[m_id.group(1)]
    low = Path(name_or_url).name.lower()
    for v in JUNCTION_VIDEOS["C3"] + ALL_PRESET_VIDEOS:  # the C16 files of C3 are in the Day 4 list too, without their movements
        v_low = v["name"].lower()
        if v_low == low or Path(v_low).stem == low:
            return v
    return None


def resolve_footage_stem(name: str = "", url: str = "", fallback: str = "") -> str:
    """
    Resolves the canonical footage stem (e.g. 'C2_Lens2_2026-12-17_14-00_to_15-00')
    without file extensions or internal 'counts_video...' / 'hist_...' prefixes.
    """
    matched = _lookup_default_video(name) or _lookup_default_video(url)
    raw = str(matched["name"] if matched else (name or fallback or "")).strip()
    if raw:
        base = Path(raw).name
        for ext in (".mp4", ".mkv", ".avi", ".mov", ".webm", ".ts", ".m4v", ".csv", ".txt"):
            if base.lower().endswith(ext):
                base = base[: -len(ext)]
                break
        clean = re.sub(r"[^A-Za-z0-9._\-]+", "_", base).strip("._-")
        if clean:
            return clean
    fb = re.sub(r"[^A-Za-z0-9._\-]+", "_", str(fallback or "footage")).strip("._-")
    return fb or "footage"


def detect_default_line_for_camera(name_or_url: str) -> Optional[Dict[str, Any]]:
    matched_vid = _lookup_default_video(name_or_url)
    if matched_vid is not None:
        if matched_vid.get("line"):
            res_l: Dict[str, Any] = {
                "line": matched_vid["line"],
                "inbound": matched_vid["inbound"],
                "line_source": matched_vid.get("line_source", "preset yellow boundary"),
            }
            for key in ("count_mode", "lines"):
                if matched_vid.get(key):
                    res_l[key] = matched_vid[key]
            return res_l
        return None
    if junction_view(name_or_url):
        return None  # counted by arm gates
    cam_id = detect_camera_id(name_or_url)
    if "2026-12-19" in (name_or_url or ""):
        if (cam_id or "").upper() not in DAY4_CALIBRATED_CAMERAS:
            return None
        if cam_id == "C18":
            return dict(_C18_DEC19_LINE_INFO)
    if cam_id == "C2" and "2026-12-12" in (name_or_url or ""):
        return dict(_C2_DEC12_LINE_INFO)
    if cam_id and cam_id in CAMERA_DEFAULT_LINES:
        return CAMERA_DEFAULT_LINES[cam_id]
    return None


def detect_default_gates_for_camera(name_or_url: str) -> List[Dict[str, Any]]:
    """Returns a deep copy of the default O-D arm gates for the camera/video, else []."""
    matched_vid = _lookup_default_video(name_or_url)
    if matched_vid is not None:
        raw_g = matched_vid.get("gates") or []
        return [dict(g, line=[list(p) for p in g["line"]]) for g in raw_g]
    if junction := junction_view(name_or_url):
        return [dict(g, line=[list(p) for p in g["line"]]) for g in junction[1]["gates"]]
    cam_id = detect_camera_id(name_or_url)
    if "2026-12-19" in (name_or_url or ""):
        if (cam_id or "").upper() not in DAY4_CALIBRATED_CAMERAS:
            return []
        if cam_id == "C18":
            return [dict(g, line=[list(p) for p in g["line"]]) for g in _C18_DEC19_GATES]
    if cam_id == "C2" and "2026-12-12" in (name_or_url or ""):
        return [dict(g, line=[list(p) for p in g["line"]]) for g in _C2_DEC12_GATES]
    if cam_id and cam_id in CAMERA_DEFAULT_GATES:
        return [dict(g, line=[list(p) for p in g["line"]]) for g in CAMERA_DEFAULT_GATES[cam_id]]
    return []


def detect_place_from_name(name_or_url: str) -> Optional[Dict[str, Any]]:
    """Matches a camera filename or Google Drive URL to its Survey Place (C5-C11) or Day 4 Camera label."""
    matched_vid = _lookup_default_video(name_or_url)
    if matched_vid is not None:
        pcode = str(matched_vid.get("place_code") or "").strip().upper()
        if pcode and pcode in PLACE_BY_CODE:
            return PLACE_BY_CODE[pcode]
        if matched_vid.get("dataset") == "day4":
            return {
                "place_code": "",
                "name": str(matched_vid.get("place_name") or ""),
                "default_count_mode": str(matched_vid.get("count_mode") or "both"),
                "default_inbound": str(matched_vid.get("inbound") or "down"),
            }
    if junction := junction_view(name_or_url):
        return PLACE_BY_CODE[junction[0]]
    cam_id = detect_camera_id(name_or_url)
    if "2026-12-19" in (name_or_url or ""):
        mapped_pcode = DAY4_CALIBRATED_CAMERAS.get((cam_id or "").upper(), "")
        if mapped_pcode and mapped_pcode in PLACE_BY_CODE:
            return PLACE_BY_CODE[mapped_pcode]
        cid = cam_id or "CAM"
        return {
            "place_code": "",
            "name": f"Day 4 Survey · {cid}",
            "default_count_mode": "both",
            "default_inbound": "down",
        }
    if cam_id and cam_id in CAMERA_TO_PLACE:
        return CAMERA_TO_PLACE[cam_id]
    return None


def get_presets_payload(dataset: str = "") -> Dict[str, Any]:
    ds = (dataset or os.environ.get("SURVEY_DATASET", "")).strip().lower()
    codes = FOLDER_DATASETS.get(ds)
    if codes:
        return {
            "active_dataset": ds,
            "places": [p for p in S4_S5_PLACES + JUNCTION_PLACES + SURVEY_PLACES if p["place_code"] in codes],
            "folders": [f for f in S4_S5_FOLDERS + JUNCTION_FOLDERS if f["place_code"] in codes],
            "videos": DATASET_SHARDS[ds],
        }
    if ds in ("day4", "day4_a40", "day4_rtx4090"):
        active_ds = ds
        ordered_videos = DAY4_VIDEOS + DEFAULT_VIDEOS
    else:
        active_ds = "day1_3"
        ordered_videos = DEFAULT_VIDEOS + DAY4_VIDEOS
    return {
        "active_dataset": active_ds,
        "places": SURVEY_PLACES,
        "folders": DEFAULT_FOLDERS,
        "videos": ordered_videos,
    }
