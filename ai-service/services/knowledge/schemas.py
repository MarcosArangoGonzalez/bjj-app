from dataclasses import dataclass
from typing import Optional

from langchain_core.documents import Document
from pydantic import BaseModel


@dataclass
class RetrievalHit:
    doc: Document
    score: float
    source_type: str
    knowledge_unit_id: str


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

    visuals: list[str] = []
    evidence_text: Optional[str] = None
    context_prev: Optional[str] = None
    context_next: Optional[str] = None

    is_primary_evidence: bool = False
