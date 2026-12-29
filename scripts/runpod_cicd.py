#!/usr/bin/env python3
"""
RunPod CI/CD Pipeline Orchestrator for 6-Category Vehicle Counter + Next.js Live UI.

Responsibilities:
1. Provisions an on-demand RunPod GPU Pod (via RunPod REST API v2 with GraphQL fallback)
   across preferred GPU types, OR attaches to an existing RUNPOD_POD_ID.
2. Passes all GitHub Secrets (MODEL_LINK, VIDEO_LINKS, PER_VIDEO_CONFIG, HF_TOKEN, etc.)
   securely into the Pod runtime environment — never logging raw secrets.
3. Bootstraps the repository at exact commit SHA (supports private & public GitHub repos,
   pre-built Docker images, or local SSH tar upload) and launches BOTH:
     - Customizable Next.js Frontend UI  -> https://<pod_id>-3000.proxy.runpod.net
     - FastAPI GPU Engine & Log Streamer -> https://<pod_id>-8000.proxy.runpod.net
4. Streams 100% of real-time process logs (hardware, model/video download, CLIP check,
   per-video progress, completed 15-min interval tables, final survey summary) to CI/CD stdout.
5. Downloads all generated results (CSVs, TXTs, events, survey_summary.csv, preview MP4s,
   review_van_freight.zip, process.log) into ./cicd_artifacts/ for GitHub Actions upload.
6. Writes rich Markdown links & summary tables to $GITHUB_STEP_SUMMARY.
7. Reliably terminates or stops the RunPod Pod on completion, failure, or cancellation.
"""

from __future__ import annotations

import argparse
import io
import json
import os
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

DEFAULT_PYTORCH_IMAGE = "runpod/pytorch:2.4.0-py3.11-cuda12.4.1-devel-ubuntu22.04"
DEFAULT_GPU_FALLBACKS = [
    "NVIDIA L4",
    "NVIDIA GeForce RTX 4090",
    "NVIDIA RTX A5000",
    "NVIDIA RTX A4500",
    "NVIDIA A40",
    "NVIDIA GeForce RTX 3090",
]

# Environment keys forwarded from GitHub Secrets / CI env into the RunPod GPU container
FORWARDED_ENV_KEYS = [
    "MODEL_LINK",
    "MODEL_FILE",
    "CLASS_OVERRIDE",
    "VIDEO_LINKS",
    "PER_VIDEO_CONFIG",
    "DEFAULT_LINE",
    "DEFAULT_INBOUND",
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
    "FREIGHT_SWITCH",
    "SAVE_REVIEW",
    "HF_TOKEN",
    "GDRIVE_COOKIES_B64",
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
        """Tries each preferred GPU SKU until RunPod allocates a Pod. Returns (pod_id, allocated_gpu)."""
        last_err = "No GPU types provided"
        clouds = ["SECURE", "COMMUNITY"] if cloud_type.upper() == "ALL" else [cloud_type.upper()]

        for gpu_id in gpu_types:
            for cloud in clouds:
                # 1. Try RunPod REST API v2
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
                        v2_payload["dockerArgs"] = docker_start_cmd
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

                # 2. Fallback to GraphQL podFindAndDeployOnDemand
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
                    log("PROVISION", f"GPU '{gpu_id}' ({cloud}) unavailable, trying next candidate... ({last_err[:120]})")

        raise RuntimeError(f"Could not allocate any RunPod GPU Pod from {gpu_types}. Last error: {last_err}")

    def get_pod(self, pod_id: str) -> Dict[str, Any]:
        # Try REST v2 first
        try:
            r = self.session.get(f"{REST_V2_BASE}/pods/{pod_id}", timeout=30)
            if r.status_code == 200:
                data = r.json()
                return data.get("pod", data)
        except Exception:
            pass

        # Fallback GraphQL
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


def build_pod_env() -> Dict[str, str]:
    has_initial_videos = bool(os.environ.get("VIDEO_LINKS", "").strip())
    batch_auto_exit = os.environ.get("BATCH_EXIT_ON_FINISH", "true" if has_initial_videos else "false")
    env: Dict[str, str] = {
        "PYTHONUNBUFFERED": "1",
        "BACKEND_PORT": "8000",
        "FRONTEND_PORT": "3000",
        "ENABLE_NEXTJS_UI": "true",
        "AUTO_START": os.environ.get("AUTO_START", "true" if has_initial_videos else "false"),
        "BATCH_EXIT_ON_FINISH": batch_auto_exit,
    }
    for k in FORWARDED_ENV_KEYS:
        val = os.environ.get(k)
        if val is not None and str(val).strip() != "":
            env[k] = str(val).strip()
    return env


def build_git_bootstrap_cmd() -> Optional[str]:
    """Builds a self-contained container startup command when running from a GitHub repo."""
    custom_image = os.environ.get("RUNPOD_IMAGE", "").strip()
    if custom_image:
        # Custom Dockerfile already has /app/scripts/runpod_bootstrap.sh as CMD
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
        "rm -rf /workspace/app; "
        f"git clone {shlex.quote(git_url)} /workspace/app && "
        "cd /workspace/app && "
        f"{checkout_part}"
        "chmod +x scripts/runpod_bootstrap.sh && "
        "WORK_DIR=/workspace/outputs exec ./scripts/runpod_bootstrap.sh"
        "'"
    )
    return script


