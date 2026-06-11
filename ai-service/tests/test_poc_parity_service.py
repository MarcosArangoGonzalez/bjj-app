import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from services.poc_parity_service import PocParityService


def test_fifty_fifty_ignores_incompatible_submission():
    frame = {
        "predictedPosition": "5050_guard",
        "positionConfidence": 0.91,
        "allTechniques": [
            {"name": "armbar", "confidence": 0.93, "type": "submission"},
        ],
    }

    label, confidence = PocParityService._select_primary_detection(frame)

    assert label == "5050_guard"
    assert confidence == 0.91


def test_fifty_fifty_keeps_specific_leg_lock_when_compatible():
    frame = {
        "predictedPosition": "5050_guard",
        "positionConfidence": 0.88,
        "allTechniques": [
            {"name": "heel_hook", "confidence": 0.94, "type": "submission"},
        ],
    }

    label, confidence = PocParityService._select_primary_detection(frame)

    assert label == "heel_hook"
    assert confidence == 0.94
