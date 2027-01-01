"""Tests of the training code that need no GPU, no network and no downloaded model."""

from __future__ import annotations

import ast
import json
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from training import common, deploy, evaluate_model, extract_frames, label_frames, monitor, train_model  # noqa: E402

CAR, VAN, BUS, FREIGHT, BIKE, TUK = range(6)


def test_counter_understands_the_class_names():
    tree = ast.parse((REPO / "backend" / "vision.py").read_text(encoding="utf-8"))
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "match_category")
    scope = {"Optional": __import__("typing").Optional}
    exec(compile(ast.Module([fn], []), "vision", "exec"), scope)
    assert [scope["match_category"](c) for c in common.CLASSES] == common.CLASSES


def test_survey_rules_for_types():
    rules = {text: cls for text, cls in common.KINDS}
    find = lambda word: {cls for text, cls in rules.items() if word in text}
    assert find("Pajero") == find("Hilux") == find("HiAce") == {"Van"}
    assert find("Tata Ace") == find("tipper") == {"Freight"}


def car_kinds(**p):
    """Answer of the second question: probability by a word of the kind, the rest goes to "something else"."""
    out = np.array([next((v for w, v in p.items() if w in text.replace(" ", "")), 0.0) for text, _ in common.CAR_KINDS])
    out[-1] = 1 - out[:-1].sum()
    return out


def test_second_answer_corrects_vans_and_never_turns_a_car_into_a_van():
    def label(probs, cls="Van", kind=3, sources=2, **more):
        return label_frames.car_or_van({"box": [0, 0, 9, 9], "cls": cls, "kind": kind, **more}, probs, sources)["cls"]

    assert label(car_kinds(WagonR=0.9)) == label(car_kinds(Roomy=0.9), car_kind=1) == "Car"
    assert label(car_kinds(Roomy=0.9), car_kind=5) == "?"  # the two answers disagree: small van or box-shaped car
    assert label(car_kinds(HiAce=0.9)) == label(car_kinds(Hilux=0.9), kind=2) == label(car_kinds(Pajero=0.9), kind=1) == "Van"
    assert label(car_kinds(Vezel=0.9), kind=1) == "?" and label(car_kinds(Lorry=0.9)) == "?"
    assert label(car_kinds(Coaster=0.9)) == "Bus"
    assert label(car_kinds()) == "Van" and label(car_kinds(), kind=1) == "?" and label(car_kinds(), "Car", 0) == "Car"  # hidden
    assert label(car_kinds(Pajero=0.9), "Car", 0) == "Car"
    assert label(car_kinds(WagonR=0.9), "?") == "Car" and label(car_kinds(WagonR=0.9), "?", sources=1) == "?"


def test_second_look_changes_only_cars_and_vans(tmp_path, monkeypatch):
    for name in ("FRAMES", "DETS", "LABELS", "RESULT", "SAMPLES"):
        (tmp_path / name).mkdir()
        monkeypatch.setattr(label_frames, name, tmp_path / name)
    monkeypatch.setattr(common, "STATUS", tmp_path)
    label_frames.cv2.imwrite(str(tmp_path / "FRAMES" / "a.jpg"), np.zeros((400, 600, 3), np.uint8))
    boxes = [{"box": [10, 10, 210, 210], "cls": c, "p": 0.9, "kind": k} for c, k in (("Van", 3), ("Bus", 4), ("Car", 0), ("?", 6))]
    common.write_json(tmp_path / "LABELS" / "a.jpg.json", boxes)
    common.write_json(tmp_path / "DETS" / "a.jpg.json", [{"box": b["box"], "sources": 2} for b in boxes])
    asked = []

    class Chooser:
        name = "test"

        def __init__(self, used):
            assert used is common.CAR_KINDS

        def __call__(self, crops):
            asked.extend(crops)
            return np.stack([car_kinds(WagonR=0.95)] * len(crops))

    monkeypatch.setattr(label_frames, "TypeChooser", Chooser)
    for _ in range(2):  # the second run has nothing left to ask
        label_frames.refine([{"file": "a.jpg", "split": "train"}], 8)
    assert [b["cls"] for b in common.read_json(tmp_path / "LABELS" / "a.jpg.json")] == ["Car", "Bus", "Car", "?"]
    assert len(asked) == 2 and (tmp_path / "SAMPLES" / "check_Van_to_Car.jpg").is_file()