def generate_ephemeral_ssh_key(tmp_dir: Path) -> Tuple[Path, str]:
    key_path = tmp_dir / "id_ed25519"
    subprocess.run(
        ["ssh-keygen", "-t", "ed25519", "-N", "", "-f", str(key_path), "-q"],
        check=True,
    )
    pub_key = (tmp_dir / "id_ed25519.pub").read_text(encoding="utf-8").strip()
    return key_path, pub_key


def extract_direct_ssh(pod_info: Dict[str, Any]) -> Optional[Tuple[str, int]]:
    runtime = pod_info.get("runtime") or {}
    for p in runtime.get("ports") or []:
        if p.get("privatePort") == 22 and p.get("isIpPublic") and p.get("ip") and p.get("publicPort"):
            return str(p["ip"]), int(p["publicPort"])
    return None


def upload_local_workspace_over_ssh(ip: str, port: int, key_path: Path, pod_env: Dict[str, str]) -> None:
    """Used when running scripts/runpod_cicd.py locally without a GitHub repository URL."""
    repo_root = Path(__file__).resolve().parent.parent
    buf = io.BytesIO()
    exclude = {".git", "node_modules", ".next", "outputs", "tmp", "cicd_artifacts", "__pycache__"}

    def _filter(ti: tarfile.TarInfo) -> Optional[tarfile.TarInfo]:
        parts = Path(ti.name).parts
        if any(p in exclude or p.endswith(".ipynb") for p in parts):
            return None
        return ti

    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for item in ("backend", "frontend", "scripts", ".env.example"):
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
    log("SSH", f"Uploading local workspace ({len(archive_bytes) / 1024:.1f} KB) to root@{ip}:{port}...")
    subprocess.run(
        ssh_base + ["mkdir -p /workspace/app /workspace/outputs && tar -xzf - -C /workspace/app"],
        input=archive_bytes,
        check=True,
    )
    env_exports = "\n".join(f"export {k}={shlex.quote(v)}" for k, v in pod_env.items())
    launch_cmd = (
        f"cat << 'EOF' > /workspace/app/.run_env.sh\n{env_exports}\nEOF\n"
        "nohup bash -lc 'source /workspace/app/.run_env.sh && cd /workspace/app && chmod +x scripts/runpod_bootstrap.sh && WORK_DIR=/workspace/outputs ./scripts/runpod_bootstrap.sh' >/workspace/outputs/nohup.log 2>&1 &"
    )
    subprocess.run(ssh_base + [launch_cmd], check=True)


