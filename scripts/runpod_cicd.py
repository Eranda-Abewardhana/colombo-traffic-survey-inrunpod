#!/usr/bin/env python3
"""
RunPod CI/CD Deployment & Live Build-Log Orchestrator for 6-Category Vehicle Counter + Next.js UI.

Modes (DEPLOYMENT_MODE env / --mode):
1. deploy_live (DEFAULT):
   - Provisions an on-demand RunPod GPU Pod (or updates/restarts existing RUNPOD_POD_ID).
   - Streams 100% of live container building logs (git clone, GPU check, apt, Node.js,
     pip install, npm install, next build) in real time from port 8000.
   - Streams FastAPI startup, YOLO26n .pt model download & class verification, and CLIP warmup
     until the GPU engine reaches phase='ready' (model_ready=True).
   - Verifies BOTH Backend API (:8000) and Next.js Frontend UI (:3000) return HTTP 200 OK.
   - FINALLY prints the live Backend URL & Frontend URL at the end of the CI/CD log +
     GitHub Actions Step Summary, leaving the deployed RunPod services running!
   - If the build or startup FAILS, automatically terminates the failed Pod so zero credits leak.

2. deploy_and_attach:
   - Performs full deployment + build log streaming above, then stays attached streaming live
     vehicle-counting logs until 'Finish CI' is clicked in the Next.js UI (or session timeout),
     downloads all History CSV/MP4/ZIP artifacts to GitHub Actions, and cleans up the Pod.

3. terminate_pod:
   - Terminates or stops a specified RUNPOD_POD_ID (or active state file).
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

REST_V2_BASE = "https://api.runpod.io/v2"
GRAPHQL_URL = "https://api.runpod.io/graphql"
STATE_FILE = Path(".runpod_active_pod.json")
ARTIFACTS_DIR = Path(os.environ.get("CICD_ARTIFACTS_DIR", "cicd_artifacts")).resolve()

# CUDA 12.8.1 + PyTorch 2.8.0 supports Blackwell (RTX 5090 sm_120) AND Ada/Ampere (RTX 4090, L4, A40, 3090)
DEFAULT_PYTORCH_IMAGE = "runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404"
DEFAULT_GPU_FALLBACKS = [
    "NVIDIA GeForce RTX 4090",
]

AUTO_FALLBACK_GPUS = [
    "NVIDIA GeForce RTX 4090",
    "NVIDIA GeForce RTX 5090",
    "NVIDIA L40S",
    "NVIDIA RTX 6000 Ada Generation",
    "NVIDIA A40",
    "NVIDIA L4",
    "NVIDIA RTX 4000 Ada Generation",
    "NVIDIA RTX A5000",
    "NVIDIA GeForce RTX 3090",
]

GPU_SHORTHAND_MAP = {
    "5090": "NVIDIA GeForce RTX 5090",
    "rtx 5090": "NVIDIA GeForce RTX 5090",
    "rtx 5090 x1": "NVIDIA GeForce RTX 5090",
    "nvidia rtx 5090": "NVIDIA GeForce RTX 5090",
    "4090": "NVIDIA GeForce RTX 4090",
    "rtx 4090": "NVIDIA GeForce RTX 4090",
    "rtx 4090 x1": "NVIDIA GeForce RTX 4090",
    "nvidia rtx 4090": "NVIDIA GeForce RTX 4090",
    "3090": "NVIDIA GeForce RTX 3090",
    "rtx 3090": "NVIDIA GeForce RTX 3090",
    "rtx 3090 x1": "NVIDIA GeForce RTX 3090",
    "l4": "NVIDIA L4",
    "l40s": "NVIDIA L40S",
    "a40": "NVIDIA A40",
}


def normalize_gpu_id(raw: str) -> str:
    cleaned = re.sub(r"\s+", " ", raw.strip())
    low = re.sub(r"\s+x\d+$", "", cleaned.lower()).strip()
    if cleaned.lower() in GPU_SHORTHAND_MAP:
        return GPU_SHORTHAND_MAP[cleaned.lower()]
    if low in GPU_SHORTHAND_MAP:
        return GPU_SHORTHAND_MAP[low]
    return re.sub(r"\s+x\d+$", "", cleaned, flags=re.I).strip()

FORWARDED_ENV_KEYS = [
    "DEPLOY_SHA",
    "SURVEY_DATASET",
    "MODEL_LINK",
    "MODEL_FILE",
    "CLASS_OVERRIDE",
    "VIDEO_LINKS",
    "PER_VIDEO_CONFIG",
    "DEFAULT_LINE",
    "DEFAULT_INBOUND",
    "DEFAULT_COUNT_MODE",
    "ARROW_GOES_TO",
    "CUSTOM_INBOUND_LABEL",
    "CUSTOM_OUTBOUND_LABEL",
    "CUSTOM_INBOUND_SHORT",
    "CUSTOM_OUTBOUND_SHORT",
    "INTERVAL_MIN",
    "RUN_VIDEOS",
    "START_MIN",
    "END_MIN",
    "PREVIEW_MIN",
    "LIVE_FPS",
    "LIVE_WIDTH",
    "LIVE_KBPS",
    "LIVE_QUALITY",
    "SMOOTH_LIVE",
    "SHOW_CO2",
    "ROAD_KM",
    "SHOW_TRACK_ID",
    "FRAME_STRIDE",
    "IMG_SIZE",
    "CONF_THRES",
    "DET_CONF_FLOOR",
    "NMS_IOU",
    "GPU_VIDEO",
    "WORK_WIDTH",
    "VERIFY_VAN_FREIGHT",
    "CLIP_MODEL",
    "SAVE_REVIEW",
    "HF_TOKEN",
    "GDRIVE_COOKIES_B64",
    "RCLONE_CONF_B64",
    "RCLONE_REMOTE",
    "MAX_PARALLEL",
    "AUTO_GOVERNOR",
    "MIN_REALTIME",
    "AUTO_START",
    "DASHBOARD_PIN",
    "API_AUTH_TOKEN",
    "UI_TITLE",
    "UI_SUBTITLE",
]


def log(tag: str, msg: str) -> None:
    ts = time.strftime("%H:%M:%S", time.gmtime())
    print(f"[{ts}] [CI-{tag:<8}] {msg}", flush=True)


def gh_notice(title: str, msg: str) -> None:
    if os.environ.get("GITHUB_ACTIONS") == "true":
        clean = msg.replace("\n", "%0A")
        print(f"::notice title={title}::{clean}", flush=True)


def set_gh_output(key: str, val: str) -> None:
    out_file = os.environ.get("GITHUB_OUTPUT")
    if out_file:
        with open(out_file, "a", encoding="utf-8") as fp:
            fp.write(f"{key}={val}\n")


def append_step_summary(markdown: str) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as fp:
            fp.write(markdown + "\n")


class RunPodClient:
    """Supports RunPod REST API v2 with automatic GraphQL fallback for pod lifecycle operations."""

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise ValueError("RUNPOD_API_KEY is missing! Add RUNPOD_API_KEY to your GitHub Repository Secrets.")
        self.api_key = api_key
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }
        )

    def _graphql(self, query: str, variables: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        resp = self.session.post(
            f"{GRAPHQL_URL}?api_key={self.api_key}",
            json={"query": query, "variables": variables or {}},
            timeout=45,
        )
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("errors"):
            raise RuntimeError(str(payload["errors"][0].get("message", payload["errors"])))
        return payload.get("data", {})

    def create_on_demand_pod(
        self,
        name: str,
        image: str,
        gpu_types: List[str],
        cloud_type: str,
        disk_gb: int,
        ports: List[str],
        env: Dict[str, str],
        docker_start_cmd: Optional[str] = None,
    ) -> Tuple[str, str]:
        last_err = "No GPU types provided"
        clouds = ["SECURE", "COMMUNITY"] if cloud_type.upper() == "ALL" else [cloud_type.upper()]
        # If strictly requesting 1 specific GPU (e.g. RTX 4090 x1), retry up to 8 times (2 min) across Secure & Community clouds
        max_rounds = 8 if len(gpu_types) == 1 else 1

        for attempt_round in range(1, max_rounds + 1):
            for gpu_id in gpu_types:
                for cloud in clouds:
                    # 1. Primary: GraphQL podFindAndDeployOnDemand (guarantees immediate stock allocation + dockerArgs start command)
                    try:
                        gql_query = """
                        mutation DeployPod($input: PodFindAndDeployOnDemandInput!) {
                          podFindAndDeployOnDemand(input: $input) {
                            id
                            imageName
                            desiredStatus
                          }
                        }
                        """
                        gql_input: Dict[str, Any] = {
                            "cloudType": cloud,
                            "gpuCount": 1,
                            "gpuTypeId": gpu_id,
                            "volumeInGb": 0,
                            "containerDiskInGb": disk_gb,
                            "name": name,
                            "imageName": image,
                            "ports": ", ".join(ports),
                            "env": [{"key": k, "value": str(v)} for k, v in env.items()],
                            "startSsh": True,
                        }
                        if docker_start_cmd:
                            gql_input["dockerArgs"] = docker_start_cmd
                        data = self._graphql(gql_query, {"input": gql_input})
                        pod = data.get("podFindAndDeployOnDemand") or {}
                        if pod.get("id"):
                            return str(pod["id"]), f"{gpu_id} ({cloud})"
                    except Exception as exc:
                        last_err = str(exc)
                        log("PROVISION", f"[Round {attempt_round}/{max_rounds}] GPU '{gpu_id}' ({cloud}) busy/unavailable: {last_err[:120]}")

                    # 2. Fallback: RunPod REST API v2 (uses 'args' for container startup command)
                    try:
                        v2_payload: Dict[str, Any] = {
                            "name": name,
                            "image": image,
                            "cloud": cloud,
                            "gpu": {"id": gpu_id, "count": 1},
                            "disk": disk_gb,
                            "ports": ports,
                            "env": env,
                            "startSsh": True,
                        }
                        if docker_start_cmd:
                            v2_payload["args"] = docker_start_cmd
                        r = self.session.post(f"{REST_V2_BASE}/pods", json=v2_payload, timeout=45)
                        if r.status_code in (200, 201):
                            data = r.json()
                            pod_obj = data.get("pod", data)
                            pod_id = pod_obj.get("id")
                            if pod_id:
                                return str(pod_id), f"{gpu_id} ({cloud})"
                        else:
                            last_err = f"REST v2 {r.status_code}: {r.text[:240]}"
                    except Exception as exc:
                        last_err = str(exc)

            if attempt_round < max_rounds:
                log("PROVISION", f"Waiting 15s for '{gpu_types[0]}' capacity on RunPod Secure/Community Cloud...")
                time.sleep(15)

        raise RuntimeError(f"Could not allocate any RunPod GPU Pod from {gpu_types}. Last error: {last_err}")

    def list_my_pods(self) -> List[Dict[str, Any]]:
        gql = """
        query MyPods {
          myself {
            pods {
              id
              name
              desiredStatus
              imageName
              containerDiskInGb
              volumeInGb
              volumeMountPath
              ports
              machine {
                gpuDisplayName
              }
            }
          }
        }
        """
        try:
            data = self._graphql(gql)
            return ((data.get("myself") or {}).get("pods")) or []
        except Exception:
            try:
                r = self.session.get(f"{REST_V2_BASE}/pods", timeout=30)
                if r.status_code == 200:
                    return r.json().get("pods") or []
            except Exception:
                pass
        return []

    def pod_id_of(self, pod: str) -> str:
        """The ID of a Pod that is given by its ID or by its name, e.g. 'select_indigo_cockroach' as the RunPod page shows it."""
        if "_" not in pod:
            return pod  # an ID
        found = [p for p in self.list_my_pods() if str(p.get("name") or "").strip().lower() == pod.lower()]
        if len(found) != 1:
            raise ValueError(f"{len(found)} Pods are named '{pod}'. Enter the ID of the Pod (it is part of its web address).")
        return str(found[0]["id"])

    def never_had_the_app(self, pod_id: str) -> bool:
        """True for a new Pod, which holds nothing to save. Every deploy opens port 8000 and it stays open, also while the Pod is
        switched off, so RunPod has to list the ports of the Pod without it. An unknown or empty list does not count as new."""
        ports = next((p.get("ports") for p in self.list_my_pods() if p.get("id") == pod_id), None) or []
        ports = [str(p).strip() for p in (ports.split(",") if isinstance(ports, str) else ports)]
        return bool(ports) and all(re.fullmatch(r"\d+/(http|tcp|udp)", p) and not p.startswith("8000/") for p in ports)

    def find_existing_running_pod(self, preferred_gpus: List[str]) -> Optional[Dict[str, Any]]:
        """Finds an already-RUNNING Pod matching the requested GPU (or any single running Pod) so CI/CD reuses it instead of double-billing."""
        pods = self.list_my_pods()
        running = [p for p in pods if str(p.get("desiredStatus") or p.get("status") or "").upper() == "RUNNING"]
        if not running:
            return None
        for want in preferred_gpus:
            want_short = want.lower().replace("nvidia geforce ", "").replace("nvidia ", "").strip()
            for p in running:
                gpu_disp = str(((p.get("machine") or {}).get("gpuDisplayName")) or "").lower()
                if want_short and want_short in gpu_disp:
                    return p
        # If the user manually started a single GPU Pod (e.g. RTX 4090/5090/L4), deploy directly onto it
        if len(running) == 1:
            return running[0]
        return None

    def cleanup_stale_ci_pods(self, keep_pod_id: Optional[str], preferred_gpus: List[str]) -> None:
        """Terminates older stuck CI pods (colombo-traffic-survey-*) on wrong GPUs (e.g. RTX 4000 Ada from Run #4)."""
        pods = self.list_my_pods()
        want_shorts = [w.lower().replace("nvidia geforce ", "").replace("nvidia ", "").strip() for w in preferred_gpus]
        for p in pods:
            pid = str(p.get("id") or "")
            pname = str(p.get("name") or "")
            if not pid or pid == keep_pod_id:
                continue
            if pname.startswith("colombo-traffic-survey-") or pname.startswith("vehicle-counter-ci-"):
                gpu_disp = str(((p.get("machine") or {}).get("gpuDisplayName")) or "").lower()
                matches_want = any(ws and ws in gpu_disp for ws in want_shorts)
                if not matches_want or keep_pod_id:
                    log("CLEANUP", f"Terminating old/stuck CI Pod '{pname}' ({pid}, {gpu_disp or 'unknown GPU'})...")
                    try:
                        self.terminate_pod(pid)
                    except Exception as exc:
                        log("WARN", f"Could not terminate old Pod {pid}: {exc}")

    def configure_and_deploy_existing_pod(
        self,
        pod_id: str,
        default_image: str,
        disk_gb: int,
        ports: List[str],
        env: Dict[str, str],
        docker_start_cmd: Optional[str],
    ) -> str:
        """Updates an existing RunPod Pod in-place (exposing ports 8000/3000, injecting env secrets & startup cmd)."""
        pods = self.list_my_pods()
        existing = next((p for p in pods if p.get("id") == pod_id), None) or self.get_pod(pod_id)
        cur_img = str(existing.get("imageName") or existing.get("image") or "").strip()
        gpu_disp = str(((existing.get("machine") or {}).get("gpuDisplayName")) or "Existing GPU")

        # Keep existing image if it already uses CUDA 12.8+ (instant 0s pull!), else upgrade to cu1281 image
        if cur_img and ("cu128" in cur_img or "cuda12.8" in cur_img or os.environ.get("RUNPOD_IMAGE", "").strip()):
            target_image = os.environ.get("RUNPOD_IMAGE", "").strip() or cur_img
        else:
            target_image = default_image

        c_disk = max(int(existing.get("containerDiskInGb") or 0), disk_gb)
        v_disk = int(existing.get("volumeInGb") or 0)
        v_path = str(existing.get("volumeMountPath") or "/workspace")
        merged_ports = list(dict.fromkeys(ports + ["8888/http"]))

        log("DEPLOY", f"Updating Pod {pod_id} ({gpu_disp}) -> image={target_image}, ports={merged_ports}")
        gql = """
        mutation EditPod($input: PodEditJobInput!) {
          podEditJob(input: $input) {
            id
            imageName
            ports
          }
        }
        """
        edit_input: Dict[str, Any] = {
            "podId": pod_id,
            "imageName": target_image,
            "containerDiskInGb": c_disk,
            "volumeInGb": v_disk,
            "volumeMountPath": v_path,
            "ports": ",".join(merged_ports),
            "env": [{"key": k, "value": str(v)} for k, v in env.items()],
        }
        if docker_start_cmd:
            edit_input["dockerArgs"] = docker_start_cmd

        try:
            self._graphql(gql, {"input": edit_input})
        except Exception as exc:
            # Retry keeping the Pod's exact existing containerDiskInGb if host disk resize was rejected
            orig_disk = int(existing.get("containerDiskInGb") or 20)
            log("WARN", f"podEditJob with {c_disk}GB disk note ({exc}); retrying with existing {orig_disk}GB disk...")
            edit_input["containerDiskInGb"] = orig_disk
            self._graphql(gql, {"input": edit_input})

        # Ensure the Pod is running after job edit
        time.sleep(2)
        info = self.get_pod(pod_id)
        st = str(info.get("desiredStatus") or info.get("status") or "").upper()
        if st != "RUNNING":
            self.start_pod(pod_id)
        return gpu_disp

    def get_pod(self, pod_id: str) -> Dict[str, Any]:
        try:
            r = self.session.get(f"{REST_V2_BASE}/pods/{pod_id}", timeout=30)
            if r.status_code == 200:
                data = r.json()
                return data.get("pod", data)
        except Exception:
            pass

        gql = """
        query GetPod($podId: String!) {
          pod(input: { podId: $podId }) {
            id
            name
            desiredStatus
            runtime {
              uptimeInSeconds
              ports {
                ip
                isIpPublic
                privatePort
                publicPort
                type
              }
            }
          }
        }
        """
        data = self._graphql(gql, {"podId": pod_id})
        return data.get("pod") or {}

    def restart_or_start_pod(self, pod_id: str) -> None:
        info = self.get_pod(pod_id)
        status = str(info.get("status") or info.get("desiredStatus") or "").upper()
        if status == "RUNNING":
            try:
                r = self.session.post(f"{REST_V2_BASE}/pods/{pod_id}/action", json={"action": "restart"}, timeout=30)
                if r.status_code in (200, 202):
                    return
            except Exception:
                pass
            self.stop_pod(pod_id)
            time.sleep(4)
        self.start_pod(pod_id)

    def start_pod(self, pod_id: str) -> None:
        try:
            r = self.session.post(f"{REST_V2_BASE}/pods/{pod_id}/action", json={"action": "start"}, timeout=30)
            if r.status_code in (200, 202):
                return
        except Exception:
            pass
        self._graphql(
            "mutation Resume($podId: String!) { podResume(input: { podId: $podId, gpuCount: 1 }) { id } }",
            {"podId": pod_id},
        )

    def stop_pod(self, pod_id: str) -> None:
        try:
            r = self.session.post(f"{REST_V2_BASE}/pods/{pod_id}/action", json={"action": "stop"}, timeout=30)
            if r.status_code in (200, 202):
                return
        except Exception:
            pass
        self._graphql("mutation Stop($podId: String!) { podStop(input: { podId: $podId }) { id } }", {"podId": pod_id})

    def terminate_pod(self, pod_id: str) -> None:
        try:
            r = self.session.delete(f"{REST_V2_BASE}/pods/{pod_id}", timeout=30)
            if r.status_code in (200, 202, 204):
                return
            r2 = self.session.post(f"{REST_V2_BASE}/pods/{pod_id}/action", json={"action": "terminate"}, timeout=30)
            if r2.status_code in (200, 202, 204):
                return
        except Exception:
            pass
        self._graphql("mutation Term($podId: String!) { podTerminate(input: { podId: $podId }) }", {"podId": pod_id})


def build_pod_env(mode: str) -> Dict[str, str]:
    has_initial_videos = bool(os.environ.get("VIDEO_LINKS", "").strip())
    batch_auto_exit = "true" if (mode == "deploy_and_attach" and has_initial_videos) else "false"
    env: Dict[str, str] = {
        "PYTHONUNBUFFERED": "1",
        "BACKEND_PORT": "8000",
        "FRONTEND_PORT": "3000",
        "ENABLE_NEXTJS_UI": "true",
        "DEPLOY_SHA": os.environ.get("GITHUB_SHA", "").strip(),
        "AUTO_START": os.environ.get("AUTO_START", "true" if has_initial_videos else "false"),
        "BATCH_EXIT_ON_FINISH": os.environ.get("BATCH_EXIT_ON_FINISH", batch_auto_exit),
    }
    for k in FORWARDED_ENV_KEYS:
        val = os.environ.get(k)
        if val is not None and str(val).strip() != "":
            env[k] = str(val).strip()
    return env


def build_git_bootstrap_cmd() -> Optional[str]:
    custom_image = os.environ.get("RUNPOD_IMAGE", "").strip()
    if custom_image:
        return None

    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    sha = os.environ.get("GITHUB_SHA", "").strip()
    gh_tok = os.environ.get("GITHUB_TOKEN", "").strip()
    git_url = os.environ.get("GIT_REPO_URL", "").strip()

    if not git_url and repo:
        if gh_tok:
            git_url = f"https://x-access-token:{gh_tok}@github.com/{repo}.git"
        else:
            git_url = f"https://github.com/{repo}.git"

    if not git_url:
        return None

    checkout_part = f"git checkout -q {shlex.quote(sha)} && " if sha else ""
    script = (
        "bash -lc '"
        "set -e; "
        "if [ -n \"${PUBLIC_KEY:-}\" ]; then mkdir -p ~/.ssh && chmod 700 ~/.ssh && echo \"$PUBLIC_KEY\" >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys && service ssh start || true; fi; "
        "mkdir -p /workspace /workspace/outputs; "
        "rm -rf /workspace/app /workspace/cache/review /workspace/cache/live /workspace/outputs/preview_*.mp4; "
        "FREE_KB=$(df -Pk /workspace 2>/dev/null | tail -n 1 | tr -s \" \" | cut -d \" \" -f 4); "
        "if [ \"${FREE_KB:-99999999}\" -lt 20971520 ]; then rm -rf /workspace/cache/videos/*; fi; "
        f"git clone {shlex.quote(git_url)} /workspace/app && "
        "cd /workspace/app && "
        f"{checkout_part}"
        "chmod +x scripts/runpod_bootstrap.sh scripts/bootstrap_log_server.py && "
        "WORK_DIR=/workspace/outputs exec ./scripts/runpod_bootstrap.sh"
        "'"
    )
    return script


def generate_ephemeral_ssh_key(tmp_dir: Path) -> Tuple[Path, str]:
    key_path = tmp_dir / "id_ed25519"
    subprocess.run(["ssh-keygen", "-t", "ed25519", "-N", "", "-f", str(key_path), "-q"], check=True)
    pub_key = (tmp_dir / "id_ed25519.pub").read_text(encoding="utf-8").strip()
    return key_path, pub_key


def extract_direct_ssh(pod_info: Dict[str, Any]) -> Optional[Tuple[str, int]]:
    runtime = pod_info.get("runtime") or {}
    for p in runtime.get("ports") or []:
        if p.get("privatePort") == 22 and p.get("isIpPublic") and p.get("ip") and p.get("publicPort"):
            return str(p["ip"]), int(p["publicPort"])
    return None


def upload_local_workspace_over_ssh(ip: str, port: int, key_path: Path, pod_env: Dict[str, str]) -> None:
    repo_root = Path(__file__).resolve().parent.parent
    buf = io.BytesIO()
    exclude = {".git", "node_modules", ".next", "outputs", "tmp", "cicd_artifacts", "__pycache__"}

    def _filter(ti: tarfile.TarInfo) -> Optional[tarfile.TarInfo]:
        parts = Path(ti.name).parts
        if any(p in exclude or p.endswith(".ipynb") for p in parts):
            return None
        return ti

    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        # Never copy the local environment example to a Pod. Developers may use
        # this file for credentials, and runtime configuration is sent separately
        # through the explicitly selected Pod environment variables below.
        for item in ("backend", "frontend", "scripts"):
            src = repo_root / item
            if src.exists():
                tf.add(src, arcname=item, filter=_filter)
    archive_bytes = buf.getvalue()

    ssh_base = [
        "ssh",
        "-i",
        str(key_path),
        "-p",
        str(port),
        "-o",
        "StrictHostKeyChecking=no",
        "-o",
        "UserKnownHostsFile=/dev/null",
        f"root@{ip}",
    ]
    log("SSH", f"Uploading workspace ({len(archive_bytes) / 1024:.1f} KB) to root@{ip}:{port}...")
    subprocess.run(
        ssh_base
        + [
            "rm -rf /workspace/cache/review /workspace/cache/live /workspace/outputs/preview_*.mp4 && "
            "FREE_KB=$(df -Pk /workspace 2>/dev/null | tail -n 1 | tr -s ' ' | cut -d ' ' -f 4) && "
            "if [ \"${FREE_KB:-99999999}\" -lt 20971520 ]; then rm -rf /workspace/cache/videos/*; fi && "
            "mkdir -p /workspace/app /workspace/outputs && tar -xzf - -C /workspace/app"
        ],
        input=archive_bytes,
        check=True,
    )
    env_exports = "\n".join(f"export {k}={shlex.quote(v)}" for k, v in pod_env.items())
    launch_cmd = (
        f"cat << 'EOF' > /workspace/app/.run_env.sh\n{env_exports}\nEOF\n"
        "nohup bash -lc 'source /workspace/app/.run_env.sh && cd /workspace/app && chmod +x scripts/runpod_bootstrap.sh && WORK_DIR=/workspace/outputs ./scripts/runpod_bootstrap.sh' >/workspace/outputs/nohup.log 2>&1 &"
    )
    subprocess.run(ssh_base + [launch_cmd], check=True)


def stream_build_and_startup_logs(
    backend_url: str,
    timeout_s: int = 1200,
    expected_sha: str = "",
    on_stale_cb: Optional[Any] = None,
) -> int:
    """
    Streams 100% of live RunPod building logs (pip install, npm install, next build) from
    bootstrap_log_server.py AND FastAPI GPU model initialization logs until phase='ready'/'running'.
    When expected_sha is set, ignores responses from a previous container until RunPod restarts
    into the new commit SHA.
    Returns the FastAPI log cursor seq reached.
    """
    log("BUILD", f"Connecting to RunPod build stream on {backend_url} (expected sha={expected_sha[:7] or 'any'}) ...")
    deadline = time.time() + timeout_s
    boot_offset = 0
    printed_boot_stream = False
    api_cursor = 0
    header_shown = False
    start_wait = time.time()
    last_wait_note = 0.0
    last_ok_seen = 0.0
    stale_seen_at = 0.0
    stale_restarted = False

    boot_timeout_s = 7200  # the recordings of the Pod wait in this job until it is back: they are lost when the job gives up
    while time.time() < deadline:
        if not header_shown and (time.time() - start_wait > boot_timeout_s):
            raise TimeoutError(
                f"RunPod container did not expose HTTP port 8000 for commit {expected_sha[:7] or 'latest'} within {boot_timeout_s}s."
            )
        if header_shown and last_ok_seen and (time.time() - last_ok_seen > 180):
            raise RuntimeError("Lost contact with RunPod backend for >3 minutes (Pod may have been stopped or terminated).")
        try:
            hr = requests.get(f"{backend_url}/api/health", timeout=10)
            if hr.status_code != 200 and not header_shown and (time.time() - last_wait_note >= 15.0):
                last_wait_note = time.time()
                log("WAIT", f"RunPod container pulling image / booting HTTP proxy ({int(time.time() - start_wait)}s elapsed, HTTP {hr.status_code})...")
            if hr.status_code == 200:
                hdata = hr.json()
                cur_sha = str(hdata.get("deploy_sha") or "").strip()
                if expected_sha and cur_sha != expected_sha:
                    now = time.time()
                    if not stale_seen_at:
                        stale_seen_at = now
                    if now - last_wait_note >= 12.0:
                        last_wait_note = now
                        log(
                            "WAIT",
                            f"Previous container (sha={cur_sha[:7] or 'legacy'}) still responding — waiting for restart into {expected_sha[:7]} ({int(now - stale_seen_at)}s)...",
                        )
                    if on_stale_cb and not stale_restarted and (now - stale_seen_at >= 35.0):
                        stale_restarted = True
                        log("DEPLOY", f"Old container did not restart after 35s — forcing Pod restart into {expected_sha[:7]}...")
                        try:
                            on_stale_cb()
                        except Exception as exc:
                            log("WARN", f"Forced restart warning: {exc}")
                    time.sleep(2.5)
                    continue

                last_ok_seen = time.time()
                if not header_shown:
                    print("\n" + "=" * 78, flush=True)
                    print(" LIVE RUNPOD CONTAINER BUILD & MODEL INITIALIZATION LOGS", flush=True)
                    print("=" * 78, flush=True)
                    header_shown = True

                # Phase 1: Early Bootstrap Build Server (apt, Node.js, pip install, npm install, next build)
                if hdata.get("bootstrap_only"):
                    br = requests.get(
                        f"{backend_url}/api/bootstrap-logs",
                        params={"offset": boot_offset},
                        timeout=15,
                    )
                    if br.status_code == 200:
                        bdata = br.json()
                        chunk = bdata.get("chunk") or ""
                        if chunk:
                            sys.stdout.write(chunk)
                            if not chunk.endswith("\n"):
                                sys.stdout.write("\n")
                            sys.stdout.flush()
                            printed_boot_stream = True
                        boot_offset = int(bdata.get("offset", boot_offset))
                    time.sleep(1.5)
                    continue

                # Phase 2: FastAPI GPU Engine is now online on port 8000!
                lr = requests.get(
                    f"{backend_url}/api/logs",
                    params={"since": api_cursor, "limit": 500},
                    timeout=15,
                )
                if lr.status_code == 200:
                    ldata = lr.json()
                    for entry in ldata.get("entries") or []:
                        api_cursor = max(api_cursor, int(entry.get("seq", api_cursor)))
                        # Avoid re-printing early bootstrap lines that were already streamed live
                        if printed_boot_stream and entry.get("tag") == "BOOTSTRAP":
                            continue
                        print(entry.get("formatted") or entry.get("message", ""), flush=True)

                phase = hdata.get("phase")
                if phase == "failed":
                    raise RuntimeError(f"Backend startup failed: {hdata.get('error')}")
                if hdata.get("model_ready") and phase in ("ready", "running", "completed"):
                    print("=" * 78 + "\n", flush=True)
                    log("READY", f"FastAPI GPU Engine & YOLO26n Model are ONLINE (phase={phase}, GPUs={hdata.get('num_gpus')})!")
                    return api_cursor
        except requests.RequestException:
            pass
        time.sleep(2.5)

    raise TimeoutError(f"Timed out after {timeout_s}s waiting for RunPod build & GPU model initialization.")


def wait_for_frontend_ready(nextjs_url: str, timeout_s: int = 180) -> None:
    log("FRONTEND", f"Verifying Next.js Frontend UI health at {nextjs_url} ...")
    deadline = time.time() + timeout_s
    last_code = None
    while time.time() < deadline:
        try:
            r = requests.get(nextjs_url, timeout=10)
            last_code = r.status_code
            if r.status_code == 200:
                log("FRONTEND", "Next.js Yellow/Black/White Frontend UI is LIVE (HTTP 200 OK)!")
                return
        except requests.RequestException:
            pass
        time.sleep(3)
    raise TimeoutError(f"Next.js Frontend at {nextjs_url} did not return HTTP 200 within {timeout_s}s (last={last_code}).")


def stream_runtime_logs_until_done(backend_url: str, start_cursor: int = 0, max_runtime_min: int = 180) -> Dict[str, Any]:
    cursor = start_cursor
    deadline = time.time() + max_runtime_min * 60
    consecutive_errors = 0

    print("\n" + "=" * 78, flush=True)
    print(" LIVE RUNTIME VEHICLE COUNTING LOG STREAM", flush=True)
    print("=" * 78, flush=True)

    while time.time() < deadline:
        try:
            r = requests.get(f"{backend_url}/api/logs", params={"since": cursor, "limit": 500}, timeout=20)
            if r.status_code == 200:
                consecutive_errors = 0
                payload = r.json()
                for entry in payload.get("entries") or []:
                    print(entry.get("formatted") or entry.get("message", ""), flush=True)
                    cursor = max(cursor, int(entry.get("seq", cursor)))

                if payload.get("finished_all"):
                    r_tail = requests.get(f"{backend_url}/api/logs", params={"since": cursor, "limit": 500}, timeout=15)
                    if r_tail.status_code == 200:
                        for entry in r_tail.json().get("entries") or []:
                            print(entry.get("formatted") or entry.get("message", ""), flush=True)
                    print("=" * 78 + "\n", flush=True)
                    return payload
            else:
                consecutive_errors += 1
        except requests.RequestException as exc:
            consecutive_errors += 1
            if consecutive_errors % 6 == 0:
                log("WARN", f"Transient connection hiccup polling logs ({exc}); retrying...")

        if consecutive_errors > 36:
            raise RuntimeError("Lost connection to RunPod Backend API for more than 3 minutes.")
        time.sleep(2.5)

    raise TimeoutError(f"Interactive session exceeded maximum runtime of {max_runtime_min} minutes.")


def print_final_deployment_urls(pod_id: str, gpu_used: str, nextjs_url: str, backend_url: str, kept_live: bool) -> None:
    status_line = "LIVE & RUNNING ON RUNPOD" if kept_live else "SESSION COMPLETED"
    print("\n" + "=" * 78, flush=True)
    print(f"  RUNPOD DEPLOYMENT SUMMARY — {status_line}", flush=True)
    print("-" * 78, flush=True)
    print(f"  RUNPOD POD ID        : {pod_id} ({gpu_used})", flush=True)
    print(f"  FRONTEND URL (UI)    : {nextjs_url}", flush=True)
    print(f"  BACKEND URL (API)    : {backend_url}", flush=True)
    print(f"  BACKEND SWAGGER DOCS : {backend_url}/docs", flush=True)
    print("=" * 78 + "\n", flush=True)

    set_gh_output("pod_id", pod_id)
    set_gh_output("frontend_url", nextjs_url)
    set_gh_output("backend_url", backend_url)

    gh_notice(
        "RunPod Deployment Ready — Frontend & Backend URLs",
        f"Frontend UI: {nextjs_url} | Backend API: {backend_url} | Pod ID: {pod_id} ({gpu_used})",
    )


def write_deployment_step_summary(
    pod_id: str,
    gpu_used: str,
    nextjs_url: str,
    backend_url: str,
    kept_live: bool,
    extracted_files: Optional[List[str]] = None,
    report_data: Optional[Dict[str, Any]] = None,
    history_items: Optional[List[Dict[str, Any]]] = None,
) -> None:
    state_badge = "LIVE & ONLINE" if kept_live else "COMPLETED"
    md_lines = [
        f"## RunPod GPU Deployment Summary ({state_badge})",
        "",
        "| Service / Resource | Live URL / Value |",
        "| :--- | :--- |",
        f"| **Frontend URL (Next.js Yellow/Black/White UI)** | **[{nextjs_url}]({nextjs_url})** |",
        f"| **Backend URL (FastAPI GPU Engine)** | **[{backend_url}]({backend_url})** |",
        f"| **Backend Interactive API Docs** | [{backend_url}/docs]({backend_url}/docs) |",
        f"| **RunPod Pod ID** | `{pod_id}` |",
        f"| **Allocated GPU** | `{gpu_used}` |",
        "",
    ]

    if kept_live:
        md_lines.extend(
            [
                "> **Next Step:** Open the **Frontend URL** above to paste your traffic video URLs, choose **Inbound Only / Outbound Only / Both**, inspect or drag the auto-detected **Yellow Counting Line**, and watch zero-delay live counting & replay history.",
                "",
            ]
        )

    if history_items:
        md_lines.extend(
            [
                "### Processed Video History Summary",
                "",
                "| Video | Mode | Inbound Total | Outbound Total | Combined Total | Duration (s) |",
                "| :--- | :--- | ---: | ---: | ---: | ---: |",
            ]
        )
        for h in history_items:
            fc = h.get("final_counts") or {}
            in_t = (fc.get("in") or {}).get("Total", 0)
            out_t = (fc.get("out") or {}).get("Total", 0)
            both_t = (fc.get("both") or {}).get("Total", 0)
            md_lines.append(
                f"| `{h.get('name')}` | `{str(h.get('count_mode', 'both')).upper()}` | {in_t} | {out_t} | **{both_t}** | {h.get('duration_s', 0)} |"
            )
        md_lines.append("")

    survey_rows = (report_data or {}).get("survey_summary") or []
    if survey_rows:
        in_hdr = (report_data or {}).get("inbound_header", "INBOUND")
        out_hdr = (report_data or {}).get("outbound_header", "OUTBOUND")
        md_lines.extend(
            [
                "### Classified Survey Summary",
                "",
                f"| Vehicle Category | {in_hdr} | {out_hdr} | Both Directions |",
                "| :--- | ---: | ---: | ---: |",
            ]
        )
        for row in survey_rows:
            bold = "**" if row["category"] == "Total" else ""
            md_lines.append(
                f"| {bold}{row['label']}{bold} | {bold}{row['inbound']}{bold} | {bold}{row['outbound']}{bold} | {bold}{row['both']}{bold} |"
            )
        md_lines.append("")

    if extracted_files:
        md_lines.append("### Exported Artifacts")
        for fname in extracted_files:
            md_lines.append(f"- `{fname}`")

    append_step_summary("\n".join(md_lines))


def download_results(backend_url: str, include_previews: bool = True) -> Tuple[List[str], Dict[str, Any], List[Dict[str, Any]]]:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    zip_url = f"{backend_url}/api/download_all.zip"
    params = {
        "include_previews": "true" if include_previews else "false",
        "include_review": "true",
    }
    log("ARTIFACT", f"Downloading outputs, logs, and history archives from {zip_url} ...")
    with requests.get(zip_url, params=params, stream=True, timeout=300) as r:
        r.raise_for_status()
        zip_dest = ARTIFACTS_DIR / "vehicle_counts_results.zip"
        with open(zip_dest, "wb") as fp:
            for chunk in r.iter_content(chunk_size=1024 * 256):
                if chunk:
                    fp.write(chunk)

    with zipfile.ZipFile(zip_dest, "r") as zf:
        zf.extractall(ARTIFACTS_DIR)
        extracted = sorted(zf.namelist())

    report_data: Dict[str, Any] = {}
    history_items: List[Dict[str, Any]] = []
    try:
        res_r = requests.get(f"{backend_url}/api/results", timeout=20)
        if res_r.status_code == 200:
            rj = res_r.json()
            report_data = rj.get("report") or {}
            history_items = rj.get("history") or []
    except Exception:
        pass
    return extracted, report_data, history_items


def _ci_backend_auth_headers() -> Dict[str, str]:
    hdrs: Dict[str, str] = {}
    tok = os.environ.get("API_AUTH_TOKEN", "").strip()
    pin = os.environ.get("DASHBOARD_PIN", "").strip()
    if tok:
        hdrs["Authorization"] = f"Bearer {tok}"
    if pin:
        hdrs["X-Dashboard-Pin"] = pin
    return hdrs


CARD_FILE = re.compile(
    r"(?:(?:counts|od_counts|events|preview)_video|frames/frame_v|checkpoints/ckpt_.*_v)(\d+)(?:_from\d+min\.\w+|\.jpg|_s\d+\.json)"
)
SUMMARY_FILES = ("counts_all_videos.csv", "counts_all_videos_flat.csv", "counts_per_video.csv", "survey_summary.csv", "final_report.json")


def drop_files_of_removed_cards(backup_work_dir: Path, cards: List[int]) -> int:
    """
    New cards are numbered from 1 again when the workspace is empty. So the counts of a card that somebody removed
    must not come back: they would show up as the counts of another video. History keeps its own copy of them.
    """
    dropped = 0
    for p in [p for p in backup_work_dir.rglob("*") if p.is_file()]:
        rel = p.relative_to(backup_work_dir).as_posix()
        m = CARD_FILE.fullmatch(rel)
        if (m and int(m[1]) not in cards) or (not cards and rel in SUMMARY_FILES):
            p.unlink()
            dropped += 1
    return dropped


def remember_states(card_list: Path, pre_states: Dict[int, str]) -> None:
    """
    Writes into the card list what every card did before this deploy stopped it. The list of the Pod itself, which comes
    with the ZIP, calls a running video "stopped", and a stopped video waits for somebody to press Play after the deploy.
    """
    try:
        cards = json.loads(card_list.read_text(encoding="utf-8"))
        for v in cards["videos"]:
            if int(v.get("no", 0)) in pre_states:
                v["pre_deploy_state"] = pre_states[int(v["no"])]
        card_list.write_text(json.dumps(cards, indent=2), encoding="utf-8")
    except Exception as exc:
        log("WARN", f"The states before the deploy were not written into the card list: {exc}")


def backup_existing_pod_history(backend_url: str, backup_work_dir: Path, pre_states: Optional[Dict[int, str]] = None) -> int:
    """
    Snapshots all Detection History (metadata, 60fps events, O-D CSVs, MP4 replay videos),
    calibrated gates/lines, UI config, and mid-run checkpoints from an active Pod BEFORE
    podEditJob recreates the container (preserving 100% of History even when volumeInGb == 0!).
    Compatible with both existing v2/v3 backends and new backends.
    A second call brings the backup up to date; with the same pre_states it still knows what the cards did before the first call.
    """
    try:
        hr = requests.get(f"{backend_url}/api/health", timeout=10)
        if hr.status_code != 200:
            log("BACKUP", f"Existing pod HTTP API not active (HTTP {hr.status_code}) — skipping pre-deploy HTTP snapshot.")
            return 0
    except Exception:
        log("BACKUP", "Existing pod HTTP API unreachable (pod may be stopped) — skipping pre-deploy HTTP snapshot.")
        return 0

    backup_work_dir.mkdir(parents=True, exist_ok=True)
    pre_status: Dict[str, Any] = {}
    pre_states = {} if pre_states is None else pre_states
    # Snapshot pre-stop Live Workspace states & finalize any actively running streams so zero counts are lost!
    try:
        st_r = requests.get(f"{backend_url}/api/status", timeout=12)
        if st_r.status_code == 200:
            pre_status = st_r.json()
            for v in pre_status.get("videos") or []:
                state = str(v.get("state") or "waiting")
                if "no" in v and not (state == "stopped" and int(v["no"]) in pre_states):  # stopped by the first call
                    pre_states[int(v["no"])] = state
            n_act = int(pre_status.get("n_running") or 0)
            if n_act > 0:
                log("BACKUP", f"Finalizing {n_act} active stream(s) to disk & History before container update...")
                requests.post(
                    f"{backend_url}/api/control",
                    json={"action": "stop_all"},
                    headers=_ci_backend_auth_headers(),
                    timeout=20,
                )
                for _ in range(18):
                    time.sleep(1.0)
                    chk = requests.get(f"{backend_url}/api/status", timeout=10)
                    if chk.status_code == 200:
                        pre_status = chk.json()
                        if int(pre_status.get("n_running") or 0) == 0:
                            break
    except Exception as exc:
        log("WARN", f"Pre-backup active stream finalize check warning: {exc}")

    # Persist full Live Workspace snapshot (all loaded cards, pre-deploy states, intervals & counts) + card frames
    post_status = pre_status
    try:
        st_after = requests.get(f"{backend_url}/api/status", timeout=12)
        if st_after.status_code == 200:
            post_status = st_after.json()
    except Exception:
        pass

    ws_videos = list(post_status.get("videos") or [])
    if ws_videos:
        for v in ws_videos:
            vno = int(v.get("no", 0))
            if vno in pre_states:
                v["pre_deploy_state"] = pre_states[vno]
        ws_payload = {
            "saved_at": time.time(),
            "videos": ws_videos,
        }
        ws_bytes = json.dumps(ws_payload, indent=2).encode("utf-8")
        (backup_work_dir / "workspace_state.json").write_bytes(ws_bytes)
        log("BACKUP", f"Snapshotted Live Workspace state ({len(ws_videos)} video card(s)).")

        frames_dir = backup_work_dir / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)
        for v in ws_videos:
            vno = int(v.get("no", 0))
            if vno <= 0:
                continue
            try:
                rf = requests.get(f"{backend_url}/api/frame/{vno}.jpg", timeout=8)
                if rf.status_code == 200 and len(rf.content) > 512:
                    (frames_dir / f"frame_v{vno}.jpg").write_bytes(rf.content)
            except Exception:
                pass

    hist_items: List[Dict[str, Any]] = []
    try:
        r_hist = requests.get(f"{backend_url}/api/history", timeout=20)
        if r_hist.status_code == 200:
            hist_items = r_hist.json().get("items") or []
    except Exception as exc:
        log("WARN", f"Could not query /api/history before deploy: {exc}")

    log("BACKUP", f"Snapshotting existing Pod state & {len(hist_items)} Detection History run(s) before redeploy...")
    saved_files = 1 if (backup_work_dir / "workspace_state.json").is_file() else 0
    total_bytes = (
        (backup_work_dir / "workspace_state.json").stat().st_size
        if (backup_work_dir / "workspace_state.json").is_file()
        else 0
    )
    if (backup_work_dir / "frames").is_dir():
        for fp_jpg in (backup_work_dir / "frames").glob("frame_v*.jpg"):
            saved_files += 1
            total_bytes += fp_jpg.stat().st_size

    # 1. Fast metadata + CSV + lines.json + gates.json bundle (exclude process.log)
    try:
        with requests.get(
            f"{backend_url}/api/download_all.zip",
            params={"include_previews": "false", "include_review": "false"},
            stream=True,
            timeout=120,
        ) as rz:
            if rz.status_code == 200:
                zpath = backup_work_dir.parent / "pre_deploy_meta.zip"
                with open(zpath, "wb") as fp:
                    for chunk in rz.iter_content(chunk_size=256 * 1024):
                        if chunk:
                            fp.write(chunk)
                with zipfile.ZipFile(zpath, "r") as zf:
                    # Files of an earlier copy that the Pod no longer has: old progress would replace the counts of a finished video
                    for old in [*backup_work_dir.glob("*_video*_from*"), *backup_work_dir.glob("checkpoints/*")]:
                        old.unlink()
                    for member in zf.infolist():
                        if member.is_dir() or Path(member.filename).name == "process.log":
                            continue
                        dest = (backup_work_dir / member.filename).resolve()
                        if backup_work_dir.resolve() not in dest.parents:
                            continue
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        with zf.open(member, "r") as src_f, open(dest, "wb") as dst_f:
                            data = src_f.read()
                            dst_f.write(data)
                            total_bytes += len(data)
                            saved_files += 1
                ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
                try:
                    zpath.replace(ARTIFACTS_DIR / "pre_deploy_history_backup.zip")
                except Exception:
                    pass
    except Exception as exc:
        log("WARN", f"Metadata ZIP backup warning: {exc}")
    if (backup_work_dir / "workspace_state.json").is_file():
        remember_states(backup_work_dir / "workspace_state.json", pre_states)

    if "videos" in post_status:  # without an answer from the Pod, every file is kept
        dropped = drop_files_of_removed_cards(backup_work_dir, [int(v.get("no", 0)) for v in ws_videos])
        if dropped:
            log("BACKUP", f"Left out {dropped} file(s) of cards that are no longer in the workspace.")

    # 2. UI customization config fallback
    ui_dest = backup_work_dir / "ui_config.json"
    if not ui_dest.is_file():
        try:
            rui = requests.get(f"{backend_url}/api/ui-config", timeout=10)
            if rui.status_code == 200:
                raw_ui = json.dumps(rui.json(), indent=2).encode("utf-8")
                ui_dest.write_bytes(raw_ui)
                total_bytes += len(raw_ui)
                saved_files += 1
        except Exception:
            pass

    # 3. Stream each History entry's annotated MP4 video individually (zero RAM spike!)
    mp4_items = [it for it in hist_items if it.get("id") and it.get("has_video")]
    for idx, it in enumerate(mp4_items, start=1):
        try:
            if shutil.disk_usage(str(backup_work_dir)).free < int(1.5 * (1024 ** 3)):
                log("WARN", f"CI runner temp disk < 1.5 GB after {idx - 1} MP4(s) — preserving all CSV/JSON History & remaining MP4s skipped.")
                break
        except Exception:
            pass
        hid = str(it["id"])
        mp4_dest = backup_work_dir / "history" / hid / "video.mp4"
        if mp4_dest.is_file() and mp4_dest.stat().st_size > 1024:
            continue
        mp4_dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            with requests.get(f"{backend_url}/api/history/{hid}/video.mp4", stream=True, timeout=(15, 300)) as rv:
                if rv.status_code in (200, 206):
                    sz = 0
                    with open(mp4_dest, "wb") as fp:
                        for chunk in rv.iter_content(chunk_size=512 * 1024):
                            if chunk:
                                fp.write(chunk)
                                sz += len(chunk)
                    if sz > 1024:
                        total_bytes += sz
                        saved_files += 1
                        log("BACKUP", f"Backed up History replay MP4 [{idx}/{len(mp4_items)}]: {hid} ({sz / 1e6:.1f} MB)")
                    else:
                        mp4_dest.unlink(missing_ok=True)
        except Exception as exc:
            mp4_dest.unlink(missing_ok=True)
            log("WARN", f"Could not back up MP4 for {hid}: {exc}")

    if saved_files > 0:
        log(
            "BACKUP",
            f"Snapshot complete: {len(hist_items)} History run(s), {saved_files} file(s), "
            f"{total_bytes / 1e6:.1f} MB safely staged for post-deploy restore.",
        )
    return saved_files