def test_plan_keeps_whole_videos_apart():
    plan = extract_frames.plan_videos(16)
    assert len({v["name"] for v in plan}) == len(plan) > 150
    for view in {v["view"] for v in plan}:
        splits = [v["split"] for v in plan if v["view"] == view]
        assert (splits.count("test"), splits.count("val")) == (2, 1) and splits.count("train") >= 7
    assert plan == extract_frames.plan_videos(16)
    assert all(0 < t < 1 and v["at"] == sorted(v["at"]) for v in plan for t in v["at"])
    files = [extract_frames.frame_file(v, i) for v in plan for i in range(len(v["at"]))]
    assert len(set(files)) == len(files)


def test_frames_are_saved_from_a_downloaded_video(tmp_path, monkeypatch):
    import cv2

    monkeypatch.setattr(extract_frames, "FRAMES", tmp_path)
    source = str(tmp_path / "cam.mp4")
    out = cv2.VideoWriter(source, cv2.VideoWriter_fourcc(*"mp4v"), 5, (320, 180))
    for k in range(100):
        out.write(np.full((180, 320, 3), 2 * k, np.uint8))
    out.release()
    video = {"name": "cam.mp4", "at": [0.1, 0.5, 0.9]}
    assert extract_frames.save_frames(source, video, [0, 1, 2]) == []
    shades = [cv2.imread(str(tmp_path / extract_frames.frame_file(video, i))).mean() for i in range(3)]
    assert shades[0] < shades[1] < shades[2]


def det(box, score, cls, src):
    return {"box": box, "score": score, "cls": cls, "src": src}


def test_two_detectors_on_one_vehicle_give_one_object():
    objects = label_frames.merge_detections(
        [det([100, 100, 200, 180], 0.8, "Car", "text"), det([104, 98, 203, 182], 0.7, "Car", "coco"), det([500, 100, 560, 190], 0.3, "Three-wheel", "text"),
         det([900, 900, 905, 905], 0.9, "Car", "text")], (1080, 1920))
    assert sorted(o["sources"] for o in objects) == [1, 2]


def test_box_around_a_row_of_vehicles_is_dropped():
    row = [det([100 + 110 * k, 100, 200 + 110 * k, 180], 0.7, "Car", "text") for k in range(4)]
    objects = label_frames.merge_detections(row + [det([95, 95, 535, 185], 0.5, "Car", "text")], (1080, 1920))
    assert len(objects) == 4


def kinds(**share):
    p = np.full(len(common.KINDS), 0.001)
    for word, v in share.items():
        p[next(k for k, (text, _) in enumerate(common.KINDS) if word in text)] = v
    return p / p.sum()


def test_type_follows_the_survey_rules():
    obj = {"box": [0, 0, 100, 100], "score": 0.7, "sources": 2, "votes": {"text:Freight": 0.6, "coco:Freight": 0.6}}
    assert label_frames.decide(obj, kinds(Hilux=0.95))["cls"] == "Van"
    assert label_frames.decide(obj, kinds(tipper=0.95))["cls"] == "Freight"
    assert label_frames.decide(obj, kinds(hatchback=0.4, HiAce=0.4))["cls"] == "?"
    assert label_frames.decide({**obj, "score": 0.25, "sources": 1}, kinds(building=0.97))["cls"] is None
    assert label_frames.decide({**obj, "score": 0.25, "sources": 1}, kinds(Hilux=0.7, building=0.3))["cls"] == "?"


def test_batches_get_smaller_when_the_memory_is_full():
    sizes = []

    def work(part):
        sizes.append(len(part))
        if len(part) > 2:
            raise RuntimeError("CUDA out of memory. Tried to allocate 6 GiB")
        return [x * 10 for x in part]

    batches = label_frames.Batches(8)
    assert list(batches.run(work, list(range(5)))) == [0, 10, 20, 30, 40]
    assert sizes == [5, 4, 2, 2, 1] or sizes == [5, 5, 2, 2, 1]
    assert batches.size == 2
    with pytest.raises(RuntimeError, match="other"):
        list(batches.run(lambda part: (_ for _ in ()).throw(RuntimeError("other problem")), [1]))


def test_crop_has_a_fixed_size():
    image = np.zeros((1080, 1920, 3), np.uint8)
    for box in ([0, 0, 30, 20], [1900, 1000, 1920, 1080], [0, 0, 1920, 1080]):
        assert label_frames.crop_square(image, box).shape == (label_frames.CROP, label_frames.CROP, 3)


def test_yolo_lines_and_doubtful_objects():
    labels = [{"box": [0, 0, 192, 108], "cls": "Van"}, {"box": [960, 540, 1060, 640], "cls": "?"}, {"box": [10, 10, 100, 100], "cls": "?"}, {"box": [1, 1, 50, 50], "cls": None}]
    assert train_model.yolo_lines(labels, (1080, 1920)) == ["1 0.050000 0.050000 0.100000 0.100000"]
    image = np.zeros((1080, 1920, 3), np.uint8)
    assert train_model.paint_doubtful(image, labels)
    assert image[600, 1000, 0] == 114 and image[50, 50, 0] == 0  # the second doubtful one lies on a labelled van


