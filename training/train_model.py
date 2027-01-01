"""Step 4: train YOLO26 on the labelled frames. Continues from the last finished epoch after a restart."""

from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

import cv2
import numpy as np

from .common import CLASSES, DATASET, FRAMES, LABELS, RESULT, ROOT, RUNS, SAMPLES, Progress, config, iou_matrix, log, read_json, write_json

MAX_REPEAT = 4


def yolo_lines(labels: List[Dict[str, Any]], size: tuple) -> List[str]:
    h, w = size
    lines = []
    for b in labels:
        if b["cls"] in CLASSES:
            x1, y1, x2, y2 = b["box"]
            lines.append(f"{CLASSES.index(b['cls'])} {(x1 + x2) / 2 / w:.6f} {(y1 + y2) / 2 / h:.6f} {(x2 - x1) / w:.6f} {(y2 - y1) / h:.6f}")
    return lines


def paint_doubtful(image: np.ndarray, labels: List[Dict[str, Any]]) -> bool:
    """Greys out doubtful objects, except where a labelled vehicle would be covered."""
    sure = [b["box"] for b in labels if b["cls"] in CLASSES]
    painted = False
    for b in labels:
        if b["cls"] != "?":
            continue
        if sure and iou_matrix([b["box"]], sure)[1].max() > 0.3:
            continue
        x1, y1, x2, y2 = (max(0, int(v)) for v in b["box"])
        image[y1:y2, x1:x2] = 114
        painted = True
    return painted


def repeats(frames: List[List[str]], target: float = 0.35) -> List[int]:
    """How often each training frame is listed, so that buses, vans and lorries are seen about as often as the rest."""
    share = Counter(c for f in frames for c in set(f))
    need = {c: max(1.0, math.sqrt(target * len(frames) / n)) for c, n in share.items()}
    return [min(MAX_REPEAT, round(max([need[c] for c in f], default=1.0))) for f in frames]


def build_dataset() -> str:
    """Writes the dataset in YOLO format. Returns a short code that changes when the labels change."""
    frames = read_json(ROOT / "frames.json")
    code = hashlib.md5()
    shutil.rmtree(DATASET, ignore_errors=True)
    lists: Dict[str, List[str]] = {"train": [], "val": []}
    present: List[List[str]] = []
    for f in frames:
        if f["split"] == "test":
            continue
        labels = read_json(LABELS / f"{f['file']}.json")
        code.update(json.dumps([f["file"], labels]).encode())
        img, txt = (DATASET / kind / f["split"] / f["file"] for kind in ("images", "labels"))
        for p in (img, txt):
            p.parent.mkdir(parents=True, exist_ok=True)
        image = cv2.imread(str(FRAMES / f["file"]))
        if f["split"] == "train" and paint_doubtful(image, labels):
            cv2.imwrite(str(img), image, [cv2.IMWRITE_JPEG_QUALITY, 92])
        else:
            shutil.copyfile(FRAMES / f["file"], img)
        txt.with_suffix(".txt").write_text("\n".join(yolo_lines(labels, image.shape[:2])), encoding="utf-8")
        lists[f["split"]].append(img.as_posix())
        if f["split"] == "train":
            present.append([b["cls"] for b in labels if b["cls"] in CLASSES])
    rep = repeats(present)
    train = [p for p, r in zip(lists["train"], rep) for _ in range(r)]
    (DATASET / "train.txt").write_text("\n".join(train), encoding="utf-8")
    (DATASET / "val.txt").write_text("\n".join(lists["val"]), encoding="utf-8")
    names = "\n".join(f"  {k}: {c}" for k, c in enumerate(CLASSES))
    (DATASET / "data.yaml").write_text(f"path: {DATASET.as_posix()}\ntrain: train.txt\nval: val.txt\nnames:\n{names}\n", encoding="utf-8")
    log(f"Dataset: {len(lists['train'])} training frames (listed {len(train)} times with repeats), {len(lists['val'])} validation frames")
    return code.hexdigest()[:8]