def recording_sizes(backend_url: str) -> Dict[str, int]:
    """History run -> size of its recording on the Pod, 0 for a run without one. Fails when the Pod does not answer."""
    answer = requests.get(f"{backend_url}/api/history", timeout=30)
    answer.raise_for_status()
    sizes: Dict[str, int] = {}
    for run in answer.json().get("items") or []:
        hid = str(run["id"])
        sizes[hid] = 0
        if run.get("has_video"):
            with requests.get(f"{backend_url}/api/history/{hid}/video.mp4", headers={"Range": "bytes=0-0"}, stream=True, timeout=60) as r:
                if r.status_code != 404:
                    r.raise_for_status()
                    sizes[hid] = int(r.headers["Content-Range"].split("/")[1])
    return sizes


def missing_in_backup(backend_url: str, backup_work_dir: Path, recordings: Dict[str, int]) -> List[str]:
    """What the Pod holds and the backup does not: cards, their counts, History runs and recordings. A recording that did not
    arrive whole is fetched again first."""
    answer = requests.get(f"{backend_url}/api/status", timeout=30)
    answer.raise_for_status()
    card_list = backup_work_dir / "workspace_state.json"
    saved = {int(v["no"]) for v in json.loads(card_list.read_text(encoding="utf-8"))["videos"]} if card_list.is_file() else set()
    missing = []
    for v in answer.json().get("videos") or []:
        counted = sum(int((v.get(way) or {}).get("Total") or 0) for way in ("counts_in", "counts_out"))
        counted += sum(int(n or 0) for n in (v.get("od_movement_counts") or {}).values())
        if int(v["no"]) not in saved:
            missing.append(f"card {v['no']}")
        if counted and not list(backup_work_dir.glob(f"events_video{v['no']}_from*min.csv")):
            missing.append(f"counts of card {v['no']}")
    for hid, size in recordings.items():
        folder = backup_work_dir / "history" / hid
        if not all((folder / name).is_file() for name in ("metadata.json", "events.json")):
            missing.append(f"History run {hid}")
        recording = folder / "video.mp4"
        for _ in range(3):
            if not size or (recording.is_file() and recording.stat().st_size == size):
                break
            folder.mkdir(parents=True, exist_ok=True)
            try:
                with requests.get(f"{backend_url}/api/history/{hid}/video.mp4", stream=True, timeout=(15, 300)) as r, open(recording, "wb") as fp:
                    r.raise_for_status()
                    for chunk in r.iter_content(chunk_size=512 * 1024):
                        fp.write(chunk)
            except (requests.RequestException, OSError) as exc:
                log("WARN", f"Recording {hid} did not arrive whole: {exc}")
        else:
            if not recording.is_file() or recording.stat().st_size != size:
                missing.append(f"recording {hid}")
    return missing


