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
    hits: List[Any] = field(default_factory=list)  # RetrievalHit list with scores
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
    "out_of_scope": [
        "weather", "tiempo hoy", "clima", "stock", "bitcoin", "crypto",
        "presidente", "politics", "política", "receta", "recipe", "football",
        "fútbol", "movie", "película",
    ],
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
    "out_of_scope": (
        "No tengo información sobre eso en la base de conocimiento de Brazilian "
        "Jiu-Jitsu. Puedo responder preguntas sobre técnicas, posiciones, escapes, "
        "sumisiones, derribos o entrenamiento de BJJ."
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

    def _intent_min_score(self, intent: str | None) -> float:
        mapping = {
            "technique_question": getattr(self._settings, "rag_min_score_qa", 0.58),
            "recommendation": getattr(self._settings, "rag_min_score_qa", 0.58),
            "training_plan": getattr(self._settings, "rag_min_score_plan", 0.50),
            "video_debug": getattr(self._settings, "rag_min_score_debug", 0.62),
        }
        return mapping.get(intent or "", 0.0)

    # ── E: Keyword-based technique hint extraction ────────────────────────────

    @staticmethod
    def _extract_hints_from_query(query: str) -> tuple[str | None, str | None]:
        """
        Extracts technique/category metadata hints from the raw query text using
        the taxonomy alias table. No LLM cost. Used to supplement explicit filters
        and improve ChromaDB metadata pre-filtering.
        Returns (technique_hint, category_hint) or (None, None).
        """
        from services.knowledge.taxonomy import TECHNIQUE_ALIASES, CATEGORY_ALIASES
        q = query.lower()
        # Pick the longest matching alias to avoid partial matches
        best_tech, best_tech_len = None, 0
        for alias, normalized in TECHNIQUE_ALIASES.items():
            if alias in q and len(alias) > best_tech_len:
                best_tech, best_tech_len = normalized, len(alias)
        best_cat, best_cat_len = None, 0
        for alias, normalized in CATEGORY_ALIASES.items():
            if alias in q and len(alias) > best_cat_len:
                best_cat, best_cat_len = normalized, len(alias)
        return best_tech, best_cat

    # ── G: Multi-query expansion for QA retrieval ─────────────────────────────

    @staticmethod
    def _expand_query(query: str) -> list[str]:
        """
        Generates up to 3 sub-queries for better recall:
        1. Original query (always included)
        2. Spanish→English keyword swap (covers mixed-language embeddings)
        3. Technique-only short form (high-precision anchor)
        """
        _ES_TO_EN = {
            "espalda": "back control",
            "guardia cerrada": "closed guard",
            "media guardia": "half guard",
            "guard": "guard",
            "triangulo": "triangle choke",
            "triángulo": "triangle choke",
            "guillotina": "guillotine choke",
            "barrido": "sweep",
            "derribo": "takedown",
            "pase de guardia": "guard pass",
            "control de espalda": "back control",
            "llave de brazo": "armbar",
            "sumisión": "submission",
            "posición": "position",
            "escape": "escape",
        }
        queries = [query]
        translated = query.lower()
        changed = False
        for es, en in _ES_TO_EN.items():
            if es in translated:
                translated = translated.replace(es, en)
                changed = True
        if changed and translated != query.lower():
            queries.append(translated)
        return queries[:3]

    def _node_retriever(self, state: GraphState) -> GraphState:
        state.nodes_visited.append("retriever")
        state.retrieval_attempts += 1

        model = self._get_embedding_model()
        if model:
            normalised = _normalise_query(state.query)
            cache_info_before = _cached_embedding.cache_info().hits
            _cached_embedding(normalised, model)
            state.embedding_cache_hit = _cached_embedding.cache_info().hits > cache_info_before

        # E: supplement caller category filter with keyword-extracted hint.
        # Technique hints are intentionally NOT applied as metadata filters — with
        # ~hundreds of docs, exact technique matching creates false negatives
        # (e.g. "mount_escape" seed doc excluded by technique="mount" filter).
        # Category-level filtering is broad enough to be safe.
        _, cat_hint = self._extract_hints_from_query(state.query)
        effective_tech = state.technique_filter  # only from explicit caller param
        effective_cat = state.category_filter or cat_hint

        min_score = self._intent_min_score(state.intent)

        # G: multi-query for QA intent — merge & deduplicate hits from sub-queries
        if state.intent in ("technique_question", "recommendation") and not state._rewrite_attempted:
            sub_queries = self._expand_query(state.query)
            all_hits: List[Any] = []
            seen_ids: set = set()
            for sq in sub_queries:
                sq_hits = self._rag.query_knowledge_units(
                    sq,
                    category=effective_cat,
                    technique=effective_tech,
                    k=self._settings.rag_retrieval_k,
                    min_score=min_score,
                )
                for h in (sq_hits or []):
                    if h.knowledge_unit_id not in seen_ids:
                        seen_ids.add(h.knowledge_unit_id)
                        all_hits.append(h)
            # Re-sort: curated first, then by score
            all_hits.sort(key=lambda h: (
                -int(bool((h.doc.metadata or {}).get("curated"))),
                -h.score,
            ))
            hits = all_hits[:self._settings.rag_retrieval_k]
        else:
            hits = self._rag.query_knowledge_units(
                state.query,
                category=effective_cat,
                technique=effective_tech,
                k=self._settings.rag_retrieval_k,
                min_score=min_score,
            ) or []

        state.hits = hits
        state.docs = [h.doc for h in state.hits]

        if not state.docs and min_score > 0:
            # Retry without threshold so pipeline doesn't starve
            hits_fallback = self._rag.query_knowledge_units(
                state.query,
                category=effective_cat,
                technique=effective_tech,
                k=self._settings.rag_retrieval_k,
            )
            state.hits = hits_fallback or []
            state.docs = [h.doc for h in state.hits]
            if state.hits:
                state.warnings.append("below_score_threshold")

        logger.debug(
            "Retriever: %d docs (min_score=%.2f, tech=%s, cat=%s, intent=%s)",
            len(state.docs), min_score, effective_tech, effective_cat, state.intent,
        )
        return state

    def _node_retriever_training_plan(self, state: GraphState) -> GraphState:
        state.nodes_visited.append("retriever_training_plan")
        state.retrieval_attempts += 1

        min_score = self._intent_min_score("training_plan")
        all_hits: List[Any] = []
        for sub_query in [state.query, "transition guard pass sweep", "submission choke joint lock"]:
            hits = self._rag.query_knowledge_units(sub_query, k=3, min_score=min_score)
            all_hits.extend(hits)

        seen: set = set()
        unique_hits: List[Any] = []
        for h in all_hits:
            key = h.doc.page_content[:80]
            if key not in seen:
                seen.add(key)
                unique_hits.append(h)

        state.hits = unique_hits[:9]
        state.docs = [h.doc for h in state.hits]
        return state

    def _build_context(self, docs: List[Document]) -> str:
        return "\n\n---\n\n".join(
            f"[KnowledgeUnit {i+1}]\n{doc.page_content}"
            for i, doc in enumerate(docs)
        )

    async def _invoke_llm_with_fallback(self, messages, state: GraphState):
        llm = self._get_llm()
        if not llm:
            return None
        try:
            response = await llm.ainvoke(messages)
            state.total_llm_calls += 1
            return response
        except Exception as exc:
            is_quota = "429" in str(exc) or "ResourceExhausted" in type(exc).__name__ or "quota" in str(exc).lower()
            if is_quota and self._llm_provider:
                self._failed_providers.add(self._llm_provider)
                self._llm = None
                self._llm_provider = None
                fallback = self._get_llm()
                if fallback:
                    try:
                        response = await fallback.ainvoke(messages)
                        state.total_llm_calls += 1
                        state.warnings.append(f"llm_provider_fallback:{self._llm_provider}")
                        return response
                    except Exception as fallback_exc:
                        logger.error("Fallback LLM also failed: %s", fallback_exc)
            logger.error("Generator LLM failed: %s", exc)
            return None

    async def _node_generator(self, state: GraphState) -> GraphState:
        """Dispatches to specialized generator based on intent."""
        intent = state.intent or "technique_question"
        if intent == "training_plan":
            return await self._node_generator_training_plan(state)
        if intent == "video_debug":
            return await self._node_generator_video_debug(state)
        return await self._node_generator_qa(state)

    async def _node_generator_qa(self, state: GraphState) -> GraphState:
        state.nodes_visited.append("generator_qa")
        llm = self._get_llm()

        if not llm or not state.docs:
            state.answer = _FALLBACK_MESSAGES["insufficient_docs"]
            state.warnings.append("insufficient_docs")
            state.confidence = 0.3
            return state

        from services.agents.technical_qa_agent import TechnicalQAAgent

        async def _run_qa(llm_instance) -> dict:
            return await TechnicalQAAgent(llm_instance).run(
                query=state.query,
                context=self._build_context(state.docs),
                session_summary=state.session_summary,
            )

        try:
            result = await _run_qa(llm)
        except Exception as exc:
            logger.warning("[generator_qa] Provider '%s' failed (%s) — cascading", self._llm_provider, exc)
            self._failed_providers.add(self._llm_provider or "gemini")
            self._llm = None
            fallback = self._get_llm()
            if fallback:
                try:
                    result = await _run_qa(fallback)
                except Exception as exc2:
                    logger.error("[generator_qa] Cascade also failed: %s", exc2)
                    state.answer = _FALLBACK_MESSAGES["llm_error"]
                    state.warnings.append("llm_error")
                    state.confidence = 0.0
                    return state
            else:
                state.answer = _FALLBACK_MESSAGES["llm_error"]
                state.warnings.append("llm_error")
                state.confidence = 0.0
                return state

        state.answer = result.get("answer", _FALLBACK_MESSAGES["insufficient_docs"])
        state.warnings.extend(result.get("warnings") or [])
        if result.get("insufficient_information"):
            state.confidence = 0.3
        state.total_llm_calls += 1
        return state

    async def _node_generator_training_plan(self, state: GraphState) -> GraphState:
        state.nodes_visited.append("generator_training_plan")
        llm = self._get_llm()

        if not llm or not state.docs:
            state.answer = _FALLBACK_MESSAGES["insufficient_docs"]
            state.warnings.append("insufficient_docs")
            state.confidence = 0.3
            return state

        from services.agents.training_plan_agent import TrainingPlanAgent
        agent = TrainingPlanAgent(llm)
        result = await agent.run(
            goal=state.query,
            context=self._build_context(state.docs),
        )

        import json
        state.answer = json.dumps(result, ensure_ascii=False, indent=2)
        state.confidence = float(result.get("confidence") or 0.6)
        state.warnings.extend(result.get("risks_or_gaps") or [])
        state.total_llm_calls += 1
        return state

    async def _node_generator_video_debug(self, state: GraphState) -> GraphState:
        state.nodes_visited.append("generator_video_debug")
        llm = self._get_llm()

        if not llm:
            state.answer = _FALLBACK_MESSAGES["llm_error"]
            state.warnings.append("llm_error")
            state.confidence = 0.0
            return state

        video_docs = [d for d in state.docs if (d.metadata or {}).get("unit_type") == "VIDEO_SEGMENT"
                      or (d.metadata or {}).get("source") == "video_analysis"]
        ref_docs = [d for d in state.docs if d not in video_docs]

        from services.agents.video_debug_agent import VideoDebugAgent
        agent = VideoDebugAgent(llm)
        result = await agent.run(
            query=state.query,
            video_context=self._build_context(video_docs) if video_docs else "",
            reference_context=self._build_context(ref_docs) if ref_docs else "",
        )

        import json
        state.answer = json.dumps(result, ensure_ascii=False, indent=2)
        state.confidence = float(result.get("confidence") or 0.6)
        state.warnings.extend(result.get("warnings") or [])
        state.total_llm_calls += 1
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

    def _node_citation_guard(self, state: GraphState) -> GraphState:
        state.nodes_visited.append("citation_guard")
        if not state.docs or not state.answer:
            return state
        answer_lower = state.answer.lower()
        # Check if the answer mentions a title, technique, or tree name from any retrieved doc
        for doc in state.docs:
            md = doc.metadata or {}
            for field in ("title", "technique", "tree_name", "primary_technique"):
                val = str(md.get(field) or "").strip().lower().replace("_", " ")
                if val and len(val) > 3 and val in answer_lower:
                    return state  # citation found — all good
        if "missing_citation" not in state.warnings:
            state.warnings.append("missing_citation")
        # Less aggressive: cap at 0.75, not 0.5 — evaluator will set the real score
        state.confidence = min(state.confidence or 0.75, 0.75)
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

            if state.intent == "out_of_scope":
                state = self._node_guarded_fallback(state, "out_of_scope")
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
            state = self._node_citation_guard(state)

            if "llm_error" in state.warnings or "insufficient_docs" in state.warnings:
                return self._build_response(state, debug)

            # ── Phase 4: Evaluate (only when retrieval was confident) ───────
            # Skip evaluator when scores are low — it would just trigger an
            # expensive retry cycle (2-3 extra LLM calls) with no quality gain.
            max_score = max((h.score for h in state.hits), default=0.0)
            run_evaluator = max_score >= 0.40 and "below_score_threshold" not in state.warnings

            if run_evaluator:
                state = await self._node_evaluator(state)

                if state._rewrite_attempted and state.retrieval_attempts == 1:
                    # Evaluator signalled retry → rewrite + re-retrieve + re-generate
                    state = await self._node_rewriter(state)
                    state = self._node_retriever(state)
                    state = await self._node_generator(state)
                    state = self._node_citation_guard(state)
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

        from services.knowledge.schemas import RetrievalHit
        from services.knowledge.source_builder import build_rag_sources
        if state.hits:
            hits = state.hits
        else:
            hits = [
                RetrievalHit(
                    doc=doc,
                    score=0.0,
                    source_type=str((doc.metadata or {}).get("source_type") or "unknown"),
                    knowledge_unit_id=str((doc.metadata or {}).get("knowledge_unit_id") or doc.page_content[:40]),
                )
                for doc in state.docs
            ]
        sources = build_rag_sources(hits)

        response: Dict = {
            "answer": state.answer or _FALLBACK_MESSAGES["insufficient_docs"],
            "sources": sources,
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
