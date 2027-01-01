"""Steps 2 and 3: label the frames. Nobody has drawn boxes on this footage, so strong models do it:

detect    two large detectors find the vehicles (LLMDet, which takes text prompts, and YOLO26x trained on COCO)
classify  a vision-language model looks at each vehicle and chooses its type by the survey's own rules (common.KINDS)

Objects that stay doubtful are painted grey in the training pictures, so they teach the model nothing wrong.
"""

from __future__ import annotations

import shutil
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List

import cv2
import numpy as np

from .common import CAR_KINDS, CLASSES, DETS, FRAMES, KINDS, LABELS, RESULT, REVIEWED_LABELS, REVIEWED_VANS, ROOT, SAMPLES, Progress, fp16, iou_matrix, log, read_json, write_json

PROMPTS = [("car", "Car"), ("van", "Van"), ("pickup truck", "Van"), ("suv", "Car"), ("bus", "Bus"), ("truck", "Freight"),
           ("motorcycle", "Motorbike"), ("auto rickshaw", "Three-wheel"), ("bicycle", None)]
COCO = {2: "Car", 3: "Motorbike", 5: "Bus", 7: "Freight"}
TEXT_DETECTORS = ["iSEE-Laboratory/llmdet_large", "IDEA-Research/grounding-dino-base"]
MIN_SIZE = 14.0  # sqrt of the box area in a 1920 px wide frame; the counter ignores anything smaller
CROP = 352
JEEP = 1  # place in common.KINDS
COLORS = {"Car": (255, 178, 56), "Van": (220, 110, 224), "Bus": (72, 72, 245), "Freight": (212, 222, 45),
          "Motorbike": (78, 220, 62), "Three-wheel": (34, 184, 255)}


