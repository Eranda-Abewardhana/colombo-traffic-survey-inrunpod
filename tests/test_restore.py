"""Cards of an earlier run come back after a restart of the pod, with their counts and the two lines."""

import json

import pytest

pytest.importorskip("torch")
pytest.importorskip("gdown")

from backend.config import Settings  # noqa: E402
from backend.counting import COUNTING_VERSION  # noqa: E402
from backend.engine import PipelineHub  # noqa: E402
from backend.survey_presets import DATASET_SHARDS  # noqa: E402


def card(no, hour, state, pct):
    return {
        "no": no, "name": f"C25_Lens2_2026-12-19_{hour:02d}-00_to_{hour + 1:02d}-00.mp4", "state": state, "pct": pct, "count_mode": "both",
        "place_code": "S4", "line": [[0.04, 0.575], [0.955, 0.575]], "inbound": "down", "line_source": "S4 / C25_Lens2 Calibrated",
        "duration_s": 3600, "fps": 20.0,
    }


def test_finished_and_half_counted_cards_survive_a_restart(tmp_path):
    settings = Settings(work_dir=tmp_path / "out", model_dir=tmp_path / "m" / "models", video_dir=tmp_path / "videos", live_dir=tmp_path / "live")
    settings.work_dir.mkdir()
    cards = [card(1, 9, "done", 100.0), card(2, 10, "paused", 40.0), card(3, 11, "waiting", 0.0)]
    (settings.work_dir / "workspace_state.json").write_text(json.dumps({"videos": cards}), encoding="utf-8")
    head = "name,camera_id,place_code,place_name,date,playback_s,time_s,clock,dir_key,direction,category,co2_kg,track_id,model_category,freight_prob\n"
    for no in (1, 2):
        row = f"v,C25,S4,x,2026-12-19,5.0,5.0,09:00:05,in,INBOUND,Car,0.1,{no},Car,\n"
        (settings.work_dir / f"events_video{no}_from0min.csv").write_text(head + row, encoding="utf-8")
    hub = PipelineHub(settings)
    assert hub.restore_workspace_from_disk() == 3
    got = {s.job["no"]: s for s in hub.streams}
    assert [got[n].state for n in (1, 2, 3)] == ["done", "paused", "waiting"]
    assert [len(got[n].rows) for n in (1, 2, 3)] == [1, 1, 0]
    assert all(s.job["lines"] for s in hub.streams)
    assert got[1].counting_version < COUNTING_VERSION  # counted by the earlier method, so never mixed with new counts


def test_two_cards_of_one_video_keep_their_own_counts(tmp_path):
    settings = Settings(work_dir=tmp_path / "out", model_dir=tmp_path / "m" / "models", video_dir=tmp_path / "videos", live_dir=tmp_path / "live")
    settings.work_dir.mkdir()
    state = settings.work_dir / "workspace_state.json"
    state.write_text(json.dumps({"videos": [card(7, 13, "paused", 20.0), card(103, 13, "done", 100.0)]}), encoding="utf-8")
    head = "name,dir_key,direction,category,playback_s,time_s,co2_kg,track_id\n"
    for no, n in ((7, 1), (103, 5)):
        rows = "".join(f"v,in,INBOUND,Car,{k}.0,{k}.0,0.1,{k}\n" for k in range(1, n + 1))
        (settings.work_dir / f"events_video{no}_from0min.csv").write_text(head + rows, encoding="utf-8")
    for _ in range(2):  # the first restart writes the partial count of card 7 to disk, the second one reads it
        hub = PipelineHub(settings)
        hub.restore_workspace_from_disk()
        assert {s.job["no"]: len(s.rows) for s in hub.streams} == {7: 1, 103: 5}


def test_a_deploy_does_not_start_videos_that_were_paused_before_they_began(tmp_path):
    settings = Settings(work_dir=tmp_path / "out", model_dir=tmp_path / "m" / "models", video_dir=tmp_path / "videos", live_dir=tmp_path / "live")
    settings.work_dir.mkdir()
    names = [v["name"] for v in DATASET_SHARDS["s4_s5_j2_j5"]]
    was = {1: ("paused", 0.0), 2: ("paused", 30.0), 3: ("waiting", 0.0), 4: ("running", 0.0), 5: ("queued", 0.0)}
    cards = [{**card(no, 9, *was.get(no, ("paused", 0.0))), "name": name, "line": None} for no, name in enumerate(names, 1)]
    (settings.work_dir / "workspace_state.json").write_text(json.dumps({"videos": cards}), encoding="utf-8")
    hub = PipelineHub(settings)
    hub.restore_workspace_from_disk()
    answer = hub.seed_dataset_if_empty("s4_s5_j2_j5", auto_start=True)
    assert (answer["count"], answer["requeued"]) == (0, 1)
    assert [s.state for s in hub.streams] == ["paused", "paused", "queued", "queued", "queued"] + ["paused"] * (len(names) - 5)
