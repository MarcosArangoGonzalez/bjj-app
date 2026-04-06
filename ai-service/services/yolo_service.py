"""
YOLO service — YOLOv11-pose detection for BJJ technique analysis.

Phase 5B: Real YOLO integration (replaces POC simulation).

Architecture:
- YOLOv11-pose: 17 COCO keypoints per detected person
- Technique classifier: Heuristic-based (MVP) - returns "technique_unknown"
- Future: Train custom YOLOv11 classifier for BJJ techniques

COCO 17-point skeleton:
    0: nose,      1: left_eye,    2: right_eye,  3: left_ear,   4: right_ear,
    5: l_shoulder, 6: r_shoulder, 7: l_elbow,    8: r_elbow,
    9: l_wrist,   10: r_wrist,   11: l_hip,     12: r_hip,
   13: l_knee,   14: r_knee,    15: l_ankle,   16: r_ankle
"""

import logging
import numpy as np
from typing import List, Tuple, Optional

from ultralytics import YOLO
from models.schemas import Keypoint

logger = logging.getLogger(__name__)


class YoloService:
    """
    YOLOv11-pose detection service.

    Provides:
    1. detect_poses(): Extract 17 COCO keypoints from frame
    2. classify_technique(): Heuristic BJJ technique classification (MVP)
    """

    def __init__(self, model_path: str, confidence_threshold: float):
        """
        Initialize YOLO model.

        Args:
            model_path: Path to YOLOv11-pose weights (e.g., "models/yolov11n-pose.pt")
            confidence_threshold: Minimum confidence for keypoint detection (default: 0.5)
        """
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold

        try:
            self.model = YOLO(model_path)
            logger.info(
                "YOLOv11-pose model loaded: %s (confidence_threshold=%.2f)",
                model_path, confidence_threshold
            )
        except Exception as exc:
            logger.error("Failed to load YOLO model from %s: %s", model_path, exc)
            raise

    def detect_poses(self, frame: np.ndarray) -> List[Keypoint] | None:
        """
        Run YOLOv11-pose inference on a single frame.

        Args:
            frame: OpenCV image (BGR format, numpy array)

        Returns:
            List of 17 Keypoint objects (COCO format), or None if no person detected.

        Implementation notes:
        - Takes first detected person only (mjj videos typically have 1-2 people)
        - Returns None if no person detected or all keypoints have low confidence
        - Keypoint confidence threshold handled by geometry service (_CONF_MIN=0.25)
        """
        try:
            # Run inference (verbose=False to reduce log noise)
            results = self.model(frame, verbose=False)

            # Check if any detections
            if len(results) == 0 or results[0].keypoints is None:
                return None

            # Extract first person's keypoints
            # Shape: [num_people, 17, 3] where 3 = (x, y, confidence)
            kpts_data = results[0].keypoints.data

            if kpts_data.shape[0] == 0:
                return None

            # First person's keypoints [17, 3]
            first_person_kpts = kpts_data[0]

            # Convert to Keypoint objects
            keypoints = []
            for i in range(17):
                x, y, conf = first_person_kpts[i]
                keypoints.append(Keypoint(
                    x=float(x),
                    y=float(y),
                    conf=float(conf)
                ))

            # Check if we have enough confident keypoints (at least 5 above threshold)
            confident_count = sum(1 for kp in keypoints if kp.conf >= self.confidence_threshold)
            if confident_count < 5:
                logger.debug(
                    "Insufficient confident keypoints: %d/%d above threshold %.2f",
                    confident_count, len(keypoints), self.confidence_threshold
                )
                return None

            return keypoints

        except Exception as exc:
            logger.error("YOLO inference failed: %s", exc)
            return None

    def classify_technique(self, keypoints: List[Keypoint]) -> Tuple[str, float]:
        """
        Heuristic BJJ technique classifier.

        Args:
            keypoints: List of 17 COCO keypoints

        Returns:
            Tuple of (technique_name, confidence)

        MVP Implementation:
        - Returns "technique_unknown" with average keypoint confidence
        - Future Phase 5C: Train custom YOLOv11 classifier for BJJ techniques
          (guard, mount, side_control, back_control, armbar, etc.)

        Heuristic classifier logic (FUTURE):
        - Check relative positions of hips, shoulders, knees
        - Detect ground vs standing (ankles near hips = ground)
        - Detect arm positions for submissions (armbar = extended arm)
        - Detect leg positions for guards (closed guard = legs wrapped)
        """
        # Calculate average confidence across all keypoints
        avg_conf = np.mean([kp.conf for kp in keypoints])

        # MVP: Return generic label
        # TODO Phase 5C: Implement heuristic classifier
        return ("technique_unknown", float(avg_conf))

    def _detect_ground_vs_standing(self, keypoints: List[Keypoint]) -> str:
        """
        Helper: Detect if person is on ground or standing.

        Logic:
        - On ground: ankles Y-coord near hips Y-coord (vertical distance < threshold)
        - Standing: ankles Y-coord much higher than hips Y-coord

        Returns:
            "ground" | "standing" | "unknown"
        """
        try:
            left_hip = keypoints[11]
            right_hip = keypoints[12]
            left_ankle = keypoints[15]
            right_ankle = keypoints[16]

            # Check if keypoints are confident enough
            if any(kp.conf < self.confidence_threshold for kp in [left_hip, right_hip, left_ankle, right_ankle]):
                return "unknown"

            # Calculate vertical distance (assume Y increases downward in image coords)
            hip_y = (left_hip.y + right_hip.y) / 2
            ankle_y = (left_ankle.y + right_ankle.y) / 2

            vertical_distance = abs(ankle_y - hip_y)

            # Threshold: if ankles are within 100 pixels of hips vertically, assume ground
            # TODO: Normalize by body_scale instead of absolute pixels
            if vertical_distance < 100:
                return "ground"
            else:
                return "standing"

        except Exception:
            return "unknown"
