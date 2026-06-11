"""Client for the Spring Boot internal API endpoints used by the worker."""

from __future__ import annotations

import logging
import os
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class InternalApiClient:
    def __init__(
        self,
        base_url: str | None = None,
        secret: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        self._base_url = (base_url or os.getenv("JAVA_BASE_URL", "http://localhost:8080")).rstrip("/")
        self._secret = secret or os.getenv("INTERNAL_SECRET", "")
        self._timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {
            "X-Internal-Secret": self._secret,
            "Content-Type": "application/json",
        }

    def get_pending_jobs(self, limit: int = 5) -> list[dict[str, Any]]:
        url = f"{self._base_url}/api/v1/internal/jobs/pending"
        resp = httpx.get(url, headers=self._headers(), params={"limit": limit}, timeout=self._timeout)
        resp.raise_for_status()
        return resp.json()

    def update_job(
        self,
        job_id: int,
        status: str,
        error_message: str | None = None,
    ) -> None:
        url = f"{self._base_url}/api/v1/internal/jobs/{job_id}"
        body: dict[str, Any] = {"status": status}
        if error_message is not None:
            body["error_message"] = error_message
        resp = httpx.patch(url, headers=self._headers(), json=body, timeout=self._timeout)
        resp.raise_for_status()

    def get_publication(self, pub_id: int) -> dict[str, Any]:
        url = f"{self._base_url}/api/v1/publications/{pub_id}"
        resp = httpx.get(url, headers=self._headers(), timeout=self._timeout)
        resp.raise_for_status()
        return resp.json()
