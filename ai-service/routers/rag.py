import logging
from typing import List, Optional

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


class RagSource(BaseModel):
    publication_id: Optional[str] = None
    title: Optional[str] = None
    block_index: Optional[int] = None


class RagQueryResponse(BaseModel):
    answer: str
    sources: List[RagSource]


def _validate_internal_secret(secret: str | None, expected: str) -> None:
    if not secret or secret != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing X-Internal-Secret header")


def _build_fallback_answer(query: str, docs: list) -> str:
    if not docs:
        return (
            "No he encontrado publicaciones relevantes en la base RAG para esa pregunta. "
            "Prueba con otra técnica o con filtros más concretos."
        )

    first = docs[0]
    metadata = first.metadata or {}
    title = metadata.get("title") or "la publicación recuperada"
    if metadata.get("document_type") == "block":
        category = metadata.get("category") or "UNKNOWN"
        technique = metadata.get("technique") or "unknown_technique"
        start = metadata.get("start_timestamp")
        prefix = (
            f"Según {title}, el bloque más relevante es una {category.lower()} "
            f"de {technique}"
        )
        if start is not None:
            prefix += f" alrededor del segundo {start}"
        extra = []
        for doc in docs[1:3]:
            doc_meta = doc.metadata or {}
            if doc_meta.get("document_type") == "block":
                extra.append(
                    f"{doc_meta.get('category', 'BLOCK').lower()} {doc_meta.get('technique', 'unknown_technique')}"
                )
        if extra:
            return (
                f"{prefix}. La secuencia recuperada para responder \"{query}\" también incluye "
                f"{', '.join(extra)}. Usa ese vídeo como referencia táctica principal."
            )
        return f"{prefix}. Usa ese vídeo como referencia táctica principal para responder \"{query}\"."

    primary = metadata.get("primary_detected_class") or "unknown_technique"
    tags = metadata.get("tag_names") or ""
    return (
        f"La publicación más relevante es {title}, centrada en {primary}. "
        f"Los metadatos recuperados incluyen {tags}. "
        f"Úsala como referencia principal para responder \"{query}\"."
    )


@router.post("/internal/rag/query", response_model=RagQueryResponse, tags=["rag"])
async def rag_query(
    request: Request,
    body: RagQueryRequest,
    x_internal_secret: str = Header(..., alias="X-Internal-Secret"),
):
    settings = request.app.state.settings
    _validate_internal_secret(x_internal_secret, settings.internal_secret)

    rag_service = request.app.state.rag_service
    filters = body.filters or RagQueryFilters()
    docs = rag_service.query_documents(
        body.query,
        category=filters.category,
        technique=filters.technique,
        k=4,
    )

    if not docs:
        return RagQueryResponse(answer=_build_fallback_answer(body.query, docs), sources=[])

    answer: str
    if getattr(settings, "gemini_api_key", ""):
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
            from langchain_core.messages import HumanMessage

            llm = ChatGoogleGenerativeAI(
                model=settings.gemini_model,
                temperature=settings.agent_temperature,
                google_api_key=settings.gemini_api_key,
            )
            context = "\n\n---\n\n".join(doc.page_content for doc in docs)
            prompt = (
                "You are a BJJ tutor. Answer using ONLY the provided context. "
                "Be specific, tactical, and concise. If the context is partial, say so.\n\n"
                f"Context:\n{context}\n\n"
                f"Question: {body.query}"
            )
            response = await llm.ainvoke([HumanMessage(content=prompt)])
            answer = str(response.content)
        except Exception as exc:  # noqa: BLE001
            logger.error("LLM generation failed for RAG query '%s': %s", body.query, exc)
            answer = _build_fallback_answer(body.query, docs)
    else:
        answer = _build_fallback_answer(body.query, docs)

    sources = [
        RagSource(
            publication_id=doc.metadata.get("publication_id"),
            title=doc.metadata.get("title"),
            block_index=doc.metadata.get("block_index"),
        )
        for doc in docs
    ]
    return RagQueryResponse(answer=answer, sources=sources)
