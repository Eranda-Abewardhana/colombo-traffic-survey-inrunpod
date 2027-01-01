"""Step 5: compare the current model with the new one on hours of video that were not used for training."""

from __future__ import annotations

import contextlib
import os
import re
import time
from typing import Any, Dict, List, Optional

import cv2
import numpy as np

from .common import CLASSES, FRAMES, LABELS, RESULT, REVIEWED_LABELS, ROOT, SAMPLES, Progress, config, fp16, iou_matrix, log, read_json, write_json
from .label_frames import draw_labels

LIVE_CONF = 0.28  # CONF_THRES of the counter
OLD_IMGSZ = 640
WORK_WIDTH = 960  # the counter decodes its video at this width
MIN_SIDE = 40.0  # sqrt of the box area at 1920 px; smaller vehicles cannot be checked by eye, so they are neither right nor wrong
IOU_LEVELS = np.arange(0.5, 1.0, 0.05)


def truth_of(file: str, reviewed: Dict[str, Any]) -> List[Dict[str, Any]]:
    return reviewed[file] if file in reviewed else read_json(LABELS / f"{file}.json")


def match(pred: np.ndarray, truth: np.ndarray, level: float) -> np.ndarray:
    """Index of the true box of each prediction (best score first), or -1. Every true box is used once."""
    hit = np.full(len(pred), -1)
    if len(pred) and len(truth):
        iou = iou_matrix(pred, truth)[0]
        for k in range(len(pred)):
            j = int(iou[k].argmax())
            if iou[k, j] >= level:
                hit[k] = j
                iou[:, j] = 0
    return hit


def average_precision(scores: np.ndarray, right: np.ndarray, n_truth: int) -> float:
    if not n_truth or not len(scores):
        return 0.0
    order = np.argsort(-scores, kind="stable")
    tp = np.cumsum(right[order])
    recall, precision = tp / n_truth, tp / np.arange(1, len(tp) + 1)
    precision = np.maximum.accumulate(precision[::-1])[::-1]
    at = np.linspace(0, 1, 101)
    k = np.searchsorted(recall, at, side="left")
    return float(np.where(k < len(precision), precision[np.minimum(k, len(precision) - 1)], 0).mean())


