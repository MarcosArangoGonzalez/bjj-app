"""
AgentGraphService — BJJ Intelligent Knowledge System (Phase 5D)

Custom graph implementation (no LangGraph dependency).
Structurally isomorphic to a LangGraph graph for mechanical post-TFG migration.

Nodes: IntentClassifier → Router → Retriever → Generator →
       CombinedEvaluator → QueryRewriter (retry) → TechniqueDebugger → GuardedFallback
"""

import logging
import re
import time
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Dict, List, Optional

from langchain_core.documents import Document

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Graph State
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class GraphState:
    query: str
    intent: Optional[str] = None
    docs: List[Document] = field(default_factory=list)
    answer: Optional[str] = None
    confidence: float = 0.0
    warnings: List[str] = field(default_factory=list)
    mode: str = "stateless"
    session_summary: Optional[str] = None
    publication_id: Optional[int] = None
    # Filters from caller
    category_filter: Optional[str] = None
    technique_filter: Optional[str] = None
    # Internal routing
    _rewrite_attempted: bool = False
    # Metrics
    retrieval_attempts: int = 0
    grader_passed_first_attempt: bool = False
    hallucination_detected: bool = False
    nodes_visited: List[str] = field(default_factory=list)
    total_llm_calls: int = 0
    latency_ms: float = 0.0
    embedding_cache_hit: bool = False
    _start_time: float = field(default_factory=time.time)


# ─────────────────────────────────────────────────────────────────────────────
# Intent Classifier — rules first, zero LLM cost
# ─────────────────────────────────────────────────────────────────────────────

_INTENT_RULES: Dict[str, List[str]] = {
    "video_debug": [
        "analiza", "analizar", "analízame", "corrige", "corregir", "corrígeme",
        "mi técnica", "mi video", "mi vídeo", "fallo en", "qué hago mal",
        "debug", "revisar mi", "revisa mi",
    ],
    "training_plan": [
        "plan de entrenamiento", "plan semanal", "rutina", "semana de entreno",
        "entrenamiento semanal", "programa", "sparring esta semana",
    ],
    "recommendation": [
        "recomienda", "recomiéndame", "qué debería", "mejor técnica",
        "mejor posición", "qué técnica usar", "consejo", "tip",
    ],
    "technique_question": [
        "cómo", "como ", "qué es", "que es ", "explica", "diferencia entre",
        "cuándo", "cuando ", "por qué", "por que ", "enseñame", "enséñame",
        "how", "what is", "explain", "when to",
    ],
}

_INSUFFICIENT_MIN_WORDS = 3


def _classify_intent(query: str) -> str:
    q = query.lower().strip()
    for intent, keywords in _INTENT_RULES.items():
        for kw in keywords:
            if kw in q:
                return intent
    if len(q.split()) < _INSUFFICIENT_MIN_WORDS:
        return "insufficient"
    return "technique_question"  # default fallback


# ─────────────────────────────────────────────────────────────────────────────
# Embedding cache with query normalisation
# ─────────────────────────────────────────────────────────────────────────────

def _normalise_query(q: str) -> str:
    return re.sub(r"\s+", " ", q.lower().strip())


@lru_cache(maxsize=200)
def _cached_embedding(normalised_query: str, embedding_model: Any) -> tuple:
    """Returns tuple (not list) so lru_cache can hash the result."""
    return tuple(embedding_model.encode(normalised_query).tolist())


# ─────────────────────────────────────────────────────────────────────────────
# Fallback messages
# ─────────────────────────────────────────────────────────────────────────────

