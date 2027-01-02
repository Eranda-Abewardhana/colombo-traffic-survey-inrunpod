"""FFmpeg NVDEC GPU video decoding, NVENC MP4 preview encoding, and HLS live streaming."""

from __future__ import annotations

import functools
import queue
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from .config import Settings
from .log_manager import LOG

CUVID = {
    "h264": "h264_cuvid",
    "hevc": "hevc_cuvid",
    "mpeg4": "mpeg4_cuvid",
    "vp8": "vp8_cuvid",
    "vp9": "vp9_cuvid",
    "av1": "av1_cuvid",
    "mjpeg": "mjpeg_cuvid",
}
FFMPEG = ["ffmpeg", "-hide_banner", "-loglevel", "error"]
# The recordings of all videos stay on the disk of the pod: at most 180 MB for an hour, so 179 hours need 32 GB
RECORDING_RATE = ["-maxrate", "400k", "-bufsize", "1600k"]
CPU_ENCODER = ["-c:v", "libx264", "-preset", "medium", "-crf", "28", "-threads", "2"]
SEGMENT_SEC = 3


def nvenc_encoder(gpu: int) -> List[str]:
    return ["-c:v", "h264_nvenc", "-gpu", str(gpu), "-preset", "p4", "-rc", "vbr", "-cq", "30", "-b:v", "0"]


def run_quiet(cmd: List[str], timeout: int = 90) -> Tuple[bool, str]:
    try:
        p = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=timeout)
        return p.returncode == 0, p.stderr.decode(errors="ignore").strip()[-300:]
    except Exception as exc:
        return False, str(exc)


def video_stream_info(path: str) -> Dict[str, str]:
    """codec_name, color_space and color_range of the video stream."""
    try:
        p = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=codec_name,color_space,color_range",
                "-of",
                "default=nw=1",
                path,
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return dict(line.split("=", 1) for line in p.stdout.split() if "=" in line)
    except Exception:
        return {}


def widen_pipe(pipe: Any) -> None:
    """Lets a whole picture wait in the pipe. With the usual 64 KB one picture takes 12 turns, and every turn waits for
    the other videos."""
    try:
        import fcntl

        fcntl.fcntl(pipe.fileno(), 1031, 1 << 20)  # 1031 = F_SETPIPE_SZ
    except (ImportError, OSError, AttributeError):
        pass


YuvFactors = Tuple[float, float, float, float, float, float]


def yuv_factors(info: Dict[str, str], gpu_decoded: bool) -> YuvFactors:
    """YUV -> RGB factors (y scale, y offset, r/v, g/u, g/v, b/u) for the stream's own colour matrix."""
    full = gpu_decoded and info.get("color_range") == "pc"  # CPU decoding always converts to limited range
    kr, kb = (0.2126, 0.0722) if info.get("color_space") == "bt709" else (0.299, 0.114)
    kg = 1 - kr - kb
    ys, cs, y0 = (1.0, 1.0, 0.0) if full else (255 / 219, 255 / 224, 16.0)
    return ys, y0, 2 * (1 - kr) * cs, 2 * (1 - kb) * kb / kg * cs, 2 * (1 - kr) * kr / kg * cs, 2 * (1 - kb) * cs


@functools.lru_cache(maxsize=1)
def _keep_all_frames() -> Tuple[str, ...]:
    """"-vsync 0" was removed in newer FFmpeg releases in favour of "-fps_mode passthrough"."""
    ok, _ = run_quiet(FFMPEG + ["-f", "lavfi", "-i", "color=s=64x64:d=0.1", "-fps_mode", "passthrough", "-f", "null", "-"])
    return ("-fps_mode", "passthrough") if ok else ("-vsync", "0")


