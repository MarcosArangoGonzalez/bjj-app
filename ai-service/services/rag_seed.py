"""
Stable seed documents for RAG quality evaluation.

These documents intentionally mirror the golden set topics so tests and manual
evaluation can run against deterministic knowledge instead of depending on a
specific local ChromaDB state.
"""

from langchain_core.documents import Document


SEED_QUALITY_DOCUMENTS = [
    {
        "technique": "triangle_choke",
        "category": "submission",
        "content": (
            "Triangle choke from guard: place one leg across the opponent's neck "
            "while one arm remains trapped inside. Cut an angle with your hips, "
            "lock your opposite leg behind the knee, pull the head down only after "
            "the angle is set, and squeeze both knees to finish the blood choke."
        ),
    },
    {
        "technique": "kimura",
        "category": "submission",
        "content": (
            "Kimura from side control: isolate the wrist, thread your second arm "
            "under the opponent's elbow, and lock a figure-four grip. Keep the "
            "elbow close as a lever and rotate the shoulder by moving the hand "
            "toward the hip line."
        ),
    },
    {
        "technique": "guard_pass",
        "category": "guard_pass",
        "content": (
            "Closed guard pass: first build posture with a straight spine, break "
            "the opponent's grips, stand or open the knees safely, then apply "
            "pressure to pin the hips before stepping around the legs."
        ),
    },
    {
        "technique": "americana",
        "category": "submission",
        "content": (
            "Americana lock: from side control, pin the wrist to the mat, connect "
            "a figure-four grip, keep the elbow bent near ninety degrees, and lift "
            "the elbow while dragging the wrist down to attack the shoulder."
        ),
    },
    {
        "technique": "rear_naked_choke",
        "category": "submission",
        "content": (
            "Rear naked choke: establish back control with hooks and chest-to-back "
            "connection. Slide the choking arm under the neck, hide the hand behind "
            "the shoulder, lock bicep to bicep, and squeeze by expanding the chest."
        ),
    },
    {
        "technique": "back_take",
        "category": "position",
        "content": (
            "Back take from turtle: secure a seatbelt grip, keep weight on the hips, "
            "insert one hook, and use a roll or chair-sit motion to expose the second "
            "hook while staying tight to the opponent's back."
        ),
    },
    {
        "technique": "double_leg",
        "category": "takedown",
        "content": (
            "Double leg takedown: change level before entry, take a penetration step "
            "between the opponent's legs, connect both hands behind the knees or hips, "
            "keep head position tight, and drive through the legs to finish."
        ),
    },
    {
        "technique": "mount_escape",
        "category": "escape",
        "content": (
            "Mount escape: bridge and roll to escape mount when the opponent's arm is "
            "across. Frame with your forearm across the throat and knee-elbow escape "
            "when there is hip space. Protect the neck at all times. "
            "The bridge creates reaction, and the shrimp recovers guard."
        ),
    },
    {
        "technique": "scissor_sweep",
        "category": "sweep",
        "content": (
            "Scissor sweep: from guard, control sleeve grip and collar grip, open the "
            "guard, move your hips out, place the shin across the torso, chop the far "
            "knee, and pull the opponent over the scissoring legs."
        ),
    },
    {
        "technique": "armbar",
        "category": "submission",
        "content": (
            "Armbar from mount: isolate an arm, climb to high mount, pivot around the "
            "head, keep knees tight, apply hip pressure above the shoulder, and extend "
            "the trapped arm with the thumb facing upward."
        ),
    },
    {
        "technique": "arm_triangle",
        "category": "submission",
        "content": (
            "Arm triangle: unlike a triangle choke with the legs, the arm triangle uses "
            "your arms and the opponent's trapped arm around the neck. Drive shoulder "
            "pressure, walk to the side, and compress both carotids for a blood choke."
        ),
    },
    {
        "technique": "single_leg",
        "category": "takedown",
        "content": (
            "Single leg takedown: change level, capture one leg tightly, elevate or shelf "
            "the leg, keep your head safe, and drive at an angle to off-balance the "
            "opponent before finishing."
        ),
    },
    {
        "technique": "de_la_riva",
        "category": "guard",
        "content": (
            "De La Riva guard: use an outside hook around the opponent's lead leg, manage "
            "distance with sleeve and collar grips, and create leg entanglement angles "
            "for off-balancing, back takes, and sweeps."
        ),
    },
    {
        "technique": "guard_retention",
        "category": "defense",
        "content": (
            "Guard retention: keep frames between you and the passer, use hip movement "
            "to maintain distance, recover knee and shin lines before your hips are "
            "pinned, and square back up to rebuild guard."
        ),
    },
    {
        "technique": "side_control_escape",
        "category": "escape",
        "content": (
            "Side control escape (escapar del control lateral): bridge and shrimp to "
            "create hip space, recover knee-elbow frame, re-insert knee to regain guard. "
            "Alternatively, turn into the opponent and take the under-hook to come to "
            "your knees. Frames protect your neck and posture."
        ),
    },
    {
        "technique": "closed_guard",
        "category": "guard",
        "content": (
            "Closed guard fundamentals (guardia cerrada): control with hips, break "
            "posture using collar and sleeve grips, attack with hip bump sweep, scissor "
            "sweep, triangle choke, or armbar. Maintain guard by crossing ankles and "
            "breaking posture before the opponent can stand."
        ),
    },
    {
        "technique": "half_guard",
        "category": "guard",
        "content": (
            "Half guard (media guardia): maintain an under-hook to prevent flattening, "
            "turn to your side, thread the knee shield, and take the back or complete a "
            "sweep. From bottom half guard, the deep half allows powerful sweeps and "
            "back exposure."
        ),
    },
]


def build_seed_documents() -> list[Document]:
    docs: list[Document] = []
    for index, item in enumerate(SEED_QUALITY_DOCUMENTS):
        docs.append(
            Document(
                page_content=item["content"],
                metadata={
                    "document_type": "seed",
                    "source_type": "quality_seed",
                    "source": "RAG_QUALITY_SEED",
                    "publication_id": f"seed-{index + 1}",
                    "title": item["technique"].replace("_", " ").title(),
                    "block_index": index,
                    "category": item["category"],
                    "technique": item["technique"],
                    "curated": True,
                },
            )
        )
    return docs


def seed_quality_documents(rag_service) -> int:
    docs = build_seed_documents()
    ids = [f"quality_seed_{doc.metadata['technique']}" for doc in docs]
    rag_service.vectorstore._collection.delete(where={"source_type": "quality_seed"})
    rag_service.vectorstore.add_documents(docs, ids=ids)
    return len(docs)