def score(frames: List[Dict[str, Any]], conf: float) -> Dict[str, Any]:
    """frames: [{pred: [[x1,y1,x2,y2,conf,class]], truth: [{box, cls}]}]. Doubtful and tiny vehicles are left out on both sides."""
    n = len(CLASSES)
    per_class: List[Dict[str, Any]] = [{"scores": [], "right": [], "truth": 0} for _ in range(n)]
    confusion = np.zeros((n + 1, n + 1), int)  # rows: true class, columns: model's class; last one = nothing
    for f in frames:
        truth = [t for t in f["truth"] if t["cls"]]
        boxes = np.array([t["box"] for t in truth], float).reshape(-1, 4)
        cls = np.array([CLASSES.index(t["cls"]) if t["cls"] in CLASSES else -1 for t in truth], int)
        small = np.sqrt(np.prod(boxes[:, 2:] - boxes[:, :2], axis=1)) < MIN_SIDE
        ignore, valid = boxes[(cls < 0) | small], (cls >= 0) & ~small
        boxes, cls = boxes[valid], cls[valid]
        p = np.asarray(f["pred"], float).reshape(-1, 6)
        p = p[np.argsort(-p[:, 4], kind="stable")]
        big = np.sqrt(np.prod(p[:, 2:4] - p[:, :2], axis=1)) >= MIN_SIDE
        if len(boxes) and len(p):
            big |= iou_matrix(p[:, :4], boxes)[0].max(axis=1) >= 0.5  # a slightly smaller box of a vehicle that counts
        on_ignored = np.zeros(len(p), bool)
        if len(ignore) and len(p):
            on_ignored = iou_matrix(p[:, :4], ignore)[0].max(axis=1) >= 0.4
            if len(boxes):
                on_ignored &= iou_matrix(p[:, :4], boxes)[0].max(axis=1) < 0.5
        p = p[big & ~on_ignored]
        for c in range(n):
            mine, real = p[p[:, 5] == c], boxes[cls == c]
            per_class[c]["truth"] += len(real)
            per_class[c]["scores"].append(mine[:, 4])
            per_class[c]["right"].append(np.stack([match(mine[:, :4], real, lv) >= 0 for lv in IOU_LEVELS], axis=1))
        live = p[p[:, 4] >= conf]
        hit = match(live[:, :4], boxes, 0.5)
        for k, j in enumerate(hit):
            confusion[cls[j] if j >= 0 else n, int(live[k, 5])] += 1
        for j in set(range(len(boxes))) - set(hit.tolist()):
            confusion[cls[j], n] += 1
    rows = {}
    for c, name in enumerate(CLASSES):
        s = np.concatenate(per_class[c]["scores"]) if frames else np.zeros(0)
        r = np.concatenate(per_class[c]["right"]) if frames else np.zeros((0, len(IOU_LEVELS)))
        ap = [average_precision(s, r[:, k], per_class[c]["truth"]) for k in range(len(IOU_LEVELS))]
        real, called, right = confusion[c].sum(), confusion[:, c].sum(), confusion[c, c]
        rows[name] = {"vehicles": int(per_class[c]["truth"]), "ap50": round(ap[0], 4), "ap": round(float(np.mean(ap)), 4),
                      "found_right": round(right / max(real, 1), 4), "precision": round(right / max(called, 1), 4), "counted": int(called)}
    shown = [r for r in rows.values() if r["vehicles"]]
    found, total = confusion[:n, :n].sum(), confusion[:n].sum()
    return {"classes": rows, "conf": conf,
            "map50": round(float(np.mean([r["ap50"] for r in shown])), 4) if shown else 0.0,
            "map": round(float(np.mean([r["ap"] for r in shown])), 4) if shown else 0.0,
            "found": round(found / max(total, 1), 4), "right_type": round(np.trace(confusion[:n, :n]) / max(found, 1), 4),
            "false_alarms": int(confusion[n, :n].sum()), "vehicles": int(total), "confusion": confusion.tolist()}


def best_confidence(frames: List[Dict[str, Any]]) -> float:
    """Confidence with the best balance of missed vehicles and false alarms. Measured on validation frames, not on the test."""
    best = (0.0, LIVE_CONF)
    for conf in np.arange(0.15, 0.61, 0.05):
        m = np.array(score(frames, float(conf))["confusion"])
        right = np.trace(m[:-1, :-1])
        best = max(best, (2 * right / max(m[:-1].sum() + m[:, :-1].sum(), 1), round(float(conf), 2)))
    return best[1]


