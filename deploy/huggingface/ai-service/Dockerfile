FROM python:3.12-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_ROOT_USER_ACTION=ignore

WORKDIR /install

COPY ai-service/requirements.txt .
RUN pip install --upgrade pip && \
    pip install --prefix=/install -r requirements.txt

FROM python:3.12-slim
ARG DEBIAN_FRONTEND=noninteractive

RUN useradd -m -u 1000 user

ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PORT=8082 \
    AGENT_ENABLED=false \
    GEMINI_VISION_ENABLED=false \
    ROBOFLOW_TECHNIQUE_ENABLED=false \
    CHROMA_PERSIST_DIRECTORY=/data/chroma_db \
    RAW_POC_JSON_LOG_PATH=/tmp/raw-poc-results.jsonl

WORKDIR $HOME/app

RUN apt-get update && apt-get install -y --no-install-recommends \
        curl \
        ffmpeg \
        libgl1 \
        libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /data/chroma_db /tmp/videos /tmp/Ultralytics \
    && chmod 777 /data /data/chroma_db /tmp/videos /tmp/Ultralytics

COPY --from=builder /install /usr/local

COPY --chown=user ai-service/ $HOME/app/

USER user

RUN python scripts/download_yolo_model.py || true

EXPOSE 8082
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8082"]
