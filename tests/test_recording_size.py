"""The recordings of a long list of videos must not fill the disk of the pod: the next videos could not be downloaded."""

import inspect

import pytest

pytest.importorskip("cv2")
pytest.importorskip("torch")

from backend import engine, video_io  # noqa: E402
from backend.survey_presets import DATASET_SHARDS  # noqa: E402


@pytest.mark.parametrize("gpu", [None, 0])
def test_recordings_of_all_videos_fit_on_the_disk(monkeypatch, gpu):
    started = []

    class Process:
        stdin = None

        def __init__(self, cmd, **kwargs):
            started.append(cmd)

    monkeypatch.setattr(video_io.subprocess, "Popen", Process)
    monkeypatch.setattr(video_io, "widen_pipe", lambda pipe: None)
    video_io.PreviewWriter("out.mp4", (2304, 1296), 10.0, gpu, {0: True})
    cmd = started[0]
    kbit_s = int(cmd[cmd.index("-maxrate") + 1].rstrip("k"))
    assert ("h264_nvenc" in cmd) == (gpu is not None)
    hours = len(DATASET_SHARDS["s4_s5_j2_j5_c5_c9_c3_weekday"])  # one video per hour: S4, S5, J2, J5, C5, C9 and C3 are counted on one pod
    assert hours == 219 and hours * 3600 * kbit_s / 8 / 1e6 < 40  # GB; the pod has 60 GB


def test_recording_stops_before_the_downloads_do():
    source = inspect.getsource(engine.PipelineHub._rolling_prefetch_loop)
    assert "free_gb >= 6.0" in source and engine.RECORDING_MIN_FREE_GB > 6.0
