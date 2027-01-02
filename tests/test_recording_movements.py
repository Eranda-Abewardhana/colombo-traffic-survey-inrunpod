"""The recording of a junction video can show the movement counts of any moment."""

import json

import pytest

pytest.importorskip("cv2")

from backend.history import HistoryStore  # noqa: E402


def test_events_of_a_junction_tell_their_movement(tmp_path):
    store = HistoryStore.__new__(HistoryStore)
    folder = tmp_path / "run1"
    folder.mkdir()
    store._safe_dir = lambda history_id: folder
    events = [{"p_s": 1.0, "t_s": 1.0, "dir": "internal", "cat": "Car", "tid": 7}, {"p_s": 2.35, "t_s": 2.35, "dir": "internal", "cat": "Bus", "tid": 9}]
    (folder / "metadata.json").write_text("{}", encoding="utf-8")
    (folder / "events.json").write_text(json.dumps(events), encoding="utf-8")
    assert store.get_entry("run1")["events"] == events  # a corridor video has no movements
    (folder / "od_counts.csv").write_text("time_s,movement_id,track_id\n2.35,M5,9\n1.0,M2,7\n", encoding="utf-8")
    assert [e["mv"] for e in store.get_entry("run1")["events"]] == ["M2", "M5"]