def test_rare_vehicles_are_repeated():
    rep = train_model.repeats([["Three-wheel"]] * 95 + [["Three-wheel", "Bus"]] * 4 + [[]])
    assert rep[0] == 1 and rep[95] == 3 and rep[-1] == 1


def truth(box, cls):
    return {"box": box, "cls": cls}


def test_score_counts_found_types_and_false_alarms():
    frame = {"truth": [truth([0, 0, 100, 100], "Car"), truth([200, 0, 300, 100], "Van"), truth([400, 0, 500, 100], "Bus"), truth([600, 0, 700, 100], "?"), truth([800, 0, 808, 8], "Car")],
             "pred": [[0, 0, 100, 100, 0.9, CAR], [200, 0, 300, 100, 0.8, FREIGHT], [600, 0, 700, 100, 0.9, CAR], [800, 0, 808, 8, 0.9, CAR], [1000, 0, 1100, 100, 0.9, TUK]]}
    s = evaluate_model.score([frame], 0.28)
    assert (s["vehicles"], s["found"], s["right_type"], s["false_alarms"]) == (3, 0.6667, 0.5, 1)
    assert s["classes"]["Car"]["ap50"] == 1.0 and s["classes"]["Van"]["ap50"] == 0.0


def test_small_vehicles_are_neither_right_nor_wrong():
    frame = {"truth": [truth([0, 0, 42, 42], "Car"), truth([200, 0, 230, 30], "Van")],
             "pred": [[1, 1, 40, 40, 0.9, CAR], [200, 0, 230, 30, 0.9, CAR], [400, 0, 430, 30, 0.9, BIKE]]}
    s = evaluate_model.score([frame], 0.28)
    assert (s["vehicles"], s["found"], s["right_type"], s["false_alarms"]) == (1, 1.0, 1.0, 0)


def test_reviewed_labels_can_be_used():
    reviewed = json.loads(common.REVIEWED_LABELS.read_text(encoding="utf-8"))
    planned = {extract_frames.frame_file(v, i): v["split"] for v in extract_frames.plan_videos(16) for i in range(len(v["at"]))}
    assert {planned[f] for f in reviewed} == {"test"}
    for b in (b for boxes in reviewed.values() for b in boxes):
        x1, y1, x2, y2 = b["box"]
        assert 0 <= x1 < x2 <= 1921 and 0 <= y1 < y2 <= 1081 and b["cls"] in (*common.CLASSES, "?", None)


def test_perfect_model_scores_100():
    frames = [{"truth": [truth([k * 50, 0, k * 50 + 40, 40], c) for k, c in enumerate(common.CLASSES)],
               "pred": [[k * 50, 0, k * 50 + 40, 40, 0.9, k] for k in range(6)]}] * 3
    s = evaluate_model.score(frames, 0.28)
    assert s["map50"] == s["map"] == s["found"] == s["right_type"] == 1.0
    assert evaluate_model.best_confidence(frames) == 0.6


def test_report_without_the_old_model():
    new = {**evaluate_model.score([{"truth": [truth([0, 0, 40, 40], "Car")], "pred": [[0, 0, 40, 40, 0.9, CAR]]}], 0.3), "ms": None}
    text = evaluate_model.report({"new": new, "test_frames": 1, "label_note": "", "imgsz": 960, "old_error": "no link"})
    assert "not measured" in text and "no link" in text


def test_private_link_is_not_shown():
    text = evaluate_model.without_links("Cannot open https://drive.google.com/file/d/1AbCdEfGhIjKlMnOpQrStUvWxYz012345/view (id=1AbCdEfGhIjKlMnOpQrStUvWxYz012345)")
    assert "1AbC" not in text and text.startswith("Cannot open")


def test_only_the_named_pod_is_chosen():
    pods = [{"id": "a", "name": "one"}, {"id": "b", "name": "faithful_maroon_armadillo"}]
    assert deploy.choose_pod(pods, "faithful_maroon_armadillo", "")["id"] == "b"
    assert deploy.choose_pod(pods, "x", "a")["id"] == "a"
    for bad in (("none", ""), ("", ""), ("x", "zzz")):
        with pytest.raises(RuntimeError):
            deploy.choose_pod(pods, *bad)