class Batches:
    """Gives a function its items in batches, and halves the batch for good when the GPU memory is too small."""

    def __init__(self, size: int) -> None:
        self.size = size

    def run(self, fn: Callable[[List[Any]], List[Any]], items: List[Any]) -> Iterator[Any]:
        k = 0
        while k < len(items):
            part, full = items[k : k + self.size], False
            try:
                results = fn(part)
            except RuntimeError as exc:
                if "out of memory" not in str(exc) or self.size == 1:
                    raise
                full = True
            if full:  # outside of "except", so that the failed batch is no longer held in memory
                self.size = max(1, self.size // 2)
                log(f"  Not enough GPU memory, continuing with batches of {self.size}")
                if "torch" in sys.modules:
                    sys.modules["torch"].cuda.empty_cache()
                continue
            k += len(part)
            yield from results


# ==================== Step 2: find the vehicles ====================

def text_detections(out: Any, input_ids: Any, size: tuple, threshold: float = 0.20) -> List[List[Dict[str, Any]]]:
    """Boxes of a Grounding-DINO type model. A phrase's score is the mean over its words."""
    probs, boxes = out.logits.float().sigmoid().cpu().numpy(), out.pred_boxes.float().cpu().numpy()
    spans, span = [], []
    for k, token in enumerate(input_ids[0].tolist()):
        if token == 1012:  # "." ends a phrase
            spans.append(span)
            span = []
        elif token not in (0, 101, 102):
            span.append(k)
    assert len(spans) == len(PROMPTS), f"{len(spans)} phrases in the prompt, expected {len(PROMPTS)}"
    h, w = size
    found = []
    for p, b in zip(probs, boxes):
        scores = np.stack([p[:, s].mean(axis=1) for s in spans], axis=1)
        keep = scores.max(axis=1) >= threshold
        xy = np.concatenate([b[:, :2] - b[:, 2:] / 2, b[:, :2] + b[:, 2:] / 2], axis=1) * (w, h, w, h)
        found.append([{"box": box.round(1).tolist(), "score": round(float(s.max()), 3), "cls": PROMPTS[int(s.argmax())][1], "src": "text"}
                      for box, s in zip(xy[keep], scores[keep])])
    return found


def merge_detections(dets: List[Dict[str, Any]], size: tuple) -> List[Dict[str, Any]]:
    """One entry per object: joins boxes of the same object and keeps what each detector called it."""
    h, w = size
    dets = sorted(dets, key=lambda d: -d["score"])
    if not dets:
        return []
    boxes = np.clip(np.array([d["box"] for d in dets], float), 0, (w, h, w, h))
    iou, inside = iou_matrix(boxes, boxes)
    area = np.prod(boxes[:, 2:] - boxes[:, :2], axis=1)
    ratio = np.minimum(area[:, None], area[None]) / np.maximum(np.maximum(area[:, None], area[None]), 1e-9)
    same = (iou > 0.55) | ((inside > 0.9) & (ratio > 0.5))
    free, objects = np.ones(len(dets), bool), []
    for k in range(len(dets)):
        if not free[k]:
            continue
        group = np.flatnonzero(free & same[k])
        free[group] = False
        tight = [g for g in group if iou[k, g] > 0.7 or g == k]
        weight = np.array([dets[g]["score"] for g in tight])
        votes: Dict[str, float] = {}
        for g in group:
            d = dets[g]
            votes[f"{d['src']}:{d['cls']}"] = max(votes.get(f"{d['src']}:{d['cls']}", 0), d["score"])
        box = (boxes[tight] * weight[:, None]).sum(axis=0) / weight.sum()
        if np.sqrt(np.prod(box[2:] - box[:2])) >= MIN_SIZE:
            objects.append({"box": box.round(1).tolist(), "score": dets[k]["score"], "votes": votes,
                            "sources": len({dets[g]["src"] for g in group})})
    if len(objects) > 3:  # one box drawn around a whole row of vehicles is not a vehicle
        b = np.array([o["box"] for o in objects])
        _, inside = iou_matrix(b, b)
        area = np.prod(b[:, 2:] - b[:, :2], axis=1)
        holds = ((inside > 0.85) & (area[:, None] > 2 * area[None])).sum(axis=1)
        objects = [o for o, n in zip(objects, holds) if not (n >= 3 and o["sources"] == 1)]
    return objects


def load_text_detector() -> tuple:
    import torch
    from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

    for name in TEXT_DETECTORS:
        try:
            model = AutoModelForZeroShotObjectDetection.from_pretrained(name).eval().to("cuda" if torch.cuda.is_available() else "cpu")
            return name, AutoProcessor.from_pretrained(name), model
        except Exception as exc:
            log(f"Could not load {name}: {str(exc)[:200]}")
    raise RuntimeError("No text-prompted detector could be loaded")


def detect(batch: int = 2) -> None:
    import torch
    from ultralytics import YOLO

    DETS.mkdir(parents=True, exist_ok=True)
    frames = [f["file"] for f in read_json(ROOT / "frames.json")]
    prog = Progress("detect", len(frames), note="Loading the detectors")
    todo = [f for f in frames if not (DETS / f"{f}.json").is_file()]
    if todo:
        name, proc, model = load_text_detector()
        coco = YOLO("yolo26x.pt")
        log(f"Finding vehicles in {len(todo)} frames with {name} and YOLO26x")
        text = " ".join(f"{p}." for p, _ in PROMPTS)

        def find(part: List[str]) -> List[int]:
            images = [cv2.imread(str(FRAMES / f)) for f in part]
            size = images[0].shape[:2]
            if any(im.shape[:2] != size for im in images):
                raise ValueError(f"Frames of different sizes: {part}")
            x = proc(images=[im[:, :, ::-1].copy() for im in images], text=[text] * len(part), return_tensors="pt").to(model.device)
            with torch.inference_mode():
                found = text_detections(model(**x), x["input_ids"], size)
            counts = []
            for f, dets, r in zip(part, found, coco.predict(images, imgsz=1536, conf=0.25, classes=list(COCO), verbose=False, **fp16())):
                dets += [{"box": b, "score": s, "cls": COCO[int(c)], "src": "coco"}
                         for b, s, c in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), r.boxes.cls.tolist())]
                objects = merge_detections(dets, size)
                write_json(DETS / f"{f}.json", objects)
                counts.append(len(objects))
            return counts

        seen = 0
        for k, n in enumerate(Batches(batch).run(find, todo), 1):
            seen += n
            prog.update(len(frames) - len(todo) + k, note="Two detectors mark every vehicle")
            if k % 200 == 0:
                log(f"  {k}/{len(todo)} frames, {seen} objects")
    n = sum(len(read_json(DETS / f"{f}.json")) for f in frames)
    prog.finish(done=len(frames), objects=n, note=f"{n} possible vehicles found")
    log(f"Possible vehicles: {n}")


