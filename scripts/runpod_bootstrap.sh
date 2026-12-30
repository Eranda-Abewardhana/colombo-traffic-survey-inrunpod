#!/usr/bin/env bash
set -euo pipefail

export PYTHONUNBUFFERED=1
export DEBIAN_FRONTEND=noninteractive
export PIP_BREAK_SYSTEM_PACKAGES=1

APP_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$APP_ROOT"

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"
WORK_DIR="${WORK_DIR:-$APP_ROOT/outputs}"
mkdir -p "$WORK_DIR"
: > "$WORK_DIR/bootstrap.log"
exec > >(tee -a "$WORK_DIR/bootstrap.log") 2>&1

# Start early stdlib HTTP log server on BACKEND_PORT so CI/CD streams 100% of live build logs immediately!
BOOT_SRV_PID=""
if [ -f "$APP_ROOT/scripts/bootstrap_log_server.py" ]; then
  python3 -u "$APP_ROOT/scripts/bootstrap_log_server.py" \
    --host 0.0.0.0 \
    --port "${BACKEND_PORT}" \
    --log-file "$WORK_DIR/bootstrap.log" >/dev/null 2>&1 &
  BOOT_SRV_PID="$!"
fi

stop_boot_server() {
  if [ -n "$BOOT_SRV_PID" ] && kill -0 "$BOOT_SRV_PID" 2>/dev/null; then
    kill "$BOOT_SRV_PID" 2>/dev/null || true
    wait "$BOOT_SRV_PID" 2>/dev/null || true
    BOOT_SRV_PID=""
    sleep 0.4
  fi
}

echo "======================================================================"
echo " RunPod GPU 6-Category Vehicle Counter — Deployment & Build Starting"
echo " Workspace : $APP_ROOT"
echo " Outputs   : $WORK_DIR"
echo " Deploy SHA: ${DEPLOY_SHA:-unknown}"
echo " API Port  : $BACKEND_PORT  |  Next.js UI Port : $FRONTEND_PORT"
echo "======================================================================"

# 1. Log NVIDIA GPU hardware & verify /workspace disk headroom
echo "[BUILD 1/6] Inspecting NVIDIA GPU hardware, CUDA drivers & /workspace disk..."
if command -v nvidia-smi >/dev/null 2>&1; then
  nvidia-smi --query-gpu=index,name,memory.total,driver_version --format=csv,noheader || true
else
  echo "[BUILD 1/6] WARNING: nvidia-smi not found (CPU mode)"
