"""The model link may name a second model for the case that the first one cannot be reached."""

from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("gdown")

from backend import downloader  # noqa: E402
from backend.config import Settings  # noqa: E402


def test_second_link_is_used_when_the_first_one_fails(tmp_path, monkeypatch):
    asked = []

    def curl(cmd, check):
        asked.append(cmd[-1])
        if "off" in cmd[-1]:
            raise OSError("no answer")
        Path(cmd[-2]).write_bytes(b"model")

    monkeypatch.setattr(downloader, "subprocess", SimpleNamespace(run=curl))
    monkeypatch.setattr(downloader, "is_valid_pt", lambda p: Path(p).is_file())
    both = Settings(model_link="https://off.example/new.pt | https://on.example/old.pt", model_dir=tmp_path)
    assert Path(downloader.fetch_model(both)).read_bytes() == b"model"
    assert asked == ["https://off.example/new.pt", "https://on.example/old.pt"]
    first = Settings(model_link="https://on.example/new.pt | https://off.example/old.pt", model_dir=tmp_path)
    downloader.fetch_model(first)
    assert asked[2:] == ["https://on.example/new.pt"]


def test_one_bad_link_still_says_so(tmp_path, monkeypatch):
    with pytest.raises(ValueError):
        downloader.fetch_model(Settings(model_link="", model_dir=tmp_path))
