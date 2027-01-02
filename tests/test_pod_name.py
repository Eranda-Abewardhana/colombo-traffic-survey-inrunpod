"""The deploy script finds a pod by its ID or by the name that the RunPod page shows, and brings back what the pod was doing."""

import importlib.util
import io
import json
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("requests")
spec = importlib.util.spec_from_file_location("runpod_cicd", Path(__file__).parents[1] / "scripts" / "runpod_cicd.py")
cicd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cicd)


def client(*pods):
    c = cicd.RunPodClient("key")
    c.list_my_pods = lambda: [{"id": i, "name": n} for i, n in pods]
    return c


def test_a_pod_by_its_name_or_id():
    c = client(("aaa111", "underground_rose_chimpanzee"), ("bbb222", "select_indigo_cockroach"))
    assert c.pod_id_of("select_indigo_cockroach") == c.pod_id_of("Select_Indigo_Cockroach") == "bbb222"
    assert c.pod_id_of("wz8nwzmdjq11ah") == "wz8nwzmdjq11ah" and c.pod_id_of("") == ""


@pytest.mark.parametrize("pods", [(), (("a", "two_same_names"), ("b", "two_same_names"))])
def test_an_unknown_name_never_ends_in_another_pod(pods):
    with pytest.raises(ValueError, match="Enter the ID"):
        client(*pods).pod_id_of("two_same_names")


class Reply:
    status_code = 200

    def __init__(self, data):
        self.content = data if isinstance(data, bytes) else json.dumps(data).encode()

    def json(self):
        return json.loads(self.content)

    def iter_content(self, chunk_size):
        return [self.content]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None


def test_videos_that_a_deploy_stops_go_on_after_it(tmp_path, monkeypatch):
    """The card list of the pod is written while the deploy stops the videos, so it does not say which ones were running."""
    states = {1: "done", 2: "running", 3: "paused", 4: "queued"}

    def cards():
        return [{"no": no, "state": state} for no, state in states.items()]

    def post(url, json=None, **_):
        assert json == {"action": "stop_all"}
        states.update({no: "stopped" for no in (2, 3, 4)})
        return Reply({"ok": True})

    def get(url, **_):
        if url.endswith("/api/status"):
            return Reply({"n_running": sum(s == "running" for s in states.values()), "videos": cards()})
        if url.endswith("download_all.zip"):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as zf:
                zf.writestr("workspace_state.json", json.dumps({"next_video_no": 5, "videos": [{**c, "counting_version": 4} for c in cards()]}))
                zf.writestr("checkpoints/ckpt_a_v2_s0.json", "{}")
            return Reply(buf.getvalue())
        return Reply({"items": []})

    monkeypatch.setattr(cicd.requests, "get", get)
    monkeypatch.setattr(cicd.requests, "post", post)
    monkeypatch.setattr(cicd.time, "sleep", lambda s: None)
    monkeypatch.setattr(cicd, "ARTIFACTS_DIR", tmp_path / "artifacts")
    cicd.backup_existing_pod_history("http://pod", tmp_path / "backup")
    saved = json.loads((tmp_path / "backup" / "workspace_state.json").read_text(encoding="utf-8"))
    assert [(v["no"], v["pre_deploy_state"], v["counting_version"]) for v in saved["videos"]] == [(1, "done", 4), (2, "running", 4), (3, "paused", 4), (4, "queued", 4)]
    assert saved["next_video_no"] == 5 and (tmp_path / "backup" / "checkpoints" / "ckpt_a_v2_s0.json").is_file()
