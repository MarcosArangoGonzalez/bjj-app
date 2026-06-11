"""RAG v2 endpoints — TechnicalQA, TrainingPlan, VideoDebug, Reindex."""

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request
from pydantic import BaseModel, Field

from services.knowledge.schemas import RagSource

logger = logging.getLogger(__name__)

router = APIRouter()


def _check_secret(secret: str | None, expected: str) -> None:
    if not secret or secret != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing X-Internal-Secret header")


# ── Request / Response models ─────────────────────────────────────────────────

class RagAskRequest(BaseModel):
    query: str = Field(min_length=1)
    filters: Optional[Dict[str, Any]] = None
    strict_grounding: bool = False
    session_id: Optional[str] = None
    session_summary: Optional[str] = None
    debug: bool = False


class RagAskResponse(BaseModel):
    answer: str
    key_points: List[str] = []
    sources: List[Dict[str, Any]] = []
    confidence: Optional[float] = None
    warnings: List[str] = []
    insufficient_information: bool = False
    mode: str = "technical_qa"
    session_summary: Optional[str] = None
    agent_metrics: Optional[Dict[str, Any]] = None


class TrainingPlanRequest(BaseModel):
    goal: str = Field(min_length=1)
    experience_level: Optional[str] = None
    gi_no_gi: Optional[str] = None
    days_per_week: Optional[int] = None
    minutes_per_session: Optional[int] = None
    horizon_weeks: int = 6
    competition_date: Optional[str] = None
    limitations: List[str] = []
    debug: bool = False


class TrainingPlanResponse(BaseModel):
    summary: str = ""
    plan_horizon_weeks: int = 0
    sessions: List[Dict[str, Any]] = []
    risks_or_gaps: List[str] = []
    sources: List[Dict[str, Any]] = []
    confidence: Optional[float] = None
    warnings: List[str] = []
    mode: str = "training_plan"
    agent_metrics: Optional[Dict[str, Any]] = None


class VideoDebugRequest(BaseModel):
    publication_id: int
    query: Optional[str] = None
    focus_technique: Optional[str] = None
    strict_grounding: bool = True
    include_reference_sources: bool = True
    debug: bool = False


class VideoDebugResponse(BaseModel):
    summary: str = ""
    timeline_feedback: List[Dict[str, Any]] = []
    top_corrections: List[str] = []
    follow_up_drills: List[str] = []
    sources: List[Dict[str, Any]] = []
    confidence: Optional[float] = None
    warnings: List[str] = []
    mode: str = "video_debug"
    agent_metrics: Optional[Dict[str, Any]] = None


class ReindexRequest(BaseModel):
    publication_id: int
    force: bool = False


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/internal/rag/ask", response_model=RagAskResponse, tags=["rag-v2"])
async def rag_ask(
    request: Request,
    body: RagAskRequest,
    x_internal_secret: str = Header(..., alias="X-Internal-Secret"),
):
    settings = request.app.state.settings
    _check_secret(x_internal_secret, settings.internal_secret)

    agent = getattr(request.app.state, "agent_graph_service", None)
    if agent is None:
        raise HTTPException(status_code=503, detail="AgentGraphService not initialized")

    filters = body.filters or {}
    result = await agent.run(
        query=body.query,
        category=filters.get("category"),
        technique=filters.get("technique"),
        session_summary=body.session_summary,
        publication_id=None,
        publication=None,
        debug=body.debug,
    )

    import json as _json
    answer_raw = result.get("answer", "")
    key_points: List[str] = []
    insufficient = False
    try:
        parsed = _json.loads(answer_raw)
        if isinstance(parsed, dict):
            answer_raw = parsed.get("answer", answer_raw)
            key_points = parsed.get("key_points", [])
            insufficient = bool(parsed.get("insufficient_information", False))
    except Exception:
        pass

    return RagAskResponse(
        answer=answer_raw,
        key_points=key_points,
        sources=result.get("sources", []),
        confidence=result.get("confidence"),
        warnings=result.get("warnings") or [],
        insufficient_information=insufficient,
        session_summary=result.get("session_summary"),
        agent_metrics=result.get("agent_metrics") if body.debug else None,
    )


