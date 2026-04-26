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
    publication_id: Optional[str] = None
    title: Optional[str] = None
    block_index: Optional[int] = None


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
                publication_id=src.get("publication_id"),
                title=src.get("title"),
                block_index=src.get("block_index"),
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
            publication_id=doc.metadata.get("publication_id"),
            title=doc.metadata.get("title"),
            block_index=doc.metadata.get("block_index"),
        )
        for doc in docs
    ]
    return RagQueryResponse(answer=docs[0].page_content[:500], sources=sources)