# ==================== Step 3: decide the type ====================

def detector_opinion(votes: Dict[str, float]) -> np.ndarray:
    """Share of each class in the detectors' votes. COCO has no three-wheeler, so the text detector counts double."""
    p = np.zeros(len(CLASSES) + 1)
    for key, score in votes.items():
        src, cls = key.split(":")
        p[CLASSES.index(cls) if cls in CLASSES else -1] += score * (2 if src == "text" else 1)
    return p / max(p.sum(), 1e-9)


def decide(obj: Dict[str, Any], kind_probs: np.ndarray) -> Dict[str, Any]:
    """Final label from the kinds' probabilities and the detectors. cls None = not a vehicle, "?" = doubtful."""
    p = np.zeros(len(CLASSES) + 1)
    for prob, (_, cls) in zip(kind_probs, KINDS):
        p[CLASSES.index(cls) if cls else -1] += prob
    sure = obj["sources"] >= 2 or obj["score"] >= 0.45
    both = 0.8 * p + 0.2 * detector_opinion(obj["votes"])
    best = int(both.argmax())
    if best == len(CLASSES):
        cls = None if p[-1] > 0.85 or not sure else "?"
    elif both[best] < 0.55 or (not sure and p[best] < 0.8):
        cls = "?"
    else:
        cls = CLASSES[best]
    return {"box": obj["box"], "cls": cls, "p": round(float(both[best]), 3), "kind": int(np.argmax(kind_probs))}


