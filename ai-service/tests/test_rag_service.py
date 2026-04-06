"""
Phase 5D: RAG Service tests.

Validates ChromaDB retrieval behaviour: always returns a list,
never raises exceptions on unknown categories.
"""

import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ.setdefault("GEMINI_API_KEY", "test-key")
os.environ.setdefault("WEBHOOK_SECRET", "test-secret")
os.environ.setdefault("INTERNAL_SECRET", "test-internal")


def _make_settings(tmp_dir: str):
    """Settings with isolated chroma_db for each test run."""
    from config import Settings
    return Settings(
        gemini_api_key="test-key",
        webhook_secret="test-secret",
        chroma_persist_directory=tmp_dir,
        chroma_collection_name="bjj_test",
    )


class TestRagServiceRetrieval:

    def test_retrieve_returns_list_on_empty_db(self):
        """retrieve() on an empty ChromaDB must return an empty list, never raise."""
        from services.rag_service import RagService
        with tempfile.TemporaryDirectory() as tmp:
            settings = _make_settings(tmp)
            rag = RagService(settings)
            results = rag.retrieve("armbar", category="armbar", k=3)
            assert isinstance(results, list)

    def test_retrieve_returns_list_length_lte_k(self):
        """retrieve() must return at most k results."""
        from services.rag_service import RagService
        with tempfile.TemporaryDirectory() as tmp:
            settings = _make_settings(tmp)
            rag = RagService(settings)
            results = rag.retrieve("armbar", category="armbar", k=3)
            assert len(results) <= 3

    def test_retrieve_never_throws_on_unknown_category(self):
        """retrieve() with an unknown category must return a list, never raise."""
        from services.rag_service import RagService
        with tempfile.TemporaryDirectory() as tmp:
            settings = _make_settings(tmp)
            rag = RagService(settings)
            results = rag.retrieve("unknown_technique", category="nonexistent_category", k=3)
            assert isinstance(results, list)

    def test_retrieve_never_throws_on_empty_query(self):
        """retrieve() with empty string query must return a list, never raise."""
        from services.rag_service import RagService
        with tempfile.TemporaryDirectory() as tmp:
            settings = _make_settings(tmp)
            rag = RagService(settings)
            results = rag.retrieve("", category="armbar", k=3)
            assert isinstance(results, list)

    def test_get_collection_stats_returns_dict(self):
        """get_collection_stats() must return a dict with 'total_chunks' key."""
        from services.rag_service import RagService
        with tempfile.TemporaryDirectory() as tmp:
            settings = _make_settings(tmp)
            rag = RagService(settings)
            stats = rag.get_collection_stats()
            assert isinstance(stats, dict)
            assert "total_chunks" in stats
