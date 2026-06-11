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
import time
from typing import TYPE_CHECKING, Optional
from collections import defaultdict
from config import Settings

if TYPE_CHECKING:
    from services.rag_service import RagService

logger = logging.getLogger(__name__)


class FlywheelService:
    """
    Data Flywheel for automated knowledge base growth.

    Features:
    - Vectorize user-validated publications → ChromaDB
    - Upload hard examples to Roboflow for model retraining
    - Batch processing with error isolation
    """

    def __init__(self, rag_service: "RagService", settings: Settings):
        """
        Initialize Flywheel service.

        Args:
            rag_service: RagService instance used for publication indexing
            settings: Application settings with API keys
        """
        self.rag_service = rag_service
        self.vectorstore = rag_service.vectorstore
        self.settings = settings
        self.batch_size = max(1, int(getattr(settings, "flywheel_batch_size", 50)))
        self.roboflow_available = bool(settings.roboflow_api_key) if hasattr(settings, 'roboflow_api_key') else False

        if not self.roboflow_available:
            logger.warning("⚠️  Roboflow API key not configured - hard example upload disabled")
        else:
            logger.info("✓ Roboflow integration enabled for hard example upload")

    def _iter_batches(self, publications: list[dict]) -> list[list[dict]]:
        return [
            publications[index:index + self.batch_size]
            for index in range(0, len(publications), self.batch_size)
        ]

    def _group_units_by_publication(self, units: list[dict]) -> list[dict]:
        grouped: dict[str, list[dict]] = defaultdict(list)
        for unit in units:
            pub_id = unit.get("publicationId")
            if pub_id is not None:
                grouped[str(pub_id)].append(unit)
        return [{"id": pub_id, "knowledgeUnits": pub_units} for pub_id, pub_units in grouped.items()]

    async def run_vectorization(self) -> dict:
        """
        Vectorization loop: Fetch pending publications from Java → Embed → Store → Mark vectorized.

        Returns:
            Dict with stats: {"processed": int, "failed": int, "errors": list}

        Process:
        1. GET /api/v1/publications/vectorization-pending (X-Internal-Secret header)
        2. Partition publications into batches (default: 50)
        3. For each publication in each batch:
            - Build master + block documents
            - Add them to ChromaDB
            - PATCH /api/v1/publications/{id}/vectorized
        3. Isolated error handling: failure on one pub doesn't stop the batch

        Security: Uses X-Internal-Secret header for Java internal API communication.
        """
        started_at = time.perf_counter()
        processed_count = 0
        failed_count = 0
        errors = []

        logger.info("[Flywheel] Starting vectorization loop (batch_size=%d)", self.batch_size)

        try:
            # Fetch publications pending vectorization from Java
            async with httpx.AsyncClient(timeout=30.0) as client:
                headers = {}
                if hasattr(self.settings, 'internal_secret') and self.settings.internal_secret:
                    headers["X-Internal-Secret"] = self.settings.internal_secret
                else:
                    logger.warning("[Flywheel] internal_secret not configured - Java may reject request")

                response = await client.get(
                    f"{self.settings.java_callback_url.rsplit('/api/v1', 1)[0]}/api/v1/publications/knowledge-units-pending",
                    headers=headers
                )
                response.raise_for_status()
                knowledge_units = response.json()

            publications = self._group_units_by_publication(knowledge_units)
            total_publications = len(publications)
            batches = self._iter_batches(publications)
            logger.info(
                "[Flywheel] Found %d publications pending vectorization from %d Knowledge Units (%d batches)",
                total_publications,
                len(knowledge_units),
                len(batches),
            )

            for batch_index, batch in enumerate(batches, start=1):
                batch_started_at = time.perf_counter()
                batch_processed = 0
                batch_failed = 0
                logger.info(
                    "[Flywheel] Starting batch %d/%d (%d publications)",
                    batch_index,
                    len(batches),
                    len(batch),
                )

                for pub in batch:
                    try:
                        pub_id = pub.get("id")
                        if not pub_id:
                            logger.error("[Flywheel] Publication missing ID - skipping")
                            failed_count += 1
                            batch_failed += 1
                            continue

                        units = pub.get("knowledgeUnits") or []
                        if not units:
                            logger.warning("[Flywheel] Publication %s has no Knowledge Units - skipping", pub_id)
                            failed_count += 1
                            batch_failed += 1
                            continue

                        counts = self.rag_service.index_knowledge_units(pub_id, units)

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

                        logger.info(
                            "[Flywheel] ✓ Vectorized publication %s (master=%d, blocks=%d)",
                            pub_id,
                            counts["master_docs"],
                            counts["block_docs"],
                        )
                        processed_count += 1
                        batch_processed += 1

                    except Exception as e:
                        error_msg = f"Publication {pub.get('id', 'unknown')}: {str(e)}"
                        logger.error(f"[Flywheel] ✗ {error_msg}")
                        errors.append(error_msg)
                        failed_count += 1
                        batch_failed += 1

                logger.info(
                    "[Flywheel] Completed batch %d/%d in %.2fs — processed=%d, failed=%d",
                    batch_index,
                    len(batches),
                    time.perf_counter() - batch_started_at,
                    batch_processed,
                    batch_failed,
                )

            logger.info(
                "[Flywheel] Vectorization loop completed in %.2fs — processed=%d, failed=%d, total=%d",
                time.perf_counter() - started_at,
                processed_count,
                failed_count,
                total_publications,
            )

            return {
                "processed": processed_count,
                "failed": failed_count,
                "total": total_publications,
                "batch_size": self.batch_size,
                "batch_count": len(batches),
                "duration_seconds": round(time.perf_counter() - started_at, 2),
                "errors": errors
            }

        except httpx.HTTPError as exc:
            logger.error(f"[Flywheel] Failed to fetch publications from Java: {exc}")
            return {
                "processed": 0,
                "failed": 0,
                "total": 0,
                "batch_size": self.batch_size,
                "batch_count": 0,
                "duration_seconds": round(time.perf_counter() - started_at, 2),
                "errors": [f"HTTP error: {str(exc)}"]
            }
        except Exception as exc:
            logger.exception(f"[Flywheel] Vectorization loop crashed: {exc}")
            return {
                "processed": 0,
                "failed": 0,
                "total": 0,
                "batch_size": self.batch_size,
                "batch_count": 0,
                "duration_seconds": round(time.perf_counter() - started_at, 2),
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
