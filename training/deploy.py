"""Runs in GitHub Actions. `start` begins the training on the chosen RunPod pod and publishes the address of its page;
`follow` shows the log until the end and collects the report and the model.

Only the pod with the given name (or ID) is touched. It is never created, stopped or deleted here.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from training.common import config  # noqa: E402
from scripts.runpod_cicd import DEFAULT_PYTORCH_IMAGE, RunPodClient, append_step_summary, gh_notice, log, set_gh_output  # noqa: E402

ARTIFACTS = Path("training_artifacts")
FORWARD = ["MODEL_LINK", "MODEL_FILE", "HF_TOKEN", "RCLONE_CONF_B64", "RCLONE_REMOTE",
           "TRAIN_MODEL", "TRAIN_IMGSZ", "TRAIN_EPOCHS", "FRAMES_PER_VIDEO"]
POD_QUERY = """query Pod($id: String!) { pod(input: {podId: $id}) {
  id name desiredStatus imageName containerDiskInGb volumeInGb volumeMountPath ports env machine { gpuDisplayName } } }"""
EDIT = "mutation Edit($input: PodEditJobInput!) { podEditJob(input: $input) { id } }"


def choose_pod(pods: List[Dict[str, Any]], name: str, pod_id: str) -> Dict[str, Any]:
    hits = [p for p in pods if (p["id"] == pod_id if pod_id else str(p.get("name", "")).strip().lower() == name.strip().lower())]
    if len(hits) != 1:
        raise RuntimeError(f"Expected one pod called '{pod_id or name}', found {len(hits)}. Check the name in the RunPod console.")
    return hits[0]


def start_command(repo: str, sha: str) -> str:
    """Trains in the background and keeps the pod's usual start script, so Jupyter and SSH stay available."""
    return (
        "bash -c '"
        "mkdir -p /workspace/training; rm -rf /opt/trainer; "
        f"(git clone -q https://github.com/{repo}.git /opt/trainer && cd /opt/trainer && git checkout -q {sha} && exec bash training/bootstrap.sh) "
        "> /workspace/training/boot.log 2>&1 & "
        "if [ -x /start.sh ]; then exec /start.sh; else exec sleep infinity; fi'"
    )


def follows_branch(page: Optional[Dict[str, Any]], branch: str, wanted: Dict[str, Any]) -> bool:
    """True when the pod already trains this branch with these settings. It then loads the new commit without a restart."""
    run = (page or {}).get("run") or {}
    return bool(branch) and run.get("branch") == branch and run.get("config", wanted) == wanted


def merged_env(current: Any, new: Dict[str, str]) -> List[Dict[str, str]]:
    pairs = current.items() if isinstance(current, dict) else (str(e).split("=", 1) for e in current or [] if "=" in str(e))
    return [{"key": k, "value": str(v)} for k, v in {**dict(pairs), **new}.items()]


def get_json(url: str) -> Optional[Dict[str, Any]]:
    try:
        r = requests.get(url, timeout=15)
        return r.json() if r.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None


def span(seconds: float) -> str:
    m = round(seconds / 60)
    return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"


def follow(base: str, sha: str, minutes: float) -> str:
    """Prints the pod's log until the training ends. Returns done, failed or running (when the time is up)."""
    offset, last_line, last_contact, began = 0, 0.0, time.time(), False
    deadline = time.time() + 60 * minutes
    while time.time() < deadline:
        st = get_json(f"{base}/api/status")
        if st and st["run"].get("sha") == sha:
            if not began:
                began = True
                log("LIVE", f"The training page is online: {base}")
            last_contact = time.time()
            new = get_json(f"{base}/api/log?offset={offset}")
            if new:
                offset = new["offset"]
                if new["text"].strip():
                    print(new["text"].rstrip(), flush=True)
            state = st["run"].get("state")
            if state in ("done", "failed"):
                return state
            if time.time() - last_line > 120:
                last_line = time.time()
                now = next((s for s in st["stages"] if s["state"] == "running"), None)
                log("PROGRESS", f"{now['title'] + ': ' + now['note'] if now else 'Installing'} | about {span(st['left_s'])} left")
        elif time.time() - last_contact > (900 if not began else 600):
            raise RuntimeError("The training page does not answer. Look at /workspace/training/boot.log on the pod.")
        time.sleep(10)
    return "running"


