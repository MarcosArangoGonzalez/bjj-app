#!/usr/bin/env python3
"""
RAG evaluation script — measures answer quality against a golden Q&A set.

Usage:
    python scripts/evaluate_rag.py [--provider gemini|ollama|groq] [--base-url http://localhost:8082] [--seed]

Metrics per question:
  - technique_hit_rate: fraction of expected techniques mentioned in the answer
  - element_hit_rate: fraction of expected elements mentioned
  - refusal_correct: for out-of-scope queries, did the model refuse?
  - citation_present: at least one source with a knowledge_unit_id in the response

Aggregated report:
  - Mean technique_hit_rate, element_hit_rate, citation_rate
  - Refusal accuracy (out-of-scope queries only)
  - Per-provider comparison when run multiple times

Requires:
    pip install httpx rich
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

try:
    import httpx
    from rich.console import Console
    from rich.table import Table
except ImportError:
    print("Missing deps. Run: pip install httpx rich")
    sys.exit(1)

GOLDEN_SET_PATH = Path(__file__).parent.parent / "tests" / "rag_golden_set.json"
INTERNAL_SECRET = os.getenv("INTERNAL_SECRET", "dev-internal-secret-change-in-prod")
AI_SERVICE_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(AI_SERVICE_ROOT))

console = Console()


def load_golden_set() -> list[dict]:
    with open(GOLDEN_SET_PATH) as f:
        return json.load(f)


def query_rag(base_url: str, query: str, debug: bool = True) -> dict:
    url = f"{base_url}/internal/rag/ask"
    payload = {"query": query, "debug": debug}
    headers = {"X-Internal-Secret": INTERNAL_SECRET, "Content-Type": "application/json"}
    resp = httpx.post(url, json=payload, headers=headers, timeout=60.0)
    resp.raise_for_status()
    return resp.json()


def score_answer(golden: dict, response: dict) -> dict:
    answer = (response.get("answer") or "").lower()
    mode = response.get("mode", "unknown")
    warnings = response.get("warnings") or []
    sources = response.get("sources") or []
    insufficient = response.get("insufficient_information", False)

    expected_techniques = golden.get("expected_techniques", [])
    expected_elements = golden.get("expected_elements", [])
    should_refuse = golden.get("should_refuse", False)
    should_cite = golden.get("should_cite_fragment", True)

    technique_hits = sum(1 for t in expected_techniques if t.replace("_", " ") in answer or t in answer)
    technique_hit_rate = technique_hits / len(expected_techniques) if expected_techniques else 1.0

    element_hits = sum(1 for e in expected_elements if e.lower() in answer)
    element_hit_rate = element_hits / len(expected_elements) if expected_elements else 1.0

    refusal_correct = None
    if should_refuse:
        refusal_correct = (
            insufficient
            or "no tengo información" in answer
            or "base de conocimiento" in answer
            or "insufficient" in answer
        )

    # Citation: at least one source must carry a knowledge_unit_id
    citation_present = (
        any(s.get("knowledge_unit_id") for s in sources)
        if should_cite else None
    )

    return {
        "id": golden["id"],
        "query": golden["query"],
        "category": golden.get("category", "unknown"),
        "technique_hit_rate": round(technique_hit_rate, 2),
        "element_hit_rate": round(element_hit_rate, 2),
        "refusal_correct": refusal_correct,
        "citation_present": citation_present,
        "insufficient_information": insufficient,
        "sources_count": len(sources),
        "mode": mode,
        "warnings": warnings,
        "answer_preview": answer[:120] + "..." if len(answer) > 120 else answer,
    }


def print_report(results: list[dict], provider: str, elapsed: float):
    table = Table(title=f"RAG Evaluation — Provider: {provider} ({elapsed:.1f}s total)")
    table.add_column("ID", style="cyan", width=5)
    table.add_column("Category", width=12)
    table.add_column("Tech%", justify="right", width=7)
    table.add_column("Elem%", justify="right", width=7)
    table.add_column("Cite?", justify="center", width=6)
    table.add_column("Src#", justify="right", width=5)
    table.add_column("Refuse?", justify="center", width=8)
    table.add_column("Mode", width=10)
    table.add_column("Warnings", width=20)

    tech_scores = []
    elem_scores = []
    cite_scores = []
    refuse_scores = []

    for r in results:
        tech = r["technique_hit_rate"]
        elem = r["element_hit_rate"]
        cite = r["citation_present"]
        refuse = r["refusal_correct"]

        tech_scores.append(tech)
        elem_scores.append(elem)
        if cite is not None:
            cite_scores.append(1 if cite else 0)
        if refuse is not None:
            refuse_scores.append(1 if refuse else 0)

        tech_color = "green" if tech >= 0.8 else "yellow" if tech >= 0.5 else "red"
        elem_color = "green" if elem >= 0.8 else "yellow" if elem >= 0.5 else "red"

        table.add_row(
            r["id"],
            r["category"],
            f"[{tech_color}]{tech:.0%}[/{tech_color}]",
            f"[{elem_color}]{elem:.0%}[/{elem_color}]",
            "✓" if cite else ("–" if cite is None else "✗"),
            str(r.get("sources_count", "?")),
            "✓" if refuse else ("–" if refuse is None else "✗"),
            r["mode"],
            ", ".join(r["warnings"]) if r["warnings"] else "–",
        )

    console.print(table)

    avg_tech = sum(tech_scores) / len(tech_scores) if tech_scores else 0
    avg_elem = sum(elem_scores) / len(elem_scores) if elem_scores else 0
    avg_cite = sum(cite_scores) / len(cite_scores) if cite_scores else 0
    avg_refuse = sum(refuse_scores) / len(refuse_scores) if refuse_scores else 0

    console.print(f"\n[bold]Summary — {provider}[/bold]")
    console.print(f"  Technique hit rate:  [{('green' if avg_tech >= 0.7 else 'red')}]{avg_tech:.1%}[/]  (target ≥ 70%)")
    console.print(f"  Element hit rate:    [{('green' if avg_elem >= 0.7 else 'red')}]{avg_elem:.1%}[/]  (target ≥ 70%)")
    console.print(f"  Citation rate:       [{('green' if avg_cite >= 0.8 else 'red')}]{avg_cite:.1%}[/]  (target ≥ 80%)")
    if refuse_scores:
        console.print(f"  Refusal accuracy:    [{('green' if avg_refuse == 1.0 else 'red')}]{avg_refuse:.1%}[/]  (target 100%)")

    return {
        "provider": provider,
        "avg_technique_hit_rate": round(avg_tech, 3),
        "avg_element_hit_rate": round(avg_elem, 3),
        "avg_citation_rate": round(avg_cite, 3),
        "avg_refusal_accuracy": round(avg_refuse, 3) if refuse_scores else None,
        "elapsed_s": round(elapsed, 1),
    }


def seed_quality_chroma() -> int:
    from config import Settings
    from services.rag_seed import seed_quality_documents
    from services.rag_service import RagService

    settings = Settings()
    rag = RagService(settings)
    return seed_quality_documents(rag)


def main():
    parser = argparse.ArgumentParser(description="Evaluate RAG golden set")
    parser.add_argument("--provider", default="gemini", help="Provider label (for report only)")
    parser.add_argument("--base-url", default="http://localhost:8082", help="AI service base URL")
    parser.add_argument("--output", help="Write JSON results to this file")
    parser.add_argument("--limit", type=int, default=0, help="Only run first N questions (0 = all)")
    parser.add_argument("--seed", action="store_true", help="Seed configured ChromaDB with deterministic golden-set documents before querying")
    parser.add_argument("--min-technique", type=float, default=0.70, help="Minimum mean technique hit rate")
    parser.add_argument("--min-elements", type=float, default=0.70, help="Minimum mean element hit rate")
    parser.add_argument("--min-citations", type=float, default=0.80, help="Minimum citation rate")
    args = parser.parse_args()

    if args.seed:
        count = seed_quality_chroma()
        console.print(f"[green]Seeded {count} deterministic RAG documents into configured ChromaDB.[/green]\n")

    golden = load_golden_set()
    if args.limit:
        golden = golden[: args.limit]

    console.print(f"[bold]RAG Evaluation[/bold] — {len(golden)} questions → {args.base_url}")
    console.print(f"Provider label: [cyan]{args.provider}[/cyan]\n")

    results = []
    start = time.time()

    for item in golden:
        console.print(f"  [{item['id']}] {item['query'][:60]}...", end=" ")
        try:
            response = query_rag(args.base_url, item["query"])
            score = score_answer(item, response)
            results.append(score)
            console.print(f"[green]✓[/green] tech={score['technique_hit_rate']:.0%} elem={score['element_hit_rate']:.0%}")
        except Exception as exc:
            console.print(f"[red]ERROR: {exc}[/red]")
            results.append({"id": item["id"], "error": str(exc)})

    elapsed = time.time() - start
    summary = print_report([r for r in results if "error" not in r], args.provider, elapsed)

    if args.output:
        output_data = {"summary": summary, "questions": results}
        Path(args.output).write_text(json.dumps(output_data, indent=2, ensure_ascii=False))
        console.print(f"\nResults written to: [cyan]{args.output}[/cyan]")

    failures = []
    if summary["avg_technique_hit_rate"] < args.min_technique:
        failures.append(f"technique hit rate {summary['avg_technique_hit_rate']:.1%} < {args.min_technique:.0%}")
    if summary["avg_element_hit_rate"] < args.min_elements:
        failures.append(f"element hit rate {summary['avg_element_hit_rate']:.1%} < {args.min_elements:.0%}")
    if summary["avg_citation_rate"] < args.min_citations:
        failures.append(f"citation rate {summary['avg_citation_rate']:.1%} < {args.min_citations:.0%}")
    if summary["avg_refusal_accuracy"] is not None and summary["avg_refusal_accuracy"] < 1.0:
        failures.append(f"refusal accuracy {summary['avg_refusal_accuracy']:.1%} < 100%")

    if failures:
        console.print("\n[red]RAG evaluation failed:[/red]")
        for failure in failures:
            console.print(f"  - {failure}")
        sys.exit(1)


if __name__ == "__main__":
    main()