def work_size(W: int, H: int, work_width: int) -> Tuple[int, int]:
    if not work_width or W <= work_width:
        return (W // 2) * 2, (H // 2) * 2
    return (work_width // 2) * 2, int(round(H * work_width / W / 2)) * 2


def decode_cmd(
    path: str,
    size: Tuple[int, int],
    codec: str,
    gpu: Optional[int] = None,
    start: float = 0.0,
    stride: int = 1,
    frames: Optional[int] = None,
) -> List[str]:
    """Raw NV12 frames on stdout: half the size of BGR, and no colour conversion on the CPU."""
    w, h = size
    cmd = FFMPEG + ["-nostdin"]
    filters: List[str] = []
    if stride > 1:
        filters.append(f"select=not(mod(n\\,{stride}))")
    if gpu is None:
        cmd += ["-threads", "2"]
        filters.append(f"scale={w}:{h}:flags=fast_bilinear:out_range=tv")
    else:
        cmd += ["-c:v", CUVID[codec], "-gpu", str(gpu), "-resize", f"{w}x{h}"]
    if start > 0:
        cmd += ["-ss", f"{start:.4f}"]
    cmd += ["-i", path, "-an", "-sn", *_keep_all_frames()]
    if filters:
        cmd += ["-vf", ",".join(filters)]
    if frames:
        cmd += ["-frames:v", str(frames)]
    return cmd + ["-pix_fmt", "nv12", "-f", "rawvideo", "pipe:1"]


def nv12_to_bgr(frame: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(frame, cv2.COLOR_YUV2BGR_NV12)


def nv12_crop(frame: np.ndarray, box: Tuple[float, float, float, float], pad: float = 0.08) -> np.ndarray:
    """BGR crop of one vehicle, converting only that part of the frame."""
    h, w = frame.shape[0] * 2 // 3, frame.shape[1]
    x1, y1, x2, y2 = box
    px, py = pad * (x2 - x1), pad * (y2 - y1)
    x1, y1 = int(max(0, x1 - px)) // 2 * 2, int(max(0, y1 - py)) // 2 * 2
    x2, y2 = int(min(w, x2 + px)) // 2 * 2, int(min(h, y2 + py)) // 2 * 2
    sub = np.concatenate([frame[y1:y2, x1:x2], frame[h + y1 // 2 : h + y2 // 2, x1:x2]])
    return cv2.cvtColor(np.ascontiguousarray(sub), cv2.COLOR_YUV2BGR_NV12)


def probe_gpu_video(jobs: List[Dict[str, Any]], settings: Settings, num_gpus: int) -> Dict[int, bool]:
    nvenc_ok: Dict[int, bool] = {}
    for g in range(num_gpus if settings.gpu_video else 0):
        ok, why = run_quiet(
            FFMPEG + ["-f", "lavfi", "-i", "color=s=1280x720:d=0.2", *nvenc_encoder(g), "-pix_fmt", "yuv420p", "-f", "null", "-"]
        )
        nvenc_ok[g] = ok
        LOG.info("FFMPEG", f"GPU {g} preview encoding: " + ("NVENC (GPU)" if ok else f"CPU libx264 fallback ({why})"))

    for n_job, job in enumerate(jobs):
        if job.get("deferred_download") or not job.get("path") or not Path(str(job["path"])).is_file():
            job.setdefault("codec", "h264")
            job.setdefault("gpu", None)
            continue
        info = video_stream_info(job["path"])
        job["codec"] = info.get("codec_name", "")
        size = work_size(job["width"], job["height"], settings.work_width)
        gpu: Optional[int] = None
        why = "GPU_VIDEO disabled or no GPU present"
        if settings.gpu_video and num_gpus > 0:
            g = n_job % num_gpus
            if job["codec"] not in CUVID:
                why = f"NVDEC unsupported codec '{job['codec']}'"
            else:
                ok, why = run_quiet(decode_cmd(job["path"], size, job["codec"], gpu=g, frames=3))
                gpu = g if ok else None
        job["gpu"] = gpu
        LOG.info(
            "FFMPEG",
            f"Video {job['no']}: {job['codec'] or 'unknown'} {job['width']}x{job['height']} -> {size[0]}x{size[1]}, decode on "
            + (f"GPU {gpu} (NVDEC)" if gpu is not None else f"CPU ({why})"),
        )
    return nvenc_ok


class PreviewWriter:
    """Pipes annotated BGR frames into FFmpeg (compact 960p H.264 so 78+ 1-hour History videos fit easily on disk)."""

    def __init__(self, path: str, size: Tuple[int, int], fps: float, gpu: Optional[int], nvenc_ok: Dict[int, bool]) -> None:
        enc = nvenc_encoder(gpu) if (gpu is not None and nvenc_ok.get(gpu)) else CPU_ENCODER
        scale = ["-vf", "scale=960:-2"] if size[0] > 960 else []
        self.proc = subprocess.Popen(
            FFMPEG
            + [
                "-y",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "bgr24",
                "-s",
                f"{size[0]}x{size[1]}",
                "-r",
                f"{fps:.3f}",
                "-i",
                "pipe:0",
                *scale,
                *enc,
                *RECORDING_RATE,
                "-g",
                "60",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                path,
            ],
            stdin=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        widen_pipe(self.proc.stdin)

    def write(self, img: np.ndarray) -> None:
        if self.proc.stdin:
            self.proc.stdin.write(img.data)

    def release(self) -> None:
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
        except OSError:
            pass
        self.proc.wait()


class LiveVideo:
    """Encodes annotated camera frames as short H.264 HLS segments for smooth playback in the Next.js UI."""

    def __init__(
        self,
        no: int,
        size: Tuple[int, int],
        fps: float,
        gpu: Optional[int],
        nvenc_ok: Dict[int, bool],
        settings: Settings,
    ) -> None:
        sid = f"v{no}_{time.time_ns()}"
        self.dir = settings.live_dir / sid
        self.dir.mkdir(parents=True, exist_ok=True)
        self.url = f"/live/{sid}/index.m3u8"
        w, h = size
        width = min(settings.live_width or w, w)
        if gpu is not None and nvenc_ok.get(gpu):
            enc = ["-c:v", "h264_nvenc", "-gpu", str(gpu), "-preset", "p4", "-rc", "vbr", "-bf", "0"]
        else:
            enc = ["-c:v", "libx264", "-preset", "superfast", "-threads", "1", "-bf", "0", "-sc_threshold", "0"]
            width = min(width, 960)
        scale = ["-vf", f"scale={(width // 2) * 2}:-2"] if width != w else []
        kbps = settings.live_kbps
        self.proc = subprocess.Popen(
            FFMPEG
            + [
                "-y",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "bgr24",
                "-s",
                f"{w}x{h}",
                "-r",
                f"{fps:.3f}",
                "-i",
                "pipe:0",
                *scale,
                *enc,
                "-b:v",
                f"{kbps}k",
                "-maxrate",
                f"{int(1.2 * kbps)}k",
                "-bufsize",
                f"{2 * kbps}k",
                "-g",
                str(max(1, round(fps * SEGMENT_SEC))),
                "-pix_fmt",
                "yuv420p",
                "-f",
                "hls",
                "-hls_time",
                str(SEGMENT_SEC - 0.1),
                "-hls_list_size",
                "15",
                "-hls_delete_threshold",
                "5",
                "-hls_flags",
                "delete_segments+independent_segments+temp_file",
                "-hls_segment_filename",
                str(self.dir / "seg%06d.ts"),
                str(self.dir / "index.m3u8"),
            ],
            stdin=subprocess.PIPE,
        )

    def ready(self) -> bool:
        try:
            return (self.dir / "index.m3u8").read_text(encoding="utf-8").count("#EXTINF") >= 3
        except OSError:
            return False

    def write(self, img: np.ndarray) -> None:
        if self.proc.stdin:
            self.proc.stdin.write(img.data)

    def release(self) -> None:
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def write_frames(writer: Any, q: "queue.Queue[Optional[np.ndarray]]") -> None:
    broken = False
    while (img := q.get()) is not None:
        if not broken:
            try:
                writer.write(img)
            except Exception as exc:
                broken = True
                LOG.warn("FFMPEG", f"Video writer stopped: {exc}")
    writer.release()


def reset_live_dir(live_dir: Path) -> None:
    shutil.rmtree(live_dir, ignore_errors=True)
    live_dir.mkdir(parents=True, exist_ok=True)
