"""
Data Flywheel Service — Phase 5C
Automated knowledge vectorization + hard example feedback to Roboflow.

Two responsibilities:
1. Vectorization loop: Fetch publications from Java → Embed → Store in ChromaDB → Mark vectorized
2. Hard example upload: Incorrect predictions → Upload to Roboflow with correct label

Runs automatically via APScheduler (cron 2:00 AM daily).
Manual trigger available via /api/v1/flywheel/run endpoint.
"""
import httpx
import cv2
import logging
import tempfile
import os
from typing import Optional
from langchain_core.documents import Document
from config import Settings

logger = logging.getLogger(__name__)


class FlywheelService:
    """
    Data Flywheel for automated knowledge base growth.

    Features:
    - Vectorize user-validated publications → ChromaDB
    - Upload hard examples to Roboflow for model retraining
    - Batch processing with error isolation
    """

    def __init__(self, vectorstore, settings: Settings):
        """
        Initialize Flywheel service.

        Args:
            vectorstore: ChromaDB instance from RagService
            settings: Application settings with API keys
        """
        self.vectorstore = vectorstore
        self.settings = settings
        self.roboflow_available = bool(settings.roboflow_api_key) if hasattr(settings, 'roboflow_api_key') else False

        if not self.roboflow_available:
            logger.warning("⚠️  Roboflow API key not configured - hard example upload disabled")
        else:
            logger.info("✓ Roboflow integration enabled for hard example upload")

    async def run_vectorization(self) -> dict:
        """
        Vectorization loop: Fetch pending publications from Java → Embed → Store → Mark vectorized.

        Returns:
            Dict with stats: {"processed": int, "failed": int, "errors": list}

        Process:
        1. GET /api/v1/publications/vectorization-pending (X-Internal-Secret header)
        2. For each publication:
            - Build content: technique + title + description + tags
            - Create Document with metadata
            - vectorstore.add_documents([doc])
            - PATCH /api/v1/publications/{id}/vectorized
        3. Isolated error handling: failure on one pub doesn't stop the batch

        Security: Uses X-Internal-Secret header for Java internal API communication.
        """
        processed_count = 0
        failed_count = 0
        errors = []

        logger.info("[Flywheel] Starting vectorization loop")

        try:
            # Fetch publications pending vectorization from Java
            async with httpx.AsyncClient(timeout=30.0) as client:
                headers = {}
                if hasattr(self.settings, 'internal_secret') and self.settings.internal_secret:
                    headers["X-Internal-Secret"] = self.settings.internal_secret
                else:
                    logger.warning("[Flywheel] internal_secret not configured - Java may reject request")

                response = await client.get(
                    f"{self.settings.java_callback_url.rsplit('/api/v1', 1)[0]}/api/v1/publications/vectorization-pending",
                    headers=headers
                )
                response.raise_for_status()
                publications = response.json()

            logger.info(f"[Flywheel] Found {len(publications)} publications pending vectorization")

            # Process each publication
            for pub in publications:
                try:
                    pub_id = pub.get("id")
                    if not pub_id:
                        logger.error("[Flywheel] Publication missing ID - skipping")
                        failed_count += 1
                        continue

                    # Build content for vectorization
                    technique = pub.get("primaryDetectedClass", "general")
                    title = pub.get("title", "")
                    description = pub.get("description", "")
                    tags = ", ".join(pub.get("tagNames", []))

                    content = (
                        f"Técnica: {technique}\n"
                        f"{title}: {description}\n"
                        f"Tags: {tags}"
                    )

                    # Create Document with metadata
                    doc = Document(
                        page_content=content,
                        metadata={
                            "technique": technique,
                            "technique_family": "user_generated",
                            "source": "USER_VALIDATED",
                            "publication_id": str(pub_id)
                        }
                    )

                    # Add to ChromaDB
                    self.vectorstore.add_documents([doc])

                    # Mark as vectorized in Java
                    async with httpx.AsyncClient(timeout=30.0) as client:
                        headers = {}
                        if hasattr(self.settings, 'internal_secret') and self.settings.internal_secret:
                            headers["X-Internal-Secret"] = self.settings.internal_secret

                        response = await client.patch(
                            f"{self.settings.java_callback_url.rsplit('/api/v1', 1)[0]}/api/v1/publications/{pub_id}/vectorized",
                            headers=headers
                        )
                        response.raise_for_status()

                    logger.info(f"[Flywheel] ✓ Vectorized publication {pub_id} (technique={technique})")
                    processed_count += 1

                except Exception as e:
                    error_msg = f"Publication {pub.get('id', 'unknown')}: {str(e)}"
                    logger.error(f"[Flywheel] ✗ {error_msg}")
                    errors.append(error_msg)
                    failed_count += 1

            logger.info(
                f"[Flywheel] Vectorization loop completed — "
                f"processed={processed_count}, failed={failed_count}"
            )

            return {
                "processed": processed_count,
                "failed": failed_count,
                "errors": errors
            }

        except httpx.HTTPError as exc:
            logger.error(f"[Flywheel] Failed to fetch publications from Java: {exc}")
            return {
                "processed": 0,
                "failed": 0,
                "errors": [f"HTTP error: {str(exc)}"]
            }
        except Exception as exc:
            logger.exception(f"[Flywheel] Vectorization loop crashed: {exc}")
            return {
                "processed": 0,
                "failed": 0,
                "errors": [f"Unexpected error: {str(exc)}"]
            }

    def upload_hard_example(
        self,
        frame_bgr,
        correct_label: str,
        publication_id: int
    ) -> bool:
        """
        Upload hard example (incorrect prediction) to Roboflow for model retraining.

        Args:
            frame_bgr: OpenCV frame in BGR format
            correct_label: Ground truth label (professor correction)
            publication_id: Publication ID for tagging

        Returns:
            True if upload successful, False otherwise

        Roboflow upload:
        - Project: bjjrecognition/bjj-recognition-model
        - Split: train
        - Tags: ["pub_{publication_id}", "hard_example", "professor_corrected"]

        Use case:
        When professor corrects a misclassified technique, upload the frame
        to Roboflow with the correct label. This creates a feedback loop where
        real-world corrections improve the YOLO model over time.
        """
        if not self.roboflow_available:
            logger.warning("[Flywheel] Roboflow not configured - skipping hard example upload")
            return False

        try:
            # Import lazily (only if Roboflow is configured)
            from roboflow import Roboflow

            # Write frame to temporary file
            with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as f:
                cv2.imwrite(f.name, frame_bgr, [cv2.IMWRITE_JPEG_QUALITY, 95])
                temp_path = f.name

            # Upload to Roboflow
            rf = Roboflow(api_key=self.settings.roboflow_api_key)
            project = rf.workspace("bjjrecognition").project("bjj-recognition-model")

            project.upload(
                image_path=temp_path,
                annotation_label=correct_label,
                split="train",
                tag_names=[
                    f"pub_{publication_id}",
                    "hard_example",
                    "professor_corrected"
                ]
            )

            # Clean up temp file
            os.unlink(temp_path)

            logger.info(
                f"[Flywheel] ✓ Uploaded hard example to Roboflow "
                f"(label={correct_label}, pub_id={publication_id})"
            )
            return True

        except ImportError:
            logger.error("[Flywheel] roboflow package not installed - pip install roboflow")
            return False
        except Exception as e:
            logger.error(f"[Flywheel] ✗ Hard example upload failed: {e}")
            return False
