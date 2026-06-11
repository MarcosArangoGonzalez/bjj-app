#!/usr/bin/env bash

set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
POC_ROOT="${POC_ROOT:-/home/marcos/Escritorio/bjj-video-recognition-poc-main}"
HOST_VIDEOS_DIR="${HOST_VIDEOS_DIR:-/tmp/storage/videos}"
CHROMA_DIR="${CHROMA_DIR:-/tmp/bjj-app-chroma}"
AI_IMAGE_NAME="${AI_IMAGE_NAME:-bjj-app-ai-service}"
AI_CONTAINER_NAME="${AI_CONTAINER_NAME:-bjj-app-ai-service-rag}"

for env_file in "$ROOT_DIR/.env" "$ROOT_DIR/ai-service/.env"; do
  if [[ -f "$env_file" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "$env_file"
    set +a
  fi
done

WEBHOOK_SECRET_VALUE="${AI_WEBHOOK_SECRET:-${WEBHOOK_SECRET:-dev-secret-change-in-prod}}"
INTERNAL_SECRET_VALUE="${AI_INTERNAL_SECRET:-${INTERNAL_SECRET:-dev-internal-secret-2025}}"
GEMINI_API_KEY_VALUE="${GEMINI_API_KEY:-}"
ROBOFLOW_API_KEY_VALUE="${ROBOFLOW_API_KEY:-}"
GROQ_API_KEY_VALUE="${GROQ_API_KEY:-}"
SPRING_POC_ENABLED_VALUE="${SPRING_POC_ENABLED:-false}"
SPRING_POC_BASE_URL_VALUE="${SPRING_POC_BASE_URL:-http://host.docker.internal:8090}"
SPRING_POC_TIMEOUT_SECONDS_VALUE="${SPRING_POC_TIMEOUT_SECONDS:-900}"
SPRING_POC_MAX_WAIT_SECONDS_VALUE="${SPRING_POC_MAX_WAIT_SECONDS:-900}"
SPRING_POC_POLL_INTERVAL_SECONDS_VALUE="${SPRING_POC_POLL_INTERVAL_SECONDS:-10}"

if [[ ! -d "$POC_ROOT/python" ]]; then
  echo "[error] POC python directory not found: $POC_ROOT/python" >&2
  exit 1
fi

mkdir -p "$HOST_VIDEOS_DIR" "$CHROMA_DIR"
chmod 777 "$HOST_VIDEOS_DIR" "$CHROMA_DIR" 2>/dev/null || true

# ── Optimización de Espacio Agresiva ─────────────────────────────────────────
_free_gb() { df --output=avail -BG / 2>/dev/null | tail -1 | tr -d 'G '; }

echo "[prune] Liberando espacio antes de la build..."

# 1. Elimina TODO lo que no se esté usando (imágenes, redes y cache)
# No borra volúmenes para no perder tu DB de Postgres
docker system prune -f 2>/dev/null | grep -E "^Total" || true

# 2. Limpieza específica de caché de build antigua (más de 24h)
docker builder prune -f --filter "until=24h" 2>/dev/null | grep -E "^Total" || true

# 3. Verificación de seguridad
FREE_GB="$(_free_gb)"
echo "[prune] Espacio libre: ${FREE_GB}GB"
if (( FREE_GB < 5 )); then
  echo "[CRITICAL] Solo quedan ${FREE_GB}GB. Intentando limpieza profunda..."
  docker image prune -a -f 2>/dev/null | grep -E "^Total" || true
fi
# ─────────────────────────────────────────────────────────────────────────────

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
  -e GROQ_API_KEY="$GROQ_API_KEY_VALUE" \
  -e ROBOFLOW_API_KEY="$ROBOFLOW_API_KEY_VALUE" \
  -e PYTHON_PARITY_MODE=true \
  -e SPRING_POC_ENABLED="$SPRING_POC_ENABLED_VALUE" \
  -e SPRING_POC_BASE_URL="$SPRING_POC_BASE_URL_VALUE" \
  -e SPRING_POC_TIMEOUT_SECONDS="$SPRING_POC_TIMEOUT_SECONDS_VALUE" \
  -e SPRING_POC_MAX_WAIT_SECONDS="$SPRING_POC_MAX_WAIT_SECONDS_VALUE" \
  -e SPRING_POC_POLL_INTERVAL_SECONDS="$SPRING_POC_POLL_INTERVAL_SECONDS_VALUE" \
  -e POC_PYTHON_DIR=/opt/poc-python \
  "$AI_IMAGE_NAME"

echo "[parity] Stack started"
echo "  backend:    http://localhost:8080/api/v1/health"
echo "  ai-service: http://localhost:8082/health"
echo "  frontend:   http://localhost:3000"