def main() -> None:
    import torch
    from ultralytics import YOLO

    cfg = config()
    prog = Progress("train", cfg["epochs"], note="Preparing the dataset")
    run = f"{cfg['model']}_{cfg['imgsz']}_e{cfg['epochs']}_{build_dataset()}"
    folder = RUNS / run
    final = RESULT / "model.pt"
    done = read_json(folder / "finished.json")
    history: List[Dict[str, Any]] = read_json(folder / "history.json", [])
    if not done:
        last = folder / "weights" / "last.pt"
        resume = last.is_file() and bool(history)
        history = history if resume else []
        gpu = torch.cuda.is_available()
        memory = torch.cuda.get_device_properties(0).total_memory / 1e9 if gpu else 0
        batch = max(4, 4 * int(min(8, memory / 6 * (960 / cfg["imgsz"]) ** 2 * (1 if cfg["model"][-1] in "ml" else 2)))) if gpu else 4
        model = YOLO(str(last) if resume else f"{cfg['model']}.pt")
        timing = {"epoch": time.time(), "lengths": [], "sent": 0.0}

        def eta(trainer: Any, part: float) -> float:
            lengths = timing["lengths"][-5:]
            spent = time.time() - timing["epoch"]
            one = sum(lengths) / len(lengths) if lengths else spent / max(part, 0.02)
            return max(0.0, one * (trainer.epochs - trainer.epoch) - min(spent, one))

        def epoch_start(trainer: Any) -> None:
            timing.update(epoch=time.time(), batch=0)

        def batch_end(trainer: Any) -> None:
            timing["batch"] += 1
            if time.time() - timing["sent"] > 3:
                timing["sent"] = time.time()
                part = timing["batch"] / max(1, len(trainer.train_loader))
                prog.update(trainer.epoch, eta_s=eta(trainer, part), part=round(part, 3), note=f"Epoch {trainer.epoch + 1} of {trainer.epochs}")

        def epoch_end(trainer: Any) -> None:
            m = {k: float(v) for k, v in trainer.metrics.items()}
            if "val/cls_loss" not in m:  # the final check of the best weights is not an epoch
                return
            losses = {k: float(v) for k, v in trainer.label_loss_items(trainer.tloss, prefix="train").items()}
            timing["lengths"].append(time.time() - timing["epoch"])
            row = {"epoch": trainer.epoch + 1, "seconds": round(timing["lengths"][-1], 1),
                   "map50": m.get("metrics/mAP50(B)"), "map": m.get("metrics/mAP50-95(B)"),
                   "precision": m.get("metrics/precision(B)"), "recall": m.get("metrics/recall(B)"),
                   "train_loss": losses.get("train/cls_loss"), "val_loss": m.get("val/cls_loss")}
            history.append({k: round(v, 5) if isinstance(v, float) else v for k, v in row.items()})
            write_json(folder / "history.json", history)
            timing["epoch"] = time.time()
            prog.update(trainer.epoch + 1, force=True, part=0, eta_s=timing["lengths"][-1] * (trainer.epochs - trainer.epoch - 1), history=history)
            log(f"  epoch {row['epoch']}/{trainer.epochs}: mAP50 {row['map50']:.3f}, mAP50-95 {row['map']:.3f} ({row['seconds']:.0f} s)")

        for event, fn in (("on_train_epoch_start", epoch_start), ("on_train_batch_end", batch_end), ("on_fit_epoch_end", epoch_end)):
            model.add_callback(event, fn)
        prog.update(len(history), force=True, history=history, note="Starting", run=run)
        log(f"Training {run}: batch {batch}" + (f", continuing after epoch {len(history)}" if resume else ""))
        if resume:
            model.train(resume=True)
        else:
            model.train(data=str(DATASET / "data.yaml"), epochs=cfg["epochs"], imgsz=cfg["imgsz"], batch=batch, device=0 if gpu else "cpu",
                        project=str(RUNS), name=run, exist_ok=True, patience=25, cos_lr=True, close_mosaic=10, seed=7, plots=True,
                        workers=env_workers(), verbose=False, amp=gpu)
        done = {"best": str(folder / "weights" / "best.pt"), "epochs": len(history), "batch": batch}
        write_json(folder / "finished.json", done)
    RESULT.mkdir(parents=True, exist_ok=True)
    previous = ROOT / "previous.pt"
    if final.is_file() and not previous.is_file() and read_json(RESULT / "model.json", {}).get("run") != run:
        shutil.copyfile(final, previous)  # the model in use now: the new one is compared with it
    shutil.copyfile(done["best"], final)
    write_json(RESULT / "model.json", {**cfg, "run": run, "classes": CLASSES, "epochs_done": done["epochs"]})
    SAMPLES.mkdir(parents=True, exist_ok=True)
    for name in ("val_batch0_pred.jpg", "val_batch1_pred.jpg"):
        if (folder / name).is_file():
            shutil.copyfile(folder / name, SAMPLES / f"training_{name}")
    best = max(history, key=lambda r: r["map"] or 0)
    prog.finish(done=done["epochs"], total=done["epochs"], part=0, history=history, run=run, note=f"Best epoch: {best['epoch']} (mAP50 {best['map50']:.3f})")
    log(f"Model ready: {final} (best epoch {best['epoch']})")


def env_workers() -> int:
    return int(os.environ.get("TRAIN_WORKERS", "") or min(8, max(1, (os.cpu_count() or 2) - 1)))


if __name__ == "__main__":
    main()
