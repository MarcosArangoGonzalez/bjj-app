"""Cloudflare R2 client for the local worker (download originals, upload derivatives)."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import boto3
from botocore.config import Config

logger = logging.getLogger(__name__)

_TMP_DIR = Path(os.getenv("LOCAL_TMP_DIR", "/tmp/bjj-app"))


class R2Client:
    def __init__(self) -> None:
        self._bucket = os.environ["R2_BUCKET"]
        self._client = boto3.client(
            "s3",
            endpoint_url=os.environ["R2_ENDPOINT"],
            aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
            aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
            config=Config(signature_version="s3v4"),
            region_name="auto",
        )

    def download_to_tmp(self, object_key: str) -> Path:
        _TMP_DIR.mkdir(parents=True, exist_ok=True)
        dest = _TMP_DIR / Path(object_key).name
        logger.info("[R2] Downloading %s → %s", object_key, dest)
        self._client.download_file(self._bucket, object_key, str(dest))
        return dest

    def upload(self, local_path: Path, object_key: str) -> None:
        logger.info("[R2] Uploading %s → %s", local_path, object_key)
        self._client.upload_file(str(local_path), self._bucket, object_key)

    def cleanup(self, path: Path) -> None:
        try:
            path.unlink(missing_ok=True)
        except Exception as exc:
            logger.warning("[R2] Failed to clean up %s: %s", path, exc)
