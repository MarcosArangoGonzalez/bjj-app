"""
RAG service — ChromaDB + HuggingFace embeddings for BJJ knowledge retrieval.

Phase 5B: Retrieval-Augmented Generation architecture.

Architecture:
- Vector store: ChromaDB (local, persistent)
- Embeddings: sentence-transformers/all-MiniLM-L6-v2 (384 dims, matching Java pgvector)
- Document loader: PyPDF for BJJ manuals
- Text splitter: RecursiveCharacterTextSplitter (500 chars, 50 overlap)

Critical: MUST use same embedding model as Java (384 dimensions) for consistency.
"""

import logging
import os
from typing import Any, Dict, List

import chromadb
from langchain_core.documents import Document
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from config import Settings

logger = logging.getLogger(__name__)


class RagService:
    """
    RAG service for BJJ knowledge retrieval.

    Provides:
    1. load_manual(): Ingest PDF manuals into ChromaDB
    2. retrieve(): Query ChromaDB for relevant BJJ knowledge chunks
    """

    def __init__(self, settings: Settings):
        """
        Initialize ChromaDB vector store and embedding model.

        Args:
            settings: Application settings (from config.py)

        Critical:
        - embedding_model_name MUST be "sentence-transformers/all-MiniLM-L6-v2" (384 dims)
        - This matches Java's pgvector embedding model for consistency
        """
        self.settings = settings
        self.logger = logging.getLogger(__name__)

        # CRITICAL: Same model as Java pgvector (384 dimensions)
        self.logger.info(
            "Initializing HuggingFace embeddings: %s",
            settings.embedding_model_name
        )
        self.embeddings = HuggingFaceEmbeddings(
            model_name=settings.embedding_model_name,
            model_kwargs={"device": "cpu"},  # Use CPU for compatibility
            encode_kwargs={"normalize_embeddings": True}  # L2 normalization
        )

        # Initialize ChromaDB vector store using PersistentClient (chromadb 0.4+)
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

    def load_manual(self, pdf_path: str, category: str | None = None) -> int:
        """
        Load PDF manual and add to ChromaDB vector store.

        Args:
            pdf_path: Path to PDF file (e.g., "knowledge/bjj-basics.pdf")
            category: Optional category metadata (e.g., "armbar", "guard", "general")

        Returns:
            Number of chunks ingested

        Example:
            rag.load_manual("knowledge/bjj-university.pdf", category="general")
        """
        try:
            # Load PDF
            loader = PyPDFLoader(pdf_path)
            documents = loader.load()
            self.logger.info("Loaded %d pages from %s", len(documents), pdf_path)

            # Split into chunks
            splitter = RecursiveCharacterTextSplitter(
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap,
                separators=["\n\n", "\n", ". ", " ", ""]
            )
            chunks = splitter.split_documents(documents)

            # Add category metadata if provided
            if category:
                for chunk in chunks:
                    chunk.metadata["category"] = category

            # Add to vector store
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
        """
        Retrieve top-k similar chunks from ChromaDB.

        Args:
            query: Search query (e.g., "armbar technique safety")
            category: Optional category filter (e.g., "armbar")
            k: Number of results to return (default: retrieval_k from settings)

        Returns:
            List of chunk texts (empty list on error - NEVER raises exception)

        Resilience:
        - If category filter returns no results, fallback to unfiltered search
        - If retrieval fails, return empty list (pipeline continues)
        - NEVER crash the agent pipeline

        Example:
            chunks = rag.retrieve("armbar elbow safety", category="armbar", k=3)
            if chunks:
                print(f"Found {len(chunks)} relevant chunks")
        """
        try:
            k = k or self.retrieval_k

            # Try filtered search first (if category provided)
            if category:
                self.logger.debug(
                    "Retrieving top-%d chunks for query='%s' (category=%s)",
                    k, query, category
                )
                results = self.vectorstore.similarity_search(
                    query, k=k, filter={"category": category}
                )
                if results:
                    self.logger.info(
                        "Retrieved %d chunks (filtered by category=%s)",
                        len(results), category
                    )
                    return [doc.page_content for doc in results]
                else:
                    self.logger.warning(
                        "No results for category=%s, falling back to unfiltered search",
                        category
                    )

            # Fallback: unfiltered search
            self.logger.debug(
                "Retrieving top-%d chunks for query='%s' (unfiltered)",
                k, query
            )
            results = self.vectorstore.similarity_search(query, k=k)

            self.logger.info(
                "Retrieved %d chunks (unfiltered)",
                len(results)
            )
            return [doc.page_content for doc in results]

        except Exception as exc:
            self.logger.error("RAG retrieval failed: %s", exc)
            return []  # CRITICAL: Don't crash pipeline, return empty list

    def build_master_document(self, publication: Dict[str, Any]) -> Document:
        pub_id = publication["id"]
        title = (publication.get("title") or "").strip()
        description = (publication.get("description") or "").strip()
        primary_detected_class = (publication.get("primaryDetectedClass") or "").strip()
        tag_names = [
            str(tag).strip()
            for tag in (publication.get("tagNames") or [])
            if str(tag).strip()
        ]
        story_blocks = publication.get("combatStory") or []

        story_lines = []
        for block in story_blocks:
            if not isinstance(block, dict):
                continue
            category = str(block.get("category") or "").strip()
            technique = str(block.get("technique") or block.get("label") or "").strip()
            status = str(block.get("status") or "").strip()
            parts = [part for part in [category, technique, status] if part]
            if parts:
                story_lines.append(": ".join([parts[0], " | ".join(parts[1:])]) if len(parts) > 1 else parts[0])

        story_text = " || ".join(story_lines)
        text_parts = [
            f"Title: {title}",
            f"Primary technique: {primary_detected_class}",
            f"Tags: {', '.join(tag_names)}",
            f"Combat story: {story_text}",
            f"Description: {description}",
        ]
        page_content = "\n".join(part for part in text_parts if part.split(": ", 1)[1])

        return Document(
            page_content=page_content,
            metadata={
                "document_type": "master",
                "publication_id": str(pub_id),
                "title": title,
                "status": str(publication.get("status") or ""),
                "primary_detected_class": primary_detected_class,
                "tag_names": ", ".join(tag_names),
                "has_combat_story": bool(story_blocks),
                "combat_story_blocks": len(story_blocks),
                "source_type": str(publication.get("sourceType") or ""),
                "created_at": str(publication.get("createdAt") or ""),
                "curated": bool(publication.get("curated", False)),
            },
        )

    def build_block_documents(self, publication: Dict[str, Any]) -> List[Document]:
        pub_id = publication["id"]
        title = (publication.get("title") or "").strip()
        story_blocks = publication.get("combatStory") or []
        documents: List[Document] = []

        for index, block in enumerate(story_blocks):
            if not isinstance(block, dict):
                continue

            category = str(block.get("category") or "").strip()
            technique = str(block.get("technique") or block.get("label") or "").strip()
            status = str(block.get("status") or "").strip()
            duration = block.get("duration") or 0
            start_timestamp = block.get("start_timestamp")
            if start_timestamp is None:
                start_timestamp = block.get("start")
            if start_timestamp is None:
                start_timestamp = 0

            text_parts = [
                f"Title: {title}",
                f"Category: {category}",
                f"Technique: {technique}",
                f"Status: {status}",
                f"Duration: {duration}s",
                f"Start: {start_timestamp}s",
            ]
            page_content = "\n".join(part for part in text_parts if not part.endswith(": "))
            documents.append(
                Document(
                    page_content=page_content,
                    metadata={
                        "document_type": "block",
                        "publication_id": str(pub_id),
                        "title": title,
                        "block_index": index,
                        "category": category,
                        "technique": technique,
                        "start_timestamp": start_timestamp,
                        "duration": duration,
                        "curated": bool(publication.get("curated", False)),
                    },
                )
            )

        return documents

    def delete_publication_documents(self, publication_id: int | str) -> None:
        self.vectorstore._collection.delete(where={"publication_id": str(publication_id)})

    def index_publication(self, publication: Dict[str, Any]) -> Dict[str, int]:
        master = self.build_master_document(publication)
        blocks = self.build_block_documents(publication)
        all_docs = [master] + blocks
        ids = [f"pub_{publication['id']}_master"] + [
            f"pub_{publication['id']}_block_{index}" for index in range(len(blocks))
        ]

        self.delete_publication_documents(publication["id"])
        self.vectorstore.add_documents(all_docs, ids=ids)
        return {"master_docs": 1, "block_docs": len(blocks)}

    def query_documents(
        self,
        query: str,
        *,
        category: str | None = None,
        technique: str | None = None,
        k: int | None = None,
    ) -> List[Document]:
        k = k or self.retrieval_k
        if category or technique:
            clauses: List[Dict[str, Any]] = [{"document_type": {"$eq": "block"}}]
            if category:
                clauses.append({"category": {"$eq": category}})
            if technique:
                clauses.append({"technique": {"$eq": technique}})
            block_filter: Dict[str, Any] = clauses[0] if len(clauses) == 1 else {"$and": clauses}
            block_results = self.vectorstore.similarity_search(query, k=k, filter=block_filter)
            if block_results:
                return block_results

        master_results = self.vectorstore.similarity_search(
            query,
            k=k,
            filter={"document_type": {"$eq": "master"}},
        )
        if master_results:
            return master_results
        # Fall back to unfiltered — covers gold-standard PDF chunks without document_type
        return self.vectorstore.similarity_search(query, k=k)

    def get_collection_stats(self) -> dict:
        """
        Get statistics about the ChromaDB collection.

        Returns:
            Dictionary with collection stats:
            - count: Total number of chunks
            - dimensions: Embedding dimensions (should be 384)
        """
        try:
            collection = self.vectorstore._collection
            count = collection.count()
            return {
                "count": count,
                "total_chunks": count,
                "dimensions": 384,  # sentence-transformers/all-MiniLM-L6-v2
                "collection_name": self.settings.chroma_collection_name
            }
        except Exception as exc:
            self.logger.error("Failed to get collection stats: %s", exc)
            return {"count": 0, "total_chunks": 0, "dimensions": 384, "error": str(exc)}