def start() -> int:
    client = RunPodClient(os.environ.get("RUNPOD_API_KEY", "").strip())
    repo, sha, branch = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"], os.environ.get("GITHUB_REF_NAME", "")
    found = choose_pod(client.list_my_pods(), os.environ.get("POD_NAME", ""), os.environ.get("POD_ID", "").strip())
    pod = client._graphql(POD_QUERY, {"id": found["id"]})["pod"]
    gpu = (pod.get("machine") or {}).get("gpuDisplayName", "GPU")
    base = f"https://{pod['id']}-8000.proxy.runpod.net"
    log("POD", f"{pod['name']} ({pod['id']}): {gpu}, {pod['desiredStatus']}, container disk {pod['containerDiskInGb']} GB, volume {pod['volumeInGb']} GB")

    gh_notice("Training progress page", f"{base} | Pod: {pod['name']} ({pod['id']}, {gpu})")
    set_gh_output("page_url", base)
    append_step_summary(f"## Training progress page\n\n[{base}]({base}) on `{pod['name']}` ({gpu})\n")
    if os.environ.get("FRESH_START", "").lower() != "true" and follows_branch(get_json(f"{base}/api/status"), branch, config()):
        log("DEPLOY", "The pod follows this branch: it loads the new commit itself and keeps its frames, labels and models.")
        return 0

    other = get_json(f"{base}/api/health")
    if other and ("model_ready" in other or "phase" in other):
        raise RuntimeError("This pod is running the vehicle counter. Training would stop it, so nothing was changed.")
    if not pod.get("volumeInGb"):
        log("WARN", "This pod has no volume: frames, labels and the model are lost when its container restarts.")

    ports = list(dict.fromkeys([p.strip() for p in str(pod.get("ports") or "").split(",") if p.strip()] + ["8000/http", "22/tcp"]))
    image = str(pod.get("imageName") or "")
    edit = {
        "podId": pod["id"],
        "imageName": image if "pytorch" in image and ("cu128" in image or "cuda12.8" in image) else DEFAULT_PYTORCH_IMAGE,
        "containerDiskInGb": max(int(pod["containerDiskInGb"] or 0), 60),
        "volumeInGb": int(pod["volumeInGb"] or 0),
        "volumeMountPath": pod.get("volumeMountPath") or "/workspace",
        "ports": ",".join(ports),
        "env": merged_env(pod.get("env"), {"DEPLOY_SHA": sha, "TRAIN_BRANCH": branch, **{k: os.environ[k].strip() for k in FORWARD if os.environ.get(k, "").strip()}}),
        "dockerArgs": start_command(repo, sha),
    }
    log("DEPLOY", f"Starting the training on {pod['name']} (image {edit['imageName']})")
    try:
        client._graphql(EDIT, {"input": edit})
    except Exception as exc:
        log("WARN", f"The pod refused a 60 GB container disk ({str(exc)[:160]}). Trying with its current size.")
        edit["containerDiskInGb"] = int(pod["containerDiskInGb"] or 20)
        client._graphql(EDIT, {"input": edit})
    time.sleep(3)
    if str(client.get_pod(pod["id"]).get("desiredStatus") or "RUNNING").upper() != "RUNNING":
        client.start_pod(pod["id"])
    return 0


def finish() -> int:
    base = os.environ["PAGE_URL"]
    state = follow(base, os.environ["GITHUB_SHA"], float(os.environ.get("FOLLOW_MIN") or 330))
    ARTIFACTS.mkdir(exist_ok=True)
    raw = get_json(f"{base}/api/log?offset=0")
    if raw:
        (ARTIFACTS / "pipeline.log").write_text(raw["text"], encoding="utf-8")
    if state == "failed":
        log("FATAL", "The training stopped with an error. The log above shows where.")
        return 1
    if state == "running":
        gh_notice("Training is still running", f"GitHub stops watching now, the pod continues: {base}")
        return 0
    for name in ("report.md", "evaluation.json", "test_labels.json", "labels.json", "model.pt"):
        r = requests.get(f"{base}/files/{name}", timeout=300)
        r.raise_for_status()
        (ARTIFACTS / name).write_bytes(r.content)
    append_step_summary((ARTIFACTS / "report.md").read_text(encoding="utf-8"))
    log("DONE", f"Report and model saved. Page: {base}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit({"start": start, "follow": finish}[sys.argv[1]]())
    except Exception as exc:
        gh_notice("Training problem", str(exc)[:300])
        log("FATAL", str(exc))
        sys.exit(1)
