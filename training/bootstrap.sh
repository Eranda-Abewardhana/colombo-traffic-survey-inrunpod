#!/usr/bin/env bash
# Runs on the GPU pod: starts the progress page at once, installs the packages, then runs the training steps.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

export TRAIN_ROOT="${TRAIN_ROOT:-/workspace/training}" PYTHONUNBUFFERED=1 PIP_BREAK_SYSTEM_PACKAGES=1 DEBIAN_FRONTEND=noninteractive
mkdir -p "$TRAIN_ROOT"
LOG="$TRAIN_ROOT/pipeline.log"
echo "{\"sha\": \"${DEPLOY_SHA:-}\", \"state\": \"installing\", \"started\": $(date +%s)}" > "$TRAIN_ROOT/run.json"
: > "$LOG"
nohup python3 -u -m training.monitor --port "${MONITOR_PORT:-8000}" > "$TRAIN_ROOT/monitor.log" 2>&1 &

{
  nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
  df -h / /workspace 2>/dev/null
  # The labelling models need about 20 GB: keep them on the disk with the most space.
  free_kb() { df -Pk "$1" 2>/dev/null | awk 'NR==2 {print $4}'; }
  if [ "$(free_kb /workspace)" -gt "$(free_kb /)" ]; then export HF_HOME=/workspace/hf_cache; else export HF_HOME=/root/hf_cache; fi
  echo "Model cache: $HF_HOME"
  python3 -m pip install --no-cache-dir --progress-bar off -q -r training/requirements.txt supervision==0.27.0 "pandas>=2.2.0" "scipy>=1.11.0"
  if [ -n "${RCLONE_CONF_B64:-}" ] && ! command -v rclone >/dev/null; then
    (apt-get update -qq && apt-get install -y -qq unzip) >/dev/null 2>&1
    curl -fsSL https://rclone.org/install.sh | bash >/dev/null 2>&1 || echo "rclone could not be installed"
  fi
  if ! python3 -c "import torch; assert torch.cuda.is_available(); print('PyTorch', torch.__version__, 'on', torch.cuda.get_device_name(0))"; then
    echo "FAILED: PyTorch cannot use the GPU"
    echo "{\"sha\": \"${DEPLOY_SHA:-}\", \"state\": \"failed\", \"failed_stage\": \"setup\"}" > "$TRAIN_ROOT/run.json"
    exit 1
  fi
  python3 -u -m training.pipeline
} >> "$LOG" 2>&1