_FALLBACK_MESSAGES = {
    "unverified_response": (
        "Encontré información relevante pero no pude verificar que mi respuesta "
        "esté completamente respaldada por la base de conocimiento. "
        "Lo que puedo confirmar con seguridad: {partial}"
    ),
    "insufficient_docs": (
        "No tengo suficiente información sobre este tema específico en la base de "
        "conocimiento actual. Intenta reformular la pregunta o pregunta sobre una "
        "técnica relacionada."
    ),
    "debugger_gate_failed": (
        "No puedo depurar este video porque {reason}. "
        "Asegúrate de que el video haya sido completamente analizado antes de "
        "solicitar una sesión de debug."
    ),
    "llm_error": (
        "El servicio de IA no está disponible temporalmente. Por favor, inténtalo "
        "de nuevo en un momento."
    ),
    "insufficient_query": (
        "La consulta es demasiado corta para procesarla. Por favor, describe la "
        "técnica o posición BJJ sobre la que quieres información."
    ),
}


def _debugger_gate_reason(pub: Optional[Dict]) -> str:
    if pub is None:
        return "no se especificó ningún video"
    if not pub.get("vectorized"):
        return "el video aún no ha sido indexado"
    if not pub.get("has_combat_story"):
        return "el análisis del video todavía está en curso"
    if not pub.get("joint_angles"):
        return "no se capturaron datos biomecánicos para este video"
    return "faltan datos requeridos"


# ─────────────────────────────────────────────────────────────────────────────
# Main Service
# ─────────────────────────────────────────────────────────────────────────────

