---
title: BJJ AI Service
emoji: 🥋
colorFrom: blue
colorTo: green
sdk: docker
app_port: 8082
pinned: false
---

# BJJ AI Service

Docker Space wrapper for the `bjj-app` FastAPI AI service.

This Space is intended for TFG demos and cloud validation, not for durable full-stack hosting. The main app still needs an external backend, database and video object storage.

## Endpoints

- `GET /health`
- `POST /internal/rag/query`
- `POST /api/v1/analyze-video`

## Required Secrets

Set these in the Hugging Face Space settings:

- `INTERNAL_SECRET`
- `WEBHOOK_SECRET`

Optional:

- `GEMINI_API_KEY`
- `GROQ_API_KEY`
- `ROBOFLOW_API_KEY`

## Recommended Variables

- `AGENT_ENABLED=false`
- `GEMINI_VISION_ENABLED=false`
- `ROBOFLOW_TECHNIQUE_ENABLED=false`
- `CHROMA_PERSIST_DIRECTORY=/data/chroma_db`
- `RAW_POC_JSON_LOG_PATH=/tmp/raw-poc-results.jsonl`
- `LOCAL_STORAGE_DIR=/tmp/videos`
- `JAVA_CALLBACK_URL=https://your-backend.example.com/api/v1/analysis/webhook`

Attach a Hugging Face Storage Bucket at `/data` if Chroma persistence is required. Without attached storage, the Space should treat Chroma as rebuildable.
