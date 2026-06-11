#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="$ROOT_DIR/.deploy/huggingface-backend"
SPACE_SRC="$ROOT_DIR/deploy/huggingface/backend"

rm -rf "$OUT_DIR"
mkdir -p "$OUT_DIR"

cp "$SPACE_SRC/README.md" "$OUT_DIR/README.md"
cp "$SPACE_SRC/Dockerfile" "$OUT_DIR/Dockerfile"
cp "$SPACE_SRC/.dockerignore" "$OUT_DIR/.dockerignore"

mkdir -p "$OUT_DIR/deploy/huggingface/backend"
cp "$SPACE_SRC/start.sh" "$OUT_DIR/deploy/huggingface/backend/start.sh"

mkdir -p "$OUT_DIR/backend"
rsync -a \
  --exclude 'target' \
  --exclude '.env' \
  --exclude '.env.*' \
  "$ROOT_DIR/backend/" "$OUT_DIR/backend/"

cat <<MSG
Prepared Hugging Face backend Space build context:
  $OUT_DIR
MSG