class Detector:
    def __init__(self, path: str, imgsz: int) -> None:
        import torch
        from ultralytics import YOLO

        from backend.vision import match_category

        self.model, self.imgsz, self.gpu, self.fast = YOLO(path), imgsz, torch.cuda.is_available(), fp16()
        self.names = {int(k): str(v) for k, v in self.model.names.items()}
        self.to_class = {k: CLASSES.index(c) for k, v in self.names.items() if (c := match_category(v)) in CLASSES}

    def __call__(self, image: np.ndarray) -> List[List[float]]:
        s = WORK_WIDTH / image.shape[1]
        small = cv2.resize(image, (WORK_WIDTH, round(image.shape[0] * s)), interpolation=cv2.INTER_AREA)
        b = self.model.predict(small, imgsz=self.imgsz, conf=0.03, iou=0.6, agnostic_nms=True, verbose=False, **self.fast)[0].boxes
        return [[*(v / s for v in box), c, self.to_class[int(k)]] for box, c, k in zip(b.xyxy.tolist(), b.conf.tolist(), b.cls.tolist()) if int(k) in self.to_class]

    def ms_per_frame(self, batch: int = 32, rounds: int = 12) -> Optional[float]:
        import torch

        if not self.gpu:
            return None
        h = -(-round(self.imgsz * 9 / 16) // 32) * 32
        x = torch.rand(batch, 3, h, self.imgsz, device="cuda")
        for k in range(rounds + 3):
            if k == 3:
                torch.cuda.synchronize()
                t = time.perf_counter()
            self.model.predict(x, imgsz=self.imgsz, verbose=False, **self.fast)
        torch.cuda.synchronize()
        return round((time.perf_counter() - t) * 1000 / rounds / batch, 2)


def old_model_path() -> str:
    from pathlib import Path

    from backend.config import Settings
    from backend.downloader import fetch_model

    folder = ROOT / "old_model"
    folder.mkdir(parents=True, exist_ok=True)
    with open(os.devnull, "w") as quiet, contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):  # it prints the private link
        return fetch_model(Settings(model_link=os.environ.get("MODEL_LINK", "").strip(), model_dir=Path(folder),
                                    model_file=os.environ.get("MODEL_FILE", "").strip() or "best_yolo26n_camera.pt"))


def without_links(text: str) -> str:
    """The page and the GitHub log are public, so links and file IDs are removed from error messages."""
    return re.sub(r"https?://\S+|[\w-]{25,}", "[link]", text)


def report(result: Dict[str, Any]) -> str:
    old, new = result.get("old"), result["new"]
    pc = lambda v: f"{100 * v:.1f}%"
    lines = ["## New vehicle model compared with the current one", "",
             f"Tested on {result['test_frames']} frames with {new['vehicles']} vehicles, from hours that were not used for training. {result['label_note']}", "",
             "| | Current model | New model |", "| :--- | ---: | ---: |"]
    for key, text in (("found", "Vehicles found"), ("right_type", "Found vehicles given the right type"), ("map50", "mAP50"), ("map", "mAP50-95")):
        lines.append(f"| {text} | {pc(old[key]) if old else 'not measured'} | **{pc(new[key])}** |")
    lines.append(f"| False alarms | {old['false_alarms'] if old else 'not measured'} | {new['false_alarms']} |")
    lines.append(f"| GPU time per frame | {(old or {}).get('ms') or '-'} ms | {new.get('ms') or '-'} ms |")
    if result.get("old_same_size"):
        o = result["old_same_size"]
        lines += ["", f"For comparison: the current model with only the image size raised to {result['imgsz']} finds {pc(o['found'])}, "
                      f"gives {pc(o['right_type'])} of them the right type and has {o['false_alarms']} false alarms."]
    lines += ["", "Found with the right type, by vehicle:", "", "| Vehicle | In the test | Current model | New model | New: share of these that is correct |", "| :--- | ---: | ---: | ---: | ---: |"]
    for c in CLASSES:
        n = new["classes"][c]
        if not n["vehicles"]:
            lines.append(f"| {c} | 0 | - | - | - |")
            continue
        lines.append(f"| {c} | {n['vehicles']} | {pc(old['classes'][c]['found_right']) if old else '-'} | **{pc(n['found_right'])}** | {pc(n['precision'])} |")
    if result.get("old_error"):
        lines += ["", f"The current model could not be tested: {result['old_error']}"]
    lines += ["", f"Use the new model with `IMG_SIZE={result['imgsz']}` and `CONF_THRES={new['conf']}`."]
    return "\n".join(lines) + "\n"


