"""The recordings of a long list of videos must not fill the disk of the pod: the next videos could not be downloaded."""

import inspect

import pytest

pytest.importorskip("cv2")
pytest.importorskip("torch")

from backend import engine, video_io  # noqa: E402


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
    assert 179 * 3600 * kbit_s / 8 / 1e6 < 35  # GB for the 179 hours of S4, S5, J1, J2, J5 and J12; the pod has 60 GB


def test_recording_stops_before_the_downloads_do():
    source = inspect.getsource(engine.PipelineHub._rolling_prefetch_loop)
    assert "free_gb >= 6.0" in source and engine.RECORDING_MIN_FREE_GB > 6.0
