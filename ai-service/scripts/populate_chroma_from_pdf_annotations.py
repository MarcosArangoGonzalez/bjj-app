#!/usr/bin/env python3
"""
Populate ChromaDB with gold-standard BJJ technique annotations from PDF evaluation.

Phase 5C BLOQUE 1: Critical - ChromaDB empty blocks RAG retrieval.

These 13 annotations represent the ground truth for Phase 5C evaluation:
- 10 techniques from PDF evaluation videos (target: ≥10/11 detection)
- 3 additional critical techniques (Heel Hook, Forward Roll, Lapel Choke)

Source: phases/5C.md lines 26-80
"""

import sys
from pathlib import Path

# Add parent directory to Python path
sys.path.append(str(Path(__file__).parent.parent))

from services.rag_service import RagService
from langchain_core.documents import Document
from config import get_settings
import glob
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Gold-standard annotations from PDF evaluation
# These are the 13 techniques that define success criteria for Phase 5C
ANNOTATIONS = [
    {
        "technique": "kimura",
        "family": "joint_lock",
        "content": """Kimura from Side Control:
Top player secures figure-four grip on bottom player's wrist, controlling the elbow as leverage point. Arm bent past 90 degrees forced toward hips/back. Elbow angle < 140 degrees required. Setup from side control or north-south."""
    },

    {
        "technique": "triangle_choke",
        "family": "choke",
        "content": """Triangle Choke from Guard:
Bottom player positions leg across opponent's neck, locking opposite leg behind knee. One shoulder trapped inside triangle. Squeeze legs to apply carotid pressure. Setup: grip transition releasing inside hand to head, outside hand to shin."""
    },

    {
        "technique": "triangle_to_armbar",
        "family": "joint_lock",
        "content": """Triangle to Armbar Transition:
From triangle choke setup, isolate and extend top player's arm. Hips positioned above defender's shoulder. Elbow angle 160-180 degrees for hyperextension."""
    },

    {
        "technique": "armbar",
        "family": "joint_lock",
        "content": """Armbar:
Arm isolated and extended, elbow angle 160-180 degrees. Attacker's hips above defender's shoulder. Legs pinch around head and shoulder. Hyperextension pressure on elbow joint."""
    },

    {
        "technique": "rear_naked_choke",
        "family": "choke",
        "content": """Rear Naked Choke (RNC):
Attacker behind defender with chest-to-back alignment. Forearm under defender's chin. Bicep and forearm form triangle around neck. Second hand grabs own bicep to lock."""
    },

    {
        "technique": "heel_hook",
        "family": "leg_lock",
        "content": """Heel Hook:
Deep false grip on opponent's foot. Knee bent past 90 degrees. Rotational pressure on ankle and knee joint. HIGH INJURY RISK — knee ligament damage. Alert required when detected."""
    },

    {
        "technique": "lateral_drop",
        "family": "takedown",
        "content": """Lateral Drop Takedown:
From standing clinch with overhook control. Attacker steps across, secures underhook, drops to hip using leverage. Shoulders below hips (level change). Results in side control."""
    },

    {
        "technique": "lapel_choke",
        "family": "choke",
        "content": """Lapel Choke (Gi specific):
Attacker opens lapel with deep grip, thumb touching tag. From turtle with seatbelt grip. Forward roll maintaining lapel grip. Feet crossed trapping arm, hips extend to finish."""
    },

    {
        "technique": "half_guard_sweep",
        "family": "sweep",
        "content": """Half Guard Sweep:
Pull opponent's arm, hide forearm on hip. Activate hook bringing opponent forward. Extend bottom leg to elevate. Bridge and roll motion to complete sweep."""
    },

    {
        "technique": "side_control",
        "family": "position",
        "content": """Side Control:
Top player chest perpendicular to bottom player torso, past leg line. Top player elevated. Controls arm and applies shoulder pressure. Hub for mount, north-south, kimura setups."""
    },

    {
        "technique": "back_control",
        "family": "position",
        "content": """Back Control:
Attacker behind defender, chest-to-back alignment. Seatbelt grip. Hooks control rotation. Highest scoring position. Setups for RNC, bow-and-arrow, lapel choke."""
    },

    {
        "technique": "turtle",
        "family": "position",
        "content": """Turtle Position:
Defender on all fours protecting neck and hips. Attacker on top with seatbelt grip attempting hooks. Vulnerability to back takes and chokes."""
    },

    {
        "technique": "forward_roll",
        "family": "transition",
        "content": """Forward Roll Transition:
Attacker dives head under armpit, extends leg to far side hip, performs forward roll while maintaining lapel grip. Transitions to back control."""
    },
]


