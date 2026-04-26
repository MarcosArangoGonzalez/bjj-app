# ── Stage 1: Builder ─────────────────────────────────────────────────────────
FROM python:3.12-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_ROOT_USER_ACTION=ignore

WORKDIR /install

COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install --prefix=/install -r requirements.txt

# ── Stage 2: Runtime ──────────────────────────────────────────────────────────
FROM python:3.12-slim
ARG DEBIAN_FRONTEND=noninteractive

WORKDIR /app

# System libs required by opencv-python-headless and ffmpeg
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
        ffmpeg \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Python packages from builder
COPY --from=builder /install /usr/local

# ── Model download (cached layer — only re-runs if requirements or this script change) ──
# Copied before COPY . . so code edits don't invalidate the 100 MB download
COPY requirements.txt requirements.txt
COPY scripts/download_yolo_model.py scripts/download_yolo_model.py
# RF classifier and label mapping must exist for the service to start
COPY models/bjj_pose_classifier.pkl models/bjj_pose_classifier.pkl
COPY models/label_mapping.json models/label_mapping.json
COPY models/__init__.py models/__init__.py
COPY models/schemas.py models/schemas.py
RUN python scripts/download_yolo_model.py && \
    chmod -R 777 /tmp/Ultralytics 2>/dev/null || true

# ── Application code (changes frequently — last COPY for best cache reuse) ──
COPY . .

RUN adduser --disabled-password --gecos "" bjjuser && \
    chown -R bjjuser /app && \
    mkdir -p /tmp/Ultralytics && chmod -R 777 /tmp/Ultralytics
USER bjjuser

EXPOSE 8082
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8082"]