def test_running_training_is_kept_for_the_same_branch_and_settings():
    want = {"model": "yolo26m", "epochs": 80}
    page = lambda **run: {"run": run}
    assert deploy.follows_branch(page(branch="train/a", config=want), "train/a", want)
    assert deploy.follows_branch(page(branch="train/a", state="installing"), "train/a", want)
    assert not deploy.follows_branch(page(branch="train/b", config=want), "train/a", want)
    assert not deploy.follows_branch(page(branch="train/a", config={**want, "epochs": 5}), "train/a", want)
    assert not deploy.follows_branch(page(branch=""), "", want) and not deploy.follows_branch(None, "train/a", want)


def test_pod_settings_are_kept():
    env = {e["key"]: e["value"] for e in deploy.merged_env(["JUPYTER_PASSWORD=a=b", "X=1"], {"X": "2"})}
    assert env == {"JUPYTER_PASSWORD": "a=b", "X": "2"}
    assert deploy.start_command("o/r", "abc").count("'") == 2


@pytest.fixture()
def site(tmp_path, monkeypatch):
    for name, path in {"ROOT": tmp_path, "STATUS": tmp_path / "status", "SAMPLES": tmp_path / "samples", "RESULT": tmp_path / "result", "FRAMES": tmp_path / "frames"}.items():
        monkeypatch.setattr(monitor, name, path)
        monkeypatch.setattr(common, name, path)
    server = ThreadingHTTPServer(("127.0.0.1", 0), monitor.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield tmp_path, f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def get(url):
    with urllib.request.urlopen(url, timeout=5) as r:
        return r.read()


def test_page_shows_the_time_left(site):
    root, base = site
    assert b"Vehicle model training" in get(base + "/")
    first = json.loads(get(base + "/api/status"))
    assert first["run"]["state"] == "installing" and 3600 < first["left_s"] < 4 * 3600
    common.write_json(root / "run.json", {"state": "running", "config": {"epochs": 10}})
    p = common.Progress("frames", 100)
    p.finish(done=100)
    p = common.Progress("train", 10)
    p.update(4, force=True, eta_s=600, part=0.5)
    st = json.loads(get(base + "/api/status"))
    by = {s["key"]: s for s in st["stages"]}
    assert by["frames"]["state"] == "done" and by["train"]["done"] == 4.5 and 590 < by["train"]["eta_s"] <= 600
    assert st["left_s"] > 600


def test_page_serves_only_its_own_files(site):
    root, base = site
    (root / "secret.txt").write_text("no")
    (root / "result").mkdir()
    (root / "result" / "other.txt").write_text("no")
    for path in ("/files/other.txt", "/files/../secret.txt", "/samples/../secret.txt", "/samples/%2e%2e/secret.txt", "/secret.txt"):
        with pytest.raises(urllib.error.HTTPError) as err:
            get(base + path)
        assert err.value.code == 404


def test_labels_checked_by_eye_win(tmp_path, monkeypatch):
    for name in ("FRAMES", "LABELS", "RESULT", "SAMPLES"):
        (tmp_path / name).mkdir()
        monkeypatch.setattr(label_frames, name, tmp_path / name)
    for name in ("REVIEWED_VANS", "REVIEWED_LABELS"):
        monkeypatch.setattr(label_frames, name, tmp_path / f"{name}.json")
    frames = [{"file": f"C25_a__0{k}.jpg", "split": "train"} for k in range(2)]
    for k, f in enumerate(frames):
        label_frames.cv2.imwrite(str(tmp_path / "FRAMES" / f["file"]), np.zeros((400, 600, 3), np.uint8))
        boxes = [{"box": [10 + k, 10, 110, 110], "cls": "Van", "was": "Van", "kind": 3, "named": 14},
                 {"box": [300, 10 + 100 * k, 400, 110 + 100 * k], "cls": "Van", "was": "Van", "kind": 3, "named": 14}]
        common.write_json(tmp_path / "LABELS" / f"{f['file']}.json", boxes)
    common.write_json(tmp_path / "REVIEWED_VANS.json", {"C25_a__01.jpg": [[[11, 10, 110, 110], "Car"]]})
    label_frames.review(frames)
    read = lambda k: [b["cls"] for b in common.read_json(tmp_path / "LABELS" / f"C25_a__0{k}.jpg.json")]
    assert read(0) == ["Van", "Van"] and read(1) == ["Car", "Van"]
    shown = common.read_json(tmp_path / "RESULT" / "review.json")["vans"]
    assert [len(s["in"]) for s in shown] == [2, 1, 1]  # the standing one once
    assert (tmp_path / "SAMPLES" / "check_vans_00.jpg").is_file()