def wait_for_backend_ready(backend_url: str, timeout_s: int = 900) -> None:
    log("WAIT", f"Waiting for RunPod GPU Backend & Next.js UI boot on {backend_url} ...")
    deadline = time.time() + timeout_s
    last_status_code = None
    while time.time() < deadline:
        try:
            r = requests.get(f"{backend_url}/api/health", timeout=10)
            last_status_code = r.status_code
            if r.status_code == 200:
                data = r.json()
                log("READY", f"Backend API is ONLINE! Phase={data.get('phase')} | GPUs={data.get('num_gpus')}")
                return
        except requests.RequestException:
            pass
        time.sleep(5)
    raise TimeoutError(
        f"Timed out after {timeout_s}s waiting for {backend_url}/api/health (last HTTP status: {last_status_code})."
    )


def stream_pipeline_logs_until_done(backend_url: str, max_runtime_min: int = 360) -> Dict[str, Any]:
    """Polls /api/logs incrementally and prints every single log line in real time to CI/CD console."""
    cursor = 0
    deadline = time.time() + max_runtime_min * 60
    consecutive_errors = 0

    print("\n" + "=" * 78, flush=True)
    print(" LIVE RUNPOD GPU PROCESS LOG STREAM", flush=True)
    print("=" * 78, flush=True)

    while time.time() < deadline:
        try:
            r = requests.get(f"{backend_url}/api/logs", params={"since": cursor, "limit": 500}, timeout=20)
            if r.status_code == 200:
                consecutive_errors = 0
                payload = r.json()
                entries = payload.get("entries") or []
                for entry in entries:
                    print(entry.get("formatted") or entry.get("message", ""), flush=True)
                    cursor = max(cursor, int(entry.get("seq", cursor)))

                if payload.get("finished_all"):
                    # Drain any trailing lines once more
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

    raise TimeoutError(f"Pipeline exceeded maximum runtime of {max_runtime_min} minutes.")


