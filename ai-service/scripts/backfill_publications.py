"""
RAG Sprint 3 backfill: index all COMPLETED publications into the ADR-004 Chroma collection.
"""

import asyncio
import logging
import os
import sys

import httpx

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config import Settings
from services.rag_service import RagService


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


async def main() -> None:
    settings = Settings()
    rag = RagService(settings)
    base_url = settings.java_callback_url.rsplit("/api/v1", 1)[0]
    headers = {"X-Internal-Secret": settings.internal_secret}

    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.get(
            f"{base_url}/api/v1/publications/completed-for-rag",
            headers=headers,
        )
        response.raise_for_status()
        publications = response.json()

    total = len(publications)
    indexed = 0
    master_count = 0
    block_count = 0
    errors = 0

    for publication in publications:
        pub_id = publication.get("id")
        try:
            counts = rag.index_publication(publication)
            master_count += counts["master_docs"]
            block_count += counts["block_docs"]

            async with httpx.AsyncClient(timeout=30.0) as client:
                mark_response = await client.patch(
                    f"{base_url}/api/v1/publications/{pub_id}/vectorized",
                    headers=headers,
                )
                mark_response.raise_for_status()

            indexed += 1
            logger.info(
                "Indexed publication %s (master=%d, blocks=%d)",
                pub_id,
                counts["master_docs"],
                counts["block_docs"],
            )
        except Exception as exc:  # noqa: BLE001
            errors += 1
            logger.error("Publication %s failed: %s", pub_id, exc)

    print("\n=== Backfill complete ===")
    print(f"  COMPLETED publications processed : {total}")
    print(f"  Successfully indexed             : {indexed}")
    print(f"  Master documents                 : {master_count}")
    print(f"  Block documents                  : {block_count}")
    print(f"  Errors                           : {errors}")


if __name__ == "__main__":
    asyncio.run(main())
