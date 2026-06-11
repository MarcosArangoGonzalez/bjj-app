import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter()


class RagQueryFilters(BaseModel):
    category: Optional[str] = None
    technique: Optional[str] = None


class RagQueryRequest(BaseModel):
    query: str = Field(min_length=1)
    filters: Optional[RagQueryFilters] = None
    session_summary: Optional[str] = None
    publication_id: Optional[int] = None
    debug: Optional[bool] = False


class RagSource(BaseModel):
    knowledge_unit_id: Optional[str] = None
    publication_id: Optional[str] = None
    title: Optional[str] = None

    source_type: Optional[str] = None
    unit_type: Optional[str] = None
    segment_type: Optional[str] = None

    technique: Optional[str] = None
    category: Optional[str] = None

    timestamp_start_ms: Optional[int] = None
    timestamp_end_ms: Optional[int] = None
    page: Optional[int] = None

    relevance_score: Optional[float] = None
    confidence: Optional[float] = None

    visuals: Optional[List[str]] = None
    evidence_text: Optional[str] = None
    context_prev: Optional[str] = None
    context_next: Optional[str] = None

    is_primary_evidence: bool = False


class RagQueryResponse(BaseModel):
    answer: str
    sources: List[RagSource]
    # Phase 5D agentic extensions (optional — backward-compatible)
    confidence: Optional[float] = None
    warnings: Optional[List[str]] = None
    mode: Optional[str] = None
    session_summary: Optional[str] = None
    agent_metrics: Optional[Dict[str, Any]] = None


def _validate_internal_secret(secret: str | None, expected: str) -> None:
    if not secret or secret != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing X-Internal-Secret header")


@router.post("/internal/rag/query", response_model=RagQueryResponse, tags=["rag"])
async def rag_query(
    request: Request,
    body: RagQueryRequest,
    x_internal_secret: str = Header(..., alias="X-Internal-Secret"),
):
    settings = request.app.state.settings
    _validate_internal_secret(x_internal_secret, settings.internal_secret)

    agent_graph_service = getattr(request.app.state, "agent_graph_service", None)
    filters = body.filters or RagQueryFilters()

    if agent_graph_service is not None:
        result = await agent_graph_service.run(
            query=body.query,
            category=filters.category,
            technique=filters.technique,
            session_summary=body.session_summary,
            publication_id=body.publication_id,
            publication=None,
            debug=body.debug or False,
        )
        sources = [
            RagSource(
                knowledge_unit_id=src.get("knowledge_unit_id"),
                publication_id=src.get("publication_id"),
                title=src.get("title"),
                source_type=src.get("source_type"),
                unit_type=src.get("unit_type"),
                segment_type=src.get("segment_type"),
                technique=src.get("technique"),
                category=src.get("category"),
                timestamp_start_ms=src.get("timestamp_start_ms"),
                timestamp_end_ms=src.get("timestamp_end_ms"),
                page=src.get("page"),
                relevance_score=src.get("relevance_score"),
                confidence=src.get("confidence"),
                visuals=src.get("visuals"),
                evidence_text=src.get("evidence_text"),
                context_prev=src.get("context_prev"),
                context_next=src.get("context_next"),
                is_primary_evidence=src.get("is_primary_evidence", False),
            )
            for src in result.get("sources", [])
        ]
        return RagQueryResponse(
            answer=result.get("answer", ""),
            sources=sources,
            confidence=result.get("confidence"),
            warnings=result.get("warnings"),
            mode=result.get("mode"),
            session_summary=result.get("session_summary"),
            agent_metrics=result.get("agent_metrics"),
        )

    # Fallback: direct RagService call (pre-5D compatibility)
    logger.warning("AgentGraphService not initialized — falling back to direct RagService")
    rag_service = request.app.state.rag_service
    docs = rag_service.query_documents(
        body.query,
        category=filters.category,
        technique=filters.technique,
        k=4,
    )
    if not docs:
        return RagQueryResponse(
            answer=(
                "No he encontrado publicaciones relevantes en la base RAG para esa pregunta. "
                "Prueba con otra técnica o con filtros más concretos."
            ),
            sources=[],
        )
    sources = [
        RagSource(
            knowledge_unit_id=doc.metadata.get("knowledge_unit_id"),
            publication_id=doc.metadata.get("publication_id"),
            title=doc.metadata.get("title"),
            source_type=doc.metadata.get("source_type") or doc.metadata.get("source"),
            unit_type=doc.metadata.get("unit_type"),
            segment_type=doc.metadata.get("document_type"),
            technique=doc.metadata.get("technique"),
            category=doc.metadata.get("category"),
            timestamp_start_ms=doc.metadata.get("start_ms"),
            timestamp_end_ms=doc.metadata.get("end_ms"),
            confidence=doc.metadata.get("confidence"),
            visuals=doc.metadata.get("visuals"),
            evidence_text=doc.page_content[:500],
            is_primary_evidence=(i == 0),
        )
        for i, doc in enumerate(docs)
    ]
    return RagQueryResponse(answer=docs[0].page_content[:500], sources=sources)
