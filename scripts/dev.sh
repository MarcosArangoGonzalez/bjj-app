#!/usr/bin/env bash

set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
POC_ROOT="${POC_ROOT:-/home/marcos/Escritorio/bjj-video-recognition-poc-main}"
HOST_VIDEOS_DIR="${HOST_VIDEOS_DIR:-/tmp/storage/videos}"

cd "$ROOT_DIR"

usage() {
  cat <<'EOF'
Usage: ./scripts/dev.sh <command>

Commands:
  infra-up       Start postgres + backend in Docker
  infra-down     Stop postgres + backend containers
  infra-reset    Remove postgres + backend containers and network
  frontend-up    Start frontend container
  frontend-down  Stop frontend container
  parity-up      Start backend + ai-service parity stack (Docker + mounted PoC pipeline)
  parity-down    Stop the parity stack
  status         Show Docker and ai-service parity container status
  health         Probe the main local endpoints used during development
  help           Show this help

Notes:
  - 'infra-up' starts only postgres + backend.
  - 'parity-up' starts the current ai-service on :8082 and mounts the PoC Python code at /opt/poc-python.
  - HOST_VIDEOS_DIR defaults to /tmp/storage/videos.
EOF
}

ensure_dirs() {
  mkdir -p "$HOST_VIDEOS_DIR"
}

require_poc_root() {
  if [[ ! -d "$POC_ROOT/python" ]]; then
    echo "[error] POC_ROOT/python does not exist: $POC_ROOT/python" >&2
    exit 1
  fi
}

cmd="${1:-help}"

case "$cmd" in
  infra-up)
    ensure_dirs
    echo "[dev] Starting postgres + backend"
    docker compose up -d postgres backend
    ;;

  infra-down)
    echo "[dev] Stopping postgres + backend"
    docker compose stop postgres backend
    ;;

  infra-reset)
    echo "[dev] Removing postgres + backend containers"
    docker compose rm -sf postgres backend
    ;;

  frontend-up)
    echo "[dev] Starting frontend container"
    docker compose up -d frontend
    ;;

  frontend-down)
    echo "[dev] Stopping frontend container"
    docker compose stop frontend
    ;;

  parity-up)
    require_poc_root
    ensure_dirs
    echo "[dev] Starting parity stack via $ROOT_DIR/scripts/run_parity_stack.sh"
    exec "$ROOT_DIR/scripts/run_parity_stack.sh"
    ;;

  parity-down)
    echo "[dev] Stopping parity stack via $ROOT_DIR/scripts/stop_parity_stack.sh"
    exec "$ROOT_DIR/scripts/stop_parity_stack.sh"
    ;;

  status)
    echo "[dev] Docker compose status"
    docker compose ps
    echo
    echo "[dev] ai-service parity container"
    if docker ps --format '{{.Names}}' | grep -Fxq bjj-app-ai-service-rag; then
      echo "  up   bjj-app-ai-service-rag"
    elif docker ps -a --format '{{.Names}}' | grep -Fxq bjj-app-ai-service-rag; then
      echo "  down bjj-app-ai-service-rag"
    else
      echo "  off  bjj-app-ai-service-rag"
    fi
    ;;

  health)
    set +e
    for url in \
      "http://localhost:8080/api/v1/health" \
      "http://localhost:8082/health" \
      "http://localhost:3000"; do
      printf '%-40s' "$url"
      if curl -fsS "$url" >/dev/null 2>&1; then
        echo "OK"
      else
        echo "DOWN"
      fi
    done
    ;;

  help|-h|--help)
    usage
    ;;

  *)
    echo "[error] Unknown command: $cmd" >&2
    echo
    usage
    exit 1
    ;;
esac
