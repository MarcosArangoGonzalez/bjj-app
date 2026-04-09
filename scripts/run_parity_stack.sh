#!/usr/bin/env bash

set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
POC_ROOT="${POC_ROOT:-/home/marcos/Escritorio/bjj-video-recognition-poc-main}"
HOST_VIDEOS_DIR="${HOST_VIDEOS_DIR:-/tmp/storage/videos}"
CHROMA_DIR="${CHROMA_DIR:-/tmp/bjj-app-chroma}"
AI_IMAGE_NAME="${AI_IMAGE_NAME:-bjj-app-ai-service}"
AI_CONTAINER_NAME="${AI_CONTAINER_NAME:-bjj-app-ai-service-rag}"

if [[ -f "$ROOT_DIR/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT_DIR/.env"
  set +a
fi

WEBHOOK_SECRET_VALUE="${AI_WEBHOOK_SECRET:-${WEBHOOK_SECRET:-dev-secret-change-in-prod}}"
INTERNAL_SECRET_VALUE="${AI_INTERNAL_SECRET:-${INTERNAL_SECRET:-dev-internal-secret-2025}}"
GEMINI_API_KEY_VALUE="${GEMINI_API_KEY:-}"
ROBOFLOW_API_KEY_VALUE="${ROBOFLOW_API_KEY:-}"

if [[ ! -d "$POC_ROOT/python" ]]; then
  echo "[error] POC python directory not found: $POC_ROOT/python" >&2
  exit 1
fi

mkdir -p "$HOST_VIDEOS_DIR" "$CHROMA_DIR"
chmod 777 "$HOST_VIDEOS_DIR" "$CHROMA_DIR" 2>/dev/null || true

cd "$ROOT_DIR"

echo "[parity] Starting postgres + backend + frontend"
docker compose up -d postgres backend frontend

echo "[parity] Building ai-service image"
docker build -t "$AI_IMAGE_NAME" ./ai-service

if docker ps -a --format '{{.Names}}' | grep -Fxq "$AI_CONTAINER_NAME"; then
  echo "[parity] Recreating $AI_CONTAINER_NAME"
  docker rm -f "$AI_CONTAINER_NAME" >/dev/null
fi

echo "[parity] Starting ai-service container on :8082"
docker run -d \
  --name "$AI_CONTAINER_NAME" \
  --add-host host.docker.internal:host-gateway \
  -p 8082:8082 \
  -v "$HOST_VIDEOS_DIR:/app/videos" \
  -v "$CHROMA_DIR:/app/chroma_db" \
  -v "$POC_ROOT/python:/opt/poc-python:ro" \
  -e JAVA_CALLBACK_URL=http://host.docker.internal:8080/api/v1/analysis/webhook \
  -e AI_SERVICE_URL=http://host.docker.internal:8082 \
  -e INTERNAL_SECRET="$INTERNAL_SECRET_VALUE" \
  -e WEBHOOK_SECRET="$WEBHOOK_SECRET_VALUE" \
  -e GEMINI_API_KEY="$GEMINI_API_KEY_VALUE" \
  -e ROBOFLOW_API_KEY="$ROBOFLOW_API_KEY_VALUE" \
  -e PYTHON_PARITY_MODE=true \
  -e POC_PYTHON_DIR=/opt/poc-python \
  "$AI_IMAGE_NAME"

echo "[parity] Stack started"
echo "  backend:    http://localhost:8080/api/v1/health"
echo "  ai-service: http://localhost:8082/health"
echo "  frontend:   http://localhost:3000"
