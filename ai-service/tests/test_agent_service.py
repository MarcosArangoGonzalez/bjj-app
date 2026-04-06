"""
Phase 5D: Agent Service tests.

Validates that analyze_frame() returns a non-empty string or None,
and never propagates exceptions (resilience guarantee).
"""

import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ.setdefault("GEMINI_API_KEY", "test-key")
os.environ.setdefault("WEBHOOK_SECRET", "test-secret")
os.environ.setdefault("INTERNAL_SECRET", "test-internal")

SAMPLE_JOINT_ANGLES = {
    "left_elbow_angle": 165.0,
    "right_elbow_angle": 170.0,
    "left_knee_angle": 90.0,
    "right_knee_angle": 85.0,
    "hip_spine_angle": 85.0,
    "spine_tilt_angle": 15.0,
}


def _make_services(tmp_dir: str):
    from config import Settings
    from services.rag_service import RagService
    from services.agent_service import AgentService

    settings = Settings(
        gemini_api_key=os.environ["GEMINI_API_KEY"],
        webhook_secret="test-secret",
        chroma_persist_directory=tmp_dir,
        chroma_collection_name="bjj_agent_test",
    )
    rag = RagService(settings)
    agent = AgentService(rag, settings)
    return agent


class TestAgentServiceResilience:

    def test_analyze_frame_returns_none_or_string(self):
        """analyze_frame() must return None or a non-empty string — never raise."""
        with tempfile.TemporaryDirectory() as tmp:
            agent = _make_services(tmp)
            result = agent.analyze_frame(
                detected_class="armbar",
                joint_angles=SAMPLE_JOINT_ANGLES,
                confidence=0.92,
            )
            # In test context with a real API key the LLM call may succeed or fail
            # depending on network. We only assert the type contract is respected.
            assert result is None or (isinstance(result, str) and len(result) > 0)

    def test_analyze_frame_returns_none_on_executor_failure(self, monkeypatch):
        """analyze_frame() returns None when the internal executor raises."""
        with tempfile.TemporaryDirectory() as tmp:
            agent = _make_services(tmp)

            def _raise(*args, **kwargs):
                raise RuntimeError("Simulated LLM failure")

            monkeypatch.setattr(agent, "_invoke_agent", _raise, raising=False)
            result = agent.analyze_frame("armbar", SAMPLE_JOINT_ANGLES, 0.9)
            assert result is None

    def test_analyze_frame_with_none_joint_angles_does_not_raise(self):
        """analyze_frame() with all-None angles must not raise."""
        with tempfile.TemporaryDirectory() as tmp:
            agent = _make_services(tmp)
            none_angles = {k: None for k in SAMPLE_JOINT_ANGLES}
            result = agent.analyze_frame(
                detected_class="guard",
                joint_angles=none_angles,
                confidence=0.5,
            )
            assert result is None or isinstance(result, str)

    def test_analyze_frame_low_confidence_does_not_raise(self):
        """analyze_frame() with confidence=0.0 must not raise."""
        with tempfile.TemporaryDirectory() as tmp:
            agent = _make_services(tmp)
            result = agent.analyze_frame("unknown", SAMPLE_JOINT_ANGLES, 0.0)
            assert result is None or isinstance(result, str)
