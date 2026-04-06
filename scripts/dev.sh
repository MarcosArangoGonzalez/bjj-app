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
  infra-up       Start postgres + backend in Docker for local/PoC development
  infra-down     Stop postgres + backend containers
  infra-reset    Remove postgres + backend containers and network
  frontend-up    Start frontend container
  frontend-down  Stop frontend container
  parity-up      Start the working parity stack via the PoC scripts
  parity-down    Stop the parity stack via the PoC scripts
  status         Show Docker and local parity process status
  health         Probe the main local endpoints used during development
  help           Show this help

Notes:
  - 'infra-up' is the base mode for: backend in Docker + PoC services/local frontend outside Docker.
  - 'parity-up' delegates to the PoC stack that was used for the working analysis path.
  - HOST_VIDEOS_DIR defaults to /tmp/storage/videos.
EOF
}

ensure_dirs() {
  mkdir -p "$HOST_VIDEOS_DIR"
}

require_poc_root() {
  if [[ ! -d "$POC_ROOT" ]]; then
    echo "[error] POC_ROOT does not exist: $POC_ROOT" >&2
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
    echo "[dev] Starting parity stack via $POC_ROOT/scripts/run_bjj_stack.sh"
    exec "$POC_ROOT/scripts/run_bjj_stack.sh"
    ;;

  parity-down)
    require_poc_root
    echo "[dev] Stopping parity stack via $POC_ROOT/scripts/stop_bjj_stack.sh"
    exec "$POC_ROOT/scripts/stop_bjj_stack.sh"
    ;;

  status)
    echo "[dev] Docker compose status"
    docker compose ps
    echo
    echo "[dev] Local parity processes"
    for pid_file in /tmp/bjj-ai-service.pid /tmp/bjj-frontend.pid /tmp/bjj-poc-yolo.pid /tmp/bjj-poc-spring.pid; do
      if [[ -f "$pid_file" ]]; then
        pid="$(cat "$pid_file")"
        if kill -0 "$pid" >/dev/null 2>&1; then
          echo "  up   $(basename "$pid_file" .pid) pid=$pid"
        else
          echo "  dead $(basename "$pid_file" .pid) pid=$pid"
        fi
      else
        echo "  off  $(basename "$pid_file" .pid)"
      fi
    done
    ;;

  health)
    set +e
    for url in \
      "http://localhost:5432" \
      "http://localhost:8080/api/v1/health" \
      "http://localhost:8081/health" \
      "http://localhost:8090/api/videos" \
      "http://localhost:8091/health" \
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
