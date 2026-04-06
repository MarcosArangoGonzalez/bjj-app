#!/usr/bin/env bash

set -Eeuo pipefail

POC_ROOT="${POC_ROOT:-/home/marcos/Escritorio/bjj-video-recognition-poc-main}"

exec "$POC_ROOT/scripts/stop_bjj_stack.sh"
