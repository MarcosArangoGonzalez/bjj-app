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
            assert docs[0].metadata["category"] == "transition"
            assert docs[1].metadata["block_index"] == 1

    def test_build_block_documents_empty_story(self):
        from services.rag_service import RagService
        with tempfile.TemporaryDirectory() as tmp:
            rag = RagService(_make_settings(tmp))
            assert rag.build_block_documents({"id": 3, "combatStory": None, "curated": False}) == []

    def test_seed_quality_documents_cover_golden_topics(self):
        from services.rag_seed import build_seed_documents
        docs = build_seed_documents()
        techniques = {doc.metadata["technique"] for doc in docs}
        assert len(docs) >= 14
        assert {"triangle_choke", "kimura", "guard_pass", "guard_retention"}.issubset(techniques)
        assert all(doc.metadata["curated"] is True for doc in docs)

    def test_query_documents_normalises_filters_dedupes_and_prioritises_curated(self):
        from langchain_core.documents import Document
        from services.rag_service import RagService

        class FakeVectorStore:
            def __init__(self):
                self.docs = [
                    Document(
                        page_content="Triangle curated",
                        metadata={
                            "document_type": "seed",
                            "publication_id": "seed-1",
                            "block_index": 0,
                            "technique": "triangle",
                            "category": "submission",
                            "curated": True,
                        },
                    ),
                    Document(
                        page_content="Triangle duplicate",
                        metadata={
                            "document_type": "seed",
                            "publication_id": "seed-1",
                            "block_index": 0,
                            "technique": "triangle",
                            "category": "submission",
                            "curated": True,
                        },
                    ),
                    Document(
                        page_content="Triangle non curated",
                        metadata={
                            "document_type": "block",
                            "publication_id": "42",
                            "block_index": 2,
                            "technique": "triangle",
                            "category": "submission",
                            "curated": False,
                        },
                    ),
                ]

            def _matches(self, doc, condition):
                if not condition:
                    return True
                if "$and" in condition:
                    return all(self._matches(doc, part) for part in condition["$and"])
                for key, expected in condition.items():
                    value = doc.metadata.get(key)
                    if isinstance(expected, dict) and "$in" in expected:
                        if value not in expected["$in"]:
                            return False
                    elif isinstance(expected, dict) and "$eq" in expected:
                        if value != expected["$eq"]:
                            return False
                    elif value != expected:
                        return False
                return True

            def similarity_search(self, query, k=4, filter=None):
                return [doc for doc in self.docs if self._matches(doc, filter)][:k]

            def similarity_search_with_relevance_scores(self, query, k=4, filter=None):
                return [(doc, 0.75) for doc in self.docs if self._matches(doc, filter)][:k]

        _noop = lambda *a, **kw: None
        rag = RagService.__new__(RagService)
        rag.vectorstore = FakeVectorStore()
        rag.retrieval_k = 4
        rag.logger = type("Logger", (), {"warning": _noop, "error": _noop, "debug": _noop, "info": _noop})()

        docs = rag.query_documents(
            "triangle",
            category="SUBMISSION",
            technique="triangle choke",
            k=3,
        )

        assert len(docs) == 2
        assert docs[0].metadata["curated"] is True
        assert docs[0].metadata["technique"] == "triangle"
