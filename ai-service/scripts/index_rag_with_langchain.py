#!/usr/bin/env python3
"""Index backend publications into the LangChain Chroma RAG store.

This is the practical backfill script for the parity stack:

    docker exec bjj-app-ai-service-rag python scripts/index_rag_with_langchain.py --seed --mode completed

It uses the existing LangChain stack in RagService:
- HuggingFaceEmbeddings
- Chroma
- Document builders for publication summaries and combat-story segments
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from collections import defaultdict

import httpx

AI_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_ROOT))

from config import Settings  # noqa: E402
from services.rag_seed import seed_quality_documents  # noqa: E402
from services.rag_service import RagService  # noqa: E402


LOG = logging.getLogger("index_rag_with_langchain")


@dataclass
class IndexStats:
    fetched: int = 0
    indexed: int = 0
    skipped_empty_story: int = 0
    master_docs: int = 0
    block_docs: int = 0
    marked_vectorized: int = 0
    errors: int = 0


def default_backend_base_url(settings: Settings) -> str:
    callback = getattr(settings, "java_callback_url", "")
    if "/api/v1" in callback:
        return callback.rsplit("/api/v1", 1)[0]
    return "http://host.docker.internal:8080"


async def fetch_publications(
    client: httpx.AsyncClient,
    *,
    backend_base_url: str,
    internal_secret: str,
    mode: str,
    limit: int | None,
) -> list[dict[str, Any]]:
    endpoint = "completed-for-rag" if mode == "completed" else "vectorization-pending"
    response = await client.get(
        f"{backend_base_url}/api/v1/publications/{endpoint}",
        headers={"X-Internal-Secret": internal_secret},
    )
    response.raise_for_status()
    publications = response.json()
    if not isinstance(publications, list):
        raise RuntimeError(f"Unexpected backend response: {type(publications).__name__}")
    if limit is not None:
        publications = publications[:limit]
    return publications


async def fetch_knowledge_units(
    client: httpx.AsyncClient,
    *,
    backend_base_url: str,
    internal_secret: str,
    limit: int | None,
) -> list[dict[str, Any]]:
    response = await client.get(
        f"{backend_base_url}/api/v1/publications/knowledge-units-pending",
        headers={"X-Internal-Secret": internal_secret},
    )
    response.raise_for_status()
    units = response.json()
    if not isinstance(units, list):
        raise RuntimeError(f"Unexpected backend response: {type(units).__name__}")
    if limit is not None:
        units = units[:limit]
    return units


def group_units_by_publication(units: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for unit in units:
        pub_id = unit.get("publicationId")
        if pub_id is not None:
            grouped[str(pub_id)].append(unit)
    return grouped


async def mark_vectorized(
    client: httpx.AsyncClient,
    *,
    backend_base_url: str,
    internal_secret: str,
    publication_id: int | str,
) -> None:
    response = await client.patch(
        f"{backend_base_url}/api/v1/publications/{publication_id}/vectorized",
        headers={"X-Internal-Secret": internal_secret},
    )
    response.raise_for_status()


def should_skip_empty_story(publication: dict[str, Any], include_empty_story: bool) -> bool:
    if include_empty_story:
        return False
    return not bool(publication.get("combatStory"))


async def run(args: argparse.Namespace) -> IndexStats:
    settings = Settings()
    if args.chroma_dir:
        settings.chroma_persist_directory = args.chroma_dir
    if args.collection:
        settings.chroma_collection_name = args.collection

    internal_secret = args.internal_secret or settings.internal_secret
    backend_base_url = args.backend_base_url or default_backend_base_url(settings)

    LOG.info("Initializing LangChain RagService: chroma_dir=%s collection=%s",
             settings.chroma_persist_directory, settings.chroma_collection_name)
    rag = RagService(settings)

    stats = IndexStats()

    if args.seed:
        count = seed_quality_documents(rag)
        LOG.info("Seeded %d deterministic quality documents", count)

    async with httpx.AsyncClient(timeout=args.timeout) as client:
        if args.source == "knowledge-units":
            units = await fetch_knowledge_units(
                client,
                backend_base_url=backend_base_url,
                internal_secret=internal_secret,
                limit=args.limit,
            )
            grouped = group_units_by_publication(units)
            stats.fetched = len(grouped)
            LOG.info("Fetched %d Knowledge Units for %d publications from %s",
                     len(units), stats.fetched, backend_base_url)

            if args.dry_run:
                for pub_id, pub_units in grouped.items():
                    LOG.info("DRY publication=%s knowledge_units=%d", pub_id, len(pub_units))
                return stats

            for pub_id, pub_units in grouped.items():
                try:
                    counts = rag.index_knowledge_units(pub_id, pub_units)
                    stats.master_docs += int(counts.get("master_docs", 0))
                    stats.block_docs += int(counts.get("block_docs", 0))
                    stats.indexed += 1
                    LOG.info("Indexed publication %s from Knowledge Units: %s", pub_id, counts)
                    if args.mark_vectorized:
                        await mark_vectorized(
                            client,
                            backend_base_url=backend_base_url,
                            internal_secret=internal_secret,
                            publication_id=pub_id,
                        )
                        stats.marked_vectorized += 1
                except Exception as exc:  # noqa: BLE001
                    stats.errors += 1
                    LOG.exception("Failed publication %s: %s", pub_id, exc)
            return stats

        publications = await fetch_publications(
            client,
            backend_base_url=backend_base_url,
            internal_secret=internal_secret,
            mode=args.mode,
            limit=args.limit,
        )
        stats.fetched = len(publications)
        LOG.info("Fetched %d publications from %s mode=%s",
                 stats.fetched, backend_base_url, args.mode)

        if args.dry_run:
            for publication in publications:
                story_len = len(publication.get("combatStory") or [])
                LOG.info(
                    "DRY id=%s title=%r primary=%r story_blocks=%d",
                    publication.get("id"),
                    publication.get("title"),
                    publication.get("primaryDetectedClass"),
                    story_len,
                )
            return stats

        for publication in publications:
            pub_id = publication.get("id")
            try:
                if should_skip_empty_story(publication, args.include_empty_story):
                    stats.skipped_empty_story += 1
                    LOG.info("Skipped publication %s: empty combatStory", pub_id)
                    continue

                counts = rag.index_publication(publication)
                stats.master_docs += int(counts.get("master_docs", 0))
                stats.block_docs += int(counts.get("block_docs", 0))
                stats.indexed += 1
                LOG.info("Indexed publication %s: %s", pub_id, counts)

                if args.mark_vectorized and pub_id is not None:
                    await mark_vectorized(
                        client,
                        backend_base_url=backend_base_url,
                        internal_secret=internal_secret,
                        publication_id=pub_id,
                    )
                    stats.marked_vectorized += 1
            except Exception as exc:  # noqa: BLE001
                stats.errors += 1
                LOG.exception("Failed publication %s: %s", pub_id, exc)

    return stats


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend-base-url", default=None,
                        help="Java backend base URL. Default derives from JAVA_CALLBACK_URL.")
    parser.add_argument("--internal-secret", default=None,
                        help="Internal API secret. Default: Settings().internal_secret.")
    parser.add_argument("--mode", choices=["pending", "completed"], default="pending",
                        help="pending indexes only vectorization-pending; completed reindexes all completed publications.")
    parser.add_argument("--source", choices=["knowledge-units", "publications"], default="knowledge-units",
                        help="knowledge-units indexes persisted reviewed KUs; publications rebuilds docs from combatStory.")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--chroma-dir", default=os.environ.get("CHROMA_PERSIST_DIRECTORY"))
    parser.add_argument("--collection", default=None)
    parser.add_argument("--seed", action="store_true",
                        help="Also add deterministic quality seed documents.")
    parser.add_argument("--include-empty-story", action="store_true",
                        help="Index publication summaries even when combatStory is empty.")
    parser.add_argument("--mark-vectorized", action="store_true",
                        help="PATCH each successfully indexed publication as vectorized in Java.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--log-level", default="INFO")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    stats = asyncio.run(run(args))
    print("\n=== RAG LangChain indexing complete ===")
    print(f"Fetched publications : {stats.fetched}")
    print(f"Indexed publications : {stats.indexed}")
    print(f"Skipped empty story  : {stats.skipped_empty_story}")
    print(f"Master docs          : {stats.master_docs}")
    print(f"Block docs           : {stats.block_docs}")
    print(f"Marked vectorized    : {stats.marked_vectorized}")
    print(f"Errors               : {stats.errors}")


if __name__ == "__main__":
    main()