@router.post("/internal/rag/training-plan", response_model=TrainingPlanResponse, tags=["rag-v2"])
async def rag_training_plan(
    request: Request,
    body: TrainingPlanRequest,
    x_internal_secret: str = Header(..., alias="X-Internal-Secret"),
):
    settings = request.app.state.settings
    _check_secret(x_internal_secret, settings.internal_secret)

    agent = getattr(request.app.state, "agent_graph_service", None)
    if agent is None:
        raise HTTPException(status_code=503, detail="AgentGraphService not initialized")

    profile_context = (
        f"Objetivo: {body.goal}\n"
        f"Nivel: {body.experience_level or 'no especificado'}\n"
        f"Modalidad: {body.gi_no_gi or 'no especificado'}\n"
        f"Días/semana: {body.days_per_week or 'no especificado'}\n"
        f"Minutos/sesión: {body.minutes_per_session or 'no especificado'}\n"
        f"Horizonte: {body.horizon_weeks} semanas\n"
        f"Competición: {body.competition_date or 'no'}\n"
        f"Limitaciones: {', '.join(body.limitations) if body.limitations else 'ninguna'}"
    )

    result = await agent.run(
        query=profile_context,
        session_summary=None,
        publication_id=None,
        publication=None,
        debug=body.debug,
    )

    import json as _json
    plan_data: Dict[str, Any] = {}
    try:
        plan_data = _json.loads(result.get("answer", "{}"))
    except Exception:
        pass

    return TrainingPlanResponse(
        summary=plan_data.get("summary", ""),
        plan_horizon_weeks=plan_data.get("plan_horizon_weeks", body.horizon_weeks),
        sessions=plan_data.get("sessions", []),
        risks_or_gaps=plan_data.get("risks_or_gaps", []),
        sources=result.get("sources", []),
        confidence=result.get("confidence"),
        warnings=result.get("warnings") or [],
        agent_metrics=result.get("agent_metrics") if body.debug else None,
    )


@router.post("/internal/rag/video-debug", response_model=VideoDebugResponse, tags=["rag-v2"])
async def rag_video_debug(
    request: Request,
    body: VideoDebugRequest,
    x_internal_secret: str = Header(..., alias="X-Internal-Secret"),
):
    settings = request.app.state.settings
    _check_secret(x_internal_secret, settings.internal_secret)

    agent = getattr(request.app.state, "agent_graph_service", None)
    if agent is None:
        raise HTTPException(status_code=503, detail="AgentGraphService not initialized")

    query = body.query or f"Depura mi técnica en la publicación {body.publication_id}"
    if body.focus_technique:
        query = f"{query} — foco en {body.focus_technique}"

    result = await agent.run(
        query=query,
        technique=body.focus_technique,
        session_summary=None,
        publication_id=body.publication_id,
        publication=None,
        debug=body.debug,
    )

    import json as _json
    debug_data: Dict[str, Any] = {}
    try:
        debug_data = _json.loads(result.get("answer", "{}"))
    except Exception:
        pass

    return VideoDebugResponse(
        summary=debug_data.get("summary", result.get("answer", "")),
        timeline_feedback=debug_data.get("timeline_feedback", []),
        top_corrections=debug_data.get("top_corrections", []),
        follow_up_drills=debug_data.get("follow_up_drills", []),
        sources=result.get("sources", []),
        confidence=result.get("confidence"),
        warnings=result.get("warnings") or [],
        agent_metrics=result.get("agent_metrics") if body.debug else None,
    )


@router.post("/internal/rag/reindex-publication", tags=["rag-v2"])
async def rag_reindex_publication(
    request: Request,
    body: ReindexRequest,
    background_tasks: BackgroundTasks,
    x_internal_secret: str = Header(..., alias="X-Internal-Secret"),
):
    settings = request.app.state.settings
    _check_secret(x_internal_secret, settings.internal_secret)

    rag_service = getattr(request.app.state, "rag_service", None)
    if rag_service is None:
        raise HTTPException(status_code=503, detail="RagService not initialized")

    async def _reindex():
        try:
            import httpx
            agent = getattr(request.app.state, "agent_graph_service", None)
            base_url = agent._java_base_url() if agent else settings.java_callback_url.rsplit("/api/v1", 1)[0]
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(
                    f"{base_url}/api/v1/publications/{body.publication_id}",
                    headers={"X-Internal-Secret": settings.internal_secret},
                )
                resp.raise_for_status()
                publication = resp.json()
            result = rag_service.index_publication(publication)
            logger.info("[reindex] publication_id=%d indexed: %s", body.publication_id, result)
        except Exception as exc:
            logger.error("[reindex] Failed for publication_id=%d: %s", body.publication_id, exc)

    background_tasks.add_task(_reindex)
    return {"status": "accepted", "publication_id": body.publication_id}


@router.get("/internal/rag/stats", tags=["rag-v2"])
async def rag_stats(
    request: Request,
    x_internal_secret: str = Header(..., alias="X-Internal-Secret"),
):
    settings = request.app.state.settings
    _check_secret(x_internal_secret, settings.internal_secret)

    rag_service = getattr(request.app.state, "rag_service", None)
    if rag_service is None:
        raise HTTPException(status_code=503, detail="RagService not initialized")

    return rag_service.get_collection_stats()
