#!/usr/bin/env python3
"""
Populate ChromaDB with BJJ knowledge from PDF manuals.

This script ingests BJJ technique manuals into the ChromaDB vector store using:
- Embedding model: sentence-transformers/all-MiniLM-L6-v2 (384 dims, matching Java)
- Chunking: RecursiveCharacterTextSplitter (500 chars, 50 overlap)
- Vector store: ChromaDB (persistent)

Usage:
    # Place PDF files in knowledge/ directory
    cp ~/bjj-manual.pdf knowledge/
    python scripts/populate_chroma.py

The script will:
1. Find all PDF files in knowledge/ directory
2. Extract text and split into chunks
3. Generate embeddings with HuggingFace sentence-transformers
4. Store in ChromaDB (chroma_db/ directory)

Optional category metadata:
    # Add category to filenames for better filtering
    knowledge/armbar-technique.pdf         → category: "armbar"
    knowledge/guard-positions.pdf          → category: "guard"
    knowledge/bjj-general-principles.pdf   → category: "general"
"""

import sys
import glob
from pathlib import Path

# Add parent directory to Python path for imports
sys.path.append(str(Path(__file__).parent.parent))

from services.rag_service import RagService
from config import get_settings

def extract_category_from_filename(pdf_path: str) -> str | None:
    """
    Extract category from PDF filename.

    Examples:
        "knowledge/armbar-technique.pdf" → "armbar"
        "knowledge/guard-positions.pdf" → "guard"
        "knowledge/bjj-university.pdf" → None (general)
    """
    filename = Path(pdf_path).stem.lower()

    # Known technique categories
    categories = [
        "armbar", "triangle", "kimura", "americana",
        "guard", "mount", "side_control", "back_control",
        "sweep", "escape", "submission", "position"
    ]

    for category in categories:
        if category in filename:
            return category

    return None  # General knowledge


def main():
    """Populate ChromaDB with PDF manuals from knowledge/ directory."""
    print("=" * 60)
    print("BJJ Knowledge Base Populator")
    print("=" * 60)

    # Initialize
    settings = get_settings()
    rag = RagService(settings)

    # Find PDF files
    pdf_files = glob.glob("knowledge/*.pdf")
    if not pdf_files:
        print("\n❌ No PDF files found in knowledge/ directory")
        print("\nTo use this script:")
        print("  1. Create knowledge/ directory: mkdir -p knowledge")
        print("  2. Copy BJJ PDF manuals: cp ~/bjj-manual.pdf knowledge/")
        print("  3. Run this script again")
        return

    print(f"\nFound {len(pdf_files)} PDF file(s):")
    for pdf in pdf_files:
        print(f"  - {pdf}")

    # Process each PDF
    total_chunks = 0
    for pdf_path in pdf_files:
        print(f"\n{'─' * 60}")
        print(f"Processing: {pdf_path}")

        # Extract category from filename
        category = extract_category_from_filename(pdf_path)
        if category:
            print(f"Category: {category}")
        else:
            print(f"Category: general (no specific category detected)")

        try:
            # Ingest PDF
            chunk_count = rag.load_manual(pdf_path, category=category)
            total_chunks += chunk_count
            print(f"✓ Ingested {chunk_count} chunks")

        except Exception as exc:
            print(f"✗ Failed to process {pdf_path}: {exc}")

    # Display stats
    print(f"\n{'=' * 60}")
    print(f"Summary:")
    print(f"  - Total PDFs processed: {len(pdf_files)}")
    print(f"  - Total chunks ingested: {total_chunks}")

    stats = rag.get_collection_stats()
    print(f"  - ChromaDB collection: {stats.get('collection_name')}")
    print(f"  - Total chunks in DB: {stats.get('count')}")
    print(f"  - Embedding dimensions: {stats.get('dimensions')}")

    print(f"\n✓ ChromaDB populated successfully")
    print(f"Vector store location: {settings.chroma_persist_directory}")


if __name__ == "__main__":
    main()