def main():
    """
    Populate ChromaDB with gold-standard chunks and any PDFs in knowledge/ directory.

    Two-stage process:
    1. Add 13 gold-standard chunks (source: PDF_GOLD_STANDARD)
    2. Add any PDF manuals from knowledge/ directory (source: MANUAL)
    """
    print("=" * 70)
    print("Phase 5C BLOQUE 1: Populating ChromaDB with Gold-Standard Chunks")
    print("=" * 70)
    print()

    # Initialize RAG service
    settings = get_settings()
    rag = RagService(settings)

    # Stage 1: Add gold-standard annotations
    print("Stage 1: Adding 13 gold-standard technique annotations...")
    print("-" * 70)

    docs = [
        Document(
            page_content=ann["content"],
            metadata={
                "technique": ann["technique"],
                "technique_family": ann["family"],
                "source": "PDF_GOLD_STANDARD"
            }
        )
        for ann in ANNOTATIONS
    ]

    rag.vectorstore.add_documents(docs)
    logger.info(f"✓ Added {len(docs)} gold-standard chunks to ChromaDB")

    # Print summary of added chunks
    for i, ann in enumerate(ANNOTATIONS, 1):
        print(f"  {i:2d}. {ann['technique']:20s} ({ann['family']})")

    # Stage 2: Add any PDF manuals from knowledge/ directory
    print()
    print("Stage 2: Searching for PDF manuals in knowledge/ directory...")
    print("-" * 70)

    pdf_files = glob.glob("knowledge/*.pdf")
    if pdf_files:
        for pdf_path in pdf_files:
            try:
                chunk_count = rag.load_manual(pdf_path, category="manual")
                logger.info(f"✓ Added {chunk_count} chunks from {pdf_path}")
            except Exception as exc:
                logger.error(f"✗ Failed to load {pdf_path}: {exc}")
    else:
        print("  (No PDF files found in knowledge/ directory)")

    # Display final stats
    print()
    print("=" * 70)
    print("ChromaDB Population Complete")
    print("=" * 70)

    stats = rag.get_collection_stats()
    print(f"Collection: {stats.get('collection_name')}")
    print(f"Total chunks: {stats.get('count')}")
    print(f"Embedding dimensions: {stats.get('dimensions')}")
    print()

    # Verification test
    print("Verification: Testing RAG retrieval...")
    print("-" * 70)

    test_queries = [
        ("kimura", "joint_lock"),
        ("lapel_choke", "choke"),
        ("heel_hook", "leg_lock"),
    ]

    for technique, family in test_queries:
        chunks = rag.retrieve(technique, category=family, k=1)
        if chunks:
            preview = chunks[0][:100] + "..." if len(chunks[0]) > 100 else chunks[0]
            print(f"✓ '{technique}' retrieval: {len(chunks)} chunks")
            print(f"  Preview: {preview}")
        else:
            print(f"✗ '{technique}' retrieval: EMPTY (ERROR)")

    print()
    print("=" * 70)
    print("BLOQUE 1 COMPLETADO")
    print("=" * 70)
    print()
    print("Next step: BLOQUE 2 - Integrate RF from PoC")
    print("  cp bjj-recognition-poc/models/bjj_pose_classifier.pkl ai-service/models/")
    print("  cp bjj-recognition-poc/models/label_mapping.json ai-service/models/")


if __name__ == "__main__":
    main()
