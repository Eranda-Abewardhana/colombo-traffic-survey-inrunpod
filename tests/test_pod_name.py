"""The deploy script finds a pod by its ID or by the name that the RunPod page shows, and brings back only what belongs there."""

import importlib.util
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