class AgentGraphService:
    """
    Custom graph agent for BJJ knowledge queries.

    Wires directly into the existing RagService and Gemini LLM.
    No LangGraph dependency — uses plain Python state machine.
    """

    def __init__(self, rag_service, settings):
        self._rag = rag_service
        self._settings = settings
        self._llm = None
        self._llm_provider: Optional[str] = None
        self._failed_providers: set = set()
        self._embedding_model = None

    # ── LLM (lazy init via cascade factory: Gemini → Groq → Ollama) ──────────

    def _get_llm(self):
        if self._llm is None:
            from services.llm_factory import get_llm_with_name
            try:
                self._llm, self._llm_provider = get_llm_with_name(
                    self._settings, excluded=self._failed_providers
                )
            except Exception as exc:
                logger.error("No LLM provider available: %s", exc)
        return self._llm

    def _get_embedding_model(self):
        if self._embedding_model is None:
            try:
                from sentence_transformers import SentenceTransformer
                self._embedding_model = SentenceTransformer(
                    "sentence-transformers/all-MiniLM-L6-v2"
                )
            except Exception as exc:
                logger.error("Failed to init embedding model: %s", exc)
        return self._embedding_model

    def _java_base_url(self) -> str:
        """Derives the Java base URL from the callback URL in settings."""
        callback = getattr(self._settings, "java_callback_url", "")
        if "/api/v1" in callback:
            return callback.rsplit("/api/v1", 1)[0]
        return callback.rsplit("/api/", 1)[0] if "/api/" in callback else callback

    async def _fetch_publication_for_debugger(self, publication_id: int) -> Optional[Dict]:
        """
        Fetches publication context from Java for the Technique Debugger gate.
        - combat_story: GET /api/v1/publications/{id}/story
        - vectorized: derived from ChromaDB (docs with matching publication_id exist)
        - joint_angles: extracted from combat_story blocks
        Returns None on any error.
        """
        try:
            import httpx
            base = self._java_base_url()
            story_url = f"{base}/api/v1/publications/{publication_id}/story"
            headers = {}
            if getattr(self._settings, "internal_secret", ""):
                headers["X-Internal-Secret"] = self._settings.internal_secret

            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(story_url, headers=headers)
                resp.raise_for_status()
                combat_story = resp.json() if resp.text.strip() else []

            # Determine vectorized: does ChromaDB have docs for this publication?
            try:
                existing = self._rag.vectorstore._collection.get(
                    where={"publication_id": str(publication_id)}, limit=1
                )
                vectorized = bool(existing and existing.get("ids"))
            except Exception:
                vectorized = False

            # Extract joint_angles from the first combat_story block that has them
            joint_angles = []
            if isinstance(combat_story, list):
                for block in combat_story:
                    if isinstance(block, dict) and block.get("joint_angles"):
                        joint_angles.append(block["joint_angles"])

            return {
                "vectorized": vectorized,
                "has_combat_story": bool(combat_story),
                "combat_story": combat_story if isinstance(combat_story, list) else [],
                "joint_angles": joint_angles,
            }
        except Exception as exc:
            logger.warning("Failed to fetch publication %s for debugger: %s", publication_id, exc)
            return None

    # ── Nodes ─────────────────────────────────────────────────────────────────

    def _node_classifier(self, state: GraphState) -> GraphState:
        state.nodes_visited.append("classifier")
        state.intent = _classify_intent(state.query)
        logger.debug("Intent classified: %s", state.intent)
        return state

    def _node_retriever(self, state: GraphState) -> GraphState:
        state.nodes_visited.append("retriever")
        state.retrieval_attempts += 1

        # Check embedding cache
        model = self._get_embedding_model()
        if model:
            normalised = _normalise_query(state.query)
            cache_info_before = _cached_embedding.cache_info().hits
            _cached_embedding(normalised, model)
            state.embedding_cache_hit = _cached_embedding.cache_info().hits > cache_info_before

        docs = self._rag.query_documents(
            state.query,
            category=state.category_filter,
            technique=state.technique_filter,
            k=5,
        )
        state.docs = docs or []
        logger.debug("Retriever: %d docs for intent=%s", len(state.docs), state.intent)
        return state

    def _node_retriever_training_plan(self, state: GraphState) -> GraphState:
        """Training plan uses 3 parallel queries: position base, transition, submission."""
        state.nodes_visited.append("retriever_training_plan")
        state.retrieval_attempts += 1

        all_docs: List[Document] = []
        for sub_query in [state.query, "transition guard pass sweep", "submission choke joint lock"]:
            docs = self._rag.query_documents(sub_query, k=3)
            if docs:
                all_docs.extend(docs)

        # Deduplicate by page_content
        seen: set = set()
        unique: List[Document] = []
        for doc in all_docs:
            key = doc.page_content[:80]
            if key not in seen:
                seen.add(key)
                unique.append(doc)

        state.docs = unique[:9]
        return state

    async def _node_generator(self, state: GraphState) -> GraphState:
        state.nodes_visited.append("generator")
        llm = self._get_llm()

        if not llm or not state.docs:
            state.answer = _FALLBACK_MESSAGES["insufficient_docs"]
            state.warnings.append("insufficient_docs")
            state.confidence = 0.3
            return state

        chunks_with_index = "\n\n---\n\n".join(
            f"[Fragmento {i+1}]\n{doc.page_content}"
            for i, doc in enumerate(state.docs)
        )
        session_ctx = f"\n\nHistorial de sesión: {state.session_summary}" if state.session_summary else ""

        system_prompt = (
            "Eres un profesor experto en Brazilian Jiu-Jitsu con 20 años de experiencia.\n"
            "Se te proporcionan fragmentos recuperados de una base de conocimiento de técnicas reales.\n\n"
            "Sigue estos pasos obligatoriamente:\n"
            "1. IDENTIFICA: qué técnica(s) y contexto aparecen en los fragmentos.\n"
            "2. RELACIONA: conecta los fragmentos — ¿tienen secuencia lógica? ¿uno refuerza al otro?\n"
            "3. RESPONDE: explica el PORQUÉ y el CÓMO con nivel pedagógico.\n"
            "   Cita explícitamente qué fragmento soporta cada afirmación que hagas.\n\n"
            "RESTRICCIÓN CRÍTICA: Usa ÚNICAMENTE información de los fragmentos proporcionados.\n"
            "Si conoces la técnica por tu entrenamiento pero no está en los fragmentos, NO la incluyas.\n"
            "Si los fragmentos no son suficientes, responde exactamente:\n"
            "\"No tengo información suficiente sobre esto en la base de conocimiento actual.\"\n\n"
            "Adapta el nivel al historial del alumno: no repitas lo ya explicado.\n\n"
            f"Fragmentos recuperados:\n{chunks_with_index}"
            f"{session_ctx}"
        )

        from langchain_core.messages import HumanMessage, SystemMessage
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=state.query)]

        try:
            response = await llm.ainvoke(messages)
            state.answer = str(response.content)
            state.total_llm_calls += 1
        except Exception as exc:
            is_quota = "429" in str(exc) or "ResourceExhausted" in type(exc).__name__ or "quota" in str(exc).lower()
            if is_quota and self._llm_provider:
                failed = self._llm_provider
                logger.warning("LLM quota/error on %s — excluding and retrying cascade: %s", failed, exc)
                self._failed_providers.add(failed)
                self._llm = None
                self._llm_provider = None
                fallback = self._get_llm()
                if fallback:
                    try:
                        response = await fallback.ainvoke(messages)
                        state.answer = str(response.content)
                        state.total_llm_calls += 1
                        state.warnings.append(f"llm_provider_fallback:{self._llm_provider}")
                        return state
                    except Exception as fallback_exc:
                        logger.error("Fallback LLM (%s) also failed: %s", self._llm_provider, fallback_exc)
            logger.error("Generator LLM failed: %s", exc)
            state.answer = _FALLBACK_MESSAGES["llm_error"]
            state.warnings.append("llm_error")
            state.confidence = 0.0

        return state

    async def _node_evaluator(self, state: GraphState) -> GraphState:
        """Combined evaluator: relevance + grounding in one LLM call."""
        state.nodes_visited.append("evaluator")
        llm = self._get_llm()

        if not llm or not state.answer or not state.docs:
            state.grader_passed_first_attempt = False
            state.confidence = 0.5
            return state

        context = "\n\n---\n\n".join(doc.page_content for doc in state.docs[:3])
        eval_prompt = (
            f"Query: {state.query}\n\n"
            f"Documents:\n{context}\n\n"
            f"Answer: {state.answer}\n\n"
            "Evaluate in TWO steps:\n"
            "1. RELEVANCE: Do the documents actually cover the query? (yes/no)\n"
            "2. GROUNDING: Does the answer contain ONLY claims supported by the documents? (yes/no)\n\n"
            "Respond ONLY with JSON: "
            "{\"relevance\": true/false, \"grounding\": true/false, \"confidence\": 0.0-1.0}"
        )

        try:
            from langchain_core.messages import HumanMessage
            response = await llm.ainvoke([HumanMessage(content=eval_prompt)])
            state.total_llm_calls += 1
            text = str(response.content).strip()

            import json
            # Extract JSON even if wrapped in markdown
            json_match = re.search(r"\{.*?\}", text, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                passed = result.get("relevance", False) and result.get("grounding", False)
                state.confidence = float(result.get("confidence", 0.5))
                state.hallucination_detected = not result.get("grounding", True)

                if passed:
                    if state.retrieval_attempts == 1 and not state._rewrite_attempted:
                        state.grader_passed_first_attempt = True
                else:
                    if not state._rewrite_attempted:
                        state._rewrite_attempted = True
                        return state  # signal to router: retry with rewriter
                    # Second failure → fallback
                    state.warnings.append("unverified_response")
                    state.confidence = 0.5
            else:
                logger.warning("Evaluator: could not parse JSON from response")
                state.grader_passed_first_attempt = True  # pass-through on parse error
        except Exception as exc:
            logger.error("Evaluator LLM failed: %s", exc)
            state.warnings.append("unverified_response")
            state.confidence = 0.5

        return state

    async def _node_rewriter(self, state: GraphState) -> GraphState:
        """Query rewriter — defensive mode, one retry only."""
        state.nodes_visited.append("rewriter")
        llm = self._get_llm()

        if not llm:
            return state

        rewrite_prompt = (
            "You are helping improve a search query about Brazilian Jiu-Jitsu.\n\n"
            f"Original query: {state.query}\n\n"
            "Rewrite the query following these rules STRICTLY:\n"
            "1. Only add BJJ synonyms if you are CERTAIN of the mapping (e.g. rnc → rear naked choke)\n"
            "2. Only add a base position if one is clearly implied\n"
            "3. Do NOT change the meaning or intent of the query\n"
            "4. Do NOT invent technique names you are not certain of\n"
            "5. If you cannot improve the query confidently, return it UNCHANGED\n"
            "6. Maximum length: 150 characters\n\n"
            "Return ONLY the rewritten query, no explanation."
        )

        try:
            from langchain_core.messages import HumanMessage
            response = await llm.ainvoke([HumanMessage(content=rewrite_prompt)])
            state.total_llm_calls += 1
            rewritten = str(response.content).strip()[:150]
            if rewritten and rewritten != state.query:
                logger.debug("Rewriter: '%s' → '%s'", state.query, rewritten)
                state.query = rewritten
            else:
                logger.debug("Rewriter: no change")
        except Exception as exc:
            logger.error("Rewriter LLM failed: %s", exc)

        return state

    async def _node_technique_debugger(self, state: GraphState, publication: Optional[Dict]) -> GraphState:
        """Technique debugger with strict gate."""
        state.nodes_visited.append("technique_debugger")

        gate_ok = (
            publication is not None
            and publication.get("vectorized")
            and publication.get("has_combat_story")
            and publication.get("joint_angles")
        )

        if not gate_ok:
            reason = _debugger_gate_reason(publication)
            state.answer = _FALLBACK_MESSAGES["debugger_gate_failed"].format(reason=reason)
            state.warnings.append("debugger_gate_failed")
            state.confidence = 0.0
            return state

        # Gate passed: enrich docs with video context
        combat_story = publication.get("combat_story", [])
        joint_angles = publication.get("joint_angles", [])

        video_context = "Combat story:\n"
        for block in combat_story[:5]:
            video_context += (
                f"  [{block.get('start_timestamp', '?')}s] "
                f"{block.get('category', '?')} — {block.get('technique', '?')} "
                f"(conf={block.get('confidence', '?')})\n"
            )

        angles_summary = ", ".join(
            f"{k}={v}°" for k, v in (joint_angles[0].items() if joint_angles else {}.items())
        )
        if angles_summary:
            video_context += f"\nJoint angles sample: {angles_summary}"

        video_doc = Document(
            page_content=video_context,
            metadata={"source": "video_analysis", "publication_id": state.publication_id},
        )
        state.docs = [video_doc] + state.docs[:4]

        state = await self._node_generator(state)
        return state

    def _node_session_summary(self, state: GraphState) -> GraphState:
        """Updates session_summary — called after generator, before final response."""
        state.nodes_visited.append("session_summary")
        llm = self._get_llm()

        if not llm or not state.answer:
            return state

        # Build synchronously via a simple template (no async needed for summary)
        answer_preview = (state.answer or "")[:300]
        prev = state.session_summary or "(ninguno)"
        state.session_summary = (
            f"[Resumen actualizado] Pregunta: {state.query[:100]}. "
            f"Respuesta clave: {answer_preview[:200]}. "
            f"Contexto anterior: {prev[:100]}"
        )[:600]
        return state

    def _node_guarded_fallback(self, state: GraphState, warning_key: str = "insufficient_docs") -> GraphState:
        state.nodes_visited.append("guarded_fallback")
        if not state.answer:
            msg = _FALLBACK_MESSAGES.get(warning_key, _FALLBACK_MESSAGES["insufficient_docs"])
            partial = ""
            if warning_key == "unverified_response" and state.docs:
                partial = state.docs[0].page_content[:120] + "..."
            state.answer = msg.format(partial=partial) if "{partial}" in msg else msg
        if warning_key not in state.warnings:
            state.warnings.append(warning_key)
        state.confidence = 0.5 if warning_key == "unverified_response" else 0.0
        return state

    # ── Main entry point ─────────────────────────────────────────────────────

    async def run(
        self,
        query: str,
        category: Optional[str] = None,
        technique: Optional[str] = None,
        session_summary: Optional[str] = None,
        publication_id: Optional[int] = None,
        publication: Optional[Dict] = None,
        debug: bool = False,
    ) -> Dict:
        state = GraphState(
            query=query,
            category_filter=category,
            technique_filter=technique,
            session_summary=session_summary,
            publication_id=publication_id,
            _start_time=time.time(),
        )

        try:
            # ── Phase 1: Classify + Route ──────────────────────────────────
            state = self._node_classifier(state)

            if state.intent == "insufficient":
                state = self._node_guarded_fallback(state, "insufficient_query")
                return self._build_response(state, debug)

            # ── Phase 2: Retrieve ──────────────────────────────────────────
            if state.intent == "training_plan":
                state = self._node_retriever_training_plan(state)
            elif state.intent == "video_debug":
                state = self._node_retriever(state)
            else:
                state = self._node_retriever(state)

            if not state.docs:
                state = self._node_guarded_fallback(state, "insufficient_docs")
                return self._build_response(state, debug)

            # ── Phase 5: Technique Debugger (video_debug path) ────────────
            if state.intent == "video_debug":
                # Auto-fetch publication context from Java if not provided
                if publication is None and state.publication_id is not None:
                    publication = await self._fetch_publication_for_debugger(state.publication_id)
                state = await self._node_technique_debugger(state, publication)
                if "debugger_gate_failed" in state.warnings:
                    return self._build_response(state, debug)
                state = self._node_session_summary(state)
                return self._build_response(state, debug)

            # ── Phase 3: Generate ──────────────────────────────────────────
            state = await self._node_generator(state)

            if "llm_error" in state.warnings or "insufficient_docs" in state.warnings:
                return self._build_response(state, debug)

            # ── Phase 4: Evaluate (with one rewrite retry) ─────────────────
            state = await self._node_evaluator(state)

            if state._rewrite_attempted and state.retrieval_attempts == 1:
                # Evaluator signalled retry → rewrite + re-retrieve + re-generate
                state = await self._node_rewriter(state)
                state = self._node_retriever(state)
                state = await self._node_generator(state)
                state = await self._node_evaluator(state)

            if "unverified_response" in state.warnings:
                state = self._node_guarded_fallback(state, "unverified_response")

            # ── Phase 6: Session summary ───────────────────────────────────
            state = self._node_session_summary(state)

        except Exception as exc:
            logger.exception("AgentGraphService unhandled error: %s", exc)
            if not state.answer:
                state.answer = _FALLBACK_MESSAGES["llm_error"]
                state.warnings.append("llm_error")
                state.confidence = 0.0

        return self._build_response(state, debug)

    def _build_response(self, state: GraphState, debug: bool) -> Dict:
        state.latency_ms = round((time.time() - state._start_time) * 1000, 1)

        response: Dict = {
            "answer": state.answer or _FALLBACK_MESSAGES["insufficient_docs"],
            "sources": [
                {
                    "publication_id": doc.metadata.get("publication_id"),
                    "title": doc.metadata.get("title"),
                    "block_index": doc.metadata.get("block_index"),
                    "technique": doc.metadata.get("technique"),
                }
                for doc in state.docs
            ],
            "confidence": round(state.confidence, 2),
            "warnings": state.warnings,
            "mode": state.mode,
            "session_summary": state.session_summary,
        }

        if debug:
            response["agent_metrics"] = {
                "retrieval_attempts": state.retrieval_attempts,
                "grader_passed_first_attempt": state.grader_passed_first_attempt,
                "hallucination_detected": state.hallucination_detected,
                "nodes_visited": state.nodes_visited,
                "total_llm_calls": state.total_llm_calls,
                "latency_ms": state.latency_ms,
                "embedding_cache_hit": state.embedding_cache_hit,
            }

        return response
