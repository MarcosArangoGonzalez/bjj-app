from .schemas import RetrievalHit


def build_rag_sources(hits: list[RetrievalHit]) -> list[dict]:
    sources = []
    for index, hit in enumerate(hits):
        md = hit.doc.metadata or {}
        visuals = md.get("visuals") or []
        if isinstance(visuals, str):
            visuals = [v.strip() for v in visuals.split(",") if v.strip()]

        sources.append({
            "knowledge_unit_id": md.get("knowledge_unit_id"),
            "publication_id": md.get("publication_id"),
            "title": md.get("title"),
            "source_type": md.get("source_type"),
            "unit_type": md.get("unit_type"),
            "segment_type": md.get("document_type"),
            "technique": md.get("technique"),
            "category": md.get("category"),
            "timestamp_start_ms": md.get("start_ms"),
            "timestamp_end_ms": md.get("end_ms"),
            "page": md.get("page"),
            "relevance_score": round(float(hit.score), 4),
            "confidence": md.get("confidence"),
            "visuals": visuals,
            "evidence_text": hit.doc.page_content[:500],
            "context_prev": md.get("context_prev"),
            "context_next": md.get("context_next"),
            "is_primary_evidence": index == 0,
        })
    return sources
