"""Computer vision core: YOLO26n 6-class detection, scale-aware NMS, line geometry, CLIP verifier, and HUD."""

from __future__ import annotations

import csv
import functools
import io
import json
import re
import threading
import time
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

import cv2
import numpy as np
import pandas as pd
import supervision as sv
import torch
import torch.nn.functional as F
from ultralytics import YOLO

from .config import COLUMNS, DIRECTIONS, EF_CO2, Settings
from .corridor import hhmm, interval_of
from .counting import Detections, overlaps
from .log_manager import LOG
from .survey_presets import (
    MOVEMENT_LINE_COLORS,
    PLACE_BY_CODE,
    describe_arm_role,
    detect_camera_id,
    detect_place_from_name,
    junction_movements,
    place_kind,
    resolve_footage_stem,
)
from .video_io import YuvFactors

# Second opinion on "Van", the class the detector mixes up most
CLIP_PROMPTS: Dict[str, List[str]] = {
    "Car": [
        "a photo of a passenger car, sedan, or compact hatchback on a street",
        "a photo of a compact tall hatchback car like Suzuki Wagon R, Alto, Toyota Aqua, or Prius",
        "a photo of a family SUV, crossover, or station wagon car",
    ],
    "Van": [
        "a photo of a large commercial commuter van like a long Toyota HiAce KDH or Nissan Caravan",
        "a photo of a full-size 12-seater passenger van with a long flat body",
    ],
    "Freight": [
        "a photo of a lorry or goods truck carrying cargo",
        "a photo of a small goods mini-truck or pickup truck with an open or covered cargo bed",
        "a photo of a commercial box truck, delivery truck, or tipper truck",
    ],
    "Three-wheel": [
        "a photo of a three wheeler auto rickshaw tuk tuk",
        "a close up overhead view of a three wheeler tuk tuk dark fabric roof canopy",
        "a photo of a Sri Lankan Bajaj three wheeler trishaw on a street",
    ],
}


def _fp16_kwargs(device: str) -> Dict[str, Any]:
    if device == "cpu":
        return {}
    try:
        from ultralytics.cfg import DEFAULT_CFG_DICT
        if "quantize" in DEFAULT_CFG_DICT:
            return {"quantize": 16}
    except Exception:
        pass
    return {"half": True}


def match_category(raw_name: str) -> Optional[str]:
    s = str(raw_name).strip().lower()
    compact = "".join(ch for ch in s if ch.isalnum())
    if any(k in compact for k in ("threewheel", "3wheel", "tuktuk", "autorickshaw")) or s == "auto":
        return "Three-wheel"
    if any(k in compact for k in ("motorbike", "motorcycle", "twowheel", "2wheel", "scooter")) or compact == "bike":
        return "Motorbike"
    if any(k in compact for k in ("freight", "truck", "minitruck", "lorry", "lcv", "pickup", "goods", "cargo", "tipper", "tractor")):
        return "Freight"
    if any(k in compact for k in ("bus", "minibus", "coaster")):
        return "Bus"
    if any(k in compact for k in ("van", "tempotraveller", "hiace")):
        return "Van"
    if any(k in compact for k in ("car", "sedan", "hatchback", "suv", "muv", "jeep")):
        return "Car"
    return None


def clock(seconds: float, start_time: Optional[str] = None) -> str:
    if start_time:
        parts = [int(x) for x in start_time.split(":")]
        h0, m0 = parts[0], parts[1]
        s0 = parts[2] if len(parts) > 2 else 0
        seconds += h0 * 3600 + m0 * 60 + s0
    h, rest = divmod(int(round(seconds)), 3600)
    m, s = divmod(rest, 60)
    return f"{(h % 24) if start_time else h:02d}:{m:02d}:{s:02d}"


def shrink(img: np.ndarray, width: int) -> np.ndarray:
    if width and img.shape[1] > width:
        return cv2.resize(img, (width, int(width * img.shape[0] / img.shape[1])), interpolation=cv2.INTER_AREA)
    return img


def encode_jpg(img: np.ndarray, width: int, quality: int) -> bytes:
    return cv2.imencode(".jpg", shrink(img, width), [cv2.IMWRITE_JPEG_QUALITY, quality])[1].tobytes()


# ==================== Ready-Made Picture Parts ====================

class Layer:
    """A drawing that stays the same for many pictures, pasted in one step.

    OpenCV lets other threads run during every call, so a picture made of hundreds of small calls waits hundreds of times
    for its turn when several videos are counted together.
    """

    def __init__(self, draw: Callable[[np.ndarray], None], H: int, W: int) -> None:
        on_black, on_white = np.zeros((H, W, 3), np.uint8), np.full((H, W, 3), 255, np.uint8)
        draw(on_black)
        draw(on_white)
        keep = 255 - cv2.subtract(on_white, on_black)  # 0 = the picture stays as it is, 255 = covered by the drawing
        rows, cols = np.flatnonzero(keep.any(axis=(1, 2))), np.flatnonzero(keep.any(axis=(0, 2)))
        self.empty = not len(rows)
        if not self.empty:
            self.at = (slice(rows[0], rows[-1] + 1), slice(cols[0], cols[-1] + 1))
            self.add, self.keep = on_black[self.at].copy(), (255 - keep)[self.at].copy()

    def paste(self, img: np.ndarray) -> None:
        if not self.empty:
            part = img[self.at]
            cv2.add(cv2.multiply(part, self.keep, scale=1 / 255), self.add, dst=part)


class LayerCache:
    """The layers of one video. A layer is drawn again when anything it shows has changed."""

    def __init__(self) -> None:
        self.layers: Dict[str, Tuple[Any, Layer]] = {}

    def paste(self, img: np.ndarray, name: str, shows: Any, draw: Callable[[np.ndarray], None]) -> None:
        key = (img.shape, shows)
        old = self.layers.get(name)
        if old is None or old[0] != key:
            old = self.layers[name] = (key, Layer(draw, *img.shape[:2]))
        old[1].paste(img)


def look_of(settings: Settings) -> Tuple[Any, ...]:
    """Everything the viewer can change about the drawings."""
    return (
        tuple(settings.vehicle_bgr.items()), tuple(settings.display_label.items()), tuple(settings.hud_order),
        tuple(settings.direction_Info()[4].items()), settings.interval_min, settings.show_co2,
    )


# ==================== Counting Line Geometry ====================

def line_geometry(cfg: Dict[str, Any], W: int, H: int) -> Tuple[np.ndarray, np.ndarray]:
    P = np.array(cfg["line"], dtype=float) * (W, H)
    D = np.diff(P, axis=0)
    N = np.stack([-D[:, 1], D[:, 0]], axis=1) / np.linalg.norm(D, axis=1)[:, None]
    chord = P[-1] - P[0]
    want = {"down": (0, 1), "up": (0, -1), "left": (-1, 0), "right": (1, 0)}[cfg["inbound"]]
    dot = float(np.array([-chord[1], chord[0]]) @ want) / np.linalg.norm(chord)
    if abs(dot) < 0.2:
        raise ValueError("The counting line is almost parallel to the inbound direction. Rotate the line or change inbound axis.")
    return P, N * np.sign(dot)


def fit_inbound(line: List[List[float]], want: str, W: int, H: int) -> str:
    w_norm = str(want or "down").lower().strip()
    if w_norm not in ("left", "right", "up", "down"):
        w_norm = "down"
    other = {"left": "down", "right": "up", "down": "left", "up": "right"}[w_norm]
    for d in (w_norm, other, "down", "left"):
        try:
            line_geometry({"line": line, "inbound": d}, W, H)
            return d
        except (ValueError, KeyError):
            pass
    return w_norm


# ==================== HUD & Bounding Box Drawing ====================

def clean_lines(raw: Any) -> Optional[Dict[str, List[List[float]]]]:
    """The inbound and the outbound line ({"in": points, "out": points}), or None when a video uses one line."""
    if not isinstance(raw, dict):
        return None
    out = {way: [[round(float(x), 4), round(float(y), 4)] for x, y in raw.get(way) or []] for way in ("in", "out")}
    return out if all(len(p) >= 2 for p in out.values()) else None


def two_line_geometry(cfg: Dict[str, Any], W: int, H: int) -> List[Tuple[str, np.ndarray, np.ndarray]]:
    """(direction, points, normals along the traffic) for the inbound and the outbound line of a video."""
    lines = clean_lines(cfg.get("lines"))
    if not lines:
        return []
    toward = str(cfg.get("inbound") or "down")
    away = {"down": "up", "up": "down", "left": "right", "right": "left"}[toward]
    return [(way, *line_geometry({"line": lines[way], "inbound": axis}, W, H)) for way, axis in (("in", toward), ("out", away))]


def _text_contrast_bgr(bgr: Tuple[int, int, int]) -> Tuple[int, int, int]:
    b, g, r = bgr
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    return (15, 15, 15) if lum > 142 else (250, 250, 250)


