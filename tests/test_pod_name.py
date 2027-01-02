"""The deploy script finds a pod by its ID or by the name that the RunPod page shows, and brings back what the pod was doing
and only what belongs there."""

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


OF_CARD_1 = [
    "counts_video1_from0min.csv", "counts_video1_from0min.txt", "od_counts_video1_from0min.csv", "events_video1_from0min.csv",
    "frames/frame_v1.jpg", "checkpoints/ckpt_C16_Lens1_2026-12-19_07-00_to_08-00.mp4_v1_s0.json",
]  # fmt: skip
OF_CARD_11 = [name.replace("video1_", "video11_").replace("v1.", "v11.").replace("v1_", "v11_") for name in OF_CARD_1]
SUMMARY = ["counts_all_videos.csv", "final_report.json"]
KEPT = ["workspace_state.json", "lines.json", "history/run_v1/events.csv", "history/run_v1/metadata.json"]


@pytest.mark.parametrize(
    "cards, left", [([1, 11], OF_CARD_1 + OF_CARD_11 + SUMMARY + KEPT), ([11], OF_CARD_11 + SUMMARY + KEPT), ([], KEPT)]
)
def test_counts_of_removed_cards_do_not_come_back(tmp_path, cards, left):
    for name in OF_CARD_1 + OF_CARD_11 + SUMMARY + KEPT:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("x")
    cicd.drop_files_of_removed_cards(tmp_path, cards)
    assert {p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file()} == set(left)


@pytest.mark.parametrize("ports, new", [
    ("8888/http,22/tcp", True), (["8888/http", "22/tcp"], True), ("8888/http, 8000/http", False), (["8000/http", "22/tcp"], False),
    ("", False), (None, False), ([], False), ([{"privatePort": 8000}], False),
])
def test_only_a_pod_that_never_opened_the_port_of_the_app_is_new(ports, new):
    c = cicd.RunPodClient("key")
    c.list_my_pods = lambda: [{"id": "aaa111", "ports": ports}, {"id": "bbb222", "ports": "8000/http"}]
    assert c.never_had_the_app("aaa111") == new and not c.never_had_the_app("bbb222") and not c.never_had_the_app("unknown")


class Reply:
    status_code = 200

    def __init__(self, data):
        self.content = data if isinstance(data, bytes) else json.dumps(data).encode()

    def json(self):
        return json.loads(self.content)

    def iter_content(self, chunk_size):
        return [self.content]

    def raise_for_status(self):
        return None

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


class Pod:
    """A pod with one counted card and two History runs. Its first `broken` transfers of a recording end too early."""

    def __init__(self, broken=0):
        self.broken, self.recording = broken, b"m" * 5000

    def get(self, url, headers=None, **_):
        reply = Reply({})
        if url.endswith("/api/status"):
            return Reply({"videos": [{"no": 1, "counts_in": {"Total": 7}}, {"no": 2, "counts_in": {"Total": 0}}]})
        if url.endswith("/api/history"):
            return Reply({"items": [{"id": "run1", "has_video": True}, {"id": "run2", "has_video": False}]})
        if headers:
            reply.headers = {"Content-Range": f"bytes 0-0/{len(self.recording)}"}
            return reply
        self.broken -= 1
        return Reply(self.recording[:100] if self.broken >= 0 else self.recording)


def saved_pod(folder):
    for name in ("events_video1_from0min.csv", "history/run1/metadata.json", "history/run1/events.json", "history/run2/metadata.json", "history/run2/events.json"):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text("x")
    (folder / "workspace_state.json").write_text(json.dumps({"videos": [{"no": 1}, {"no": 2}]}))
    (folder / "history/run1/video.mp4").write_bytes(b"m" * 100)  # did not arrive whole


@pytest.mark.parametrize("broken, missing", [(0, []), (2, []), (9, ["recording run1"])])
def test_a_deploy_knows_when_a_recording_is_not_saved_whole(tmp_path, monkeypatch, broken, missing):
    saved_pod(tmp_path)
    monkeypatch.setattr(cicd.requests, "get", Pod(broken).get)
    sizes = cicd.recording_sizes("http://pod")
    assert sizes == {"run1": 5000, "run2": 0}
    assert cicd.missing_in_backup("http://pod", tmp_path, sizes) == missing


