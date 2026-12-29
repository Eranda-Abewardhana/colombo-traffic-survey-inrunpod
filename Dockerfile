FROM runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PIP_BREAK_SYSTEM_PACKAGES=1 \
    BACKEND_PORT=8000 \
    FRONTEND_PORT=3000 \
    WORK_DIR=/workspace/outputs

# Install FFmpeg, curl, OpenSSH server, and Node.js 20 LTS
RUN apt-get update && apt-get install -y --no-install-recommends \
      ffmpeg \
      curl \
      ca-certificates \
      xz-utils \
      openssh-server \
      git \
    && curl -fsSL https://nodejs.org/dist/v20.18.3/node-v20.18.3-linux-x64.tar.xz \
       | tar -xJ -C /usr/local --strip-components=1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python GPU backend packages
COPY backend/requirements.txt /app/backend/requirements.txt
RUN python3 -m pip install --no-cache-dir --upgrade pip \
    && python3 -m pip install --no-cache-dir -r /app/backend/requirements.txt \
    && touch /app/.deps_installed

# Install & pre-build Next.js frontend UI
COPY frontend/package.json /app/frontend/package.json
RUN cd /app/frontend && npm install --no-audit --no-fund

COPY frontend /app/frontend
RUN cd /app/frontend && INTERNAL_BACKEND_URL="http://127.0.0.1:8000" npm run build

# Copy backend & runtime scripts
COPY backend /app/backend
COPY scripts /app/scripts
RUN chmod +x /app/scripts/runpod_bootstrap.sh /app/scripts/bootstrap_log_server.py

EXPOSE 8000 3000 22

CMD ["/bin/bash", "-c", "if [ -n \"${PUBLIC_KEY:-}\" ]; then mkdir -p ~/.ssh && chmod 700 ~/.ssh && echo \"$PUBLIC_KEY\" >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys && service ssh start || true; fi; exec /app/scripts/runpod_bootstrap.sh"]