def download_results_and_write_summary(
    backend_url: str,
    nextjs_url: str,
    pod_id: str,
    gpu_used: str,
    include_previews: bool = True,
) -> None:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    zip_url = f"{backend_url}/api/download_all.zip"
    params = {
        "include_previews": "true" if include_previews else "false",
        "include_review": "true",
    }
    log("ARTIFACT", f"Downloading all CSVs, summaries, logs, and previews from {zip_url} ...")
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
    log("ARTIFACT", f"Downloaded & extracted {len(extracted)} output file(s) to {ARTIFACTS_DIR}: {', '.join(extracted)}")

    # Build GitHub Actions Step Summary Markdown
    report_data: Dict[str, Any] = {}
    history_items: List[Dict[str, Any]] = []
    try:
        res_r = requests.get(f"{backend_url}/api/results", timeout=20)
        if res_r.status_code == 200:
            res_json = res_r.json()
            report_data = res_json.get("report") or {}
            history_items = res_json.get("history") or []
    except Exception:
        pass

    md_lines = [
        "## RunPod GPU 6-Category Vehicle Counter — Run Summary",
        "",
        "| Resource | Value |",
        "| :--- | :--- |",
        f"| **RunPod Pod ID** | `{pod_id}` |",
        f"| **Allocated GPU** | `{gpu_used}` |",
        f"| **Customizable Next.js Frontend UI** | [{nextjs_url}]({nextjs_url}) |",
        f"| **FastAPI Telemetry & Docs** | [{backend_url}/docs]({backend_url}/docs) |",
        "",
    ]

    survey_rows = report_data.get("survey_summary") or []
    if survey_rows:
        in_hdr = report_data.get("inbound_header", "INBOUND")
        out_hdr = report_data.get("outbound_header", "OUTBOUND")
        md_lines.extend(
            [
                "### Classified Survey Summary (All Videos)",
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

    pv_rows = report_data.get("per_video_totals") or []
    if pv_rows:
        md_lines.extend(
            [
                "### Per-Video Directional Totals",
                "",
                "| Video # | Direction | Car | Van | Motorbike | Three-wheel | Bus | Freight | Total |",
                "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for r in pv_rows:
            md_lines.append(
                f"| Video {r.get('video')} | {r.get('direction')} | {r.get('Car', 0)} | {r.get('Van', 0)} | "
                f"{r.get('Motorbike', 0)} | {r.get('Three-wheel', 0)} | {r.get('Bus', 0)} | {r.get('Freight', 0)} | **{r.get('Total', 0)}** |"
            )
        md_lines.append("")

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

    md_lines.append("### Saved Output Artifacts")
    for fname in extracted:
        md_lines.append(f"- `{fname}`")

    append_step_summary("\n".join(md_lines))


def save_active_pod_state(pod_id: str, created_by_ci: bool, cleanup_action: str) -> None:
    STATE_FILE.write_text(
        json.dumps(
            {
                "pod_id": pod_id,
                "created_by_ci": created_by_ci,
                "cleanup_action": cleanup_action,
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

    pod_id = state.get("pod_id")
    created_by_ci = bool(state.get("created_by_ci"))
    action = str(state.get("cleanup_action") or "terminate").lower()
    if not pod_id:
        return

    if not created_by_ci and action == "terminate":
        # Protect pre-existing user pods from accidental deletion unless explicitly requested
        action = os.environ.get("EXISTING_POD_CLEANUP_ACTION", "keep").lower()

    try:
        if action == "terminate":
            log("CLEANUP", f"Terminating on-demand RunPod Pod {pod_id} so zero GPU credits are wasted...")
            client.terminate_pod(pod_id)
            log("CLEANUP", f"Pod {pod_id} terminated.")
        elif action == "stop":
            log("CLEANUP", f"Stopping RunPod Pod {pod_id}...")
            client.stop_pod(pod_id)
            log("CLEANUP", f"Pod {pod_id} stopped.")
        else:
            log("CLEANUP", f"Leaving RunPod Pod {pod_id} running (cleanup_action='{action}').")
    except Exception as exc:
        log("WARN", f"Cleanup API warning for Pod {pod_id}: {exc}")
    finally:
        STATE_FILE.unlink(missing_ok=True)


def run_orchestrator(cleanup_only: bool = False) -> int:
    api_key = os.environ.get("RUNPOD_API_KEY", "").strip()
    client = RunPodClient(api_key)

    if cleanup_only:
        perform_cleanup_from_state(client)
        return 0

    # Validate required secrets early before spending GPU credits (VIDEO_LINKS is added via Next.js Frontend, NOT required as secret!)
    if not os.environ.get("MODEL_LINK", "").strip():
        raise ValueError("MODEL_LINK secret is empty! Add MODEL_LINK to GitHub Secrets.")

    session_max_min = int(float(os.environ.get("SESSION_MAX_MIN", "180") or "180"))
    cleanup_action = os.environ.get("RUNPOD_CLEANUP_ACTION", "terminate").strip().lower() or "terminate"
    keep_alive_min = float(os.environ.get("KEEP_ALIVE_MIN", "0") or "0")
    include_previews = os.environ.get("DOWNLOAD_PREVIEWS", "true").strip().lower() in ("1", "true", "yes")

    existing_pod_id = os.environ.get("RUNPOD_POD_ID", "").strip()
    gpu_types_raw = os.environ.get("RUNPOD_GPU_TYPES", "") or os.environ.get("RUNPOD_GPU_TYPE", "")
    gpu_types = [g.strip() for g in gpu_types_raw.split(",") if g.strip()] or list(DEFAULT_GPU_FALLBACKS)
    cloud_type = os.environ.get("RUNPOD_CLOUD_TYPE", "ALL").strip() or "ALL"
    disk_gb = int(os.environ.get("RUNPOD_DISK_GB", "60") or "60")
    image = os.environ.get("RUNPOD_IMAGE", "").strip() or DEFAULT_PYTORCH_IMAGE

    pod_env = build_pod_env()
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
            log("SIGNAL", f"Received signal {signum} — cleaning up RunPod Pod...")
            perform_cleanup_from_state(client)
            sys.exit(130)

        signal.signal(signal.SIGINT, _handle_sig)
        signal.signal(signal.SIGTERM, _handle_sig)

        created_by_ci = False
        allocated_gpu = "Existing Pod"
        if existing_pod_id:
            pod_id = existing_pod_id
            log("POD", f"Using existing RunPod Pod: {pod_id}")
            client.start_pod(pod_id)
            save_active_pod_state(pod_id, created_by_ci=False, cleanup_action=cleanup_action)
        else:
            run_num = os.environ.get("GITHUB_RUN_NUMBER", str(int(time.time()) % 10000))
            pod_name = f"vehicle-counter-ci-{run_num}"
            log("PROVISION", f"Requesting on-demand RunPod GPU Pod (candidates: {gpu_types}, disk: {disk_gb}GB)...")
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
            save_active_pod_state(pod_id, created_by_ci=True, cleanup_action=cleanup_action)
            log("PROVISION", f"Allocated RunPod Pod ID: {pod_id} on {allocated_gpu}")

        nextjs_url = f"https://{pod_id}-3000.proxy.runpod.net"
        backend_url = f"https://{pod_id}-8000.proxy.runpod.net"

        print("\n" + "*" * 78, flush=True)
        print(f"  RUNPOD POD ID              : {pod_id} ({allocated_gpu})", flush=True)
        print(f"  NEXT.JS FRONTEND UI        : {nextjs_url}", flush=True)
        print(f"  ADD VIDEO URLS IN UI       : Open {nextjs_url} -> Paste Video URLs & Select Direction Mode", flush=True)
        print(f"  FINISH & EXPORT TO CI/CD   : Click 'Finish Session' in Next.js UI when done (max {session_max_min}m)", flush=True)
        print(f"  FASTAPI TELEMETRY & DOCS   : {backend_url}/docs", flush=True)
        print("*" * 78 + "\n", flush=True)

        gh_notice(
            "Live Customizable Next.js Dashboard Ready",
            f"Open Next.js Live UI: {nextjs_url} | Pod ID: {pod_id} ({allocated_gpu})",
        )

        try:
            # If running locally without GitHub repo URL or custom Docker image, upload workspace via SSH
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

            # Wait for FastAPI + Next.js bootstrap & stream full real-time process logs
            wait_for_backend_ready(backend_url, timeout_s=900)
            final_state = stream_pipeline_logs_until_done(backend_url, max_runtime_min=session_max_min)

            # Always download outputs & write Step Summary even if partial
            download_results_and_write_summary(
                backend_url=backend_url,
                nextjs_url=nextjs_url,
                pod_id=pod_id,
                gpu_used=allocated_gpu,
                include_previews=include_previews,
            )

            if final_state.get("phase") == "failed" or final_state.get("error"):
                log("ERROR", f"Pipeline reported error: {final_state.get('error')}")
                return 1

            if keep_alive_min > 0:
                log(
                    "KEEPALIVE",
                    f"Keeping Next.js Live UI ({nextjs_url}) online for {keep_alive_min:.1f} minutes as requested...",
                )
                time.sleep(keep_alive_min * 60.0)

            log("SUCCESS", "Vehicle counting CI/CD pipeline completed successfully!")
            return 0
        finally:
            if created_by_ci or existing_pod_id:
                perform_cleanup_from_state(client)


def main() -> int:
    parser = argparse.ArgumentParser(description="RunPod CI/CD GPU Pipeline Orchestrator")
    parser.add_argument(
        "--cleanup-only",
        action="store_true",
        help="Emergency post-step cleanup: stops/terminates active Pod recorded in .runpod_active_pod.json",
    )
    args = parser.parse_args()
    try:
        return run_orchestrator(cleanup_only=args.cleanup_only)
    except Exception as exc:
        log("FATAL", str(exc))
        return 1


if __name__ == "__main__":
    sys.exit(main())
