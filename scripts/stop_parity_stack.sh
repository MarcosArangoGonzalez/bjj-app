#!/usr/bin/env bash

set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
AI_CONTAINER_NAME="${AI_CONTAINER_NAME:-bjj-app-ai-service-rag}"

cd "$ROOT_DIR"

if docker ps -a --format '{{.Names}}' | grep -Fxq "$AI_CONTAINER_NAME"; then
  echo "[parity] Stopping $AI_CONTAINER_NAME"
  docker rm -f "$AI_CONTAINER_NAME" >/dev/null
else
  echo "[parity] $AI_CONTAINER_NAME not running"
fi

echo "[parity] Stopping frontend + backend + postgres"
docker compose stop frontend backend postgres
