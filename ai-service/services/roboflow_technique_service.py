"""
Roboflow Technique Service — Phase 5D
Image-level technique detection using Roboflow hosted model.

Model: bjjrecognition/rbflw-sample-zt6cg  version 1  (object-detection model)
Classes: sweep, guard_pass, takedown, joint_lock, choke

API: POST https://detect.roboflow.com/{model_id}/{version}?api_key={key}
     Content-Type: multipart/form-data, file: <JPEG bytes>
Response: {"predictions": [{"class": "joint_lock", "confidence": 0.87, ...}], "image": {...}}

Note: detect.roboflow.com is used (not classify.roboflow.com) because rbflw-sample-zt6cg is
an object-detection model. classify.roboflow.com returns 405 for detection models.
We pick the highest-confidence prediction whose class is in _VALID_CLASSES.

Resilience contract: classify_technique() NEVER raises. Returns None on any failure.
No new dependencies — uses httpx which is already in requirements.txt.
"""

import cv2
import httpx
import logging
from typing import Dict, Optional

from config import settings

logger = logging.getLogger(__name__)

# Valid output classes from this Roboflow model
_VALID_CLASSES = {"sweep", "guard_pass", "takedown", "joint_lock", "choke"}

# Random baseline for 5-class model = 0.20.
# 0.40 = 2× above random — rejects noise while accepting moderate signal.
_MIN_CONFIDENCE: float = 0.40


class RoboflowTechniqueService:
    """
    Roboflow-hosted image classification for BJJ technique categories.

    Provides:
    - classify_technique(): Predict technique from a raw video frame

    Activation gated by:
    - roboflow_technique_enabled (env var)
    - roboflow_api_key (env var)
    - roboflow_technique_sample_rate: call at most every N frames
    """

    def __init__(self):
        self.is_available = False
        self._frame_call_count = 0
        self._sample_rate = settings.roboflow_technique_sample_rate
        self._endpoint: str = ""

        try:
            if not settings.roboflow_technique_enabled:
                logger.warning(
                    "ROBOFLOW_TECHNIQUE_ENABLED=false — technique classifier disabled"
                )
                return

            if not settings.roboflow_api_key:
                logger.warning(
                    "Roboflow API key not configured — technique classifier disabled"
                )
                return

            # Extract project slug — model_id may be "workspace/project" or just "project".
            # detect.roboflow.com only accepts the project slug (no workspace prefix).
            project_slug = settings.roboflow_technique_model_id.split("/")[-1]

            # Build URL once at init; avoids per-frame string formatting.
            # Final form: https://detect.roboflow.com/{project_slug}/{version}?api_key={key}
            self._endpoint = (
                f"https://detect.roboflow.com/"
                f"{project_slug}/"
                f"{settings.roboflow_technique_version}"
                f"?api_key={settings.roboflow_api_key}"
            )
            logger.info("✓ Roboflow endpoint: %s", self._endpoint.split("?")[0])
            self.is_available = True
            logger.info(
                "✓ RoboflowTechniqueService initialized "
                "(model=%s/v%d, sample_rate=%d, min_conf=%.2f)",
                project_slug,
                settings.roboflow_technique_version,
                self._sample_rate,
                _MIN_CONFIDENCE,
            )

        except Exception as exc:
            logger.error("✗ RoboflowTechniqueService initialization failed: %s", exc)
            self.is_available = False

    def classify_technique(self, frame_bgr) -> Optional[Dict]:
        """
        Classify BJJ technique category from a raw video frame.

        Args:
            frame_bgr: OpenCV frame in BGR format (numpy array)

        Returns:
            Dict with keys:
                - technique:   str   — one of sweep/guard_pass/takedown/joint_lock/choke
                - confidence:  float — model confidence (0.0–1.0)
                - source:      str   — "roboflow_technique"
            Returns None when:
            - Service is unavailable
            - Frame is skipped by sample_rate
            - API call fails or times out
            - Confidence is below _MIN_CONFIDENCE
            - Returned class is not in _VALID_CLASSES
        """
        if not self.is_available:
            return None

        # Frame sampling: count first so frame 0 is never sampled
        # (first real sample at frame == sample_rate)
        self._frame_call_count += 1
        if self._sample_rate > 0 and self._frame_call_count % self._sample_rate != 0:
            return None

        try:
            # Encode frame to JPEG at quality 85 (same as GeminiVisionService)
            encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 85]
            success, buf = cv2.imencode(".jpg", frame_bgr, encode_param)
            if not success:
                logger.error("[RoboflowTechnique] JPEG encoding failed")
                return None

            with httpx.Client(timeout=10.0) as client:
                response = client.post(
                    self._endpoint,
                    files={"file": ("frame.jpg", buf.tobytes(), "image/jpeg")},
                )
                response.raise_for_status()

            data = response.json()
            # detect.roboflow.com returns {"predictions": [{class, confidence, x, y, ...}]}
            predictions = data.get("predictions", [])
            if not predictions:
                logger.debug("[RoboflowTechnique] No predictions returned — ignoring")
                return None

            # Pick the highest-confidence prediction in _VALID_CLASSES
            best = max(
                (p for p in predictions if p.get("class", "") in _VALID_CLASSES),
                key=lambda p: p.get("confidence", 0.0),
                default=None,
            )
            if best is None:
                logger.debug(
                    "[RoboflowTechnique] No valid-class prediction returned — ignoring"
                )
                return None

            top_class = best["class"]
            top_conf = float(best.get("confidence", 0.0))

            if top_conf < _MIN_CONFIDENCE:
                logger.debug(
                    "[RoboflowTechnique] Low confidence %.2f for '%s' (min=%.2f) — ignoring",
                    top_conf, top_class, _MIN_CONFIDENCE,
                )
                return None

            logger.info(
                "[RoboflowTechnique] %s (conf=%.2f)", top_class, top_conf
            )
            return {
                "technique": top_class,
                "confidence": top_conf,
                "source": "roboflow_technique",
            }

        except httpx.TimeoutException:
            logger.warning("[RoboflowTechnique] API call timed out — skipping frame")
            return None
        except httpx.HTTPStatusError as exc:
            logger.error(
                "[RoboflowTechnique] HTTP %d: %s",
                exc.response.status_code,
                exc.response.text[:200],
            )
            return None
        except Exception as exc:
            logger.error("[RoboflowTechnique] classify_technique failed: %s", exc)
            return None
