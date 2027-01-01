#!/usr/bin/env bash
# Runs on the GPU pod: starts the progress page at once, installs the packages, then runs the training steps.
# Afterwards it follows the Git branch: a new commit is loaded here without restarting the pod, because a pod
# without a volume loses its frames, labels and models in a restart. Finished steps are not repeated.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

export TRAIN_ROOT="${TRAIN_ROOT:-/workspace/training}" PYTHONUNBUFFERED=1 PIP_BREAK_SYSTEM_PACKAGES=1 DEBIAN_FRONTEND=noninteractive
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export DEPLOY_SHA="${DEPLOY_SHA:-$(git rev-parse HEAD)}" TRAIN_BRANCH="${TRAIN_BRANCH:-}"
mkdir -p "$TRAIN_ROOT"
LOG="$TRAIN_ROOT/pipeline.log"
PAGE_PID="" WORK_PID=""

state() { echo "{\"sha\": \"$DEPLOY_SHA\", \"branch\": \"$TRAIN_BRANCH\", \"state\": \"$1\", \"failed_stage\": \"${2:-}\", \"started\": $(date +%s)}" > "$TRAIN_ROOT/run.json"; }
free_kb() { df -Pk "$1" 2>/dev/null | awk 'NR==2 {print $4}'; }

start_page() {
  [ -n "$PAGE_PID" ] && kill "$PAGE_PID" 2>/dev/null && wait "$PAGE_PID" 2>/dev/null
  python3 -u -m training.monitor --port "${MONITOR_PORT:-8000}" > "$TRAIN_ROOT/monitor.log" 2>&1 &
  PAGE_PID=$!
}

work() {
  nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
  df -h / /workspace 2>/dev/null
  if ! python3 -m pip install --no-cache-dir --progress-bar off -q -r training/requirements.txt supervision==0.27.0 "pandas>=2.2.0" "scipy>=1.11.0"; then
    echo "FAILED: the Python packages could not be installed"
    state failed setup
    return 1
  fi
  if [ -n "${RCLONE_CONF_B64:-}" ] && ! command -v rclone >/dev/null; then
    (apt-get update -qq && apt-get install -y -qq unzip) >/dev/null 2>&1
    curl -fsSL https://rclone.org/install.sh | bash >/dev/null 2>&1 || echo "rclone could not be installed"
  fi
  if ! python3 -c "import torch; assert torch.cuda.is_available(); print('PyTorch', torch.__version__, 'on', torch.cuda.get_device_name(0))"; then
    echo "FAILED: PyTorch cannot use the GPU"
    state failed setup
    return 1
  fi
  python3 -u -m training.pipeline
}

start_work() {
  state installing
  : > "$LOG"
  set -m  # own process group, so that stopping it also stops the training and its data loaders
  work >> "$LOG" 2>&1 &
  WORK_PID=$!
  set +m
}

# The labelling models need about 20 GB: keep them on the disk with the most space.
if [ "$(free_kb /workspace)" -gt "$(free_kb /)" ]; then export HF_HOME=/workspace/hf_cache; else export HF_HOME=/root/hf_cache; fi
start_work
start_page

while [ -n "$TRAIN_BRANCH" ]; do
  sleep 30
  git fetch -q origin "$TRAIN_BRANCH" 2>/dev/null || continue
  new="$(git rev-parse FETCH_HEAD)"
  [ "$new" = "$(git rev-parse HEAD)" ] && continue
  echo "Loading commit $new"
  kill -TERM -- "-$WORK_PID" 2>/dev/null
  sleep 5
  kill -KILL -- "-$WORK_PID" 2>/dev/null
  wait "$WORK_PID" 2>/dev/null
  git checkout -q --force "$new" || continue
  export DEPLOY_SHA="$new"
  start_work
  start_page
done
wait
