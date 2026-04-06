"""
RF Position Service — Random Forest classifier for BJJ position detection.

Phase 5C BLOQUE 2: Integrates the trained RF model from bjj-recognition-poc.

Model Details:
- Trained on ViCoS dataset (120K frames, 18 position classes)
- 95.6% test accuracy
- Features: 35 = 17×(x_norm, y_norm) + avg_confidence
- Normalization: hip-centered, shoulder-hip scaled (resolution-independent)

Source: bjj-recognition-poc/python/hybrid_bjj_detector.py
"""

import logging
import joblib
import json
import numpy as np
import warnings

# Suppress sklearn/joblib parallel verbose output (RF predict generates hundreds of lines)
warnings.filterwarnings("ignore", category=UserWarning, module="sklearn")
logging.getLogger("joblib").setLevel(logging.WARNING)
from typing import List, Dict, Optional
from pathlib import Path

from models.schemas import Keypoint

logger = logging.getLogger(__name__)


class RFPositionService:
    """
    Random Forest position classifier for BJJ pose analysis.

    Provides:
    1. classify_position(): Predict BJJ position from 17 COCO keypoints
    2. detect_contradiction(): Check if YOLO/RF results contradict
    """

    # Reliable YOLO classes (high confidence, don't need RF validation)
    YOLO_RELIABLE_CLASSES = {
        "armbar", "triangle", "rear_naked_choke", "kimura",
        "heel_hook", "omoplata", "guillotine"
    }

    def __init__(self, model_path: str = "models/bjj_pose_classifier.pkl"):
        """
        Initialize RF Position Service.

        Args:
            model_path: Path to trained Random Forest model PKL file

        Raises:
            FileNotFoundError: If model file doesn't exist
            ValueError: If model format is invalid
        """
        self.model_path = Path(model_path)
        self.is_available = False
        self.model = None
        self.label_mapping = {}
        self.idx_to_label = {}

        try:
            self._load_model()
        except Exception as exc:
            logger.error("Failed to load RF model from %s: %s", model_path, exc)
            logger.warning("RF Position Service disabled - will skip RF predictions")

    def _load_model(self):
        """Load PKL file with Random Forest model and label mapping."""
        if not self.model_path.exists():
            raise FileNotFoundError(f"RF model not found: {self.model_path}")

        logger.info("Loading RF model from %s...", self.model_path)

        # Load PKL (format: dict with 'model' and 'label_mapping' keys)
        data = joblib.load(self.model_path)

        if not isinstance(data, dict):
            raise ValueError(f"Invalid PKL format: expected dict, got {type(data)}")

        self.model = data.get("model")
        self.label_mapping = data.get("label_mapping", {})

        if self.model is None:
            raise ValueError("PKL file missing 'model' key")

        # Silence joblib parallel verbose output (set during training, noisy at inference)
        if hasattr(self.model, 'verbose'):
            self.model.verbose = 0

        # Create reverse mapping (index → label)
        self.idx_to_label = {v: k for k, v in self.label_mapping.items()}

        self.is_available = True
        logger.info(
            "✓ RF model loaded successfully (%d classes, accuracy: %.1f%%)",
            len(self.label_mapping),
            data.get("metrics", {}).get("test_accuracy", 0.0) * 100
        )

    def _extract_features(self, keypoints: List[Keypoint]) -> Optional[np.ndarray]:
        """
        Extract 35 resolution-independent features from COCO keypoints.

        Features:
        - 17 keypoints as (x_norm, y_norm) relative to hip center
        - Normalized by body_scale (shoulder-hip distance)
        - 1 average confidence value
        Total: 17×2 + 1 = 35 features

        Args:
            keypoints: List of 17 COCO keypoints

        Returns:
            numpy array of 35 features, or None if extraction fails

        Normalization method (from PoC hybrid_bjj_detector.py lines 886-929):
        1. Hip center: (left_hip + right_hip) / 2
        2. Shoulder center: (left_shoulder + right_shoulder) / 2
        3. Body scale: Euclidean distance from hip center to shoulder center
        4. For each keypoint: (x_norm, y_norm) = (x - hip_cx, y - hip_cy) / body_scale
        """
        if len(keypoints) != 17:
            logger.warning("Expected 17 keypoints, got %d", len(keypoints))
            return None

        try:
            # Extract coordinates and confidences
            kp_array = np.array([[kp.x, kp.y, kp.conf] for kp in keypoints])

            # COCO indices
            L_HIP, R_HIP = 11, 12
            L_SHOULDER, R_SHOULDER = 5, 6

            # Calculate hip center (origin for normalization)
            hip_cx = (kp_array[L_HIP, 0] + kp_array[R_HIP, 0]) / 2.0
            hip_cy = (kp_array[L_HIP, 1] + kp_array[R_HIP, 1]) / 2.0

            # Calculate shoulder center
            shoulder_cx = (kp_array[L_SHOULDER, 0] + kp_array[R_SHOULDER, 0]) / 2.0
            shoulder_cy = (kp_array[L_SHOULDER, 1] + kp_array[R_SHOULDER, 1]) / 2.0

            # Body scale: shoulder-to-hip distance
            body_scale = np.sqrt(
                (shoulder_cx - hip_cx) ** 2 + (shoulder_cy - hip_cy) ** 2
            )

            # Safety: avoid division by zero
            if body_scale < 1e-6:
                logger.warning("Body scale too small (%.6f), using fallback", body_scale)
                body_scale = 1.0

            # Normalize all keypoints
            features = []
            for i in range(17):
                x_norm = (kp_array[i, 0] - hip_cx) / body_scale
                y_norm = (kp_array[i, 1] - hip_cy) / body_scale
                features.extend([x_norm, y_norm])

            # Add average confidence as 35th feature
            avg_conf = np.mean(kp_array[:, 2])
            features.append(avg_conf)

            return np.array(features, dtype=np.float32)

        except Exception as exc:
            logger.error("Feature extraction failed: %s", exc)
            return None

    def classify_position(self, keypoints: List[Keypoint]) -> Optional[Dict]:
        """
        Predict BJJ position from COCO keypoints using Random Forest.

        Args:
            keypoints: List of 17 COCO keypoints

        Returns:
            Dictionary with:
            - position: Predicted position name (e.g., "mount1", "guard")
            - position_base: Base position without angle suffix (e.g., "mount")
            - confidence: Prediction confidence (0.0-1.0)
            - dominant_athlete: "top" or "bottom" or "standing"
            - source: "random_forest"

            Returns None if RF unavailable or prediction fails
        """
        if not self.is_available:
            return None

        try:
            # Extract 35 features
            features = self._extract_features(keypoints)
            if features is None:
                return None

            # Predict with Random Forest
            prediction_idx = self.model.predict([features])[0]
            probabilities = self.model.predict_proba([features])[0]
            confidence = float(probabilities[prediction_idx])

            # Get position label
            position = self.idx_to_label.get(prediction_idx, "unknown")

            # Extract base position (remove angle suffix: "mount1" → "mount")
            position_base = position.rstrip("12")

            # Determine dominant athlete
            dominant = self._determine_dominant_athlete(position_base)

            return {
                "position": position,
                "position_base": position_base,
                "confidence": confidence,
                "dominant_athlete": dominant,
                "source": "random_forest"
            }

        except Exception as exc:
            logger.error("RF prediction failed: %s", exc)
            return None

    def _determine_dominant_athlete(self, position_base: str) -> str:
        """
        Determine which athlete is dominant in the position.

        Args:
            position_base: Base position name (e.g., "mount", "guard")

        Returns:
            "top", "bottom", or "standing"
        """
        top_positions = {"mount", "side_control", "back"}
        bottom_positions = {"closed_guard", "open_guard", "half_guard", "5050_guard"}
        standing_positions = {"standing", "takedown"}

        if position_base in top_positions:
            return "top"
        elif position_base in bottom_positions:
            return "bottom"
        elif position_base in standing_positions:
            return "standing"
        else:
            return "neutral"

    def detect_contradiction(
        self,
        yolo_class: Optional[str],
        rf_result: Optional[Dict]
    ) -> bool:
        """
        Detect if YOLO and RF predictions contradict each other.

        Contradiction occurs when:
        - YOLO detects submission (armbar, RNC, etc.)
        - RF detects positional control (mount, guard, etc.)
        - This indicates RF may have missed the submission setup

        Args:
            yolo_class: YOLO detected technique (can be None)
            rf_result: RF prediction result dictionary (can be None)

        Returns:
            True if contradiction detected, False otherwise

        Example contradictions:
        - YOLO: "rear_naked_choke", RF: "mount" → contradiction
        - YOLO: "armbar", RF: "side_control" → contradiction
        - YOLO: "guard", RF: "closed_guard" → no contradiction
        """
        if not yolo_class or not rf_result:
            return False

        # If YOLO class is reliable (submission), check for position contradiction
        if yolo_class.lower() in self.YOLO_RELIABLE_CLASSES:
            rf_position = rf_result.get("position_base", "")

            # Contradiction: YOLO sees submission, RF sees position
            if rf_position in {"mount", "side_control", "back", "guard", "half_guard"}:
                logger.warning(
                    "Contradiction detected: YOLO='%s', RF='%s' (confidence=%.2f)",
                    yolo_class, rf_position, rf_result.get("confidence", 0.0)
                )
                return True

        return False