@pytest.mark.parametrize("lost, missing", [
    ("events_video1_from0min.csv", ["counts of card 1"]), ("history/run2/events.json", ["History run run2"]), ("workspace_state.json", ["card 1", "card 2"]),
])
def test_a_deploy_knows_when_counts_are_not_saved(tmp_path, monkeypatch, lost, missing):
    saved_pod(tmp_path)
    (tmp_path / lost).unlink()
    monkeypatch.setattr(cicd.requests, "get", Pod().get)
    assert cicd.missing_in_backup("http://pod", tmp_path, cicd.recording_sizes("http://pod")) == missing


@pytest.mark.parametrize("new, complete", [(False, True), (False, False), (True, False)])
def test_the_pod_is_only_changed_after_a_complete_backup_or_when_it_is_new(tmp_path, monkeypatch, new, complete):
    changed = []

    class Client:
        def __init__(self, key):
            pass

        def pod_id_of(self, name):
            return "pod1"

        def never_had_the_app(self, pod_id):
            return new

        def configure_and_deploy_existing_pod(self, **_):
            changed.append(1)
            raise InterruptedError("far enough")

        def __getattr__(self, name):
            return lambda *a, **k: None

    for name, value in {"RUNPOD_API_KEY": "k", "MODEL_LINK": "m", "RUNPOD_POD_ID": "pod1", "REQUIRE_FULL_BACKUP": "true", "GITHUB_REPOSITORY": "a/b", "GITHUB_SHA": "c"}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(cicd, "RunPodClient", Client)
    monkeypatch.setattr(cicd, "backup_existing_pod_history", lambda url, folder, states: 1)
    monkeypatch.setattr(cicd, "recording_sizes", lambda url: {})
    monkeypatch.setattr(cicd, "missing_in_backup", lambda *a: [] if complete else ["recording run1"])
    with pytest.raises((InterruptedError, RuntimeError), match="far enough" if complete or new else "was not changed.*recording run1"):
        cicd.run_orchestrator(cli_mode="deploy_live")
    assert bool(changed) == (complete or new)


def test_the_second_copy_holds_what_was_counted_during_the_first(tmp_path, monkeypatch):
    """Card 1 was paused halfway, was started while the recordings were copied, and finished."""
    now = {"states": {1: "paused", 2: "running"}, "files": {"checkpoints/ckpt_a_v1_s0.json": "half", "events_video1_from0min.csv": "half", "od_counts_video1_from0min.csv": "half"}}

    def post(url, json=None, **_):
        now["states"][2] = "stopped"
        return Reply({})

    def get(url, **_):
        cards = [{"no": no, "state": state} for no, state in now["states"].items()]
        if url.endswith("/api/status"):
            return Reply({"n_running": sum(c["state"] == "running" for c in cards), "videos": cards})
        if url.endswith("download_all.zip"):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as zf:
                for name, text in {"workspace_state.json": json.dumps({"videos": cards}), **now["files"]}.items():
                    zf.writestr(name, text)
            return Reply(buf.getvalue())
        return Reply({"items": []})

    monkeypatch.setattr(cicd.requests, "get", get)
    monkeypatch.setattr(cicd.requests, "post", post)
    monkeypatch.setattr(cicd.time, "sleep", lambda s: None)
    monkeypatch.setattr(cicd, "ARTIFACTS_DIR", tmp_path / "artifacts")
    states, folder = {}, tmp_path / "backup"
    cicd.backup_existing_pod_history("http://pod", folder, states)
    (folder / "history/run1").mkdir(parents=True)
    (folder / "history/run1/video.mp4").write_bytes(b"m")
    now["states"][1], now["files"] = "done", {"events_video1_from0min.csv": "all"}
    cicd.backup_existing_pod_history("http://pod", folder, states)
    saved = json.loads((folder / "workspace_state.json").read_text(encoding="utf-8"))["videos"]
    assert [v["pre_deploy_state"] for v in saved] == ["done", "running"]
    assert (folder / "events_video1_from0min.csv").read_text() == "all" and (folder / "history/run1/video.mp4").is_file()
    assert not list(folder.glob("checkpoints/*")) and not (folder / "od_counts_video1_from0min.csv").exists()
