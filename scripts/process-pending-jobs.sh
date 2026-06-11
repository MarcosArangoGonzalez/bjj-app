#!/usr/bin/env bash
# Run the local AI worker once — processes all pending jobs and exits.
# Requires ai-service deps installed: pip install -r ai-service/requirements.txt
# Also requires the environment variables in .env to be sourced.

set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

for env_file in "$ROOT_DIR/.env" "$ROOT_DIR/ai-service/.env"; do
  if [[ -f "$env_file" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "$env_file"
    set +a
  fi
done

cd "$ROOT_DIR/ai-service"
python worker.py --once
