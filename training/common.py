"""Settings, vehicle classes, folders and progress files shared by all training steps."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

# These names are read by backend/vision.py (match_category), so the counter needs no change to use the model.
CLASSES: List[str] = ["Car", "Van", "Bus", "Freight", "Motorbike", "Three-wheel"]

# What the labelling model chooses from: (description, class). Pickups, jeeps and large 4x4s are "Van".
# Every truck is "Freight", mini trucks included. None = not a vehicle that is counted.
KINDS: List[tuple] = [
    ("small or medium car: hatchback, sedan, station wagon or compact crossover", "Car"),
    ("jeep or large 4x4 SUV, like Mitsubishi Pajero, Toyota Prado, Land Cruiser, Land Rover or Defender", "Van"),
    ("pickup with a passenger cabin and a low open cargo bed, like Toyota Hilux, Mitsubishi L200 or Isuzu D-Max", "Van"),
    ("van of any size, like Toyota HiAce, Nissan Caravan, Toyota TownAce or Suzuki Every", "Van"),
    ("bus or minibus, like a city bus, coach, Toyota Coaster or Mitsubishi Rosa", "Bus"),
    ("mini truck with a small cab and a cargo tray or box, like Tata Ace, Dimo Batta or Suzuki Carry truck", "Freight"),
    ("lorry or truck: box truck, tipper, tanker, container truck or tractor", "Freight"),
    ("motorcycle, scooter or moped", "Motorbike"),
    ("three-wheeler: auto rickshaw or tuk-tuk", "Three-wheel"),
    ("bicycle, push cart, hand cart or wheelchair", None),
    ("no vehicle: only people, a shop, a building, a sign or a plant", None),
]

# Second question for everything that looks like a car or van. Tall box-shaped cars and crossovers are counted as cars by
# the surveyors, but the first question has no such answer, so many of them were labelled "Van".
CAR_KINDS: List[tuple] = [
    ("low family car: sedan, hatchback or station wagon, like Toyota Corolla, Toyota Prius, Toyota Vitz or Suzuki Alto", "Car"),
    ("small box-shaped car: tall and narrow, with a short bonnet, like Suzuki Wagon R, Suzuki Spacia, Toyota Roomy, Daihatsu Tanto or Honda N-Box", "Car"),
    ("crossover car, like Toyota Raize, Toyota C-HR, Honda Vezel, Honda CR-V, Nissan X-Trail, Kia Sportage or MG ZS", "Car"),
    ("jeep or large 4x4, like Mitsubishi Pajero or Montero, Toyota Prado, Toyota Land Cruiser, Land Rover or Defender", "Van"),
    ("pickup with a passenger cabin and an open cargo bed, like Toyota Hilux, Mitsubishi L200 or Isuzu D-Max", "Van"),
    ("small van with a flat front and no bonnet, like Suzuki Every, Daihatsu Hijet or Nissan Clipper", "Van"),
    ("large van or minivan, like Toyota HiAce, Nissan Caravan, Toyota TownAce, Toyota Noah, Toyota Voxy or Toyota Alphard", "Van"),
    ("something else, or a vehicle that cannot be seen well", None),
]

ROOT = Path(os.environ.get("TRAIN_ROOT", "/workspace/training"))
FRAMES, DETS, LABELS = ROOT / "frames", ROOT / "detections", ROOT / "labels"
DATASET, RUNS, RESULT = ROOT / "dataset", ROOT / "runs", ROOT / "result"
STATUS, SAMPLES = ROOT / "status", ROOT / "samples"
REVIEWED_LABELS = Path(__file__).with_name("reviewed_test_labels.json")

STAGES = {
    "frames": "Extract frames from the videos",
    "detect": "Find vehicles in the frames",
    "classify": "Check the type of each vehicle",
    "train": "Train the model",
    "evaluate": "Compare the old and new model",
}


def env_int(name: str, default: int) -> int:
    return int(float(os.environ.get(name, "").strip() or default))


def config() -> Dict[str, Any]:
    return {
        "model": os.environ.get("TRAIN_MODEL", "").strip() or "yolo26m",
        "imgsz": env_int("TRAIN_IMGSZ", 960),
        "epochs": env_int("TRAIN_EPOCHS", 80),
        "frames_per_video": env_int("FRAMES_PER_VIDEO", 16),
    }


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S', time.gmtime())}] {msg}", flush=True)


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, path)


def read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


class Progress:
    """Writes how far one stage is, for the progress page. Each stage has its own file, so nothing is overwritten."""

    def __init__(self, stage: str, total: int = 0, note: str = "", **extra: Any) -> None:
        self.path = STATUS / f"{stage}.json"
        self.data: Dict[str, Any] = {"state": "running", "started": time.time(), "done": 0, "total": total, "note": note, **extra}
        self.first: Optional[tuple] = None  # (time, done) when the work itself began, without the model download
        self.last_write = 0.0
        self.write()

    def write(self) -> None:
        self.data["updated"] = self.last_write = time.time()
        write_json(self.path, self.data)

    def update(self, done: Optional[int] = None, force: bool = False, **extra: Any) -> None:
        self.data.update(extra)
        if done is not None:
            now = time.time()
            if self.first is None:
                self.first = (now, done)
            self.data["done"] = done
            t0, d0 = self.first
            if "eta_s" not in extra and done > d0 and now > t0 + 3:
                self.data["eta_s"] = (now - t0) / (done - d0) * max(0, self.data["total"] - done)
        if force or time.time() - self.last_write > 1.0:
            self.write()

    def finish(self, **extra: Any) -> None:
        self.data.update(extra, state="done", finished=time.time(), eta_s=0)
        self.write()


def fp16() -> Dict[str, Any]:
    """The option for half precision on a GPU. Its name changed between Ultralytics versions."""
    import torch
    from ultralytics.cfg import DEFAULT_CFG_DICT

    if not torch.cuda.is_available():
        return {}
    return {"quantize": 16} if "quantize" in DEFAULT_CFG_DICT else {"half": True}


def iou_matrix(a: Any, b: Any) -> tuple:
    """IoU of every box in a with every box in b, and the share of the smaller box that overlaps."""
    import numpy as np

    a, b = np.asarray(a, float).reshape(-1, 4), np.asarray(b, float).reshape(-1, 4)
    lt, rb = np.maximum(a[:, None, :2], b[None, :, :2]), np.minimum(a[:, None, 2:], b[None, :, 2:])
    inter = np.prod(np.clip(rb - lt, 0, None), axis=2)
    area_a, area_b = np.prod(a[:, 2:] - a[:, :2], axis=1), np.prod(b[:, 2:] - b[:, :2], axis=1)
    union = area_a[:, None] + area_b[None] - inter
    return inter / np.maximum(union, 1e-9), inter / np.maximum(np.minimum(area_a[:, None], area_b[None]), 1e-9)
