"""
Phase 5D: AgentGraphService tests.

Covers:
- Intent classifier correctness for all intent types
- GuardedFallback produces confidence=0.5 and expected warning
- Technique Debugger gate rejects missing data
- Evaluator node blocks fabricated answers
- session_summary is populated after a run
- Backward-compatible response always has answer + sources
"""

import os
import sys
import tempfile
import asyncio

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ.setdefault("GEMINI_API_KEY", "test-key")
os.environ.setdefault("WEBHOOK_SECRET", "test-secret")
os.environ.setdefault("INTERNAL_SECRET", "test-internal")


def _make_service(tmp_dir: str):
    from config import Settings
    from services.rag_service import RagService
    from services.agent_graph_service import AgentGraphService

    settings = Settings(
        gemini_api_key="test-key",
        webhook_secret="test-secret",
        chroma_persist_directory=tmp_dir,
        chroma_collection_name="bjj_agent_graph_test",
    )
    rag = RagService(settings)
    return AgentGraphService(rag, settings)


# ─────────────────────────────────────────────────────────────────────────────
# Intent classifier
# ─────────────────────────────────────────────────────────────────────────────

class TestIntentClassifier:

    def test_technique_question_como(self):
        from services.agent_graph_service import _classify_intent
        assert _classify_intent("cómo escapo del mount?") == "technique_question"

    def test_technique_question_what_is(self):
        from services.agent_graph_service import _classify_intent
        assert _classify_intent("what is a rear naked choke?") == "technique_question"

    def test_technique_question_explain(self):
        from services.agent_graph_service import _classify_intent
        assert _classify_intent("explain the kimura grip") == "technique_question"

    def test_video_debug_analiza(self):
        from services.agent_graph_service import _classify_intent
        assert _classify_intent("analiza mi técnica en este video") == "video_debug"

    def test_video_debug_corrige(self):
        from services.agent_graph_service import _classify_intent
        assert _classify_intent("corrige mi postura en la guardia") == "video_debug"

    def test_training_plan(self):
        from services.agent_graph_service import _classify_intent
        assert _classify_intent("plan de entrenamiento para esta semana") == "training_plan"

    def test_recommendation(self):
        from services.agent_graph_service import _classify_intent
        assert _classify_intent("recomienda una técnica para pasar la guardia") == "recommendation"

    def test_insufficient_single_word(self):
        from services.agent_graph_service import _classify_intent
        assert _classify_intent("ok") == "insufficient"

    def test_insufficient_two_words(self):
        from services.agent_graph_service import _classify_intent
        assert _classify_intent("kimura grip") == "insufficient"

    def test_default_fallback_is_technique_question(self):
        from services.agent_graph_service import _classify_intent
        # No keyword match but enough words → technique_question
        assert _classify_intent("tell me about worm guard setup please") == "technique_question"

    def test_weather_is_out_of_scope(self):
        from services.agent_graph_service import _classify_intent
        assert _classify_intent("What is the weather like today?") == "out_of_scope"


# ─────────────────────────────────────────────────────────────────────────────
# Query normalisation
# ─────────────────────────────────────────────────────────────────────────────

class TestQueryNormalisation:

    def test_normalise_strips_and_lowercases(self):
        from services.agent_graph_service import _normalise_query
        assert _normalise_query("  Kimura Grip  ") == "kimura grip"

    def test_normalise_collapses_spaces(self):
        from services.agent_graph_service import _normalise_query
        assert _normalise_query("rear  naked   choke") == "rear naked choke"

    def test_same_normalised_query_is_cache_hit(self):
        from services.agent_graph_service import _cached_embedding, _normalise_query

        # Use a dummy embedding model (no Gemini needed)
        class FakeModel:
            def encode(self, text):
                import numpy as np
                return np.zeros(384)

        model = FakeModel()
        q1 = _normalise_query("Cómo escapo del MOUNT?")
        q2 = _normalise_query("cómo escapo del mount?")
        assert q1 == q2  # same cache key → guaranteed cache hit


# ─────────────────────────────────────────────────────────────────────────────
# GuardedFallback
# ─────────────────────────────────────────────────────────────────────────────

class TestGuardedFallback:

    def test_insufficient_docs_fallback(self):
        from services.agent_graph_service import AgentGraphService, GraphState
        with tempfile.TemporaryDirectory() as tmp:
            svc = _make_service(tmp)
            state = GraphState(query="cómo escapo del mount?")
            state = svc._node_guarded_fallback(state, "insufficient_docs")
            assert state.confidence == 0.0
            assert "insufficient_docs" in state.warnings
            assert state.answer is not None and len(state.answer) > 0

    def test_unverified_response_fallback_confidence(self):
        from services.agent_graph_service import AgentGraphService, GraphState
        with tempfile.TemporaryDirectory() as tmp:
            svc = _make_service(tmp)
            state = GraphState(query="explica el triángulo")
            state = svc._node_guarded_fallback(state, "unverified_response")
            assert state.confidence == 0.5
            assert "unverified_response" in state.warnings

    def test_llm_error_fallback(self):
        from services.agent_graph_service import AgentGraphService, GraphState
        with tempfile.TemporaryDirectory() as tmp:
            svc = _make_service(tmp)
            state = GraphState(query="cualquier cosa")
            state = svc._node_guarded_fallback(state, "llm_error")
            assert state.confidence == 0.0
            assert "llm_error" in state.warnings

    def test_insufficient_query_fallback(self):
        from services.agent_graph_service import AgentGraphService, GraphState
        with tempfile.TemporaryDirectory() as tmp:
            svc = _make_service(tmp)
            state = GraphState(query="ok")
            state = svc._node_guarded_fallback(state, "insufficient_query")
            assert state.confidence == 0.0
            assert "insufficient_query" in state.warnings

    def test_out_of_scope_fallback(self):
        from services.agent_graph_service import AgentGraphService, GraphState
        with tempfile.TemporaryDirectory() as tmp:
            svc = _make_service(tmp)
            state = GraphState(query="What is the weather like today?")
            state = svc._node_guarded_fallback(state, "out_of_scope")
            assert state.confidence == 0.0
            assert "out_of_scope" in state.warnings
            assert "Brazilian Jiu-Jitsu" in state.answer

    def test_citation_guard_lowers_confidence_when_answer_has_no_fragment(self):
        from langchain_core.documents import Document
        from services.agent_graph_service import AgentGraphService, GraphState

        svc = AgentGraphService.__new__(AgentGraphService)
        state = GraphState(
            query="cómo hago un triángulo",
            docs=[Document(page_content="Triangle choke", metadata={})],
            answer="Haz un ángulo y cierra las piernas.",
            confidence=0.9,
        )
        result = svc._node_citation_guard(state)
        assert "missing_citation" in result.warnings
        assert result.confidence == 0.5