fi
rm -rf /workspace/cache/review /workspace/cache/live "$WORK_DIR"/preview_*.mp4 2>/dev/null || true
if [ -d /workspace ]; then
  FREE_KB="$(df -Pk /workspace 2>/dev/null | tail -n 1 | tr -s ' ' | cut -d ' ' -f 4)"
  if [ "${FREE_KB:-99999999}" -lt 20971520 ] && [ -d /workspace/cache/videos ]; then
    echo "[BUILD 1/6] Low /workspace free space (<20 GB) — clearing raw video cache (completed History preserved)..."
    rm -rf /workspace/cache/videos/* 2>/dev/null || true
  fi
  df -h /workspace || true
fi

# 2. Ensure FFmpeg & curl exist
echo "[BUILD 2/6] Verifying system dependencies (ffmpeg, curl, ca-certificates)..."
if ! command -v ffmpeg >/dev/null 2>&1 || ! command -v curl >/dev/null 2>&1; then
  apt-get update && apt-get install -y --no-install-recommends ffmpeg curl ca-certificates xz-utils
else
  echo "[BUILD 2/6] ffmpeg and curl already present."
fi

# 2b. Optional authenticated rclone setup (750 GB/day Google Drive API quota — bypasses anonymous gdown limits!)
if [ -n "${RCLONE_CONF_B64:-}" ]; then
  echo "[BUILD 2/6] Configuring authenticated rclone from RCLONE_CONF_B64..."
  mkdir -p "$HOME/.config/rclone"
  python3 -c 'import base64, os, pathlib; p=pathlib.Path.home()/".config"/"rclone"/"rclone.conf"; p.write_bytes(base64.b64decode(os.environ["RCLONE_CONF_B64"].strip()).lstrip(b"\xef\xbb\xbf").replace(b"\r\n", b"\n")); os.chmod(p, 0o600)' || echo "[BUILD 2/6] WARNING: Could not decode RCLONE_CONF_B64"
  if ! command -v rclone >/dev/null 2>&1; then
    echo "[BUILD 2/6] Installing rclone binary..."
    curl -fsSL https://rclone.org/install.sh | bash || echo "[BUILD 2/6] WARNING: rclone install failed"
  fi
  if command -v rclone >/dev/null 2>&1; then
    echo "[BUILD 2/6] rclone version: $(rclone version | head -n 1) | remotes: $(rclone listremotes | tr '\n' ' ')"
  fi
else
  echo "[BUILD 2/6] RCLONE_CONF_B64 not set (using local /workspace/videos or fallback downloader)."
fi

# 3. Ensure Node.js >= 20 is installed for Next.js 15
echo "[BUILD 3/6] Verifying Node.js 20+ runtime for Next.js 15..."
NEED_NODE=0
if ! command -v node >/dev/null 2>&1; then
  NEED_NODE=1
else
  NODE_MAJOR="$(node -p 'process.versions.node.split(".")[0]')"
  if [ "${NODE_MAJOR:-0}" -lt 20 ]; then
    NEED_NODE=1
  fi
fi

if [ "$NEED_NODE" -eq 1 ]; then
  NODE_VER="v20.18.3"
  echo "[BUILD 3/6] Downloading & installing Node.js ${NODE_VER}..."
  curl -fsSL "https://nodejs.org/dist/${NODE_VER}/node-${NODE_VER}-linux-x64.tar.xz" \
    | tar -xJ -C /usr/local --strip-components=1
fi
echo "[BUILD 3/6] Runtime versions: Node $(node -v) | npm $(npm -v) | $(python3 --version)"

# 4. Install Python dependencies (shows full pip build & wheel installation logs)
echo "[BUILD 4/6] Verifying PyTorch CUDA architecture & installing Python GPU packages..."
if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi --query-gpu=name --format=csv,noheader | grep -Eqi "5090|5080"; then
  if ! python3 -c "import torch; assert any('120' in a for a in torch.cuda.get_arch_list())" >/dev/null 2>&1; then
    echo "[BUILD 4/6] RTX 50-series (Blackwell sm_120) detected — upgrading PyTorch to CUDA 12.8 (+cu128)..."
    python3 -m pip install --no-cache-dir --upgrade torch torchvision --index-url https://download.pytorch.org/whl/cu128
  else
    echo "[BUILD 4/6] PyTorch native Blackwell sm_120 (CUDA 12.8+) support verified!"
  fi
fi
if [ ! -f "$APP_ROOT/.deps_installed" ] || [ "${FORCE_PIP_INSTALL:-false}" = "true" ]; then
  python3 -m pip install --no-cache-dir --progress-bar off -r "$APP_ROOT/backend/requirements.txt"
  touch "$APP_ROOT/.deps_installed"
else
  echo "[BUILD 4/6] Python GPU packages pre-installed in container image."
fi

# 5. Build & launch customizable Next.js Frontend UI on port 3000
FRONTEND_PID=""
if [ "${ENABLE_NEXTJS_UI:-true}" = "true" ]; then
  pushd "$APP_ROOT/frontend" >/dev/null
  if [ ! -d "node_modules" ]; then
    echo "[BUILD 5/6] Installing Next.js frontend npm packages..."
    npm install --no-audit --no-fund
  fi
  if [ ! -d ".next" ] || [ "${FORCE_NEXT_BUILD:-false}" = "true" ]; then
    echo "[BUILD 5/6] Running production Next.js build (next build)..."
    INTERNAL_BACKEND_URL="http://127.0.0.1:${BACKEND_PORT}" npm run build
  fi
  echo "[BUILD 6/6] Starting Next.js UI server on 0.0.0.0:${FRONTEND_PORT}..."
  INTERNAL_BACKEND_URL="http://127.0.0.1:${BACKEND_PORT}" \
    nohup npm run start -- -p "${FRONTEND_PORT}" -H 0.0.0.0 >"$WORK_DIR/nextjs_ui.log" 2>&1 &
  FRONTEND_PID="$!"
  popd >/dev/null
fi

cleanup() {
  stop_boot_server
  if [ -n "$FRONTEND_PID" ] && kill -0 "$FRONTEND_PID" 2>/dev/null; then
    echo "[SHUTDOWN] Stopping Next.js UI server (PID $FRONTEND_PID)..."
    kill "$FRONTEND_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

# Hand over port 8000 from early build-log server to FastAPI/Uvicorn
echo "[BUILD 6/6] Handing port ${BACKEND_PORT} over to FastAPI GPU Vehicle Counter Engine..."
stop_boot_server

EXTRA_ARGS=()
if [ "${BATCH_EXIT_ON_FINISH:-false}" = "true" ]; then
  EXTRA_ARGS+=("--exit-when-done")
fi

python3 -u -m backend.main --host 0.0.0.0 --port "${BACKEND_PORT}" "${EXTRA_ARGS[@]}"
