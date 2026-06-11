#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="$ROOT_DIR/.deploy/huggingface-ai-service"
SPACE_SRC="$ROOT_DIR/deploy/huggingface/ai-service"

rm -rf "$OUT_DIR"
mkdir -p "$OUT_DIR"

cp "$SPACE_SRC/README.md" "$OUT_DIR/README.md"
cp "$SPACE_SRC/Dockerfile" "$OUT_DIR/Dockerfile"
cp "$SPACE_SRC/.dockerignore" "$OUT_DIR/.dockerignore"
cp "$SPACE_SRC/SPACE_ENV.md" "$OUT_DIR/SPACE_ENV.md"

mkdir -p "$OUT_DIR/ai-service"
rsync -a \
  --exclude '.env' \
  --exclude '.env.*' \
  --exclude '.venv' \
  --exclude 'venv' \
  --exclude '__pycache__' \
  --exclude '.pytest_cache' \
  --exclude 'chroma_db' \
  --exclude 'videos' \
  --exclude '*.mp4' \
  --exclude '*.mov' \
  --exclude '*.avi' \
  --exclude '*.mkv' \
  --exclude '*.webm' \
  "$ROOT_DIR/ai-service/" "$OUT_DIR/ai-service/"

cat <<MSG
Prepared Hugging Face Space build context:
  $OUT_DIR

Next:
  cd "$OUT_DIR"
  git init
  git remote add origin https://huggingface.co/spaces/<user>/<space>
  git add .
  git commit -m "Deploy bjj ai service"
  git push -u origin main
MSG
