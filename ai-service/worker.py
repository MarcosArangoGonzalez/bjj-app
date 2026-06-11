#!/usr/bin/env python3
"""
Local BJJ-app worker.

Polls the Spring Boot backend for pending processing_jobs, downloads the source
file from Cloudflare R2, runs the AI pipeline locally, and marks the job done or failed.

Usage:
    python worker.py            # continuous loop (POLL_INTERVAL_SECONDS, default 30)
    python worker.py --once     # process all pending jobs and exit
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("worker")

# Resolve ai-service root so we can import services/
sys.path.insert(0, str(Path(__file__).parent))

from services.internal_api_client import InternalApiClient  # noqa: E402

POLL_INTERVAL = int(os.getenv("POLL_INTERVAL_SECONDS", "30"))
JOB_LIMIT = int(os.getenv("JOB_BATCH_LIMIT", "5"))


def _is_r2_configured() -> bool:
    return bool(os.getenv("R2_BUCKET") and os.getenv("R2_ENDPOINT") and os.getenv("R2_ACCESS_KEY_ID"))


def process_job(job: dict, api: InternalApiClient) -> None:
    job_id: int = job["id"]
    job_type: str = job["type"]
    pub_id: int = job["publication_id"]

    logger.info("[worker] Processing job id=%s type=%s publication=%s", job_id, job_type, pub_id)
    api.update_job(job_id, "running")

    tmp_path: Path | None = None
    try:
        pub = api.get_publication(pub_id)
        video_url: str = pub.get("videoUrl", "") or ""

        if job_type == "video_analysis":
            _run_video_analysis(job_id, pub_id, video_url, pub, api)
        else:
            logger.warning("[worker] Unknown job type '%s' for job id=%s — marking failed", job_type, job_id)
            api.update_job(job_id, "failed", error_message=f"Unsupported job type: {job_type}")
            return

        api.update_job(job_id, "done")
        logger.info("[worker] Job id=%s done", job_id)

    except Exception as exc:  # noqa: BLE001
        logger.exception("[worker] Job id=%s failed: %s", job_id, exc)
        api.update_job(job_id, "failed", error_message=str(exc))
    finally:
        if tmp_path and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def _run_video_analysis(
    job_id: int,
    pub_id: int,
    video_url: str,
    pub: dict,
    api: InternalApiClient,
) -> None:
    """
    Download the video from R2 (if needed) and run the analysis pipeline.
    Falls back to the local webhook-based HTTP flow when R2 is not configured.
    """
    if _is_r2_configured() and video_url and not video_url.startswith("local:"):
        from services.r2_client import R2Client  # lazy — not needed if R2 not used

        r2 = R2Client()
        tmp_path = r2.download_to_tmp(video_url)
        local_ref = f"local:{tmp_path.name}"
        logger.info("[worker] Downloaded %s → %s", video_url, tmp_path)
    elif video_url.startswith("local:"):
        local_ref = video_url
        tmp_path = None
    else:
        # No R2 and no local ref — nothing to process
        raise ValueError(f"Cannot resolve video for publication {pub_id}: videoUrl='{video_url}'")

    # Delegate to the existing HTTP-based analysis trigger on the ai-service itself.
    # This reuses the YOLO + Gemini pipeline already wired in routers/analysis.py.
    import httpx

    ai_service_url = os.getenv("AI_SERVICE_URL", "http://localhost:8082")
    internal_secret = os.getenv("INTERNAL_SECRET", "")
    callback_url = os.getenv(
        "AI_CALLBACK_URL",
        f"{os.getenv('JAVA_BASE_URL', 'http://localhost:8080')}/api/v1/analysis/webhook",
    )

    payload = {
        "publication_id": str(pub_id),
        "video_url": local_ref,
        "callback_url": callback_url,
        "user_belt": pub.get("userBelt", "white"),
        "auto_tag": True,
        "biometric_tracking": False,
    }
    resp = httpx.post(
        f"{ai_service_url}/api/v1/analyze-video",
        json=payload,
        headers={"X-Internal-Secret": internal_secret},
        timeout=10.0,
    )
    resp.raise_for_status()
    logger.info("[worker] Analysis dispatched for publication %s (202 Accepted)", pub_id)

    if tmp_path:
        from services.r2_client import R2Client
        R2Client().cleanup(tmp_path)


def run_loop(api: InternalApiClient, once: bool = False) -> None:
    logger.info("[worker] Starting%s. Poll interval: %ss, batch: %s",
                " (once)" if once else "", POLL_INTERVAL, JOB_LIMIT)
    while True:
        try:
            jobs = api.get_pending_jobs(limit=JOB_LIMIT)
            if jobs:
                logger.info("[worker] Fetched %d pending job(s)", len(jobs))
                for job in jobs:
                    process_job(job, api)
            else:
                logger.debug("[worker] No pending jobs")
        except Exception as exc:  # noqa: BLE001
            logger.error("[worker] Error polling backend: %s", exc)

        if once:
            break
        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="BJJ-app local AI worker")
    parser.add_argument("--once", action="store_true", help="Process all pending jobs and exit")
    args = parser.parse_args()

    client = InternalApiClient()
    run_loop(client, once=args.once)
