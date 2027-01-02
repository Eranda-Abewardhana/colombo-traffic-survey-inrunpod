"""The deploy script finds a pod by its ID or by the name that the RunPod page shows."""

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