def crop_square(image: np.ndarray, box: List[float]) -> np.ndarray:
    """The vehicle with some surroundings, on a grey square of a fixed size."""
    h, w = image.shape[:2]
    x1, y1, x2, y2 = box
    m = 0.12 * max(x2 - x1, y2 - y1) + 4
    c = image[max(0, int(y1 - m)) : min(h, int(y2 + m)), max(0, int(x1 - m)) : min(w, int(x2 + m))]
    s = CROP / max(c.shape[:2])
    c = cv2.resize(c, (max(1, round(c.shape[1] * s)), max(1, round(c.shape[0] * s))), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    out = np.full((CROP, CROP, 3), 114, np.uint8)
    y, x = (CROP - c.shape[0]) // 2, (CROP - c.shape[1]) // 2
    out[y : y + c.shape[0], x : x + c.shape[1]] = c[:CROP, :CROP]
    return out


class TypeChooser:
    """Asks a vision-language model one multiple-choice question per vehicle and reads the probability of each answer."""

    def __init__(self, kinds: List[tuple] = KINDS) -> None:
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor

        gpu = torch.cuda.is_available()
        memory = torch.cuda.get_device_properties(0).total_memory / 1e9 if gpu else 0
        disk = shutil.disk_usage(Path.home()).free / 1e9
        self.name = "Qwen/Qwen3-VL-8B-Instruct" if memory > 20 and disk > 25 else "Qwen/Qwen3-VL-4B-Instruct"
        self.model = AutoModelForImageTextToText.from_pretrained(self.name, dtype=torch.bfloat16).eval().to("cuda" if gpu else "cpu")
        self.proc = AutoProcessor.from_pretrained(self.name)
        letters = [chr(65 + k) for k in range(len(kinds))]
        question = (
            "This is a street camera picture from Colombo, Sri Lanka. What is the main object in the centre of the picture?\n"
            + "\n".join(f"{a}. {text}" for a, (text, _) in zip(letters, kinds))
            + "\nAnswer with the letter only."
        )
        chat = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": question}]}]
        self.text = self.proc.apply_chat_template(chat, tokenize=False, add_generation_prompt=True)
        ids = [self.proc.tokenizer.encode(a, add_special_tokens=False) for a in letters]
        assert all(len(i) == 1 for i in ids)
        self.letter_ids = [i[0] for i in ids]

    def __call__(self, crops: List[np.ndarray]) -> np.ndarray:
        import torch
        from PIL import Image

        x = self.proc(text=[self.text] * len(crops), images=[Image.fromarray(c[:, :, ::-1]) for c in crops], return_tensors="pt", padding=True)
        with torch.inference_mode():
            logits = self.model(**x.to(self.model.device), logits_to_keep=1, use_cache=False).logits[:, -1, self.letter_ids]
        return logits.float().softmax(-1).cpu().numpy()


def draw_labels(image: np.ndarray, boxes: List[Dict[str, Any]], width: int = 1280) -> np.ndarray:
    s = width / image.shape[1]
    image = cv2.resize(image, (width, round(image.shape[0] * s)), interpolation=cv2.INTER_AREA)
    for b in boxes:
        x1, y1, x2, y2 = (round(v * s) for v in b["box"])
        color = COLORS.get(b["cls"], (150, 150, 150))
        cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)
        text = str(b["cls"])
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
        cv2.rectangle(image, (x1, max(0, y1 - th - 6)), (x1 + tw + 4, max(th + 6, y1)), color, -1)
        cv2.putText(image, text, (x1 + 2, max(th + 2, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (10, 10, 10), 1, cv2.LINE_AA)
    return image


def car_or_van(obj: Dict[str, Any], probs: np.ndarray, sources: int = 2) -> Dict[str, Any]:
    """Adds the answer to the second question to a car, a van or a doubtful vehicle, and its label after that."""
    p = {c: float(sum(q for q, (_, cls) in zip(probs, CAR_KINDS) if cls == c)) for c in ("Car", "Van", "Bus", "Freight")}
    best, was = max(p, key=p.get), obj.get("was", obj["cls"])
    new = {**obj, "was": was, "named": int(np.argmax(probs))}
    if was == "?":
        new["cls"] = best if p[best] >= 0.8 and best in ("Car", "Van") and sources >= 2 else "?"
    return settled(new)


def settled(b: Dict[str, Any]) -> Dict[str, Any]:
    """The label after all answers. The labelling model mixes up small vans with box-shaped cars and Pajeros with
    crossovers, so a van whose second answer says something else is doubtful. What was called a car at first is a car.
    "car_kind" is the answer to an earlier wording of the second question, where 1 = small box-shaped car, 3 = jeep."""
    if b.get("was") not in ("Car", "Van") or "named" not in b:
        return b
    name, kind = CAR_KINDS[b["named"]]
    box = [name.startswith(("Suzuki Wagon R", "Toyota Roomy"))] + ([b["car_kind"] == 1] if "car_kind" in b else [])
    if b["was"] == "Car":
        cls = "Car"
    elif kind == "Bus":
        cls = "Bus"
    elif b["kind"] == JEEP:
        cls = "Van" if kind == "Van" or b.get("car_kind") == 3 else "?"
    elif kind == "Freight":
        cls = "?"
    else:
        cls = "Car" if all(box) else "?" if any(box) else "Van"
    return {**b, "cls": cls}


def asks_again(obj: Dict[str, Any]) -> bool:
    cls = obj.get("was", obj["cls"])
    return cls in ("Car", "Van") or (cls == "?" and obj["kind"] in (0, 1, 2, 3))


def sheet(name: str, tiles: List[tuple], side: int = 150, columns: int = 12, most: int = 180) -> None:
    """Small pictures side by side, to check the labels by eye. tiles: (picture, text)."""
    step = max(1, len(tiles) // most)
    cells = []
    for crop, text in tiles[::step][:most]:
        cell = cv2.resize(crop, (side, side), interpolation=cv2.INTER_AREA)
        cv2.putText(cell, text, (3, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(cell, text, (3, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 255, 255), 1, cv2.LINE_AA)
        cells.append(cell)
    if cells:
        cells += [np.zeros_like(cells[0])] * (-len(cells) % columns)
        rows = [np.hstack(cells[k : k + columns]) for k in range(0, len(cells), columns)]
        cv2.imwrite(str(SAMPLES / f"{name}.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 80])


def corridor(file: str) -> bool:
    return file.startswith(("C20_", "C25_"))


def review(frames: List[Dict[str, Any]]) -> None:
    """Uses the labels that were checked by eye, and shows all vans of the corridor cameras on numbered sheets.
    A vehicle that stands in several frames of a video is shown once."""
    checked = read_json(REVIEWED_VANS, {}) or {}
    tiles: List[tuple] = []
    shown: List[Dict[str, Any]] = []
    for f in frames:
        video = f["file"].split("__")[0]
        before, image = read_json(LABELS / f"{f['file']}.json"), None
        labels = [settled(b) for b in before]
        for box, cls in checked.get(f["file"], []):
            for b in labels:
                if "was" in b and np.abs(np.subtract(b["box"], box)).max() < 1:
                    b["cls"] = cls
        if labels != before:
            write_json(LABELS / f"{f['file']}.json", labels)
        if not corridor(f["file"]):
            continue
        for b in labels:
            x1, y1, x2, y2 = b["box"]
            if b.get("was") != "Van" or np.sqrt((x2 - x1) * (y2 - y1)) < 35:
                continue
            same = next((s for s in shown if s["video"] == video and iou_matrix([b["box"]], [s["box"]])[0][0, 0] > 0.75), None)
            if same is None:
                image = cv2.imread(str(FRAMES / f["file"])) if image is None else image
                same = {"video": video, "box": b["box"], "in": []}
                shown.append(same)
                tiles.append((crop_square(image, b["box"]), str(len(shown) - 1)))
            same["in"].append([f["file"], b["box"], b["cls"], b["kind"], b.get("named")])
    for k in range(0, len(tiles), 96):
        sheet(f"check_vans_{k // 96:02d}", tiles[k : k + 96])
    tests, where = [], []
    for file, labels in (read_json(REVIEWED_LABELS, {}) or {}).items():
        for n, b in enumerate(labels):
            if b["cls"] == "Van" and (FRAMES / file).is_file():
                tests.append((crop_square(cv2.imread(str(FRAMES / file)), b["box"]), str(len(tests))))
                where.append([file, n])
    sheet("check_vans_test", tests)
    write_json(RESULT / "review.json", {"vans": shown, "test": where})
    log(f"Vans of the corridor cameras: {len(shown)} different ones. Labels checked by eye, all cameras: {len(checked)} frames")


def refine(frames: List[Dict[str, Any]], batch: int) -> None:
    """Cars and vans are looked at a second time, with the kinds that the surveyors keep apart."""
    todo = []
    for f in sorted(frames, key=lambda f: corridor(f["file"]), reverse=True):  # first, so that their labels can be checked early
        labels = read_json(LABELS / f"{f['file']}.json")
        if any(asks_again(b) and "named" not in b for b in labels):
            todo.append((f, labels))
    if not todo:
        return
    total = sum(asks_again(b) for _, labels in todo for b in labels)
    prog = Progress("classify", total, note="Cars and vans: loading the vision-language model")
    choose, batches, done = TypeChooser(CAR_KINDS), Batches(batch), 0
    log(f"Cars or vans? Asking {choose.name} again about {total} vehicles")
    tiles: Dict[str, List[tuple]] = {}
    moved: Counter = Counter()
    for n, (f, labels) in enumerate(todo):
        image, objects = cv2.imread(str(FRAMES / f["file"])), read_json(DETS / f"{f['file']}.json")
        which = [k for k, b in enumerate(labels) if asks_again(b)]
        crops = [crop_square(image, labels[k]["box"]) for k in which]
        for k, crop, probs in zip(which, crops, batches.run(lambda part: list(choose(part)), crops)):
            new = labels[k] = car_or_van(labels[k], probs, objects[k]["sources"])
            moved[f"{new['was']} -> {new['cls']}"] += 1
            x1, y1, x2, y2 = new["box"]
            group = "check_test" if f["split"] == "test" else f"check_{new['was']}_to_{new['cls']}".replace("?", "doubtful")
            if np.sqrt((x2 - x1) * (y2 - y1)) >= (40 if f["split"] == "test" else 60 if corridor(f["file"]) else 90):
                name = CAR_KINDS[new["named"]][0].split(",")[0].split(" or ")[0][:17]
                tiles.setdefault(group, []).append((crop, f"{n} {k} {new['cls']} {name}"))
        write_json(LABELS / f"{f['file']}.json", labels)
        done += len(which)
        prog.update(done, note="Cars and vans are checked a second time")
        if n % 200 == 0:
            log(f"  {n + 1}/{len(todo)} frames, {dict(moved)}")
        if corridor(f["file"]) and not (n + 1 < len(todo) and corridor(todo[n + 1][0]["file"])):
            for name, group in tiles.items():
                sheet(name.replace("check_", "check_corridor_"), group)
    log(f"Cars and vans checked: {dict(moved)}")
    for name, group in tiles.items():
        sheet(name, group, most=400 if name == "check_test" else 180)
    write_json(RESULT / "labels_moved.json", dict(moved))


def classify(batch: int = 24) -> None:
    LABELS.mkdir(parents=True, exist_ok=True)
    SAMPLES.mkdir(parents=True, exist_ok=True)
    frames = read_json(ROOT / "frames.json")
    n_objects = {f["file"]: len(read_json(DETS / f"{f['file']}.json")) for f in frames}
    total = sum(n_objects.values())
    prog = Progress("classify", total, note="Loading the vision-language model")
    todo = [f for f in frames if not (LABELS / f"{f['file']}.json").is_file()]
    done = total - sum(n_objects[f["file"]] for f in todo)
    counts: Counter = Counter()
    if todo:
        choose = TypeChooser()
        log(f"Checking the type of {total - done} objects with {choose.name}")
        batches = Batches(batch)
        for n, f in enumerate(todo):
            image, objects = cv2.imread(str(FRAMES / f["file"])), read_json(DETS / f"{f['file']}.json")
            crops = [crop_square(image, o["box"]) for o in objects]
            probs = list(batches.run(lambda part: list(choose(part)), crops))
            labels = [decide(o, p) for o, p in zip(objects, probs)]
            write_json(LABELS / f"{f['file']}.json", labels)
            counts.update(str(b["cls"]) for b in labels)
            done += len(objects)
            if n % 60 == 0 and n // 60 < 12:
                cv2.imwrite(str(SAMPLES / f"labels_{n // 60:02d}.jpg"), draw_labels(image, [b for b in labels if b["cls"]]), [cv2.IMWRITE_JPEG_QUALITY, 82])
            if n % 100 == 0:
                log(f"  {n + 1}/{len(todo)} frames, {dict(counts)}")
            prog.update(done, note="A vision-language model chooses the type of each vehicle")
        del choose, batches
    refine(frames, batch)
    review(frames)
    summary = {s: Counter() for s in ("train", "val", "test")}
    for f in frames:
        summary[f["split"]].update(b["cls"] for b in read_json(LABELS / f"{f['file']}.json") if b["cls"])
    dataset = {"frames": Counter(f["split"] for f in frames), "boxes": {s: {c: n.get(c, 0) for c in CLASSES} for s, n in summary.items()},
               "doubtful": sum(n.get("?", 0) for n in summary.values())}
    write_json(ROOT / "dataset.json", dataset)
    write_json(RESULT / "labels.json", {f["file"]: {"split": f["split"], "labels": read_json(LABELS / f"{f['file']}.json")} for f in frames})
    kept = sum(sum(v.values()) for v in dataset["boxes"].values())
    prog.finish(done=total, note=f"{kept} vehicles labelled, {dataset['doubtful']} doubtful ones left out")
    log(f"Labels ready: {dataset}")


if __name__ == "__main__":
    {"detect": detect, "classify": classify}[sys.argv[1]]()