def draw_line(
    img: np.ndarray,
    P: np.ndarray,
    N: np.ndarray,
    settings: Settings,
    show_arrow: bool = True,
    count_mode: str = "both",
) -> None:
    _, _, _, _, dir_short = settings.direction_Info()
    z = max(img.shape[0] / 1080.0, 0.55)
    pts = P.astype(np.int32)
    yellow_bgr = (0, 214, 255)  # #FFD600 traffic yellow
    black_bgr = (10, 10, 10)
    cv2.polylines(img, [pts], False, black_bgr, max(4, round(5.2 * z)), cv2.LINE_AA)
    cv2.polylines(img, [pts], False, yellow_bgr, max(2, round(3.0 * z)), cv2.LINE_AA)
    rad = max(5, round(6.0 * z))
    for px, py in pts:
        cv2.circle(img, (int(px), int(py)), rad + 2, black_bgr, -1, cv2.LINE_AA)
        cv2.circle(img, (int(px), int(py)), rad, yellow_bgr, -1, cv2.LINE_AA)
    if show_arrow:
        k = len(N) // 2
        mid = (P[k] + P[k + 1]) / 2
        fs, ft = 0.55 * z, max(1, round(1.6 * z))
        arrows = []
        if count_mode in ("both", "inbound"):
            arrows.append((dir_short["in"].upper(), 1))
        if count_mode in ("both", "outbound"):
            arrows.append((dir_short["out"].upper(), -1))
        for text, sign in arrows:
            tip = (mid + sign * N[k] * img.shape[0] * 0.085).astype(int)
            mid_i, tip_i = tuple(map(int, mid)), tuple(map(int, tip))
            cv2.arrowedLine(img, mid_i, tip_i, black_bgr, max(3, round(4.8 * z)), cv2.LINE_AA, tipLength=0.28)
            cv2.arrowedLine(img, mid_i, tip_i, yellow_bgr, max(2, round(2.8 * z)), cv2.LINE_AA, tipLength=0.28)
            (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, fs, ft)
            lx, ly = tip_i[0] + round(8 * z), tip_i[1] + th // 2
            pad = round(4 * z)
            cv2.rectangle(img, (lx - pad, ly - th - pad), (lx + tw + pad, ly + pad), black_bgr, -1)
            cv2.rectangle(img, (lx - pad, ly - th - pad), (lx + tw + pad, ly + pad), yellow_bgr, 1)
            cv2.putText(img, text, (lx, ly), cv2.FONT_HERSHEY_SIMPLEX, fs, yellow_bgr, ft, cv2.LINE_AA)


def draw_two_lines(
    img: np.ndarray, lines: List[Tuple[str, np.ndarray, np.ndarray]], settings: Settings, count_mode: str = "both"
) -> None:
    """Inbound line in green and outbound line in orange, each with one arrow along its traffic."""
    _, _, _, _, dir_short = settings.direction_Info()
    z = max(img.shape[0] / 1080.0, 0.55)
    black = (10, 10, 10)
    for way, P, N in lines:
        if count_mode != "both" and way != ("in" if count_mode == "inbound" else "out"):
            continue
        col = _OD_BGR_COLORS["inbound" if way == "in" else "outbound"]
        pts = P.astype(np.int32)
        cv2.polylines(img, [pts], False, black, max(4, round(5.2 * z)), cv2.LINE_AA)
        cv2.polylines(img, [pts], False, col, max(2, round(3.0 * z)), cv2.LINE_AA)
        for px, py in pts.tolist():
            cv2.circle(img, (px, py), max(5, round(6.0 * z)) + 2, black, -1, cv2.LINE_AA)
            cv2.circle(img, (px, py), max(5, round(6.0 * z)), col, -1, cv2.LINE_AA)
        k = len(N) // 2
        mid = (P[k] + P[k + 1]) / 2
        tip = mid + N[k] * img.shape[0] * 0.085
        a, b = tuple(int(v) for v in mid), tuple(int(v) for v in tip)
        cv2.arrowedLine(img, a, b, black, max(3, round(4.8 * z)), cv2.LINE_AA, tipLength=0.28)
        cv2.arrowedLine(img, a, b, col, max(2, round(2.8 * z)), cv2.LINE_AA, tipLength=0.28)
        text, fs, ft = dir_short[way].upper(), 0.55 * z, max(1, round(1.6 * z))
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, fs, ft)
        lx, ly, pad = b[0] + round(8 * z), b[1] + th // 2, round(4 * z)
        cv2.rectangle(img, (lx - pad, ly - th - pad), (lx + tw + pad, ly + pad), black, -1)
        cv2.rectangle(img, (lx - pad, ly - th - pad), (lx + tw + pad, ly + pad), col, 1)
        cv2.putText(img, text, (lx, ly), cv2.FONT_HERSHEY_SIMPLEX, fs, col, ft, cv2.LINE_AA)


_ARM_BGR_COLORS: Dict[str, Tuple[int, int, int]] = {
    "A": (255, 200, 50),   # Sky Cyan
    "B": (94, 197, 34),    # Green
    "C": (0, 214, 255),    # Yellow
    "D": (22, 115, 249),   # Orange
    "E": (247, 85, 168),   # Purple
}

_OD_BGR_COLORS: Dict[str, Tuple[int, int, int]] = {
    "inbound": (94, 197, 34),    # #22C55E
    "outbound": (22, 115, 249),  # #F97316
    "internal": (246, 130, 59),  # #3B82F6
    "external": (247, 85, 168),  # #A855F7
}


def _hex_to_bgr(hex_col: str, fallback: Tuple[int, int, int] = (0, 214, 255)) -> Tuple[int, int, int]:
    h = (hex_col or "").strip().lstrip("#")
    if len(h) == 6:
        try:
            r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
            return (b, g, r)
        except ValueError:
            pass
    return fallback


