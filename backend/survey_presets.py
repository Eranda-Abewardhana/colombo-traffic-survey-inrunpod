"""Colombo Traffic Survey (C5-C11 / S6) place-to-camera mapping, direction modes & default C1_Lens1 (C5) video links."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

# Mapped strictly from the survey spreadsheet (Place -> Camera ID) and junction movement diagrams (C5-C11).
SURVEY_PLACES: List[Dict[str, Any]] = [
    {
        "place_code": "C5",
        "name": "Old Moor Street / Dam Street",
        "camera_ids": ["C1", "C11"],
        "camera_label": "C1 / C11 Camera",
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
        # Pre-calibrated kerb-to-kerb yellow line on C1_Lens1 (Old Moor St / Dam St junction)
        "default_line": [[0.425, 0.585], [0.905, 0.650]],
        "default_inbound": "down",
        "default_line_source": "C5 Old Moor St / Dam St kerb boundary preset",
    },
    {
        "place_code": "C6",
        "name": "New Moor Street / Saunders Place",
        "camera_ids": ["C21"],
        "camera_label": "C21 Camera",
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
        "camera_ids": ["C18"],
        "camera_label": "C18 Camera",
        "default_count_mode": "inbound",
        "inbound_movements": [
            "M1: A to C — Central Rd east (LK054) -> Central Rd west (LK033)",
            "M2: A to B — Central Rd east (LK054) -> Saunders Pl (LK051)",
        ],
        "outbound_movements": [],
        "internal_movements": ["M3 (B->C)"],
        "external_movements": [],
        "note": "There is no outbound movement at this point.",
        "default_line": None,
        "default_inbound": "left",
        "default_line_source": "",
    },
    {
        "place_code": "C9",
        "name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
        "camera_ids": ["C36"],
        "camera_label": "C36 Camera",
        "default_count_mode": "outbound",
        "inbound_movements": [],
        "outbound_movements": [
            "M1: A to C — Sir Ratnajothi Mw west (LK034) -> east (LK056) [also S6]",
            "M3: B to C — St Paul's Mw (LK055) -> Sir Ratnajothi Mw east (LK056) [also S6]",
        ],
        "internal_movements": ["M2 (A->B)"],
        "external_movements": [],
        "note": "There is no inbound movement at this point. M1 and M3 are also corridor count S6 on LK056.",
        "default_line": None,
        "default_inbound": "right",
        "default_line_source": "",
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
        "default_line": None,
        "default_inbound": "up",
        "default_line_source": "",
    },
]

# Fast lookup by camera token (e.g. "C1", "C11", "C21", "C18", "C36", "C24", "C2")
CAMERA_TO_PLACE: Dict[str, Dict[str, Any]] = {}
PLACE_BY_CODE: Dict[str, Dict[str, Any]] = {}
for _place in SURVEY_PLACES:
    PLACE_BY_CODE[_place["place_code"]] = _place
    for _cam in _place["camera_ids"]:
        CAMERA_TO_PLACE[_cam.upper()] = _place

# Pre-configured Lens 1 (C1 Camera -> Place C5: Old Moor Street / Dam Street) chronological folder & 14 MP4 links
DEFAULT_FOLDERS: List[Dict[str, Any]] = [
    {
        "place_code": "C5",
        "camera_id": "C1",
        "label": "C5 — Old Moor St / Dam St (Lens 1 Folder, 14 MP4s)",
        "url": "https://drive.google.com/drive/folders/1BF1BZlSyTeSqZAwfr9StTO3lpUMuMlAb",
        "count_mode": "both",
    }
]

_C5_LINE = [[0.425, 0.585], [0.905, 0.650]]
_C5_INBOUND = "down"

DEFAULT_VIDEOS: List[Dict[str, Any]] = [
    {
        "id": "c5_l1_06_07",
        "place_code": "C5",
        "place_name": "Old Moor Street / Dam Street",
        "camera_id": "C1",
        "name": "C1_Lens1_2026-12-17_06-00_to_07-00.mp4",
        "time_slot": "06:00 – 07:00",
        "url": "https://drive.google.com/file/d/1MwcwzyAF7hR71gpEF3tuLPk-FEqTcKsq/view?usp=drivesdk",
        "count_mode": "both",
        "line": _C5_LINE,
        "inbound": _C5_INBOUND,
    },
    {
        "id": "c5_l1_07_08",
        "place_code": "C5",
        "place_name": "Old Moor Street / Dam Street",
        "camera_id": "C1",
        "name": "C1_Lens1_2026-12-17_07-00_to_08-00.mp4",
        "time_slot": "07:00 – 08:00",
        "url": "https://drive.google.com/file/d/147jTNt5ZY4rGkfPx78f7pDYgeH7FdzXa/view?usp=drivesdk",
        "count_mode": "both",
        "line": _C5_LINE,
        "inbound": _C5_INBOUND,
    },
    {
        "id": "c5_l1_08_09",
        "place_code": "C5",
        "place_name": "Old Moor Street / Dam Street",
        "camera_id": "C1",
        "name": "C1_Lens1_2026-12-17_08-00_to_09-00.mp4",
        "time_slot": "08:00 – 09:00",
        "url": "https://drive.google.com/file/d/1y2Zk8NQ56v2pQ8lEgM0RQV_wg72GPvfO/view?usp=drivesdk",
        "count_mode": "both",
        "line": _C5_LINE,
        "inbound": _C5_INBOUND,
    },
    {
        "id": "c5_l1_09_10",
        "place_code": "C5",
        "place_name": "Old Moor Street / Dam Street",
        "camera_id": "C1",
        "name": "C1_Lens1_2026-12-17_09-00_to_10-00.mp4",
        "time_slot": "09:00 – 10:00",
        "url": "https://drive.google.com/file/d/1VxmoCdcv3WyVp-7vtykGDZ97CayNYhMk/view?usp=drivesdk",
        "count_mode": "both",
        "line": _C5_LINE,
        "inbound": _C5_INBOUND,
    },
    {
        "id": "c5_l1_10_11",
        "place_code": "C5",
        "place_name": "Old Moor Street / Dam Street",
        "camera_id": "C1",
        "name": "C1_Lens1_2026-12-17_10-00_to_11-00.mp4",
        "time_slot": "10:00 – 11:00",
        "url": "https://drive.google.com/file/d/1ki22EnMmYohfppA8V1i8CktPvRa6Fazg/view?usp=drivesdk",
        "count_mode": "both",
        "line": _C5_LINE,
        "inbound": _C5_INBOUND,
    },
    {
        "id": "c5_l1_11_12",
        "place_code": "C5",
        "place_name": "Old Moor Street / Dam Street",
        "camera_id": "C1",
        "name": "C1_Lens1_2026-12-17_11-00_to_12-00.mp4",
        "time_slot": "11:00 – 12:00",
        "url": "https://drive.google.com/file/d/1igbEisb3vaFzCEA6DPu6Y6lZpgLjiCA6/view?usp=drivesdk",
        "count_mode": "both",
        "line": _C5_LINE,
        "inbound": _C5_INBOUND,
    },
    {
        "id": "c5_l1_12_13",
        "place_code": "C5",
        "place_name": "Old Moor Street / Dam Street",
        "camera_id": "C1",
        "name": "C1_Lens1_2026-12-17_12-00_to_13-00.mp4",
        "time_slot": "12:00 – 13:00",
        "url": "https://drive.google.com/file/d/1LKaEhK1QqYCwbyuY0a_9yDiM-AhdQ41X/view?usp=drivesdk",
        "count_mode": "both",
        "line": _C5_LINE,
        "inbound": _C5_INBOUND,
    },
    {
        "id": "c5_l1_13_14",
        "place_code": "C5",
        "place_name": "Old Moor Street / Dam Street",
        "camera_id": "C1",
        "name": "C1_Lens1_2026-12-17_13-00_to_14-00.mp4",
        "time_slot": "13:00 – 14:00",
        "url": "https://drive.google.com/file/d/1DD0Rq_XpY0UydX8y1qnObCnRMDaNSxLv/view?usp=drivesdk",
        "count_mode": "both",
        "line": _C5_LINE,
        "inbound": _C5_INBOUND,
    },
    {
        "id": "c5_l1_14_15",
        "place_code": "C5",
        "place_name": "Old Moor Street / Dam Street",
        "camera_id": "C1",
        "name": "C1_Lens1_2026-12-17_14-00_to_15-00.mp4",
        "time_slot": "14:00 – 15:00",
        "url": "https://drive.google.com/file/d/14oEukbXPEXuOr7U6tzjvgGFeoDFuSQHa/view?usp=drivesdk",
        "count_mode": "both",
        "line": _C5_LINE,
        "inbound": _C5_INBOUND,
    },
    {
        "id": "c5_l1_15_16",
        "place_code": "C5",
        "place_name": "Old Moor Street / Dam Street",
        "camera_id": "C1",
        "name": "C1_Lens1_2026-12-17_15-00_to_16-00.mp4",
        "time_slot": "15:00 – 16:00",
        "url": "https://drive.google.com/file/d/1HRscF2NVmxn_Y-CdWaxhfiziXImE4qAO/view?usp=drivesdk",
        "count_mode": "both",
        "line": _C5_LINE,
        "inbound": _C5_INBOUND,
    },
    {
        "id": "c5_l1_16_17",
        "place_code": "C5",
        "place_name": "Old Moor Street / Dam Street",
        "camera_id": "C1",
        "name": "C1_Lens1_2026-12-17_16-00_to_17-00.mp4",
        "time_slot": "16:00 – 17:00",
        "url": "https://drive.google.com/file/d/1CLj0ev0tEZ3s0sEFeq_YH5VW4FMaTHQ/view?usp=drivesdk",
        "count_mode": "both",
        "line": _C5_LINE,
        "inbound": _C5_INBOUND,
    },
    {
        "id": "c5_l1_17_18",
        "place_code": "C5",
        "place_name": "Old Moor Street / Dam Street",
        "camera_id": "C1",
        "name": "C1_Lens1_2026-12-17_17-00_to_18-00.mp4",
        "time_slot": "17:00 – 18:00",
        "url": "https://drive.google.com/file/d/1oDnxDYMdR8TeKWGJr6bNwDJoWAqtF3o8/view?usp=drivesdk",
        "count_mode": "both",
        "line": _C5_LINE,
        "inbound": _C5_INBOUND,
    },
    {
        "id": "c5_l1_18_19",
        "place_code": "C5",
        "place_name": "Old Moor Street / Dam Street",
        "camera_id": "C1",
        "name": "C1_Lens1_2026-12-17_18-00_to_19-00.mp4",
        "time_slot": "18:00 – 19:00",
        "url": "https://drive.google.com/file/d/1WW7X64ySozkniLz_JzU7I-7xZl8j5xfh/view?usp=drivesdk",
        "count_mode": "both",
        "line": _C5_LINE,
        "inbound": _C5_INBOUND,
    },
    {
        "id": "c5_l1_19_20",
        "place_code": "C5",
        "place_name": "Old Moor Street / Dam Street",
        "camera_id": "C1",
        "name": "C1_Lens1_2026-12-17_19-00_to_20-00.mp4",
        "time_slot": "19:00 – 20:00",
        "url": "https://drive.google.com/file/d/1i9q310IsXT_RNLf_ZUmoytLKDMGdoEit/view?usp=drivesdk",
        "count_mode": "both",
        "line": _C5_LINE,
        "inbound": _C5_INBOUND,
    },
]

_DEFAULT_BY_URL = {v["url"]: v for v in DEFAULT_VIDEOS}


def detect_place_from_name(name_or_url: str) -> Optional[Dict[str, Any]]:
    """Matches a camera filename like 'C21_Lens1_...', 'C36_...', 'Camera01', 'C1_Lens1_...' to its Survey Place (C5-C11)."""
    if not name_or_url:
        return None
    if name_or_url in _DEFAULT_BY_URL:
        return PLACE_BY_CODE.get(_DEFAULT_BY_URL[name_or_url]["place_code"])

    # Match explicit Camera ID tokens (check 2-digit IDs first so C11/C18/C21/C24/C36 don't match C1/C2)
    m = re.search(
        r"(?:^|[_\-\s/])(?:cam(?:era)?[_\-\s]*|c)0*(36|24|21|18|11|2|1)(?:[_\-\s.]|$)",
        name_or_url,
        re.I,
    )
    if m:
        cam_key = f"C{int(m.group(1))}"
        if cam_key in CAMERA_TO_PLACE:
            return CAMERA_TO_PLACE[cam_key]
    return None


def get_presets_payload() -> Dict[str, Any]:
    return {
        "places": SURVEY_PLACES,
        "folders": DEFAULT_FOLDERS,
        "videos": DEFAULT_VIDEOS,
    }