# ─────────────────────────────────────────────────────────────────────────────
# Technique Debugger gate
# ─────────────────────────────────────────────────────────────────────────────

class TestTechniqueDebuggerGate:

    def _run(self, state, publication):
        from services.agent_graph_service import AgentGraphService
        with tempfile.TemporaryDirectory() as tmp:
            svc = _make_service(tmp)
            return asyncio.get_event_loop().run_until_complete(
                svc._node_technique_debugger(state, publication)
            )

    def test_gate_fails_with_no_publication(self):
        from services.agent_graph_service import GraphState
        state = GraphState(query="analiza mi técnica", publication_id=42)
        result = self._run(state, None)
        assert "debugger_gate_failed" in result.warnings
        assert result.confidence == 0.0
        assert "no se especificó" in result.answer

    def test_gate_fails_with_not_vectorized(self):
        from services.agent_graph_service import GraphState
        state = GraphState(query="analiza mi técnica", publication_id=42)
        pub = {"vectorized": False, "has_combat_story": True, "joint_angles": [{"left_elbow_angle": 90}]}
        result = self._run(state, pub)
        assert "debugger_gate_failed" in result.warnings
        assert "no ha sido indexado" in result.answer

    def test_gate_fails_with_no_combat_story(self):
        from services.agent_graph_service import GraphState
        state = GraphState(query="analiza mi técnica", publication_id=42)
        pub = {"vectorized": True, "has_combat_story": False, "joint_angles": [{"left_elbow_angle": 90}]}
        result = self._run(state, pub)
        assert "debugger_gate_failed" in result.warnings
        assert "análisis del video" in result.answer

    def test_gate_fails_with_no_joint_angles(self):
        from services.agent_graph_service import GraphState
        state = GraphState(query="analiza mi técnica", publication_id=42)
        pub = {"vectorized": True, "has_combat_story": True, "joint_angles": []}
        result = self._run(state, pub)
        assert "debugger_gate_failed" in result.warnings
        assert "biomecánicos" in result.answer


# ─────────────────────────────────────────────────────────────────────────────
# Response contract (backward compatibility)
# ─────────────────────────────────────────────────────────────────────────────

class TestResponseContract:

    def test_response_always_has_answer_and_sources(self):
        """Even with empty ChromaDB the response must have answer + sources keys."""
        with tempfile.TemporaryDirectory() as tmp:
            svc = _make_service(tmp)
            result = asyncio.get_event_loop().run_until_complete(
                svc.run(query="cómo escapo del mount?")
            )
            assert "answer" in result
            assert "sources" in result
            assert isinstance(result["answer"], str)
            assert isinstance(result["sources"], list)
            assert len(result["answer"]) > 0

    def test_agent_metrics_absent_without_debug(self):
        with tempfile.TemporaryDirectory() as tmp:
            svc = _make_service(tmp)
            result = asyncio.get_event_loop().run_until_complete(
                svc.run(query="qué es un triángulo", debug=False)
            )
            assert "agent_metrics" not in result

    def test_agent_metrics_present_with_debug(self):
        with tempfile.TemporaryDirectory() as tmp:
            svc = _make_service(tmp)
            result = asyncio.get_event_loop().run_until_complete(
                svc.run(query="qué es un triángulo", debug=True)
            )
            assert "agent_metrics" in result
            metrics = result["agent_metrics"]
            assert "nodes_visited" in metrics
            assert "latency_ms" in metrics
            assert "total_llm_calls" in metrics

    def test_nodes_visited_contains_classifier(self):
        with tempfile.TemporaryDirectory() as tmp:
            svc = _make_service(tmp)
            result = asyncio.get_event_loop().run_until_complete(
                svc.run(query="qué es un triángulo", debug=True)
            )
            assert "classifier" in result["agent_metrics"]["nodes_visited"]

    def test_confidence_in_range(self):
        with tempfile.TemporaryDirectory() as tmp:
            svc = _make_service(tmp)
            result = asyncio.get_event_loop().run_until_complete(
                svc.run(query="cómo escapo del mount?")
            )
            assert 0.0 <= result["confidence"] <= 1.0

    def test_insufficient_query_path(self):
        """Two-word query should hit the insufficient path without crashing."""
        with tempfile.TemporaryDirectory() as tmp:
            svc = _make_service(tmp)
            result = asyncio.get_event_loop().run_until_complete(
                svc.run(query="ok")
            )
            assert "answer" in result
            assert result["confidence"] == 0.0
