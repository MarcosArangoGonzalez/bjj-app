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

    def test_build_master_document_text_and_metadata(self):
        from services.rag_service import RagService
        with tempfile.TemporaryDirectory() as tmp:
            rag = RagService(_make_settings(tmp))
            doc = rag.build_master_document({
                "id": 1,
                "title": "Armbar",
                "description": "From guard",
                "primaryDetectedClass": "armbar",
                "tagNames": ["guard", "armbar"],
                "combatStory": [
                    {"category": "SUBMISSION", "technique": "armbar", "status": "attempted", "duration": 5}
                ],
                "sourceType": "youtube",
                "createdAt": "2024-01-01T00:00:00",
                "curated": True,
                "status": "COMPLETED",
            })
            assert doc.metadata["document_type"] == "master"
            assert doc.metadata["publication_id"] == "1"
            assert doc.metadata["curated"] is True
            assert "Armbar" in doc.page_content
            assert "difficulty" not in doc.metadata
            assert "outcome" not in doc.metadata

    def test_build_block_documents_deterministic_metadata(self):
        from services.rag_service import RagService
        with tempfile.TemporaryDirectory() as tmp:
            rag = RagService(_make_settings(tmp))
            docs = rag.build_block_documents({
                "id": 2,
                "title": "T",
                "combatStory": [
                    {"category": "TRANSITION", "technique": "guard_pass", "duration": 3, "start_timestamp": 10},
                    {"category": "SUBMISSION", "technique": "armbar", "duration": 5, "start_timestamp": 15},
                ],
                "curated": False,
            })
            assert len(docs) == 2
            assert docs[0].metadata["publication_id"] == "2"
            assert docs[0].metadata["block_index"] == 0
            assert docs[0].metadata["category"] == "TRANSITION"
            assert docs[1].metadata["block_index"] == 1

    def test_build_block_documents_empty_story(self):
        from services.rag_service import RagService
        with tempfile.TemporaryDirectory() as tmp:
            rag = RagService(_make_settings(tmp))
            assert rag.build_block_documents({"id": 3, "combatStory": None, "curated": False}) == []
