from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import httpx

from config import Settings


class SpringPocClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    def analyze_video(self, video_path: str) -> dict[str, Any]:
        path = Path(video_path)
        if not path.exists():
            raise FileNotFoundError(f"Video file not found: {path}")

        with httpx.Client(
            base_url=self.settings.spring_poc_base_url,
            timeout=self.settings.spring_poc_timeout_seconds,
        ) as client:
            with path.open("rb") as handle:
                files = {"file": (path.name, handle, "video/mp4")}
                response = client.post("/api/videos/upload", files=files)
                response.raise_for_status()

            video_dto = response.json()
            video_id = int(video_dto["id"])
            status = str(video_dto.get("analysisStatus", "")).upper()

            if status == "COMPLETED":
                return video_dto
            if status == "FAILED":
                raise RuntimeError(video_dto.get("analysisError") or "Spring PoC analysis failed")

            deadline = time.monotonic() + self.settings.spring_poc_max_wait_seconds
            while time.monotonic() < deadline:
                status_response = client.get(f"/api/videos/{video_id}")
                status_response.raise_for_status()
                video_dto = status_response.json()
                status = str(video_dto.get("analysisStatus", "")).upper()
                if status == "COMPLETED":
                    return video_dto
                if status == "FAILED":
                    raise RuntimeError(video_dto.get("analysisError") or "Spring PoC analysis failed")
                time.sleep(self.settings.spring_poc_poll_interval_seconds)

        raise TimeoutError(
            f"Spring PoC analysis timed out after {self.settings.spring_poc_max_wait_seconds}s for video {path.name}"
        )
