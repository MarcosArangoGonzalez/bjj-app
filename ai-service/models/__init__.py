"""Models package for BJJ AI Service."""

from .schemas import (
    # Primitive building blocks
    Keypoint,
    BoundingBox,

    # Geometric metrics
    GeometricHeuristics,
    JointAngles,

    # Frame detection
    FrameDetectionItem,

    # Request/Response
    AnalysisRequest,
    DetectedFrameDto,
    WebhookPayload,
    AnalysisStatus,
)

__all__ = [
    "Keypoint",
    "BoundingBox",
    "GeometricHeuristics",
    "JointAngles",
    "FrameDetectionItem",
    "AnalysisRequest",
    "DetectedFrameDto",
    "WebhookPayload",
    "AnalysisStatus",
]