def draw_gates(
    img: np.ndarray,
    gate_polys: List[Tuple[str, np.ndarray, str]],
    gate_center: Optional[np.ndarray] = None,
    place_code: str = "",
) -> None:
    """Draws diagram-matched Arm Gate lines (A/B/C/D/E) with Outbound/Internal/Inbound role labels & directional arrows."""
    H, W = img.shape[:2]
    z = max(H / 1080.0, 0.55)
    black_bgr = (10, 10, 10)
    center = (
        gate_center
        if gate_center is not None
        else (np.mean([p.mean(axis=0) for _, p, _ in gate_polys], axis=0) if gate_polys else np.array([W / 2.0, H / 2.0]))
    )
    for arm, P, label in gate_polys:
        role = describe_arm_role(place_code, arm) if place_code else {}
        role_tag = role.get("role_tag", "")
        arrow_dir = role.get("arrow_dir", "inward")
        col = (
            _hex_to_bgr(role["color_hex"])
            if role.get("color_hex") and role_tag
            else _ARM_BGR_COLORS.get(arm.upper(), (0, 214, 255))
        )
        pts = P.astype(np.int32)
        cv2.polylines(img, [pts], False, black_bgr, max(4, round(5.4 * z)), cv2.LINE_AA)
        cv2.polylines(img, [pts], False, col, max(2, round(3.2 * z)), cv2.LINE_AA)
        rad = max(5, round(5.8 * z))
        for px, py in pts:
            cv2.circle(img, (int(px), int(py)), rad + 2, black_bgr, -1, cv2.LINE_AA)
            cv2.circle(img, (int(px), int(py)), rad, col, -1, cv2.LINE_AA)

        if len(P) >= 2:
            seg_lens = [float(np.hypot(b[0] - a[0], b[1] - a[1])) for a, b in zip(P[:-1], P[1:])]
            best_k = int(np.argmax(seg_lens))
            mid_f = 0.5 * (P[best_k] + P[best_k + 1])
        else:
            mid_f = P.mean(axis=0)
        vec = center - mid_f
        v_norm = float(np.hypot(vec[0], vec[1]))
        if v_norm > 4.0:
            unit_in = vec / v_norm
            arrow_len = H * (0.042 if arrow_dir == "both" else 0.048)
            m_i = (int(round(mid_f[0])), int(round(mid_f[1])))
            dirs = [1.0, -1.0] if arrow_dir == "both" else ([-1.0] if arrow_dir == "outward" else [1.0])
            for sgn in dirs:
                tip_f = mid_f + sgn * unit_in * arrow_len
                t_i = (
                    int(np.clip(round(tip_f[0]), 6, W - 7)),
                    int(np.clip(round(tip_f[1]), 6, H - 7)),
                )
                cv2.arrowedLine(img, m_i, t_i, black_bgr, max(3, round(4.4 * z)), cv2.LINE_AA, tipLength=0.32)
                cv2.arrowedLine(img, m_i, t_i, col, max(2, round(2.5 * z)), cv2.LINE_AA, tipLength=0.32)

        mid = mid_f.astype(int)
        short_lbl = label.split("(")[0].strip()[:18] if label else ""
        tag = f"GATE {arm.upper()}"
        if role_tag:
            tag += f": {role_tag}"
        if short_lbl:
            tag += f" ({short_lbl})"
        fs = 0.48 * z
        ft = max(1, round(1.5 * z))
        (tw, th), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, fs, ft)
        tx = int(np.clip(mid[0] - tw / 2, 6, W - tw - 10))
        if v_norm > 4.0 and arrow_dir == "inward" and (vec[1] / v_norm) < -0.35 and mid[1] > int(0.55 * H):
            ty = int(np.clip(mid[1] + th + int(12 * z), th + 8, H - 10))
        else:
            ty = int(np.clip(mid[1] - int(12 * z), th + 8, H - 10))
        cv2.rectangle(img, (tx - 6, ty - th - 6), (tx + tw + 6, ty + 6), black_bgr, -1)
        cv2.rectangle(img, (tx - 6, ty - th - 6), (tx + tw + 6, ty + 6), col, max(1, round(1.4 * z)))
        cv2.putText(img, tag, (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, fs, col, ft, cv2.LINE_AA)


def draw_movement_lines(img: np.ndarray, lines: List[Tuple[str, np.ndarray, np.ndarray]]) -> None:
    """The two lines of every movement in the colour of that movement: "M2 1/2" is driven over first, "M2 2/2" last."""
    H, W = img.shape[:2]
    z = max(H / 1080.0, 0.55)
    black = (10, 10, 10)
    fs, ft, pad, rad = 0.5 * z, max(1, round(1.5 * z)), max(3, round(4 * z)), max(4, round(5.0 * z))
    chips = []
    for name, *two in lines:
        col = _hex_to_bgr(MOVEMENT_LINE_COLORS.get(name, ""))
        middles = [P.mean(axis=0) for P in two]
        for no, (P, mid) in enumerate(zip(two, middles), start=1):
            pts = P.round().astype(np.int32)
            cv2.polylines(img, [pts], False, black, max(4, round(5.4 * z)), cv2.LINE_AA)
            cv2.polylines(img, [pts], False, col, max(2, round(3.2 * z)), cv2.LINE_AA)
            for x, y in pts.tolist():
                cv2.circle(img, (x, y), rad + 2, black, -1, cv2.LINE_AA)
                cv2.circle(img, (x, y), rad, col, -1, cv2.LINE_AA)
            way = (middles[1] - middles[0]) / max(float(np.hypot(*(middles[1] - middles[0]))), 1e-6)
            a, b = (tuple(int(v) for v in (mid + way * H * k).round()) for k in (-0.018, 0.03))  # a short arrow along the traffic
            cv2.arrowedLine(img, a, b, black, max(3, round(4.6 * z)), cv2.LINE_AA, tipLength=0.4)
            cv2.arrowedLine(img, a, b, col, max(2, round(2.6 * z)), cv2.LINE_AA, tipLength=0.4)
            text = f"{name} {no}/2"
            (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, fs, ft)
            x, y = min(pts.tolist(), key=lambda p: p[1])  # at the upper end, beside the traffic
            chips.append([text, col, int(np.clip(x - tw / 2, pad + 2, W - tw - pad - 2)), int(np.clip(y - rad - 2 * pad, th + pad + 2, H - pad - 2)), tw, th])
    taken: List[Tuple[int, int, int, int]] = []
    for text, col, x, y, tw, th in chips:
        for k in (0, 1, -1, 2, -2, 3, -3, 4):  # a label never covers another one
            at = (x - pad, y + k * (th + 3 * pad) - th - pad, x + tw + pad, y + k * (th + 3 * pad) + pad)
            if at[1] >= 0 and at[3] < H and not any(at[0] < t[2] and t[0] < at[2] and at[1] < t[3] and t[1] < at[3] for t in taken):
                break
        else:
            at = (x - pad, y - th - pad, x + tw + pad, y + pad)
        taken.append(at)
        cv2.rectangle(img, at[:2], at[2:], col, -1)
        cv2.rectangle(img, at[:2], at[2:], black, 1)
        cv2.putText(img, text, (at[0] + pad, at[3] - pad), cv2.FONT_HERSHEY_SIMPLEX, fs, _text_contrast_bgr(col), ft, cv2.LINE_AA)


def draw_od_panel(
    img: np.ndarray,
    od_counts: Dict[str, Counter],
    place_code: str = "",
    od_movement_counts: Optional[Counter] = None,
) -> None:
    """Draws a crisp 4-row Inbound / Outbound / Internal / External summary & legend box on the frame. A junction (J2, ...) has
    one row per turning movement instead."""
    H, W = img.shape[:2]
    z = max(H / 1080.0, 0.55)
    row_h = int(26 * z)
    junction = place_kind(place_code) == "junction"
    turning = sorted((od_movement_counts or {}).items()) if junction else []
    has_mvs = bool(od_movement_counts) and not junction
    pw = int((230 if junction else 335) * z)
    ph = row_h * (1 + (len(turning) if junction else 4) + has_mvs) + int(18 * z)
    x0 = max(6, W - pw - int(14 * z))
    y0 = int(16 * z)
    x1, y1 = min(W - 4, x0 + pw), min(H - 4, y0 + ph)

    roi = img[y0:y1, x0:x1]
    dark = np.full_like(roi, 10)
    cv2.addWeighted(roi, 0.24, dark, 0.76, 0, dst=roi)
    cv2.rectangle(img, (x0, y0), (x1, y1), (0, 214, 255), 1)

    fs = 0.52 * z
    ft = max(1, round(1.5 * z))
    title = f"MOVEMENTS ({place_code})" if junction else f"4-WAY O-D ({place_code})" if place_code else "4-WAY O-D MOVEMENTS"
    cv2.putText(img, title, (x0 + int(12 * z), y0 + int(22 * z)), cv2.FONT_HERSHEY_SIMPLEX, fs, (0, 214, 255), ft, cv2.LINE_AA)
    for idx, (name, count) in enumerate(turning, start=1):
        ry = y0 + int(22 * z) + idx * row_h
        col = _hex_to_bgr(MOVEMENT_LINE_COLORS.get(name, ""), fallback=(255, 255, 255))
        cv2.circle(img, (x0 + int(18 * z), ry - int(5 * z)), max(4, round(4.5 * z)), col, -1, cv2.LINE_AA)
        for text, x in ((name, x0 + int(32 * z)), (str(count), x1 - int(80 * z))):
            cv2.putText(img, text, (x, ry), cv2.FONT_HERSHEY_SIMPLEX, fs, (255, 255, 255), ft, cv2.LINE_AA)
    if junction:
        return
    hints = {
        "inbound": "INBOUND",
        "outbound": "OUTBOUND",
        "internal": "INTERNAL",
        "external": "EXTERNAL",
    }
    for idx, mtype in enumerate(("inbound", "outbound", "internal", "external"), start=1):
        ry = y0 + int(22 * z) + idx * row_h
        col = _OD_BGR_COLORS[mtype]
        bucket = od_counts.get(mtype, {})
        total = bucket["Total"] if "Total" in bucket else sum(v for k, v in bucket.items() if k != "Total")
        cv2.circle(img, (x0 + int(16 * z), ry - int(5 * z)), max(4, round(4.5 * z)), col, -1, cv2.LINE_AA)
        cv2.putText(img, hints[mtype], (x0 + int(30 * z), ry), cv2.FONT_HERSHEY_SIMPLEX, fs, col, ft, cv2.LINE_AA)
        cv2.putText(img, str(total), (x1 - int(62 * z), ry), cv2.FONT_HERSHEY_SIMPLEX, fs, (255, 255, 255), ft, cv2.LINE_AA)

    if has_mvs and od_movement_counts:
        top_mvs = " ".join(f"{k}:{v}" for k, v in sorted(od_movement_counts.items())[:6])
        my = y0 + int(22 * z) + 5 * row_h
        cv2.putText(img, top_mvs[:34], (x0 + int(12 * z), my), cv2.FONT_HERSHEY_SIMPLEX, fs * 0.82, (210, 210, 210), max(1, ft - 1), cv2.LINE_AA)


def draw_vehicle_box(
    canvas: np.ndarray,
    box: np.ndarray,
    category: str,
    settings: Settings,
    direction: Optional[str] = None,
    tid: Optional[int] = None,
) -> None:
    vbgr = settings.vehicle_bgr
    if category not in vbgr:
        return
    _, _, _, _, dir_short = settings.direction_Info()
    H, W = canvas.shape[:2]
    z = max(H / 1080.0, 0.55)
    x1, y1, x2, y2 = (min(max(round(v), 0), m - 1) for v, m in zip(map(float, box), (W, H, W, H)))
    if x2 <= x1 + 2 or y2 <= y1 + 2:
        return

    counted = direction is not None
    bgr = vbgr[category]
    color = _color_of(bgr)
    thick = max(2, round((2.8 if counted else 2.1) * z)) // 2
    top, left, bottom, right = max(0, y1 - thick), max(0, x1 - thick), y2 + thick + 1, x2 + thick + 1
    canvas[top : y1 + thick + 1, left:right] = color
    canvas[y2 - thick : bottom, left:right] = color
    canvas[top:bottom, left : x1 + thick + 1] = color
    canvas[top:bottom, x2 - thick : right] = color

    label_txt = settings.display_label.get(category, category)
    if settings.show_track_id and tid is not None:
        label_txt = f"{label_txt} #{tid}"
    od_short_map = {"internal": "INT", "external": "EXT", "inbound": "IN", "outbound": "OUT"}
    if counted and direction:
        label_txt = f"{label_txt} {dir_short.get(direction) or od_short_map.get(direction) or direction}"
    chip = _label_chip(label_txt, bgr, z)
    ph = chip.shape[0]
    by1 = y1 - ph if y1 - ph >= 0 else y1
    part = canvas[by1 : by1 + ph, x1 : x1 + chip.shape[1]]
    part[:] = chip[: part.shape[0], : part.shape[1]]

    add, keep, r = _foot_dot((0, 238, 255) if counted else bgr, max(2, round(3.2 * z)))
    cx = (x1 + x2) // 2
    if r <= cx < W - r and r <= y2 < H - r:
        part = canvas[y2 - r : y2 + r + 1, cx - r : cx + r + 1]
        part[:] = (part * keep + add) >> 8


@functools.lru_cache(maxsize=64)
def _color_of(bgr: Tuple[int, int, int]) -> np.ndarray:
    return np.array(bgr, np.uint8)


@functools.lru_cache(maxsize=2048)
def _label_chip(text: str, bgr: Tuple[int, int, int], z: float) -> np.ndarray:
    fs, ft = 0.52 * z, max(1, round(1.5 * z))
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, fs, ft)
    px, py = max(4, round(6 * z)), max(3, round(4 * z))
    chip = np.full((th + 2 * py + 1, tw + 2 * px + 1, 3), bgr, np.uint8)
    cv2.putText(chip, text, (px, th + py), cv2.FONT_HERSHEY_SIMPLEX, fs, _text_contrast_bgr(bgr), ft, cv2.LINE_AA)
    return chip


