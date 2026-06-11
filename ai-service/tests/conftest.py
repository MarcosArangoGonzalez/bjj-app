import os
import sys

import pytest


sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ.setdefault("GEMINI_API_KEY", "test-key")
os.environ.setdefault("WEBHOOK_SECRET", "test-secret")
os.environ.setdefault("INTERNAL_SECRET", "test-internal")


class DeterministicTestEmbeddings:
    """Fast local embeddings for tests that only need Chroma semantics."""

    def __init__(self, *args, **kwargs):
        pass

    def _embed(self, text: str) -> list[float]:
        seed = sum(ord(ch) for ch in text or "")
        vector = [0.0] * 384
        vector[seed % 384] = 1.0
        vector[(seed * 31 + 7) % 384] = 0.5
        return vector

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class DeterministicSentenceModel:
    def encode(self, text: str):
        import numpy as np

        return np.array(DeterministicTestEmbeddings().embed_query(text))


@pytest.fixture(autouse=True)
def patch_embedding_models(monkeypatch):
    import services.rag_service as rag_service
    import services.agent_graph_service as agent_graph_service

    monkeypatch.setattr(
        rag_service,
        "HuggingFaceEmbeddings",
        DeterministicTestEmbeddings,
    )
    monkeypatch.setattr(
        agent_graph_service.AgentGraphService,
        "_get_embedding_model",
        lambda self: DeterministicSentenceModel(),
    )