def restore_pod_history_if_needed(backend_url: str, backup_work_dir: Path) -> None:
    """Restores pre-deploy History, MP4s, gates, lines & checkpoints onto the newly deployed container in 20MB chunks."""
    if not backup_work_dir.is_dir():
        return
    all_files = [p for p in backup_work_dir.rglob("*") if p.is_file()]
    if not all_files:
        return

    # Check which History records already exist on disk (e.g. if a persistent volume preserved them)
    existing_complete_hids = set()
    try:
        rh = requests.get(f"{backend_url}/api/history", timeout=15)
        if rh.status_code == 200:
            for it in rh.json().get("items") or []:
                hid = str(it.get("id") or "")
                if not hid:
                    continue
                need_mp4 = (backup_work_dir / "history" / hid / "video.mp4").is_file()
                if not need_mp4 or it.get("has_video"):
                    existing_complete_hids.add(hid)
    except Exception:
        pass

    # Upload metadata.json and workspace_state.json LAST so History & Live Workspace rehydrate after all CSVs/frames arrive
    def _sort_key(p: Path) -> Tuple[int, str]:
        if p.name == "workspace_state.json":
            return (2, p.as_posix())
        if p.name == "metadata.json":
            return (1, p.as_posix())
        return (0, p.as_posix())

    to_upload: List[Tuple[str, Path]] = []
    for p in sorted(all_files, key=_sort_key):
        rel = p.relative_to(backup_work_dir).as_posix()
        parts = rel.split("/")
        if parts[0] == "history" and len(parts) >= 2 and parts[1] in existing_complete_hids:
            continue
        to_upload.append((rel, p))

    if not to_upload:
        log("RESTORE", f"All {len(existing_complete_hids)} Detection History run(s) already intact on persistent volume.")
        return

    log("RESTORE", f"Restoring {len(to_upload)} backed-up History & configuration file(s) onto deployed Pod...")
    chunk_bytes = 20 * 1024 * 1024  # 20 MB chunks stay safely below Cloudflare 100 MB proxy cap
    hdrs = {"Content-Type": "application/octet-stream", **_ci_backend_auth_headers()}
    restored_n = 0

    for rel, path in to_upload:
        fsize = path.stat().st_size
        ok_file = True
        with open(path, "rb") as fp:
            offset = 0
            first_chunk = True
            while True:
                data = fp.read(chunk_bytes)
                if not data and not first_chunk:
                    break
                append_flag = "false" if first_chunk else "true"
                sent = False
                for attempt in range(1, 4):
                    try:
                        rr = requests.post(
                            f"{backend_url}/api/backup/restore-file",
                            params={"rel_path": rel, "append": append_flag},
                            data=data,
                            headers=hdrs,
                            timeout=120,
                        )
                        if rr.status_code == 200:
                            sent = True
                            break
                    except Exception:
                        pass
                    time.sleep(2 * attempt)
                if not sent:
                    log("WARN", f"Failed to restore chunk for {rel} at offset {offset}/{fsize}")
                    ok_file = False
                    break
                offset += len(data)
                first_chunk = False
                if not data:
                    break
        if ok_file:
            restored_n += 1
            if path.suffix.lower() == ".mp4":
                path.unlink(missing_ok=True)

    try:
        reload_r = requests.post(
            f"{backend_url}/api/backup/reload-state",
            headers=_ci_backend_auth_headers(),
            timeout=30,
        )
        rj = reload_r.json() if reload_r.status_code == 200 else {}
        h_cnt = rj.get("history_count", "?")
        w_cnt = rj.get("workspace_videos", "?")
    except Exception:
        h_cnt, w_cnt = "?", "?"
    log(
        "RESTORE",
        f"Restored {restored_n}/{len(to_upload)} file(s) — {h_cnt} Detection History run(s) & "
        f"{w_cnt} Live Workspace card(s) active on Pod!",
    )