@functools.lru_cache(maxsize=64)
def _foot_dot(bgr: Tuple[int, int, int], dot_r: int) -> Tuple[np.ndarray, np.ndarray, int]:
    r = dot_r + 2

    def draw(img: np.ndarray) -> None:
        cv2.circle(img, (r, r), dot_r + 1, (15, 15, 15), -1, cv2.LINE_AA)
        cv2.circle(img, (r, r), dot_r, bgr, -1, cv2.LINE_AA)

    on_black, on_white = np.zeros((2 * r + 1, 2 * r + 1, 3), np.uint8), np.full((2 * r + 1, 2 * r + 1, 3), 255, np.uint8)
    draw(on_black)
    draw(on_white)
    keep = (on_white.astype(np.uint16) - on_black) * 256 // 255
    return on_black.astype(np.uint16) * 256, keep, r


def draw_video_time(img: np.ndarray, video_sec: float, count_mode: str = "both", od_mode: bool = False) -> None:
    z = max(img.shape[0] / 1080.0, 0.55)
    vh, rem = divmod(max(0.0, float(video_sec)), 3600.0)
    vm, vs = divmod(rem, 60.0)
    if od_mode:
        mode_tag = "4-WAY O-D: INBOUND · OUTBOUND · INTERNAL · EXTERNAL"
    else:
        names = {"inbound": "INBOUND ONLY", "outbound": "OUTBOUND ONLY", "internal": "TURNING MOVEMENTS"}
        mode_tag = names.get(count_mode, "BOTH DIRECTIONS")
    sub_txt = f"video {int(vh):02d}:{int(vm):02d}:{vs:04.1f}  |  {mode_tag}"
    sx, sy = int(18 * z), int(78 * z)
    cv2.putText(img, sub_txt, (sx + 1, sy + 1), cv2.FONT_HERSHEY_SIMPLEX, 0.48 * z, (0, 0, 0), max(1, round(2.2 * z)), cv2.LINE_AA)
    cv2.putText(img, sub_txt, (sx, sy), cv2.FONT_HERSHEY_SIMPLEX, 0.48 * z, (0, 214, 255), max(1, round(1.3 * z)), cv2.LINE_AA)


def draw_panel(
    img: np.ndarray,
    live: Dict[Any, int],
    co2: Counter,
    k: int,
    settings: Settings,
    count_mode: str = "both",
    od_mode: bool = False,
) -> None:
    vbgr = settings.vehicle_bgr
    hud_order = settings.hud_order
    _, _, _, _, dir_short = settings.direction_Info()

    H, W = img.shape[:2]
    z = max(H / 1080.0, 0.55)
    now, whole = Counter(), Counter()
    for (j, d, category), v in live.items():
        if count_mode == "internal":
            d = "internal"  # a junction: inbound, outbound and through vehicles in one column
        if category in vbgr:
            whole[(d, category)] += v
            if j == k:
                now[(d, category)] += v

    x0, y0 = int(14 * z), int(88 * z)
    row_h = int(28 * z)
    n_rows = len(hud_order) + 2 + (1 if (settings.show_co2 and not od_mode) else 0)
    fs = 0.54 * z
    ft = max(1, round(1.5 * z))

    if od_mode:
        od_dirs = ("in", "out", "internal", "external")
        cols_x = [14, 180, 295, 415, 535, 650]
        pw = int(735 * z)
        headers = ["VEHICLE", "INBOUND", "OUTBOUND", "INTERNAL", "EXTERNAL", "TOTAL"]
        hdr_cols = [
            (0, 214, 255),
            _OD_BGR_COLORS["inbound"],
            _OD_BGR_COLORS["outbound"],
            _OD_BGR_COLORS["internal"],
            _OD_BGR_COLORS["external"],
            (0, 214, 255),
        ]
        ph = row_h * n_rows + int(14 * z)
        x1, y1 = min(W - 4, x0 + pw), min(H - 4, y0 + ph)

        roi = img[y0:y1, x0:x1]
        dark = np.full_like(roi, 10)
        cv2.addWeighted(roi, 0.22, dark, 0.78, 0, dst=roi)
        cv2.rectangle(img, (x0, y0), (x1, y1), (0, 214, 255), 1)

        hy = y0 + int(23 * z)
        for cx_off, h_txt, h_col in zip(cols_x, headers, hdr_cols):
            cv2.putText(img, h_txt, (x0 + int(cx_off * z), hy), cv2.FONT_HERSHEY_SIMPLEX, fs * 0.88, h_col, ft, cv2.LINE_AA)

        for idx, cat in enumerate(hud_order, start=1):
            ry = y0 + int(23 * z) + idx * row_h
            col = vbgr[cat]
            d_vals = [whole[(d, cat)] for d in od_dirs]
            vals = [settings.display_label.get(cat, cat)] + [str(v) for v in d_vals] + [str(sum(d_vals))]
            for cx_off, val in zip(cols_x, vals):
                cv2.putText(img, val, (x0 + int(cx_off * z), ry), cv2.FONT_HERSHEY_SIMPLEX, fs, col, ft, cv2.LINE_AA)

        tot_idx = len(hud_order) + 1
        sep_y = y0 + int(23 * z) + tot_idx * row_h - int(20 * z)
        cv2.line(img, (x0 + int(10 * z), sep_y), (x1 - int(10 * z), sep_y), (95, 95, 95), 1)
        ty = y0 + int(23 * z) + tot_idx * row_h
        d_tots = [sum(whole[(d, c)] for c in hud_order) for d in od_dirs]
        tot_vals = ["TOTAL"] + [str(v) for v in d_tots] + [str(sum(d_tots))]
        for cx_off, val in zip(cols_x, tot_vals):
            cv2.putText(img, val, (x0 + int(cx_off * z), ty), cv2.FONT_HERSHEY_SIMPLEX, fs, (245, 245, 245), ft, cv2.LINE_AA)
        return

    im = settings.interval_min
    if count_mode == "inbound":
        active_dirs: Tuple[str, ...] = ("in",)
        cols_x = [14, 230, 395] + ([530] if settings.show_co2 else [])
        pw = int((620 if settings.show_co2 else 520) * z)
        headers = ["VEHICLE", f"{im}m {dir_short['in']}", f"ALL {dir_short['in']}"] + (["CO2 kg"] if settings.show_co2 else [])
    elif count_mode == "outbound":
        active_dirs = ("out",)
        cols_x = [14, 230, 395] + ([530] if settings.show_co2 else [])
        pw = int((620 if settings.show_co2 else 520) * z)
        headers = ["VEHICLE", f"{im}m {dir_short['out']}", f"ALL {dir_short['out']}"] + (["CO2 kg"] if settings.show_co2 else [])
    elif count_mode == "internal":  # a junction: all its vehicles, the movements have their own list
        active_dirs = ("internal",)
        cols_x = [14, 185, 305] + ([425] if settings.show_co2 else [])
        pw = int((515 if settings.show_co2 else 420) * z)
        headers = ["VEHICLE", f"{im}m", "ALL"] + (["CO2 kg"] if settings.show_co2 else [])
    else:
        active_dirs = DIRECTIONS
        cols_x = [14, 185, 305, 425, 545] + ([665] if settings.show_co2 else [])
        pw = int((740 if settings.show_co2 else 660) * z)
        headers = [
            "VEHICLE",
            f"{im}m {dir_short['in']}",
            f"{im}m {dir_short['out']}",
            f"ALL {dir_short['in']}",
            f"ALL {dir_short['out']}",
        ] + (["CO2 kg"] if settings.show_co2 else [])

    ph = row_h * n_rows + int(14 * z)
    x1, y1 = min(W - 4, x0 + pw), min(H - 4, y0 + ph)

    roi = img[y0:y1, x0:x1]
    dark = np.full_like(roi, 10)
    cv2.addWeighted(roi, 0.24, dark, 0.76, 0, dst=roi)
    cv2.rectangle(img, (x0, y0), (x1, y1), (0, 214, 255), 1)

    hy = y0 + int(23 * z)
    for cx_off, h_txt in zip(cols_x, headers):
        cv2.putText(img, h_txt, (x0 + int(cx_off * z), hy), cv2.FONT_HERSHEY_SIMPLEX, fs * 0.92, (0, 214, 255), ft, cv2.LINE_AA)

    for idx, cat in enumerate(hud_order, start=1):
        ry = y0 + int(23 * z) + idx * row_h
        col = vbgr[cat]
        vals = [settings.display_label.get(cat, cat)] + [str(src[(d, cat)]) for src in (now, whole) for d in active_dirs]
        if settings.show_co2:
            vals.append("")
        for cx_off, val in zip(cols_x, vals):
            cv2.putText(img, val, (x0 + int(cx_off * z), ry), cv2.FONT_HERSHEY_SIMPLEX, fs, col, ft, cv2.LINE_AA)

    tot_idx = len(hud_order) + 1
    sep_y = y0 + int(23 * z) + tot_idx * row_h - int(20 * z)
    cv2.line(img, (x0 + int(10 * z), sep_y), (x1 - int(10 * z), sep_y), (95, 95, 95), 1)
    ty = y0 + int(23 * z) + tot_idx * row_h
    tot_vals = (
        ["TOTAL"]
        + [str(sum(src[(d, c)] for c in hud_order)) for src in (now, whole) for d in active_dirs]
        + ([f"{co2[k]:.1f}"] if settings.show_co2 else [])
    )
    for cx_off, val in zip(cols_x, tot_vals):
        cv2.putText(img, val, (x0 + int(cx_off * z), ty), cv2.FONT_HERSHEY_SIMPLEX, fs, (245, 245, 245), ft, cv2.LINE_AA)


