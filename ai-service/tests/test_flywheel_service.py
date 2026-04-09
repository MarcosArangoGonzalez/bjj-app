import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class DummyRagService:
    def __init__(self):
        self.vectorstore = object()


def _make_settings(batch_size: int = 50):
    return SimpleNamespace(
        roboflow_api_key="",
        internal_secret="test-internal",
        java_callback_url="http://backend:8080/api/v1/analysis/webhook",
        flywheel_batch_size=batch_size,
    )


def test_iter_batches_uses_configured_batch_size():
    from services.flywheel_service import FlywheelService

    service = FlywheelService(DummyRagService(), _make_settings(batch_size=3))
    batches = service._iter_batches([{"id": idx} for idx in range(7)])

    assert [len(batch) for batch in batches] == [3, 3, 1]


def test_iter_batches_defaults_to_single_batch_when_small():
    from services.flywheel_service import FlywheelService

    service = FlywheelService(DummyRagService(), _make_settings(batch_size=50))
    batches = service._iter_batches([{"id": 1}, {"id": 2}])

    assert len(batches) == 1
    assert batches[0] == [{"id": 1}, {"id": 2}]
