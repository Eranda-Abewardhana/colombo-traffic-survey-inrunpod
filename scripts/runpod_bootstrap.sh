#!/usr/bin/env bash
set -euo pipefail

export PYTHONUNBUFFERED=1
export DEBIAN_FRONTEND=noninteractive

APP_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$APP_ROOT"

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"
WORK_DIR="${WORK_DIR:-$APP_ROOT/outputs}"
mkdir -p "$WORK_DIR"
exec > >(tee -a "$WORK_DIR/bootstrap.log") 2>&1

echo "======================================================================"
echo " RunPod GPU 6-Category Vehicle Counter — Bootstrap Starting"
echo " Workspace : $APP_ROOT"
echo " Outputs   : $WORK_DIR"
echo " API Port  : $BACKEND_PORT  |  Next.js UI Port : $FRONTEND_PORT"
echo "======================================================================"

# 1. Log NVIDIA GPU hardware
if command -v nvidia-smi >/dev/null 2>&1; then
  echo "[BOOTSTRAP] NVIDIA GPU Inventory:"
  nvidia-smi --query-gpu=index,name,memory.total,driver_version --format=csv,noheader || true
else
  echo "[BOOTSTRAP] WARNING: nvidia-smi not found (CPU mode)"
fi

# 2. Ensure FFmpeg & curl exist
if ! command -v ffmpeg >/dev/null 2>&1 || ! command -v curl >/dev/null 2>&1; then
  echo "[BOOTSTRAP] Installing system packages (ffmpeg, curl, ca-certificates)..."
  apt-get update -qq && apt-get install -y -qq --no-install-recommends ffmpeg curl ca-certificates xz-utils >/dev/null
fi

# 3. Ensure Node.js >= 20 is installed for Next.js 15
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
  echo "[BOOTSTRAP] Installing Node.js ${NODE_VER} binary into /usr/local..."
  curl -fsSL "https://nodejs.org/dist/${NODE_VER}/node-${NODE_VER}-linux-x64.tar.xz" \
    | tar -xJ -C /usr/local --strip-components=1
fi
echo "[BOOTSTRAP] Node.js $(node -v) | npm $(npm -v) | Python $(python3 --version)"

# 4. Install Python dependencies (fast no-op if pre-installed in Docker image)
if [ ! -f "$APP_ROOT/.deps_installed" ] || [ "${FORCE_PIP_INSTALL:-false}" = "true" ]; then
  echo "[BOOTSTRAP] Verifying Python GPU backend dependencies..."
  python3 -m pip install --no-cache-dir -q --upgrade pip
  python3 -m pip install --no-cache-dir -r "$APP_ROOT/backend/requirements.txt"
  touch "$APP_ROOT/.deps_installed"
fi

# 5. Build & launch customizable Next.js Frontend UI on port 3000
FRONTEND_PID=""
if [ "${ENABLE_NEXTJS_UI:-true}" = "true" ]; then
  pushd "$APP_ROOT/frontend" >/dev/null
  if [ ! -d "node_modules" ]; then
    echo "[BOOTSTRAP] Installing Next.js frontend dependencies..."
    npm install --no-audit --no-fund --loglevel=error
  fi
  if [ ! -d ".next" ] || [ "${FORCE_NEXT_BUILD:-false}" = "true" ]; then
    echo "[BOOTSTRAP] Building production Next.js customizable UI..."
    INTERNAL_BACKEND_URL="http://127.0.0.1:${BACKEND_PORT}" npm run build
  fi
  echo "[BOOTSTRAP] Starting Next.js UI server on 0.0.0.0:${FRONTEND_PORT}..."
  INTERNAL_BACKEND_URL="http://127.0.0.1:${BACKEND_PORT}" \
    nohup npm run start -- -p "${FRONTEND_PORT}" -H 0.0.0.0 >"$WORK_DIR/nextjs_ui.log" 2>&1 &
  FRONTEND_PID="$!"
  popd >/dev/null
fi

cleanup() {
  if [ -n "$FRONTEND_PID" ] && kill -0 "$FRONTEND_PID" 2>/dev/null; then
    echo "[BOOTSTRAP] Stopping Next.js UI server (PID $FRONTEND_PID)..."
    kill "$FRONTEND_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

if [ -n "${RUNPOD_POD_ID:-}" ]; then
  echo "======================================================================"
  echo " LIVE CUSTOMIZABLE NEXT.JS UI : https://${RUNPOD_POD_ID}-${FRONTEND_PORT}.proxy.runpod.net"
  echo " LIVE FASTAPI BACKEND / DOCS  : https://${RUNPOD_POD_ID}-${BACKEND_PORT}.proxy.runpod.net/docs"
  echo "======================================================================"
fi

# 6. Run GPU Vehicle Counting Backend
EXTRA_ARGS=()
if [ "${BATCH_EXIT_ON_FINISH:-false}" = "true" ]; then
  EXTRA_ARGS+=("--exit-when-done")
fi

echo "[BOOTSTRAP] Launching Python GPU Vehicle Counter Engine..."
python3 -u -m backend.main --host 0.0.0.0 --port "${BACKEND_PORT}" "${EXTRA_ARGS[@]}"
