#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="$ROOT_DIR/.deploy/huggingface-frontend"
SPACE_SRC="$ROOT_DIR/deploy/huggingface/frontend"

rm -rf "$OUT_DIR"
mkdir -p "$OUT_DIR"

cp "$SPACE_SRC/README.md" "$OUT_DIR/README.md"
cp "$SPACE_SRC/Dockerfile" "$OUT_DIR/Dockerfile"
cp "$SPACE_SRC/.dockerignore" "$OUT_DIR/.dockerignore"

mkdir -p "$OUT_DIR/frontend"
rsync -a \
  --exclude 'node_modules' \
  --exclude '.next' \
  --exclude '.env' \
  --exclude '.env.*' \
  "$ROOT_DIR/frontend/" "$OUT_DIR/frontend/"

cat <<MSG
Prepared Hugging Face frontend Space build context:
  $OUT_DIR
MSG
