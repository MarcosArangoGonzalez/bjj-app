"""
RAG service — ChromaDB + HuggingFace embeddings for BJJ knowledge retrieval.

Architecture:
- Vector store: ChromaDB (local, persistent)
- Embeddings: sentence-transformers/all-MiniLM-L6-v2 (384 dims, matching Java pgvector)
- Document loader: PyPDF for BJJ manuals
- Text splitter: RecursiveCharacterTextSplitter (500 chars, 50 overlap)

Critical: MUST use same embedding model as Java (384 dimensions) for consistency.
"""

import logging
import os
import json
from typing import Any, Dict, List

import chromadb
from langchain_core.documents import Document
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from config import Settings

from services.knowledge.schemas import RetrievalHit
from services.knowledge.taxonomy import normalize_technique, normalize_category

logger = logging.getLogger(__name__)

_EMBEDDING_VERSION = "all-MiniLM-L6-v2:v1"
_METADATA_VERSION = "v1"


class RagService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.logger = logging.getLogger(__name__)

        self.logger.info(
            "Initializing HuggingFace embeddings: %s",
            settings.embedding_model_name
        )
        self.embeddings = HuggingFaceEmbeddings(
            model_name=settings.embedding_model_name,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True}
        )

        persist_dir = os.path.abspath(settings.chroma_persist_directory)
        os.makedirs(persist_dir, exist_ok=True)
        self.logger.info(
            "Initializing ChromaDB: persist_dir=%s, collection=%s",
            persist_dir,
            settings.chroma_collection_name
        )
        chroma_client = chromadb.PersistentClient(path=persist_dir)
        self.vectorstore = Chroma(
            client=chroma_client,
            embedding_function=self.embeddings,
            collection_name=settings.chroma_collection_name
        )

        self.chunk_size = settings.rag_chunk_size
        self.chunk_overlap = settings.rag_chunk_overlap
        self.retrieval_k = settings.rag_retrieval_k

        self.logger.info(
            "RagService initialized (chunk_size=%d, chunk_overlap=%d, retrieval_k=%d)",
            self.chunk_size, self.chunk_overlap, self.retrieval_k
        )

    def _sanitize_metadata(self, metadata: Dict[str, Any]) -> Dict[str, Any]:
        sanitized: Dict[str, Any] = {}
        for key, value in (metadata or {}).items():
            if value is None:
                continue
            if isinstance(value, (str, int, float, bool)):
                sanitized[key] = value
            elif isinstance(value, list) and all(isinstance(item, str) for item in value):
                sanitized[key] = ", ".join(value)
            else:
                sanitized[key] = json.dumps(value, ensure_ascii=False)
        return sanitized

    def load_manual(self, pdf_path: str, category: str | None = None) -> int:
        try:
            loader = PyPDFLoader(pdf_path)
            documents = loader.load()
            self.logger.info("Loaded %d pages from %s", len(documents), pdf_path)

            splitter = RecursiveCharacterTextSplitter(
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap,
                separators=["\n\n", "\n", ". ", " ", ""]
            )
            chunks = splitter.split_documents(documents)

            if category:
                for chunk in chunks:
                    chunk.metadata["category"] = category

            self.vectorstore.add_documents(chunks)
            self.logger.info(
                "Ingested %d chunks from %s (category=%s)",
                len(chunks), pdf_path, category or "none"
            )

            return len(chunks)

        except Exception as exc:
            self.logger.error("Failed to load manual %s: %s", pdf_path, exc)
            raise

    def retrieve(
        self,
        query: str,
        category: str | None = None,
        k: int | None = None
    ) -> List[str]:
        """Legacy method — returns page_content strings. Use query_knowledge_units for scored results."""
        hits = self.query_knowledge_units(query, category=category, k=k)
        return [h.doc.page_content for h in hits]

    # ── KnowledgeUnit builders ──────────────────────────────────────────────

    def build_master_knowledge_unit(self, publication: Dict[str, Any]) -> Document:
        pub_id = publication["id"]
        title = (publication.get("title") or "").strip()
        description = (publication.get("description") or "").strip()
        primary = normalize_technique(publication.get("primaryDetectedClass")) or ""
        tag_names = [
            str(t).strip()
            for t in (publication.get("tagNames") or [])
            if str(t).strip()
        ]
        story_blocks = publication.get("combatStory") or []

        story_lines = []
        for block in story_blocks:
            if not isinstance(block, dict):
                continue
            category = str(block.get("category") or "").strip()
            technique = str(block.get("technique") or block.get("label") or "").strip()
            status = str(block.get("status") or "").strip()
            start = block.get("start_timestamp") or block.get("start") or 0
            parts = [p for p in [category, technique, status] if p]
            if parts:
                story_lines.append(f"{start}s: {' '.join(parts)}")

        embedding_text = "\n".join([
            "Tipo: PUBLICATION_SUMMARY",
            f"Título: {title}",
            f"Técnica principal: {primary}",
            f"Tags: {', '.join(tag_names)}",
            f"Combat story: {' | '.join(story_lines)}",
            f"Descripción: {description}",
        ])

        return Document(
            page_content=embedding_text,
            metadata={
                "knowledge_unit_id": f"ku:publication:{pub_id}:summary",
                "unit_type": "PUBLICATION_SUMMARY",
                "document_type": "master",
                "source_type": str(publication.get("sourceType") or "publication"),
                "publication_id": str(pub_id),
                "title": title,
                "status": str(publication.get("status") or ""),
                "primary_detected_class": primary,
                "technique": primary,
                "category": "publication",
                "tag_names": ", ".join(tag_names),
                "has_combat_story": bool(story_blocks),
                "combat_story_blocks": len(story_blocks),
                "created_at": str(publication.get("createdAt") or ""),
                "curated": bool(publication.get("curated", False)),
                "metadata_version": _METADATA_VERSION,
                "embedding_version": _EMBEDDING_VERSION,
            },
        )

    def build_video_segment_knowledge_units(self, publication: Dict[str, Any]) -> List[Document]:
        pub_id = publication["id"]
        title = (publication.get("title") or "").strip()
        primary = normalize_technique(publication.get("primaryDetectedClass")) or ""
        tag_names = [
            str(t).strip()
            for t in (publication.get("tagNames") or [])
            if str(t).strip()
        ]
        story_blocks = publication.get("combatStory") or []
        docs: List[Document] = []

        for index, block in enumerate(story_blocks):
            if not isinstance(block, dict):
                continue

            raw_category = str(block.get("category") or "").strip()
            raw_technique = str(block.get("technique") or block.get("label") or "").strip()
            status = str(block.get("status") or "").strip()
            description = str(block.get("description") or "").strip()
            visuals = block.get("visuals") or []
            if isinstance(visuals, str):
                visuals = [v.strip() for v in visuals.split(",") if v.strip()]
            confidence = block.get("confidence")
            duration = float(block.get("duration") or 0)
            start = block.get("start_timestamp")
            if start is None:
                start = block.get("start")
            if start is None:
                start = 0
            start = float(start)

            start_ms = int(start * 1000)
            end_ms = start_ms + int(duration * 1000)

            prev_block = story_blocks[index - 1] if index > 0 and isinstance(story_blocks[index - 1], dict) else None
            next_block = story_blocks[index + 1] if index + 1 < len(story_blocks) and isinstance(story_blocks[index + 1], dict) else None

            context_prev = ""
            if prev_block:
                context_prev = f"{prev_block.get('category', '')} {prev_block.get('technique', prev_block.get('label', ''))}".strip()

            context_next = ""
            if next_block:
                context_next = f"{next_block.get('category', '')} {next_block.get('technique', next_block.get('label', ''))}".strip()

            ku_id = f"ku:video:{pub_id}:block:{start_ms}-{end_ms}:{index}"

            embedding_text = "\n".join([
                "Tipo: VIDEO_SEGMENT",
                f"Título: {title}",
                f"Categoría: {raw_category}",
                f"Técnica: {raw_technique}",
                f"Estado: {status}",
                f"Descripción: {description}",
                f"Visuales: {', '.join(map(str, visuals))}",
                f"Feedback: {block.get('feedback', '')}",
                f"Confianza: {confidence}",
                f"Inicio: {start:.1f}s",
                f"Duración: {duration:.1f}s",
                f"Contexto anterior: {context_prev}",
                f"Contexto posterior: {context_next}",
                f"Tags: {', '.join(tag_names)}",
            ])

            docs.append(Document(
                page_content=embedding_text,
                metadata={
                    "knowledge_unit_id": ku_id,
                    "unit_type": "VIDEO_SEGMENT",
                    "document_type": "block",
                    "source_type": "video",
                    "publication_id": str(pub_id),
                    "title": title,
                    "block_index": index,
                    "category": normalize_category(raw_category),
                    "technique": normalize_technique(raw_technique),
                    "raw_category": raw_category,
                    "raw_technique": raw_technique,
                    "status": status,
                    "description": description,
                    "visuals": visuals,
                    "feedback": str(block.get("feedback") or ""),
                    "confidence": confidence,
                    "primary_detected_class": primary,
                    "tags": tag_names,
                    "start_ms": start_ms,
                    "end_ms": end_ms,
                    "start_timestamp": start,
                    "duration": duration,
                    "context_prev": context_prev,
                    "context_next": context_next,
                    "curated": bool(publication.get("curated", False)),
                    "metadata_version": _METADATA_VERSION,
                    "embedding_version": _EMBEDDING_VERSION,
                },
            ))

        return docs

    # Keep old names as aliases for backward compatibility with rag_seed.py and tests
    def build_master_document(self, publication: Dict[str, Any]) -> Document:
        return self.build_master_knowledge_unit(publication)

    def build_block_documents(self, publication: Dict[str, Any]) -> List[Document]:
        return self.build_video_segment_knowledge_units(publication)

    def delete_publication_documents(self, publication_id: int | str) -> None:
        self.vectorstore._collection.delete(where={"publication_id": str(publication_id)})

    def _enrich_content(self, content: str, metadata: dict, unit_type: str | None) -> str:
        """
        Transforms formulaic KnowledgeUnit text into richer narrative for better semantic embedding.
        Uses JSONB metadata fields (tree_path_names, primary_technique, etc.) not present in raw content.
        Falls back to original content if metadata is sparse.
        """
        if unit_type == "VIDEO_SEGMENT":
            title = str(metadata.get("title") or "").strip()
            technique = str(metadata.get("technique") or metadata.get("raw_technique") or "").replace("_", " ").strip()
            primary_tech = str(metadata.get("primary_technique") or "").replace("_", " ").strip()
            primary_pos = str(metadata.get("primary_position") or "").replace("_", " ").strip()
            category = str(metadata.get("raw_category") or metadata.get("category") or "").strip()
            status = str(metadata.get("status") or "").strip()
            description = str(metadata.get("description") or "").strip()
            confidence = metadata.get("confidence")
            start = metadata.get("start_timestamp") or (metadata.get("start_ms", 0) / 1000)
            duration = metadata.get("duration") or 0
            ctx_prev = str(metadata.get("context_prev") or "").replace("_", " ").strip()
            ctx_next = str(metadata.get("context_next") or "").replace("_", " ").strip()
            tree_name = str(metadata.get("tree_name") or "").strip()
            tree_path = metadata.get("tree_path_names") or []
            if isinstance(tree_path, str):
                import json as _json
                try:
                    tree_path = _json.loads(tree_path)
                except Exception:
                    tree_path = []
            # Build meaningful taxonomy breadcrumb (skip root node)
            breadcrumb = " → ".join(str(p) for p in tree_path[1:]) if len(tree_path) > 1 else tree_name
            visuals = metadata.get("visuals") or []
            if isinstance(visuals, str):
                visuals = [v.strip() for v in visuals.split(",") if v.strip()]

            parts = []
            header = f'En el vídeo "{title}"'
            if breadcrumb:
                header += f" ({breadcrumb})"
            if technique:
                header += f" se detectó {technique}"
            if category:
                header += f" (categoría {category})"
            if confidence is not None:
                header += f" con {confidence}% de confianza"
            if start is not None:
                header += f" a los {float(start):.1f}s"
            if duration:
                header += f" (duración {float(duration):.1f}s)"
            header += f". Estado: {status}." if status else "."
            parts.append(header)

            if description:
                parts.append(description)
            if visuals:
                parts.append(f"Visuales: {', '.join(str(v) for v in visuals)}.")

            # Temporal sequence — key for BJJ context understanding
            if ctx_prev or ctx_next:
                seq = []
                if ctx_prev:
                    seq.append(ctx_prev)
                seq.append(technique or "?")
                if ctx_next:
                    seq.append(ctx_next)
                parts.append(f"Secuencia: {' → '.join(seq)}.")

            if primary_tech and primary_tech != technique:
                parts.append(f"Técnica principal del vídeo: {primary_tech}.")
            if primary_pos:
                parts.append(f"Posición principal: {primary_pos}.")

            enriched = " ".join(parts)
            return enriched if len(enriched) > 60 else content

        elif unit_type == "PUBLICATION_SUMMARY":
            # Add tree path to summary if present in metadata
            tree_path = metadata.get("tree_path_names") or []
            if isinstance(tree_path, str):
                import json as _json
                try:
                    tree_path = _json.loads(tree_path)
                except Exception:
                    tree_path = []
            if tree_path and len(tree_path) > 1:
                breadcrumb = " → ".join(str(p) for p in tree_path[1:])
                return content + f"\nÁrbol técnico: {breadcrumb}"
            return content

        return content

    def index_knowledge_units(self, publication_id: int | str, units: list[dict[str, Any]]) -> Dict[str, int]:
        docs: list[Document] = []
        ids: list[str] = []
        for unit in units:
            metadata = dict(unit.get("metadata") or {})
            ku_id = str(
                unit.get("knowledgeUnitId")
                or metadata.get("knowledge_unit_id")
                or ""
            )
            if not ku_id:
                continue
            unit_type = unit.get("unitType") or metadata.get("unit_type")
            metadata.setdefault("knowledge_unit_id", ku_id)
            metadata.setdefault("publication_id", str(unit.get("publicationId") or publication_id))
            metadata.setdefault("unit_type", unit_type)
            metadata.setdefault("source_type", unit.get("sourceType"))
            metadata.setdefault("embedding_version", unit.get("embeddingVersion") or _EMBEDDING_VERSION)
            metadata.setdefault("metadata_version", unit.get("metadataVersion") or _METADATA_VERSION)
            raw_content = str(unit.get("content") or "")
            enriched_content = self._enrich_content(raw_content, metadata, unit_type)
            docs.append(Document(
                page_content=enriched_content,
                metadata=self._sanitize_metadata(metadata),
            ))
            ids.append(ku_id)

        self.delete_publication_documents(publication_id)
        if docs:
            self.vectorstore.add_documents(docs, ids=ids)

        master_docs = sum(1 for doc in docs if (doc.metadata or {}).get("unit_type") == "PUBLICATION_SUMMARY")
        block_docs = sum(1 for doc in docs if (doc.metadata or {}).get("unit_type") == "VIDEO_SEGMENT")
        return {"master_docs": master_docs, "block_docs": block_docs}

    def index_publication(self, publication: Dict[str, Any]) -> Dict[str, int]:
        master = self.build_master_knowledge_unit(publication)
        blocks = self.build_video_segment_knowledge_units(publication)
        all_docs = [master] + blocks
        pub_id = publication["id"]
        ids = [f"ku:publication:{pub_id}:summary"] + [
            f"ku:video:{pub_id}:block:{index}" for index in range(len(blocks))
        ]

        all_docs = [
            Document(page_content=doc.page_content, metadata=self._sanitize_metadata(doc.metadata or {}))
            for doc in all_docs
        ]

        self.delete_publication_documents(pub_id)
        self.vectorstore.add_documents(all_docs, ids=ids)
        return {"master_docs": 1, "block_docs": len(blocks)}

    # ── Scored retrieval ────────────────────────────────────────────────────

    def query_knowledge_units(
        self,
        query: str,
        *,
        category: str | None = None,
        technique: str | None = None,
        unit_types: list[str] | None = None,
        publication_id: str | None = None,
        k: int | None = None,
        min_score: float = 0.0,
    ) -> list[RetrievalHit]:
        k = k or self.retrieval_k

        filters: list[dict] = []
        if category:
            norm_cat = normalize_category(category)
            if norm_cat:
                filters.append({"category": {"$eq": norm_cat}})
        if technique:
            norm_tech = normalize_technique(technique)
            if norm_tech:
                filters.append({"technique": {"$eq": norm_tech}})
        if unit_types:
            filters.append({"unit_type": {"$in": unit_types}})
        if publication_id:
            filters.append({"publication_id": {"$eq": str(publication_id)}})

        chroma_filter = None
        if len(filters) == 1:
            chroma_filter = filters[0]
        elif len(filters) > 1:
            chroma_filter = {"$and": filters}

        try:
            raw = self.vectorstore.similarity_search_with_relevance_scores(
                query, k=k, filter=chroma_filter
            )
        except Exception as exc:
            self.logger.warning("Scored retrieval failed (filter=%s): %s — falling back", chroma_filter, exc)
            try:
                raw = self.vectorstore.similarity_search_with_relevance_scores(query, k=k)
            except Exception as exc2:
                self.logger.error("Unfiltered scored retrieval also failed: %s", exc2)
                return []

        hits: list[RetrievalHit] = []
        seen: set[str] = set()
        for doc, score in raw:
            # LangChain Chroma uses L2 relevance formula (1 - dist/sqrt(2)) which
            # can go negative for cross-lingual Spanish↔English queries. Clamp to 0
            # so docs aren't silently dropped by the min_score=0.0 fallback filter.
            score = max(0.0, float(score))
            if score < min_score:
                continue
            md = doc.metadata or {}
            ku_id = md.get("knowledge_unit_id") or md.get("id")
            if not ku_id:
                # Fallback composite key for legacy docs without knowledge_unit_id
                ku_id = "|".join(
                    str(md.get(f) or "")
                    for f in ("source_type", "publication_id", "document_type", "block_index", "technique")
                ) or doc.page_content[:40]
            ku_id = str(ku_id)
            if ku_id in seen:
                continue
            seen.add(ku_id)
            hits.append(RetrievalHit(
                doc=doc,
                score=score,
                source_type=str(md.get("source_type") or "unknown"),
                knowledge_unit_id=ku_id,
            ))

        hits.sort(key=lambda h: (-int(bool((h.doc.metadata or {}).get("curated"))), -h.score))
        return hits[:k]

    def query_documents(
        self,
        query: str,
        *,
        category: str | None = None,
        technique: str | None = None,
        k: int | None = None,
        min_score: float = 0.0,
    ) -> List[Document]:
        """Backward-compatible wrapper returning Documents. Use query_knowledge_units for hits with scores."""
        hits = self.query_knowledge_units(
            query, category=category, technique=technique, k=k, min_score=min_score
        )
        return [h.doc for h in hits]

    def get_collection_stats(self) -> dict:
        try:
            collection = self.vectorstore._collection
            count = collection.count()
            return {
                "count": count,
                "total_chunks": count,
                "dimensions": 384,
                "collection_name": self.settings.chroma_collection_name
            }
        except Exception as exc:
            self.logger.error("Failed to get collection stats: %s", exc)
            return {"count": 0, "total_chunks": 0, "dimensions": 384, "error": str(exc)}