# ==================== Scale-Aware NMS & Multi-GPU YOLO Pool ====================

def nms_keep(boxes: np.ndarray, scores: np.ndarray, iou_thr: float, bike: np.ndarray) -> np.ndarray:
    """Drops double boxes on one vehicle, but keeps vehicles standing close behind each other."""
    keep = np.ones(len(boxes), dtype=bool)
    if len(boxes) > 1:
        order = np.argsort(-scores)
        iou, ios, ratio = overlaps(boxes[order], boxes[order])
        clash = (iou > iou_thr) | ((ios > 0.85) & (ratio > 0.45))
        # the rider and the lower part of the same motorbike: one box inside the other, standing on the same ground point
        foot, tall, two = boxes[order, 3], (boxes[:, 3] - boxes[:, 1])[order], bike[order]
        clash |= (ios > 0.85) & two[:, None] & two & (np.abs(foot[:, None] - foot) < 0.08 * np.maximum(tall[:, None], tall))
        for k in range(1, len(order)):
            keep[order[k]] = not (clash[k, :k] & keep[order[:k]]).any()
    return keep


# The GPU prepares itself for each new batch size, which takes a moment. So it only ever sees these sizes.
BATCH_SIZES = (4, 8, 16, 32)


def to_network_input(nv12: np.ndarray, yuv: YuvFactors, size: int, device: str) -> Tuple[torch.Tensor, Tuple[float, int, int]]:
    """Batch of NV12 frames -> RGB letterbox on the GPU, and (scale, pad x, pad y) to map the boxes back."""
    n, H, W = len(nv12), nv12.shape[1] * 2 // 3, nv12.shape[2]
    r = min(size / H, size / W)
    nw, nh = round(W * r), round(H * r)
    pad_x, pad_y = -nw % 32, -nh % 32
    left, top = pad_x // 2, pad_y // 2
    x = torch.from_numpy(nv12).to(device, non_blocking=True)
    y = x[:, :H].float()[:, None]
    uv = x[:, H:].reshape(n, H // 2, W // 2, 2).permute(0, 3, 1, 2).float()
    y = F.interpolate(y, size=(nh, nw), mode="bilinear", align_corners=False, antialias=True)
    uv = F.interpolate(uv, size=(nh, nw), mode="bilinear", align_corners=False) - 128.0
    ys, y0, rv, gu, gv, bu = yuv
    y = (y - y0) * ys
    u, v = uv[:, :1], uv[:, 1:]
    rgb = torch.cat([y + rv * v, y - gu * u - gv * v, y + bu * u], 1).clamp_(0, 255).div_(255.0)
    return F.pad(rgb, (left, pad_x - left, top, pad_y - top), value=114 / 255), (r, left, top)


class DetectorPool:
    """Manages YOLO26n model replicas across all available GPUs and executes batched GPU inference."""

    def __init__(self, model_path: str, settings: Settings, num_gpus: int, primary_device: str) -> None:
        self.model_path = model_path
        self.settings = settings
        self.num_gpus = num_gpus
        self.primary_device = primary_device
        self.fp16 = _fp16_kwargs(primary_device)

        primary = YOLO(model_path)
        self.trained_size = int(primary.overrides.get("imgsz", 640))
        self.imgsz = int(settings.img_size or self.trained_size)
        if self.imgsz > 1.5 * self.trained_size:
            LOG.warn(
                "MODEL",
                f"Model was trained at {self.trained_size}px but IMG_SIZE={self.imgsz}px. Consider matching IMG_SIZE={self.trained_size}.",
            )

        self.model_map: Dict[int, Optional[str]] = {}
        for cid, raw_name in primary.names.items():
            cid_int = int(cid)
            override = (
                settings.class_override.get(cid_int)
                or settings.class_override.get(str(cid_int))
                or settings.class_override.get(str(raw_name))
            )
            self.model_map[cid_int] = override or match_category(raw_name)

        self.counted_class_ids = [cid for cid, cat in self.model_map.items() if cat in COLUMNS]
        if not self.counted_class_ids:
            raise ValueError(f"Could not map model classes {primary.names} to {COLUMNS}. Set CLASS_OVERRIDE.")

        self.cat_to_id = {cat: cid for cid, cat in self.model_map.items() if cat}

        mapping_lines = [f"Inference image size: {self.imgsz}px | Model classes ({len(primary.names)}):"]
        for cid, raw_name in primary.names.items():
            mapping_lines.append(f"  class {cid}: '{raw_name}' --> {self.model_map[int(cid)] or '(ignored)'}")
        LOG.info("MODEL", "\n".join(mapping_lines))

        self.models: List[Tuple[YOLO, str]] = [(primary, primary_device)]
        self._gpu_locks: List[threading.Lock] = [threading.Lock()]
        for g in range(1, num_gpus):
            self.models.append((YOLO(model_path), f"cuda:{g}"))
            self._gpu_locks.append(threading.Lock())

        # Dedicated thread-safe YOLO replica for parallel yellow-line auto-detection so it never blocks live counting!
        self._line_lock = threading.Lock()
        self._line_model: YOLO = YOLO(model_path)
        self._line_device: str = primary_device

    def clean_detections(self, frame_shape: Tuple[int, ...], raw_out: Tuple[np.ndarray, np.ndarray, np.ndarray]) -> Detections:
        """Drops impossible and double boxes. Returns boxes, confidences and class indices in COLUMNS."""
        H, W = frame_shape[:2]
        boxes, confs, raw_cls = raw_out
        boxes = boxes.reshape(-1, 4)
        cls = np.array([COLUMNS.index(c) if (c := self.model_map.get(int(k))) in COLUMNS else -1 for k in raw_cls], dtype=int)
        bw, bh = boxes[:, 2] - boxes[:, 0], boxes[:, 3] - boxes[:, 1]
        bike, tuk = cls == COLUMNS.index("Motorbike"), cls == COLUMNS.index("Three-wheel")
        small = 5.0 * W / 960
        ok = (cls >= 0) & (bw >= small) & (bh >= small) & ~((bw > 0.8 * W) & (bh > 0.8 * H))
        ok &= ~(bike & ((bw > 0.24 * W) | (bw > 2.8 * bh))) & ~(tuk & (bw > 0.58 * W))
        boxes, confs, cls = boxes[ok], confs[ok], cls[ok]
        keep = nms_keep(boxes, confs, self.settings.nms_iou, cls == COLUMNS.index("Motorbike"))
        return boxes[keep].astype(np.float32), confs[keep].astype(np.float32), cls[keep]

    @torch.inference_mode()
    def detect_single(self, frame: np.ndarray) -> sv.Detections:
        with self._line_lock:
            b = self._line_model.predict(
                frame,
                imgsz=self.imgsz,
                conf=self.settings.det_conf_floor,
                iou=self.settings.nms_iou,
                classes=self.counted_class_ids,
                agnostic_nms=True,
                device=self._line_device,
                verbose=False,
                **self.fp16,
            )[0].boxes
            raw = (b.xyxy.cpu().numpy(), b.conf.cpu().numpy(), b.cls.cpu().numpy().astype(int))
        boxes, confs, cls = self.clean_detections(frame.shape, raw)
        return sv.Detections(xyxy=boxes, confidence=confs, class_id=cls)

    def warm_up(self, work_width: int) -> None:
        """First run of every batch size the GPU will see, so that no video waits for it later."""
        H, W = (round((work_width or 960) * 9 / 16) // 2) * 2, work_width or 960
        blank = np.full((H * 3 // 2, W), 128, np.uint8)
        took = []
        for g in range(len(self.models)):
            for n in BATCH_SIZES:
                t = time.time()
                self.detect_many([((1.0, 0.0, 1.4, 0.34, 0.71, 1.77), blank)] * n, g, n)
                took.append(f"{n}: {time.time() - t:.1f} s")
        LOG.ok("MODEL", "Detector is warm. First run by number of pictures: " + ", ".join(took))

    @torch.inference_mode()
    def detect_many(self, items: List[Tuple[YuvFactors, np.ndarray]], gpu_idx: int, batch_size: int = 32) -> List[Detections]:
        """Detections for NV12 frames, in the same order. Frames of videos with the same size share a batch."""
        model_g, device = self.models[gpu_idx]
        fp16_g = _fp16_kwargs(device)
        found: List[Any] = [None] * len(items)
        groups: Dict[Any, List[int]] = {}
        for k, (yuv, frame) in enumerate(items):
            groups.setdefault((yuv, frame.shape), []).append(k)

        for (yuv, shape), same in groups.items():
            H, W = shape[0] * 2 // 3, shape[1]
            for start in range(0, len(same), batch_size):
                part = same[start : start + batch_size]
                x, (r, left, top) = to_network_input(np.stack([items[k][1] for k in part]), yuv, self.imgsz, device)
                full = next((n for n in BATCH_SIZES if n >= len(part)), len(part))
                if full > len(part):
                    x = torch.cat([x, x.new_full((full - len(part), *x.shape[1:]), 114 / 255)])
                with self._gpu_locks[gpu_idx]:
                    out = model_g.predict(
                        x,
                        imgsz=self.imgsz,
                        conf=self.settings.det_conf_floor,
                        iou=self.settings.nms_iou,
                        classes=self.counted_class_ids,
                        agnostic_nms=True,
                        device=device,
                        verbose=False,
                        **fp16_g,
                    )
                    out = out[: len(part)]
                    d = torch.cat([res.boxes.data[:, :6] for res in out]).float().cpu().numpy()  # one GPU -> CPU copy per batch
                d[:, [0, 2]] = np.clip((d[:, [0, 2]] - left) / r, 0, W)
                d[:, [1, 3]] = np.clip((d[:, [1, 3]] - top) / r, 0, H)
                ends = np.cumsum([len(res.boxes) for res in out])[:-1]
                for k, p in zip(part, np.split(d, ends)):
                    found[k] = self.clean_detections((H, W), (p[:, :4], p[:, 4], p[:, 5]))
        return found


# ==================== Automatic Counting Line Suggestion ====================

def moving_tracks(
    path: str,
    pool: DetectorPool,
    settings: Settings,
    seconds: int = 25,
    start_min: Optional[float] = None,
) -> List[np.ndarray]:
    """Samples vehicle ground-contact tracks quickly (~5 fps for 25s, resized to max 960px wide) for instant parallel line detection."""
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    s_min = settings.start_min if start_min is None else float(start_min)
    cap.set(cv2.CAP_PROP_POS_MSEC, s_min * 60000)
    every = max(1, round(fps / 5))
    tracker = sv.ByteTrack(
        track_activation_threshold=settings.conf_thres,
        minimum_matching_threshold=0.9,
        frame_rate=max(1, round(fps / every)),
    )
    points: Dict[int, List[Tuple[float, float]]] = {}
    max_frames = int(seconds * fps)
    for i in range(max_frames):
        if not cap.grab():
            break
        if i % every:
            continue
        ok, frame = cap.retrieve()
        if not ok:
            break
        orig_h, orig_w = frame.shape[:2]
        scale = 1.0
        if orig_w > 960:
            scale = 960.0 / orig_w
            small = cv2.resize(frame, (960, int(round(orig_h * scale))), interpolation=cv2.INTER_AREA)
        else:
            small = frame
        det = tracker.update_with_detections(pool.detect_single(small))
        if det.tracker_id is None:
            continue
        inv = 1.0 / scale
        for box, tid in zip(det.xyxy, det.tracker_id):
            by = box[3] * inv
            if by < orig_h - 3:
                points.setdefault(int(tid), []).append((((box[0] + box[2]) / 2) * inv, by))
        # Early exit once we already have plenty of long moving vehicle tracks!
        if i > int(10 * fps) and len([p for p in points.values() if len(p) >= 5]) >= 12:
            break
    cap.release()
    return [np.array(p, dtype=float) for p in points.values() if len(p) >= 3]


def suggest_line(tracks: List[np.ndarray], W: int, H: int) -> Optional[List[List[float]]]:
    moving = [t for t in tracks if np.linalg.norm(t[-1] - t[0]) > 0.12 * np.hypot(W, H)]
    if len(moving) < 3:
        return None
    U = np.array([(t[-1] - t[0]) / np.linalg.norm(t[-1] - t[0]) for t in moving])
    along = np.linalg.eigh(U.T @ U)[1][:, -1]
    across = np.array([-along[1], along[0]])
    S = [t @ along for t in moving]

    def cuts(s0: float) -> List[np.ndarray]:
        found = []
        for t, s in zip(moving, S):
            for j in range(len(t) - 1):
                if (s[j] - s0) * (s[j + 1] - s0) <= 0 and s[j] != s[j + 1]:
                    found.append(t[j] + (s0 - s[j]) / (s[j + 1] - s[j]) * (t[j + 1] - t[j]))
                    break
        return found

    places = np.linspace(*np.percentile(np.concatenate(S), [10, 90]), 41)
    hits = [cuts(float(s)) for s in places]
    most = max(len(h) for h in hits)
    if most == 0:
        return None
    good = [k for k, h in enumerate(hits) if len(h) >= 0.9 * most]
    k = good[len(good) // 2]
    q = np.array([p @ across for p in hits[k]])
    ends = np.array([places[k] * along + v * across for v in (q.min() - 0.04 * W, q.max() + 0.04 * W)])
    ends = np.clip(ends / (W, H), 0, 1)
    ends = ends[np.argsort(ends[:, 0])]
    return [[round(float(x), 3), round(float(y), 3)] for x, y in ends]


def resolve_counting_lines(jobs: List[Dict[str, Any]], pool: DetectorPool, settings: Settings) -> None:
    lines_file = settings.work_dir / "lines.json"
    saved_lines = json.loads(lines_file.read_text(encoding="utf-8")) if lines_file.is_file() else {}
    for job in jobs:
        W, H = job["width"], job["height"]
        explicit_mode = job.get("count_mode")
        if job["name"] in saved_lines:
            saved_entry = dict(saved_lines[job["name"]])
            if explicit_mode in ("both", "inbound", "outbound"):
                saved_entry["count_mode"] = explicit_mode
            job.update(saved_entry, line_source="saved from Next.js UI")
            job.setdefault("auto_line", None)
        elif job.get("line"):
            # Preset boundary line already calibrated — ensure inbound axis is perpendicular & instant ready!
            job["inbound"] = fit_inbound(job["line"], job.get("inbound") or settings.default_inbound, W, H)
            job.setdefault("line_source", "preset yellow boundary")
            if not job.get("line_source"):
                job["line_source"] = "preset yellow boundary"
            job.setdefault("auto_line", job["line"])
        elif job.get("gates"):  # the gates count; the line is only a place holder, so there is nothing to search
            job.update(line=[[0.10, 0.60], [0.90, 0.60]], inbound="down", auto_line=None, line_source="arm gates")
        else:
            LOG.info("LINE", f"Auto-detecting yellow counting line boundary on Video {job['no']} ({job['name']})...")
            job["auto_line"] = suggest_line(
                moving_tracks(job["path"], pool, settings, start_min=job.get("start_min")), W, H
            )
            if job["auto_line"]:
                job.update(
                    line=job["auto_line"],
                    inbound=fit_inbound(job["auto_line"], job.get("inbound") or settings.default_inbound, W, H),
                    line_source="auto-detected yellow road boundary",
                )
            else:
                job.update(
                    line=[[0.05, 0.60], [0.95, 0.60]],
                    inbound="down",
                    line_source="fallback yellow line (drag handles in UI to adjust)",
                )
        LOG.ok(
            "LINE",
            f"Video {job['no']} ({job.get('place_code') or 'CAM'} · {job['line_source']}): "
            f"line={job['line']} inbound={job['inbound']} mode={job.get('count_mode', 'both').upper()}",
        )


# ==================== Box Smoothing For Drawing ====================

def smooth_track_box(t: Dict[str, Any], raw_xyxy: np.ndarray, frame_idx: int, max_gap: int) -> np.ndarray:
    x1, y1, x2, y2 = map(float, raw_xyxy)
    cx, cy = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
    bw, bh = max(4.0, x2 - x1), max(4.0, y2 - y1)
    prev = t.get("smooth")
    gap = frame_idx - t.get("smooth_i", -9999)
    if prev is None or gap <= 0 or gap > max_gap:
        t["smooth"] = (cx, cy, bw, bh, 0.0, 0.0)
        t["smooth_i"] = frame_idx
        return np.array([x1, y1, x2, y2], dtype=float)

    px, py, pw, ph, vx, vy = prev
    pred_x, pred_y = px + vx * gap, py + vy * gap
    nx = 0.84 * cx + 0.16 * pred_x
    ny = 0.84 * cy + 0.16 * pred_y
    size_jump = max(abs(bw - pw) / (pw + 1e-6), abs(bh - ph) / (ph + 1e-6))
    alpha_sz = 0.80 if size_jump > 0.35 else 0.56
    nw = alpha_sz * bw + (1.0 - alpha_sz) * pw
    nh = alpha_sz * bh + (1.0 - alpha_sz) * ph
    nvx = 0.6 * ((nx - px) / gap) + 0.4 * vx
    nvy = 0.6 * ((ny - py) / gap) + 0.4 * vy
    t["smooth"] = (nx, ny, nw, nh, nvx, nvy)
    t["smooth_i"] = frame_idx
    return np.array([nx - 0.5 * nw, ny - 0.5 * nh, nx + 0.5 * nw, ny + 0.5 * nh], dtype=float)


def box_iou(a: np.ndarray, b: np.ndarray) -> float:
    inter = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / (union + 1e-6)


# ==================== CLIP Second Opinion On Vans ====================

def _square_pad(img: np.ndarray) -> np.ndarray:
    h, w = img.shape[:2]
    s = max(h, w)
    top, left = (s - h) // 2, (s - w) // 2
    return cv2.copyMakeBorder(img, top, s - h - top, left, s - w - left, cv2.BORDER_CONSTANT, value=(114, 114, 114))


class ClipVanVerifier:
    """Checks vehicles the detector called "Van" against Car / Van / Freight / Three-wheel, many vehicles per batch."""

    def __init__(self, settings: Settings, num_gpus: int) -> None:
        self.enabled = False
        self.model = None
        self.processor = None
        self.device = "cpu"
        self._lock = threading.Lock()  # shared by all video streams
        if not settings.verify_van_freight:
            LOG.info("CLIP", "Second-stage CLIP check on vans disabled via VERIFY_VAN_FREIGHT=false.")
            return
        try:
            from transformers import CLIPModel, CLIPProcessor

            self.device = f"cuda:{num_gpus - 1}" if num_gpus > 0 else "cpu"
            LOG.info("CLIP", f"Loading CLIP verifier ({settings.clip_model}) onto {self.device}...")
            net = CLIPModel.from_pretrained(settings.clip_model).eval().to(self.device)
            if num_gpus > 0:
                net = net.half()
            self.model = net
            self.processor = CLIPProcessor.from_pretrained(settings.clip_model)
            self.enabled = True
            self.verify([[np.zeros((64, 96, 3), np.uint8)]])
            LOG.ok("CLIP", f"Van check ready ({settings.clip_model} on {self.device})")
        except Exception as exc:
            self.enabled = False
            LOG.warn("CLIP", f"CLIP van check disabled (failed to load {settings.clip_model}): {exc}")

    @torch.inference_mode()
    def verify(self, vehicles: List[List[np.ndarray]]) -> List[Dict[str, float]]:
        """Probability of each category per vehicle, averaged over its pictures (BGR crops)."""
        images = [cv2.cvtColor(_square_pad(c), cv2.COLOR_BGR2RGB) for crops in vehicles for c in crops]
        prompts = [p for group in CLIP_PROMPTS.values() for p in group]
        probs = []
        with self._lock:
            for k in range(0, len(images), 32):
                x = self.processor(text=prompts, images=images[k : k + 32], return_tensors="pt", padding=True).to(self.device)
                if self.device != "cpu":
                    x["pixel_values"] = x["pixel_values"].half()
                probs.append(self.model(**x).logits_per_image.float().softmax(-1).cpu().numpy())
        per_image = iter(np.concatenate(probs))
        found = []
        for crops in vehicles:
            p = np.mean([next(per_image) for _ in crops], axis=0)
            ends = np.cumsum([len(group) for group in CLIP_PROMPTS.values()])[:-1]
            found.append({cat: round(float(s.sum()), 3) for cat, s in zip(CLIP_PROMPTS, np.split(p, ends))})
        return found


# ==================== 15-Minute Tables, CSV Block Matrix & Text Formatting ====================

def resolve_video_identity(cfg: Optional[Dict[str, Any]]) -> Tuple[str, str, str, str, str]:
    """Returns (camera_id, place_code, place_name, place_display, footage_stem) for any job, history entry, or table row."""
    cfg = cfg or {}
    raw_name = str(cfg.get("footage") or cfg.get("name") or cfg.get("file") or "").strip()
    src_url = str(cfg.get("url") or cfg.get("source_url") or "").strip()
    fb = f"video_{cfg['no']}" if cfg.get("no") is not None else (f"video_{cfg['video_no']}" if cfg.get("video_no") is not None else "")
    footage_stem = resolve_footage_stem(raw_name, src_url, fallback=fb) if (raw_name or src_url or fb) else ""

    cam_id = str(cfg.get("camera_id") or "").strip()
    if not cam_id:
        cam_id = detect_camera_id(footage_stem or raw_name) or detect_camera_id(src_url) or ""
    if not cam_id and (footage_stem or raw_name):
        m_cam = re.match(r"^([A-Za-z]+\d+)", footage_stem or raw_name)
        if m_cam:
            cam_id = m_cam.group(1).upper()

    p_code = str(cfg.get("place_code") or "").strip().upper()
    place = PLACE_BY_CODE.get(p_code) or detect_place_from_name(footage_stem or raw_name) or detect_place_from_name(src_url)
    if not p_code and place:
        p_code = str(place.get("place_code") or "").strip()
    p_name = str(cfg.get("place_name") or (place.get("name") if place else "") or "").strip()

    if p_code and p_name and not p_name.upper().startswith(p_code.upper()):
        place_display = f"{p_code} - {p_name}"
    else:
        place_display = p_name or p_code
    return cam_id, p_code, p_name, place_display, footage_stem


def _identity_from_table_or_cfg(table: pd.DataFrame, cfg: Optional[Dict[str, Any]] = None) -> Tuple[str, str, str, str, str]:
    merged: Dict[str, Any] = {}
    if not table.empty:
        first_row = table.iloc[0]
        for k in ("camera_id", "place_code", "place_name", "footage", "file"):
            if k in table.columns and pd.notna(first_row[k]) and str(first_row[k]).strip():
                merged[k] = str(first_row[k]).strip()
    if cfg:
        for k, v in cfg.items():
            if v is not None and str(v).strip():
                merged[k] = v
    return resolve_video_identity(merged)


def interval_table(
    rows: List[Dict[str, Any]],
    cfg: Dict[str, Any],
    start_s: float,
    end_s: float,
    settings: Settings,
    od_rows: Iterable[Dict[str, Any]] = (),
) -> pd.DataFrame:
    """Vehicles per interval and direction, in the intervals of the data entry sheets (07:30 to 07:45). The directions of a
    junction video are its movements (M2, M7): `od_rows` tells which one each vehicle made."""
    step = settings.interval_min * 60
    _, _, _, dir_label, _ = settings.direction_Info()
    cam_id, p_code, p_name, _, vid_file = resolve_video_identity(cfg)
    late = bool(cfg.get("started_late"))
    k0 = interval_of(start_s, cfg, late, step)
    k1 = max(k0, interval_of(max(start_s, end_s - 1), cfg, late, step))
    count_mode = str(cfg.get("count_mode", "both")).lower()
    has_gates = bool(cfg.get("gates"))
    movements = junction_movements(p_code, str(cfg.get("name") or vid_file)) if has_gates else []
    made = {(round(float(r["time_s"]), 2), int(r["track_id"])): r["movement_id"] for r in od_rows} if movements else {}
    counts: Counter = Counter()
    co2: Counter = Counter()
    for r in rows:
        k = min(interval_of(r["time_s"], cfg, late, step), k1)
        d = made.get((round(float(r["time_s"]), 2), int(r["track_id"])), r["direction"]) if movements else r["direction"]
        counts[(k, d, r["category"])] += 1
        co2[(k, d)] += r["co2_kg"]
    if movements:  # and whatever else was counted, so that the table always adds up to the total of the video
        included_dirs = movements + sorted({d for _, d, _ in counts} - set(movements))
    elif has_gates:
        included_dirs = [dir_label["in"], dir_label["out"], "INTERNAL", "EXTERNAL"]
    elif count_mode == "inbound":
        included_dirs = [dir_label["in"]]
    elif count_mode == "outbound":
        included_dirs = [dir_label["out"]]
    else:
        included_dirs = list(dir_label.values())

    table = []
    for k in range(k0, k1 + 1):
        if cfg.get("start_time"):
            begins, ends = hhmm(k * step), hhmm((k + 1) * step)
        else:
            a = max(k * step, start_s)
            begins, ends = clock(a), clock(max(a, end_s) if k == k1 else (k + 1) * step)
        for d in included_dirs:
            row: Dict[str, Any] = {
                "camera_id": cam_id,
                "place_code": p_code,
                "place_name": p_name,
                "file": vid_file,
                "date": cfg.get("date", ""),
                "from": begins,
                "to": ends,
                "direction": d,
                **{c: counts[(k, d, c)] for c in COLUMNS},
            }
            row["Total"] = sum(row[c] for c in COLUMNS)
            if settings.show_co2:
                row["CO2_kg"] = round(co2[(k, d)], 2)
            table.append(row)
    return pd.DataFrame(table)


def _direction_columns(table: pd.DataFrame, settings: Settings) -> List[Tuple[str, str]]:
    """(direction in the table, heading of its column): the movements of a junction video, for others the four directions."""
    to_in, to_out, heads, _, _ = settings.direction_Info()
    usual = {to_in: heads[0], to_out: heads[1], "INTERNAL": "Internal", "EXTERNAL": "External"}
    found = list(dict.fromkeys(table["direction"]))
    return list(usual.items()) if set(found) <= set(usual) else [(d, usual.get(d, d)) for d in found]


def _fmt_cell_val(c: str, val: Any) -> Any:
    if c == "CO2_kg":
        return round(float(val or 0.0), 2)
    return int(round(float(val or 0)))


def _count_rows(by_dir: pd.DataFrame, columns: List[Tuple[str, str]], row_keys: List[str], settings: Settings) -> List[List[Any]]:
    """One row per vehicle category: label, count of every direction, total."""
    rows = []
    for c in row_keys:
        vals = [_fmt_cell_val(c, by_dir.at[d, c] if d in by_dir.index else 0) for d, _ in columns]
        rows.append([settings.display_label.get(c, c), *vals, _fmt_cell_val(c, sum(vals))])
    return rows


def as_text(table: pd.DataFrame, settings: Settings, cfg: Optional[Dict[str, Any]] = None) -> str:
    if table.empty:
        return ""
    columns = _direction_columns(table, settings)
    cam_id, _, _, place_disp, footage_stem = _identity_from_table_or_cfg(table, cfg)
    meta_parts = []
    if footage_stem:
        meta_parts.append(f"Name: {footage_stem}")
    if cam_id:
        meta_parts.append(f"Camera ID: {cam_id}")
    if place_disp:
        meta_parts.append(f"Place: {place_disp}")
    meta_suffix = ("  |  " + "  |  ".join(meta_parts)) if meta_parts else ""

    blocks: List[str] = []
    if meta_parts:
        blocks.append("  |  ".join(meta_parts))

    row_keys = COLUMNS + ["Total"] + (["CO2_kg"] if settings.show_co2 and "CO2_kg" in table.columns else [])
    for (date, start, end), g in table.groupby(["date", "from", "to"], sort=False):
        lines = [f"{date} {start} to {end}".strip() + meta_suffix]
        heads = ["", *(head for _, head in columns), "Total"]
        for label, *vals, tot in [heads, *_count_rows(g.set_index("direction"), columns, row_keys, settings)]:
            lines.append(f"{label:<13}" + "".join(f"{v:>{13 if n < 2 else 12}}" for n, v in enumerate(vals)) + f"{tot:>9}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def as_csv(table: pd.DataFrame, settings: Settings, cfg: Optional[Dict[str, Any]] = None) -> str:
    """
    Formats 15-minute counts as clean Excel-ready interval matrix blocks matching the survey layout:
      - Footage Name (e.g. C2_Lens2_2026-12-17_14-00_to_15-00), Camera ID & Place Name header
      - Columns: [, INBOUND, OUTBOUND, Internal, External, Total], for a junction its movements: [, M2, M7, Total]
      - Rows: Van, Car, Bus, Motorbike, Freight, Three wheel, Total
    """
    buf = io.StringIO(newline="")
    writer = csv.writer(buf)
    cam_id, _, _, place_disp, footage_stem = _identity_from_table_or_cfg(table, cfg)

    writer.writerow(
        [
            "Name",
            footage_stem or "-",
            "Camera ID",
            cam_id or "-",
            "Place",
            place_disp or "-",
        ]
    )
    writer.writerow([])

    if table.empty:
        return buf.getvalue()

    row_keys = COLUMNS + ["Total"] + (["CO2_kg"] if settings.show_co2 and "CO2_kg" in table.columns else [])
    columns = _direction_columns(table, settings)
    grouped = list(table.groupby(["date", "from", "to"], sort=False))

    for idx, ((date, start, end), g) in enumerate(grouped):
        span_str = f"{date} {start} to {end}".strip()
        writer.writerow(
            [
                span_str,
                footage_stem or "",
                f"Camera ID: {cam_id}" if cam_id else "",
                f"Place: {place_disp}" if place_disp else "",
                "",
                "",
            ]
        )
        writer.writerow(["", *(head for _, head in columns), "Total"])
        writer.writerows(_count_rows(g.set_index("direction"), columns, row_keys, settings))
        if idx < len(grouped) - 1:
            writer.writerow([])

    # Append Full-Video Total block when multiple 15-minute intervals exist
    if len(grouped) > 1:
        first_date, first_start, _ = grouped[0][0]
        _, _, last_end = grouped[-1][0]
        by_dir = table.groupby("direction", sort=False)[row_keys].sum()
        writer.writerow([])
        writer.writerow(
            [
                f"{first_date} {first_start} to {last_end} (Full Video Total)".strip(),
                footage_stem or "",
                f"Camera ID: {cam_id}" if cam_id else "",
                f"Place: {place_disp}" if place_disp else "",
                "",
                "",
            ]
        )
        writer.writerow(["", *(head for _, head in columns), "Total"])
        writer.writerows(_count_rows(by_dir, columns, row_keys, settings))

    return buf.getvalue()


def save_counts(
    table: pd.DataFrame,
    tag: str,
    settings: Settings,
    cfg: Optional[Dict[str, Any]] = None,
) -> None:
    csv_txt = as_csv(table, settings, cfg=cfg)
    (settings.work_dir / f"counts_{tag}.csv").write_text(
        csv_txt,
        encoding="utf-8",
        newline="",
    )
    _, _, _, _, footage_stem = _identity_from_table_or_cfg(table, cfg)
    if footage_stem:
        csv_dir = settings.work_dir / "csv"
        csv_dir.mkdir(parents=True, exist_ok=True)
        (csv_dir / f"{footage_stem}.csv").write_text(csv_txt, encoding="utf-8", newline="")
    (settings.work_dir / f"counts_{tag}.txt").write_text(
        as_text(table, settings, cfg=cfg) + "\n",
        encoding="utf-8",
    )
