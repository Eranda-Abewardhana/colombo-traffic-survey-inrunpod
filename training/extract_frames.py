"""Step 1: save frames from every survey video, by seeking in the Google Drive file instead of downloading it.

Whole videos are kept apart for testing, so the test hours are never seen in training.
"""

from __future__ import annotations

import os

# Read by OpenCV for links and for local files alike, so only options that both accept. The certificates of the
# system are named because OpenCV's own SSL library does not find them on Linux.
CERTIFICATES = "/etc/ssl/certs/ca-certificates.crt"
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "user_agent;Mozilla/5.0|multiple_requests;1|rw_timeout;30000000" + (
    f"|ca_file;{CERTIFICATES}" if os.path.isfile(CERTIFICATES) else "")
if os.path.isfile(CERTIFICATES):
    os.environ.setdefault("SSL_CERT_FILE", CERTIFICATES)

import concurrent.futures as cf
import random
import shutil
import threading
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List

import cv2

from backend.survey_presets import ALL_PRESET_VIDEOS

from .common import FRAMES, ROOT, Progress, config, log, read_json, write_json

FRAME_WIDTH = 1920
VAL_FRAMES, TEST_FRAMES = 10, 4
THREADS = 12


def plan_videos(frames_per_video: int) -> List[Dict[str, Any]]:
    """One entry per video: camera view, split and the moments to save. The same input always gives the same plan."""
    views = defaultdict(list)
    for v in ALL_PRESET_VIDEOS:
        views[(v["camera_id"], v["date"])].append(v)  # cameras were moved between days, so a day is its own view
    plan = []
    for (camera, date), videos in sorted(views.items()):
        videos = sorted({v["name"]: v for v in videos}.values(), key=lambda v: v["name"])
        last = len(videos) - 1
        test, val = {round(0.25 * last), round(0.85 * last)}, {round(0.55 * last)}
        for k, v in enumerate(videos):
            split = "test" if k in test else "val" if k in val else "train"
            n = {"test": TEST_FRAMES, "val": VAL_FRAMES, "train": frames_per_video}[split]
            rng = random.Random(v["name"])
            at = [round((i + rng.uniform(0.1, 0.9)) / n, 4) for i in range(n)]  # as a fraction of the video length
            plan.append({"name": v["name"], "url": v["url"], "camera": camera, "place": v["place_code"],
                         "view": f"{camera}_{date}", "split": split, "at": at})
    return plan


def frame_file(video: Dict[str, Any], i: int) -> str:
    return f"{Path(video['name']).stem}__{i:02d}.jpg"


def save_frames(source: str, video: Dict[str, Any], todo: List[int]) -> List[int]:
    """Saves the wanted frames from a file or link. Returns the ones that could not be read."""
    cap = cv2.VideoCapture(source, cv2.CAP_FFMPEG)
    failed = []
    try:
        seconds = cap.get(cv2.CAP_PROP_FRAME_COUNT) / (cap.get(cv2.CAP_PROP_FPS) or 20.0)
        if not cap.isOpened() or seconds < 10:
            return todo
        for i in todo:
            cap.set(cv2.CAP_PROP_POS_MSEC, video["at"][i] * (seconds - 4) * 1000)
            ok, frame = cap.read()
            if not ok or frame is None:
                failed.append(i)
                continue
            h, w = frame.shape[:2]
            if w > FRAME_WIDTH:
                frame = cv2.resize(frame, (FRAME_WIDTH, round(h * FRAME_WIDTH / w)), interpolation=cv2.INTER_AREA)
            part = FRAMES / f"part_{frame_file(video, i)}"
            cv2.imwrite(str(part), frame, [cv2.IMWRITE_JPEG_QUALITY, 92])
            os.replace(part, FRAMES / frame_file(video, i))
    finally:
        cap.release()
    return failed


_download_slots = threading.Semaphore(4)
_streaming = {"failed": 0, "worked": 0}  # from some data centres Google Drive only allows downloads


def save_frames_after_download(video: Dict[str, Any], todo: List[int]) -> List[int]:
    """Plan B when Google Drive refuses to stream: download the video with the project's downloader, then delete it."""
    from backend.config import Settings
    from backend.downloader import VideoDownloader

    folder = ROOT / "video_downloads" / Path(video["name"]).stem
    with _download_slots:
        try:
            folder.mkdir(parents=True, exist_ok=True)
            getter = VideoDownloader(Settings(work_dir=folder, video_dir=folder, model_dir=folder, live_dir=folder))
            return save_frames(getter.fetch_single_video(video["url"], name_hint=video["name"]), video, todo)
        except Exception as exc:
            log(f"  {video['name']}: download failed: {str(exc)[:160]}")
            return todo
        finally:
            shutil.rmtree(folder, ignore_errors=True)


def one_video(video: Dict[str, Any]) -> int:
    missing = lambda: [i for i in range(len(video["at"])) if not (FRAMES / frame_file(video, i)).is_file()]
    todo = missing()
    if todo:
        file_id = video["url"].split("/d/")[1].split("/")[0]
        link = f"https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t"
        left = todo
        if _streaming["worked"] or _streaming["failed"] < 8:
            left = save_frames(link, video, todo)
            _streaming["failed" if left == todo else "worked"] += 1
        if left:
            save_frames_after_download(video, left)
    return len(video["at"]) - len(missing())


def main() -> None:
    FRAMES.mkdir(parents=True, exist_ok=True)
    os.environ.pop("GDRIVE_COOKIES_B64", None)  # rclone is used for the downloads
    plan = plan_videos(config()["frames_per_video"])
    total = sum(len(v["at"]) for v in plan)
    splits = Counter(v["split"] for v in plan)
    log(f"Frames: {total} from {len(plan)} videos ({splits['train']} for training, {splits['val']} for validation, {splits['test']} for the final test)")
    prog, done, short = Progress("frames", total), 0, []
    with cf.ThreadPoolExecutor(THREADS) as pool:
        jobs = {pool.submit(one_video, v): v for v in plan}
        for n, job in enumerate(cf.as_completed(jobs), 1):
            video, got = jobs[job], job.result()
            done += got
            if got < len(video["at"]):
                short.append(video["name"])
            if n % 10 == 0 or got < len(video["at"]):
                log(f"  {n}/{len(plan)} videos, {done} frames ({video['name']}: {got}/{len(video['at'])})")
            prog.update(done, note=f"{n} of {len(plan)} videos read")

    index = [{"file": frame_file(v, i), "view": v["view"], "camera": v["camera"], "place": v["place"], "split": v["split"], "video": v["name"]}
             for v in plan for i in range(len(v["at"])) if (FRAMES / frame_file(v, i)).is_file()]
    if len(index) < 0.8 * total:
        raise RuntimeError(f"Only {len(index)} of {total} frames could be read from Google Drive. Videos with missing frames: {short[:8]}")
    for split in ("train", "val", "test"):
        lost = {v["view"] for v in plan} - {f["view"] for f in index if f["split"] == split}
        if lost:
            raise RuntimeError(f"No {split} frames for these camera views: {sorted(lost)}")
    write_json(ROOT / "frames.json", index)
    prog.finish(done=len(index), note=f"{len(index)} frames from {len(plan)} videos")
    log(f"Frames ready: {len(index)}. Videos with missing frames: {short or 'none'}")


if __name__ == "__main__":
    main()