def main() -> None:
    frames = read_json(ROOT / "frames.json")
    test, val = ([f for f in frames if f["split"] == s] for s in ("test", "val"))
    reviewed = {k: v for k, v in (read_json(REVIEWED_LABELS, {}) or {}).items()}
    prog = Progress("evaluate", 3 * len(test) + len(val), note="Loading both models")
    imgsz, old_error, done = config()["imgsz"], None, 0
    new = Detector(str(RESULT / "model.pt"), imgsz)
    previous = ROOT / "previous.pt"
    old_size, old_conf = (imgsz, 0.40) if previous.is_file() else (OLD_IMGSZ, LIVE_CONF)
    try:
        old: Optional[Detector] = Detector(str(previous) if previous.is_file() else old_model_path(), old_size)
        log(f"Current model's classes: {old.names}")
    except Exception as exc:
        old, old_error = None, f"{type(exc).__name__}: {without_links(str(exc))[:200]}"
        log(f"WARNING: the current model cannot be compared: {old_error}")

    def run(model: Detector, part: List[Dict[str, Any]], marks: Dict[str, Any], note: str) -> List[Dict[str, Any]]:
        nonlocal done
        out = []
        for f in part:
            out.append({**f, "pred": model(cv2.imread(str(FRAMES / f["file"]))), "truth": truth_of(f["file"], marks)})
            done += 1
            prog.update(done, note=note)
        return out

    conf = best_confidence(run(new, val, {}, "Choosing the confidence level"))
    on_test = {"new": run(new, test, reviewed, "Testing the new model")}
    results = {"new": {**score(on_test["new"], conf), "ms": new.ms_per_frame()}}
    if old:
        on_test["old"] = run(old, test, reviewed, "Testing the current model")
        results["old"] = {**score(on_test["old"], old_conf), "ms": old.ms_per_frame()}
        same_size = None
        if old_size != imgsz:
            old.imgsz = imgsz
            same_size = score(run(old, test, reviewed, "Testing the current model with larger images"), LIVE_CONF)
    n_reviewed = sum(f["file"] in reviewed for f in test)
    note = (f"The labels of {n_reviewed} of these frames were checked and corrected one by one by Claude (an AI) from the pictures; no person has confirmed them. "
            f"Vehicles smaller than {MIN_SIDE:.0f} px at 1920 px width are left out." if n_reviewed else
            "The labels of these frames were made by the labelling models and not yet checked.")
    result = {**results, "imgsz": imgsz, "test_frames": len(test), "reviewed": n_reviewed, "label_note": note, "old_error": old_error,
              "old_same_size": same_size if old else None,
              "views": {}}
    for view in sorted({f["view"] for f in test}):
        by_model = {k: score([f for f in fs if f["view"] == view], results[k]["conf"]) for k, fs in on_test.items()}
        result["views"][view] = {k: {m: r[m] for m in ("found", "right_type", "vehicles")} for k, r in by_model.items()}
    write_json(RESULT / "evaluation.json", result)
    write_json(RESULT / "test_labels.json", {f["file"]: truth_of(f["file"], reviewed) for f in test})
    (RESULT / "report.md").write_text(report(result), encoding="utf-8")
    for old_sample in SAMPLES.glob("compare_*.jpg"):
        old_sample.unlink()
    for k, f in enumerate(on_test["new"][:: max(1, len(test) // 12)]):
        image, panels = cv2.imread(str(FRAMES / f["file"])), []
        for name, title in (("old", "Current model"), ("new", "New model")):
            if name in on_test:
                pred = next(g["pred"] for g in on_test[name] if g["file"] == f["file"])
                drawn = draw_labels(image, [{"box": p[:4], "cls": CLASSES[int(p[5])]} for p in pred if p[4] >= results[name]["conf"]], 960)
                cv2.putText(drawn, title, (330, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 5, cv2.LINE_AA)
                cv2.putText(drawn, title, (330, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 214, 255), 2, cv2.LINE_AA)
                panels.append(drawn)
        cv2.imwrite(str(SAMPLES / f"compare_{k:02d}.jpg"), np.hstack(panels), [cv2.IMWRITE_JPEG_QUALITY, 82])
    log("\n" + report(result))
    prog.finish(done=done, total=done, note="Report ready")


if __name__ == "__main__":
    main()