def save_active_pod_state(pod_id: str, created_by_ci: bool, cleanup_action: str, deployed_keep_live: bool = False) -> None:
    STATE_FILE.write_text(
        json.dumps(
            {
                "pod_id": pod_id,
                "created_by_ci": created_by_ci,
                "cleanup_action": cleanup_action,
                "deployed_keep_live": deployed_keep_live,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def perform_cleanup_from_state(client: RunPodClient) -> None:
    if not STATE_FILE.is_file():
        return
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return

    if state.get("deployed_keep_live"):
        log("LIVE", f"RunPod Pod {state.get('pod_id')} is deployed & active — leaving online as requested.")
        STATE_FILE.unlink(missing_ok=True)
        return

    pod_id = state.get("pod_id")
    created_by_ci = bool(state.get("created_by_ci"))
    action = str(state.get("cleanup_action") or "terminate").lower()
    if not pod_id:
        return

    if not created_by_ci and action == "terminate":
        action = os.environ.get("EXISTING_POD_CLEANUP_ACTION", "keep").lower()

    try:
        if action == "terminate":
            log("CLEANUP", f"Terminating RunPod Pod {pod_id}...")
            client.terminate_pod(pod_id)
            log("CLEANUP", f"Pod {pod_id} terminated.")
        elif action == "stop":
            log("CLEANUP", f"Stopping RunPod Pod {pod_id}...")
            client.stop_pod(pod_id)
            log("CLEANUP", f"Pod {pod_id} stopped.")
        else:
            log("CLEANUP", f"Leaving RunPod Pod {pod_id} running (action='{action}').")
    except Exception as exc:
        log("WARN", f"Cleanup warning for Pod {pod_id}: {exc}")
    finally:
        STATE_FILE.unlink(missing_ok=True)


def run_orchestrator(cleanup_only: bool = False, cli_mode: Optional[str] = None) -> int:
    api_key = os.environ.get("RUNPOD_API_KEY", "").strip()
    client = RunPodClient(api_key)

    if cleanup_only:
        perform_cleanup_from_state(client)
        return 0

    mode = (cli_mode or os.environ.get("DEPLOYMENT_MODE", "deploy_live")).strip().lower() or "deploy_live"
    existing_pod_id = client.pod_id_of(os.environ.get("RUNPOD_POD_ID", "").strip())

    if mode == "terminate_pod":
        if not existing_pod_id:
            raise ValueError("Set RUNPOD_POD_ID (via input or secret) to terminate a specific Pod.")
        log("TEARDOWN", f"Terminating RunPod Pod {existing_pod_id}...")
        client.terminate_pod(existing_pod_id)
        log("TEARDOWN", f"Pod {existing_pod_id} terminated successfully.")
        return 0

    if not os.environ.get("MODEL_LINK", "").strip():
        raise ValueError("MODEL_LINK secret is empty! Add MODEL_LINK to GitHub Secrets.")

    session_max_min = int(float(os.environ.get("SESSION_MAX_MIN", "180") or "180"))
    cleanup_action = os.environ.get("RUNPOD_CLEANUP_ACTION", "terminate").strip().lower() or "terminate"
    include_previews = os.environ.get("DOWNLOAD_PREVIEWS", "true").strip().lower() in ("1", "true", "yes")

    gpu_types_raw = (os.environ.get("RUNPOD_GPU_TYPES", "") or os.environ.get("RUNPOD_GPU_TYPE", "")).strip()
    if gpu_types_raw.lower() == "auto_fallback":
        gpu_types = list(AUTO_FALLBACK_GPUS)
    else:
        gpu_types = [normalize_gpu_id(g) for g in gpu_types_raw.split(",") if g.strip()] or list(DEFAULT_GPU_FALLBACKS)
    cloud_type = os.environ.get("RUNPOD_CLOUD_TYPE", "ALL").strip() or "ALL"
    disk_gb = int(os.environ.get("RUNPOD_DISK_GB", "60") or "60")
    image = os.environ.get("RUNPOD_IMAGE", "").strip() or DEFAULT_PYTORCH_IMAGE

    pod_env = build_pod_env(mode)
    docker_cmd = build_git_bootstrap_cmd()

    with tempfile.TemporaryDirectory() as tmp_str:
        tmp_dir = Path(tmp_str)
        need_local_ssh = docker_cmd is None and not os.environ.get("RUNPOD_IMAGE", "").strip()
        ssh_key_path: Optional[Path] = None
        if need_local_ssh or not existing_pod_id:
            try:
                ssh_key_path, pub_key = generate_ephemeral_ssh_key(tmp_dir)
                pod_env.setdefault("PUBLIC_KEY", pub_key)
            except Exception:
                ssh_key_path = None

        def _handle_sig(signum: int, _frame: Any) -> None:
            log("SIGNAL", f"Received signal {signum} — running Pod cleanup check...")
            perform_cleanup_from_state(client)
            sys.exit(130)

        signal.signal(signal.SIGINT, _handle_sig)
        signal.signal(signal.SIGTERM, _handle_sig)

        created_by_ci = False
        allocated_gpu = "Existing Pod"

        # If RUNPOD_POD_ID wasn't explicitly set, check if user already has a RUNNING matching GPU Pod (e.g. RTX 5090)
        if not existing_pod_id:
            found_pod = client.find_existing_running_pod(gpu_types)
            if found_pod and found_pod.get("id"):
                existing_pod_id = str(found_pod["id"])
                log(
                    "DISCOVER",
                    f"Found your already-running Pod '{found_pod.get('name')}' ({existing_pod_id}) — deploying onto it!",
                )

        backup_work_dir = tmp_dir / "pod_history_backup"
        backed_up_files = 0
        recordings: Dict[str, int] = {}
        if existing_pod_id:
            pod_id = existing_pod_id
            log("TARGET", f"Isolated deployment target: Pod {pod_id} (all other running Pods remain untouched)")
            gh_notice("Deploy started", f"Pod ID: {pod_id} | Page when ready: https://{pod_id}-3000.proxy.runpod.net/live")
            pre_backend_url = f"https://{pod_id}-8000.proxy.runpod.net"
            pre_states: Dict[int, str] = {}
            backed_up_files = backup_existing_pod_history(pre_backend_url, backup_work_dir, pre_states)
            if client.never_had_the_app(pod_id):
                log("BACKUP", "The app has never run on this Pod (port 8000 was never opened): there is nothing to save.")
            elif os.environ.get("REQUIRE_FULL_BACKUP", "").strip().lower() in ("1", "true", "yes", "on"):
                for _ in range(3):
                    # Copying the recordings takes minutes: what was counted meanwhile is copied now
                    backed_up_files = backup_existing_pod_history(pre_backend_url, backup_work_dir, pre_states) or backed_up_files
                    recordings = recording_sizes(pre_backend_url)
                    missing = missing_in_backup(pre_backend_url, backup_work_dir, recordings)
                    if not missing:
                        break
                    log("WARN", f"Not yet in the backup: {', '.join(missing)}")
                else:
                    raise RuntimeError(f"The Pod was not changed, because its backup is not complete. Missing: {', '.join(missing)}")
                log("BACKUP", f"Checked against the Pod: every card, its counts and {len(recordings)} History run(s) with recordings are saved.")
            if os.environ.get("CLEANUP_STALE_CI_PODS", "").strip().lower() == "true":
                client.cleanup_stale_ci_pods(keep_pod_id=pod_id, preferred_gpus=gpu_types)
            allocated_gpu = client.configure_and_deploy_existing_pod(
                pod_id=pod_id,
                default_image=image,
                disk_gb=disk_gb,
                ports=["8000/http", "3000/http", "22/tcp"],
                env=pod_env,
                docker_start_cmd=docker_cmd,
            )
            save_active_pod_state(pod_id, created_by_ci=False, cleanup_action="keep", deployed_keep_live=True)
        else:
            run_num = os.environ.get("GITHUB_RUN_NUMBER", str(int(time.time()) % 10000))
            pod_name = f"colombo-traffic-survey-{run_num}"
            log("DEPLOY", f"Provisioning RunPod GPU Pod '{pod_name}' (candidates: {gpu_types}, disk: {disk_gb}GB)...")
            pod_id, allocated_gpu = client.create_on_demand_pod(
                name=pod_name,
                image=image,
                gpu_types=gpu_types,
                cloud_type=cloud_type,
                disk_gb=disk_gb,
                ports=["8000/http", "3000/http", "22/tcp"],
                env=pod_env,
                docker_start_cmd=docker_cmd,
            )
            created_by_ci = True
            # Until build & health checks succeed, mark deployed_keep_live=False so failed deploys auto-clean!
            save_active_pod_state(pod_id, created_by_ci=True, cleanup_action="terminate", deployed_keep_live=False)
            log("DEPLOY", f"Allocated RunPod Pod ID: {pod_id} on {allocated_gpu}")

        nextjs_url = f"https://{pod_id}-3000.proxy.runpod.net/live"
        backend_url = f"https://{pod_id}-8000.proxy.runpod.net"

        try:
            if need_local_ssh and ssh_key_path is not None:
                log("SSH", "Waiting for direct SSH port allocation on Pod...")
                ssh_target = None
                for _ in range(60):
                    info = client.get_pod(pod_id)
                    ssh_target = extract_direct_ssh(info)
                    if ssh_target:
                        break
                    time.sleep(4)
                if not ssh_target:
                    raise RuntimeError("Direct SSH port was not exposed; push to GitHub or set GIT_REPO_URL / RUNPOD_IMAGE.")
                upload_local_workspace_over_ssh(ssh_target[0], ssh_target[1], ssh_key_path, pod_env)

            # 1. Stream ALL live container building logs + YOLO26n startup logs
            expected_sha = os.environ.get("GITHUB_SHA", "").strip()
            api_cursor = stream_build_and_startup_logs(
                backend_url,
                timeout_s=9000,
                expected_sha=expected_sha,
                on_stale_cb=(lambda: client.restart_or_start_pod(pod_id)) if existing_pod_id else None,
            )

            # 1b. Automatically restore pre-deploy Detection History, MP4s, gates, lines & checkpoints
            if backed_up_files > 0:
                restore_pod_history_if_needed(backend_url, backup_work_dir)
                for attempt in range(3):
                    there = recording_sizes(backend_url) if recordings else {}
                    lost = [hid for hid, size in recordings.items() if there.get(hid) != size]
                    if not lost:
                        break
                    log("WARN" if attempt < 2 else "ERROR", f"Not yet back on the Pod: {', '.join(lost)}")
                    if attempt < 2:
                        restore_pod_history_if_needed(backend_url, backup_work_dir)

            # 1c. Sync SURVEY_DATASET / GPU shard (e.g. 'day4_rtx4090' = 40 videos, 'day4_a40' = 31 videos) additively!
            survey_ds = os.environ.get("SURVEY_DATASET", "").strip().lower()
            if survey_ds:  # the backend knows the names, see DATASET_SHARDS in backend/survey_presets.py
                auto_st = os.environ.get("AUTO_START", "true").strip().lower() in ("1", "true", "yes", "on")
                try:
                    sr = requests.post(
                        f"{backend_url}/api/videos/seed-dataset",
                        json={"dataset": survey_ds, "auto_start": auto_st},
                        headers=_ci_backend_auth_headers(),
                        timeout=30,
                    )
                    if sr.status_code == 200:
                        sj = sr.json()
                        log(
                            "DATASET",
                            f"Pod {pod_id} shard '{survey_ds.upper()}': appended={sj.get('count', 0)}, "
                            f"pruned={sj.get('pruned', 0)}, preserved={sj.get('preserved', sj.get('existing_videos', 0))} "
                            f"(auto_start={auto_st})!",
                        )
                except Exception as exc:
                    log("WARN", f"Dataset shard sync warning: {exc}")

            # 2. Verify Next.js Frontend UI on port 3000 is live and serving HTTP 200
            wait_for_frontend_ready(nextjs_url, timeout_s=180)

            # 3A. DEFAULT MODE (deploy_live): Keep deployed services running & finally print Backend + Frontend URLs!
            if mode == "deploy_live":
                save_active_pod_state(
                    pod_id,
                    created_by_ci=created_by_ci,
                    cleanup_action="keep",
                    deployed_keep_live=True,
                )
                # Save build log artifact for GitHub Actions history
                ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
                try:
                    raw_log = requests.get(f"{backend_url}/api/logs/raw", timeout=20).text
                    (ARTIFACTS_DIR / "deployment_build.log").write_text(raw_log, encoding="utf-8")
                except Exception:
                    pass

                write_deployment_step_summary(
                    pod_id=pod_id,
                    gpu_used=allocated_gpu,
                    nextjs_url=nextjs_url,
                    backend_url=backend_url,
                    kept_live=True,
                )
                print_final_deployment_urls(
                    pod_id=pod_id,
                    gpu_used=allocated_gpu,
                    nextjs_url=nextjs_url,
                    backend_url=backend_url,
                    kept_live=True,
                )
                return 0

            # 3B. ATTACHED SESSION MODE (deploy_and_attach): Stream runtime logs until Finish CI, export artifacts & cleanup
            save_active_pod_state(
                pod_id,
                created_by_ci=created_by_ci,
                cleanup_action=cleanup_action,
                deployed_keep_live=False,
            )
            print_final_deployment_urls(
                pod_id=pod_id,
                gpu_used=allocated_gpu,
                nextjs_url=nextjs_url,
                backend_url=backend_url,
                kept_live=True,
            )
            final_state = stream_runtime_logs_until_done(
                backend_url,
                start_cursor=api_cursor,
                max_runtime_min=session_max_min,
            )
            extracted, report_data, history_items = download_results(
                backend_url,
                include_previews=include_previews,
            )
            write_deployment_step_summary(
                pod_id=pod_id,
                gpu_used=allocated_gpu,
                nextjs_url=nextjs_url,
                backend_url=backend_url,
                kept_live=(cleanup_action == "keep"),
                extracted_files=extracted,
                report_data=report_data,
                history_items=history_items,
            )
            print_final_deployment_urls(
                pod_id=pod_id,
                gpu_used=allocated_gpu,
                nextjs_url=nextjs_url,
                backend_url=backend_url,
                kept_live=(cleanup_action == "keep"),
            )
            if final_state.get("phase") == "failed" or final_state.get("error"):
                return 1
            return 0
        finally:
            # Always persist latest build/process log as artifact when possible
            try:
                ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
                rl = requests.get(f"{backend_url}/api/logs/raw", timeout=10)
                if rl.status_code == 200 and rl.text:
                    (ARTIFACTS_DIR / "deployment_build.log").write_text(rl.text, encoding="utf-8")
            except Exception:
                pass
            perform_cleanup_from_state(client)


def main() -> int:
    parser = argparse.ArgumentParser(description="RunPod CI/CD Deployment & Live Build-Log Orchestrator")
    parser.add_argument("--cleanup-only", action="store_true", help="Cleanup failed/finished Pod from state file")
    parser.add_argument("--mode", default=None, help="deploy_live | deploy_and_attach | terminate_pod")
    args = parser.parse_args()
    try:
        return run_orchestrator(cleanup_only=args.cleanup_only, cli_mode=args.mode)
    except Exception as exc:
        log("FATAL", str(exc))
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print("::error title=Deploy stopped::" + str(exc).replace("\n", "%0A"), flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
