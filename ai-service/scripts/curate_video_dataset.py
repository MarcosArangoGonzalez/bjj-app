#!/usr/bin/env python3
"""Validate a supervised list of BJJ video candidates before app ingestion.

The script intentionally does not create publications, publish videos, or add
anything to RAG. It prepares a review artifact so a human can approve the batch.
"""

from __future__ import annotations

import argparse
import csv
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse
from urllib.error import HTTPError
from urllib.request import Request, urlopen


DEFAULT_TARGETS = Path(__file__).resolve().parents[1] / "config" / "dataset" / "bjj_technique_targets.json"
DEFAULT_TREE_SOURCE = Path(__file__).resolve().parents[1] / "config" / "dataset" / "bjj_tree_source_v0_6.json"
DEFAULT_PSQL_CONTAINER = "bjj-app-postgres-1"
DEFAULT_PSQL_USER = "bjj"
DEFAULT_PSQL_DB = "bjjapp"

CATEGORY_TREE_PREFIXES = {
    "escape": "escape",
    "guard_pass": "pass",
    "submission": "submission",
    "sweep": "sweep",
    "takedown": "takedown",
    "transition": "transition",
    "back_take": "back_take",
}

TREE_ID_ALIASES = {
    "basic_side_control_escape": "escape_basic_side_control",
    "turtle_back_take": "back_take_turtle",
    "knee_cut_pass": "pass_knee_cut",
    "toreando_pass": "pass_toreando",
    "over_under_pass": "pass_over_under",
    "double_under_pass": "pass_double_under",
    "north_south_pass": "pass_north_south",
    "scissor_sweep": "sweep_scissor",
    "hip_bump_sweep": "sweep_hip_bump",
    "butterfly_sweep": "sweep_butterfly",
    "single_leg": "takedown_single_leg",
    "double_leg": "takedown_double_leg",
    "rear_naked_choke": "submission_rear_naked_choke",
}


@dataclass(frozen=True)
class Target:
    technique: str
    category: str
    primary_position: str
    practice_types: list[str]
    level_target: str
    target_count: int


@dataclass(frozen=True)
class TreeNode:
    id: str
    name: str
    type: str
    subtype: str
    app: str
    top_branch: str
    parent_id: str | None
    path_ids: list[str]
    path_names: list[str]


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)
    if not isinstance(payload, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return payload


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


def load_targets(path: Path) -> tuple[dict[str, Any], dict[str, Target]]:
    payload = load_json(path)
    targets: dict[str, Target] = {}
    for item in payload.get("targets", []):
        technique = str(item["technique"]).strip()
        targets[technique] = Target(
            technique=technique,
            category=str(item["category"]).strip(),
            primary_position=str(item.get("primary_position") or "").strip(),
            practice_types=list(item.get("practice_types") or []),
            level_target=str(item.get("level_target") or "all_levels").strip(),
            target_count=int(item.get("target_count") or 1),
        )
    return payload, targets


def load_candidate_rows(payload: dict[str, Any]) -> list[Any]:
    videos = payload.get("videos")
    if isinstance(videos, list):
        return videos

    targets = payload.get("targets")
    if isinstance(targets, list) and any(isinstance(item, dict) and item.get("url") for item in targets):
        return targets

    return []


def load_tree_index(path: Path | None) -> dict[str, TreeNode]:
    if not path:
        return {}
    payload = load_json(path)
    root = payload.get("tree")
    if not isinstance(root, dict):
        raise ValueError(f"{path} must contain a tree object")

    index: dict[str, TreeNode] = {}

    def walk(node: dict[str, Any], parent_id: str | None, path_ids: list[str], path_names: list[str]) -> None:
        node_id = str(node.get("id") or "").strip()
        if not node_id:
            return
        next_path_ids = [*path_ids, node_id]
        next_path_names = [*path_names, str(node.get("name") or node_id)]
        index[node_id] = TreeNode(
            id=node_id,
            name=str(node.get("name") or node_id),
            type=str(node.get("type") or ""),
            subtype=str(node.get("subtype") or ""),
            app=str(node.get("app") or ""),
            top_branch=str(node.get("top_branch") or ""),
            parent_id=parent_id,
            path_ids=next_path_ids,
            path_names=next_path_names,
        )
        for child in node.get("children") or []:
            if isinstance(child, dict):
                walk(child, node_id, next_path_ids, next_path_names)

    walk(root, None, [], [])
    return index


def resolve_tree_node(item: dict[str, Any], tree_index: dict[str, TreeNode]) -> tuple[TreeNode | None, list[str]]:
    if not tree_index:
        return None, []

    technique = str(item.get("technique") or "").strip()
    category = str(item.get("category") or "").strip()
    candidates = []

    explicit = str(item.get("tree_id") or "").strip()
    if explicit:
        candidates.append(explicit)

    alias = TREE_ID_ALIASES.get(technique)
    if alias:
        candidates.append(alias)

    prefix = CATEGORY_TREE_PREFIXES.get(category)
    if prefix:
        candidates.append(f"{prefix}_{technique}")

    candidates.append(technique)

    tried: list[str] = []
    for candidate in candidates:
        if not candidate or candidate in tried:
            continue
        tried.append(candidate)
        node = tree_index.get(candidate)
        if node:
            return node, tried
    return None, tried


def find_yt_dlp() -> list[str]:
    for candidate in ("yt-dlp", "yt_dlp"):
        resolved = shutil.which(candidate)
        if resolved:
            return [resolved]
    return [sys.executable, "-m", "yt_dlp"]


def fetch_metadata(url: str, timeout: int) -> tuple[dict[str, Any] | None, str | None]:
    cmd = [
        *find_yt_dlp(),
        "--dump-single-json",
        "--skip-download",
        "--no-playlist",
        "--no-warnings",
        url,
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return None, "metadata_timeout"
    except OSError as exc:
        return None, f"metadata_tool_error:{exc}"

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip().splitlines()
        detail = err[-1] if err else f"yt-dlp exited {proc.returncode}"
        return None, f"metadata_error:{detail[:220]}"

    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return None, f"metadata_json_error:{exc}"
    return payload, None


def canonical_url(url: str | None) -> str:
    if not url:
        return ""
    video_id = youtube_id(url)
    if video_id:
        return f"https://www.youtube.com/watch?v={video_id}"

    parsed = urlparse(url.strip())
    host = parsed.netloc.lower().removeprefix("www.")
    path = re.sub(r"/+$", "", parsed.path)
    return f"{parsed.scheme.lower()}://{host}{path}"


def youtube_id(url: str | None) -> str:
    if not url:
        return ""
    parsed = urlparse(url.strip())
    host = parsed.netloc.lower().removeprefix("www.")
    if host == "youtu.be":
        return parsed.path.strip("/").split("/")[0]
    if host in {"youtube.com", "m.youtube.com", "music.youtube.com"}:
        if parsed.path == "/watch":
            return parse_qs(parsed.query).get("v", [""])[0]
        match = re.match(r"^/(?:shorts|embed)/([^/?#]+)", parsed.path)
        if match:
            return match.group(1)
    return ""


def normalized_title(title: str | None) -> str:
    if not title:
        return ""
    lowered = title.lower()
    lowered = re.sub(r"\b(?:bjj|jiu jitsu|jiu-jitsu|jiujitsu|jits|tutorial|technique|shorts?)\b", " ", lowered)
    lowered = re.sub(r"[^a-z0-9]+", " ", lowered)
    return re.sub(r"\s+", " ", lowered).strip()


def fetch_existing_publications(backend_url: str, page_size: int, timeout: int) -> list[dict[str, Any]]:
    base = backend_url.rstrip("/")
    publications: list[dict[str, Any]] = []
    page = 0
    while True:
        url = f"{base}/api/v1/publications?page={page}&size={page_size}"
        req = Request(url, headers={"Accept": "application/json"})
        with urlopen(req, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        items = payload.get("items") or []
        if not isinstance(items, list):
            raise ValueError(f"Unexpected backend publication response at page {page}")
        publications.extend(items)
        if not payload.get("existMoreItems"):
            break
        page += 1
    return publications


def build_duplicate_index(publications: list[dict[str, Any]]) -> dict[str, Any]:
    by_url: dict[str, dict[str, Any]] = {}
    by_youtube_id: dict[str, dict[str, Any]] = {}
    title_rows: list[tuple[str, dict[str, Any]]] = []

    for pub in publications:
        video_url = pub.get("videoUrl")
        title = pub.get("title")
        canonical = canonical_url(video_url)
        yt_id = youtube_id(video_url)
        norm_title = normalized_title(title)
        if canonical:
            by_url[canonical] = pub
        if yt_id:
            by_youtube_id[yt_id] = pub
        if norm_title:
            title_rows.append((norm_title, pub))

    return {
        "by_url": by_url,
        "by_youtube_id": by_youtube_id,
        "title_rows": title_rows,
    }


def find_duplicate_matches(
    url: str,
    title: str,
    duplicate_index: dict[str, Any] | None,
    title_threshold: float,
) -> list[dict[str, Any]]:
    if not duplicate_index:
        return []

    matches: list[dict[str, Any]] = []
    canonical = canonical_url(url)
    yt_id = youtube_id(url)

    pub = duplicate_index["by_url"].get(canonical)
    if pub:
        matches.append(duplicate_match("url", 1.0, pub))

    pub = duplicate_index["by_youtube_id"].get(yt_id) if yt_id else None
    if pub and not any(match["publication_id"] == pub.get("id") for match in matches):
        matches.append(duplicate_match("youtube_id", 1.0, pub))

    norm_title = normalized_title(title)
    if norm_title:
        for existing_title, existing_pub in duplicate_index["title_rows"]:
            score = difflib.SequenceMatcher(None, norm_title, existing_title).ratio()
            if score >= title_threshold and not any(match["publication_id"] == existing_pub.get("id") for match in matches):
                matches.append(duplicate_match("title", round(score, 3), existing_pub))
    return matches


def duplicate_match(kind: str, score: float, publication: dict[str, Any]) -> dict[str, Any]:
    return {
        "kind": kind,
        "score": score,
        "publication_id": publication.get("id"),
        "title": publication.get("title"),
        "video_url": publication.get("videoUrl"),
        "published": publication.get("published"),
        "status": publication.get("status"),
    }


def validate_candidates(args: argparse.Namespace) -> int:
    targets_payload, targets = load_targets(args.targets)
    candidates = load_json(args.candidates)
    videos = load_candidate_rows(candidates)
    if not isinstance(videos, list):
        raise ValueError("candidates file must contain a 'videos' array or URL-bearing 'targets' array")

    tree_index = load_tree_index(args.tree_source) if args.tree_source else {}
    seen_urls: set[str] = set()
    seen_youtube_ids: set[str] = set()
    rows: list[dict[str, Any]] = []
    coverage: Counter[str] = Counter()
    duplicate_index = None
    existing_publications_count = 0
    if args.backend_url:
        existing = fetch_existing_publications(args.backend_url, args.backend_page_size, args.timeout)
        existing_publications_count = len(existing)
        duplicate_index = build_duplicate_index(existing)

    for index, item in enumerate(videos, start=1):
        if not isinstance(item, dict):
            rows.append(rejected_row(index, {}, ["invalid_row"]))
            continue

        url = str(item.get("url") or "").strip()
        url_key = canonical_url(url)
        yt_id = youtube_id(url)
        technique = str(item.get("technique") or "").strip()
        reasons: list[str] = []

        if not url:
            reasons.append("missing_url")
        elif not url.startswith(("https://www.youtube.com/", "https://youtube.com/", "https://youtu.be/", "https://m.youtube.com/")):
            reasons.append("unsupported_url")
        elif "REPLACE_ME" in url:
            reasons.append("placeholder_url")
        if url_key and url_key in seen_urls:
            reasons.append("duplicate_url")
        if yt_id and yt_id in seen_youtube_ids:
            reasons.append("duplicate_youtube_id")
        if technique not in targets:
            reasons.append("unknown_technique")
        if not any(pt in ("gi", "nogi") for pt in item.get("practice_types") or []):
            reasons.append("missing_practice_type")

        tree_node, tree_candidates = resolve_tree_node(item, tree_index)
        if tree_index and not tree_node:
            reasons.append("unknown_tree_id")

        if url_key:
            seen_urls.add(url_key)
        if yt_id:
            seen_youtube_ids.add(yt_id)

        metadata: dict[str, Any] | None = None
        metadata_error: str | None = None
        if url and not args.no_metadata:
            metadata, metadata_error = fetch_metadata(url, args.timeout)
            if metadata_error:
                reasons.append(metadata_error)

        duration = int(metadata.get("duration") or 0) if metadata else None
        if duration is not None and duration > args.max_duration:
            reasons.append(f"duration_gt_{args.max_duration}s")

        target = targets.get(technique)
        title = str(item.get("title_override") or (metadata or {}).get("title") or "").strip()
        duplicate_matches = find_duplicate_matches(url, title, duplicate_index, args.title_threshold)
        if any(match["kind"] in ("url", "youtube_id") for match in duplicate_matches):
            reasons.append("already_published_url")
        elif duplicate_matches:
            reasons.append("possible_existing_title")

        row = {
            "row": index,
            "status": "candidate_ok" if not reasons else "needs_review",
            "reasons": reasons,
            "url": url,
            "canonical_url": url_key,
            "youtube_id": yt_id,
            "webpage_url": (metadata or {}).get("webpage_url") or url,
            "title": title,
            "duration_seconds": duration,
            "uploader": (metadata or {}).get("uploader"),
            "thumbnail": (metadata or {}).get("thumbnail"),
            "extractor": (metadata or {}).get("extractor_key"),
            "technique": technique,
            "category": item.get("category") or (target.category if target else None),
            "tree_id": tree_node.id if tree_node else None,
            "tree_name": tree_node.name if tree_node else None,
            "tree_type": tree_node.type if tree_node else None,
            "tree_subtype": tree_node.subtype if tree_node else None,
            "tree_app": tree_node.app if tree_node else None,
            "tree_top_branch": tree_node.top_branch if tree_node else None,
            "tree_parent_id": tree_node.parent_id if tree_node else None,
            "tree_path_ids": tree_node.path_ids if tree_node else [],
            "tree_path_names": tree_node.path_names if tree_node else [],
            "tree_candidates_tried": tree_candidates,
            "primary_position": item.get("primary_position") or (target.primary_position if target else None),
            "practice_types": item.get("practice_types") or (target.practice_types if target else []),
            "level_target": item.get("level_target") or (target.level_target if target else None),
            "language": item.get("language") or targets_payload.get("default_language"),
            "notes": item.get("notes") or "",
            "duplicate_matches": duplicate_matches,
            "approved": False,
        }
        if not reasons:
            coverage[technique] += 1
        rows.append(row)

    missing = []
    for technique, target in targets.items():
        if coverage[technique] < target.target_count:
            missing.append({
                "technique": technique,
                "needed": target.target_count,
                "candidate_ok": coverage[technique],
            })

    report = {
        "batch_id": candidates.get("batch_id"),
        "targets_file": str(args.targets),
        "candidates_file": str(args.candidates),
        "max_duration_seconds": args.max_duration,
        "summary": {
            "target_total_declared": candidates.get("target_total") or targets_payload.get("target_total"),
            "target_total_actual": sum(target.target_count for target in targets.values()),
            "total_rows": len(rows),
            "candidate_ok": sum(1 for row in rows if row["status"] == "candidate_ok"),
            "needs_review": sum(1 for row in rows if row["status"] != "candidate_ok"),
            "existing_publications_checked": existing_publications_count,
            "duplicate_hits": sum(1 for row in rows if row.get("duplicate_matches")),
            "tree_nodes_loaded": len(tree_index),
            "tree_resolved": sum(1 for row in rows if row.get("tree_id")),
            "tree_unresolved": sum(1 for row in rows if "unknown_tree_id" in row.get("reasons", [])),
            "targets_missing_candidates": len(missing),
        },
        "coverage_missing": missing,
        "videos": rows,
    }
    write_json(args.output, report)

    if args.csv:
        export_csv(args.output, args.csv)

    print(json.dumps(report["summary"], indent=2))
    print(f"Review JSON: {args.output}")
    if args.csv:
        print(f"Review CSV : {args.csv}")
    return 0 if report["summary"]["needs_review"] == 0 else 2


def rejected_row(index: int, item: dict[str, Any], reasons: list[str]) -> dict[str, Any]:
    return {
        "row": index,
        "status": "needs_review",
        "reasons": reasons,
        "url": item.get("url"),
        "technique": item.get("technique"),
        "approved": False,
    }


def export_csv(review_path: Path, output_path: Path) -> None:
    review = load_json(review_path)
    rows = review.get("videos") or []
    fields = [
        "approved",
        "status",
        "reasons",
        "technique",
        "category",
        "tree_id",
        "tree_name",
        "tree_type",
        "tree_subtype",
        "tree_parent_id",
        "tree_top_branch",
        "tree_path_names",
        "primary_position",
        "practice_types",
        "level_target",
        "duration_seconds",
        "title",
        "uploader",
        "url",
        "canonical_url",
        "youtube_id",
        "duplicate_matches",
        "thumbnail",
        "notes",
    ]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: normalize_csv_value(row.get(field)) for field in fields})


def normalize_csv_value(value: Any) -> str:
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        if any(isinstance(v, dict) for v in value):
            return json.dumps(value, ensure_ascii=False)
        return ",".join(str(v) for v in value)
    if value is None:
        return ""
    return str(value)


def print_targets(args: argparse.Namespace) -> int:
    _, targets = load_targets(args.targets)
    by_category: dict[str, list[Target]] = defaultdict(list)
    for target in targets.values():
        by_category[target.category].append(target)

    for category, items in sorted(by_category.items()):
        print(f"{category}:")
        for item in items:
            practice = ",".join(item.practice_types)
            print(f"  - {item.technique} ({item.primary_position}, {practice}, target={item.target_count})")
    print(f"\nTotal target videos: {sum(item.target_count for item in targets.values())}")
    return 0


def internal_request(method: str, backend_url: str, path: str, secret: str, body: dict[str, Any] | None = None) -> Any:
    data = None
    headers = {
        "Accept": "application/json",
        "X-Internal-Secret": secret,
    }
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = Request(
        f"{backend_url.rstrip('/')}{path}",
        data=data,
        headers=headers,
        method=method,
    )
    with urlopen(req, timeout=60) as response:
        raw = response.read().decode("utf-8")
    return json.loads(raw) if raw else None


def import_approved(args: argparse.Namespace) -> int:
    review = load_json(args.review)
    rows = review.get("videos") or []
    imported = 0
    skipped = 0
    failed = 0
    results = []

    for row in rows:
        approved = bool(row.get("approved")) or (args.include_candidate_ok and row.get("status") == "candidate_ok")
        if not approved:
            skipped += 1
            continue
        if row.get("reasons") and not args.include_with_reasons:
            skipped += 1
            continue

        title = (row.get("title") or row.get("tree_name") or row.get("technique") or "BJJ canonical video")[:60]
        tags = []
        tags.extend(row.get("practice_types") or [])
        if row.get("category"):
            tags.append(str(row["category"]))
        if row.get("technique") and len(str(row["technique"])) <= 80:
            tags.append(str(row["technique"]))

        body = {
            "username": args.username,
            "title": title,
            "description": f"Canonical BJJ dataset video for {row.get('tree_name') or row.get('technique')}.",
            "videoUrl": row.get("url"),
            "tags": sorted(set(tags)),
            "canonicalDataset": True,
            "datasetBatchId": args.batch_id,
            "treeId": row.get("tree_id"),
            "treeName": row.get("tree_name"),
            "treeType": row.get("tree_type"),
            "treeSubtype": row.get("tree_subtype"),
            "treePathNames": row.get("tree_path_names") or [],
            "clipStartSeconds": row.get("clip_start_seconds"),
            "clipEndSeconds": row.get("clip_end_seconds"),
            "primaryTechnique": row.get("technique"),
            "primaryPosition": row.get("primary_position"),
            "language": row.get("language") or review.get("default_language") or "en",
            "levelTarget": row.get("level_target") or "all_levels",
        }
        try:
            created = internal_request(
                "POST",
                args.backend_url,
                "/api/v1/internal/dataset-checkpoints/publication",
                args.internal_secret,
                body,
            )
            imported += 1
            results.append({"row": row.get("row"), "publication": created})
        except HTTPError as exc:
            failed += 1
            detail = exc.read().decode("utf-8", errors="replace")[:1000]
            results.append({"row": row.get("row"), "url": row.get("url"), "error": f"HTTP {exc.code}: {detail}"})
        except Exception as exc:
            failed += 1
            results.append({"row": row.get("row"), "url": row.get("url"), "error": str(exc)})

    payload = {
        "batch_id": args.batch_id,
        "summary": {"imported": imported, "skipped": skipped, "failed": failed},
        "results": results,
    }
    if args.output:
        write_json(args.output, payload)
    print(json.dumps(payload["summary"], indent=2))
    if args.output:
        print(f"Import report: {args.output}")
    return 0 if failed == 0 else 2


def discover_candidates(args: argparse.Namespace) -> int:
    tree_index = load_tree_index(args.tree_source)
    videos = []
    node_types = set(args.node_types.split(","))
    for node in tree_index.values():
        if node.type in {"root", "category"} or node.type not in node_types:
            continue
        query = f"{node.name} BJJ technique short"
        cmd = [
            *find_yt_dlp(),
            "--dump-single-json",
            "--skip-download",
            "--no-playlist",
            "--no-warnings",
            f"ytsearch{args.max_results_per_node}:{query}",
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=args.timeout, check=False)
            if proc.returncode != 0:
                continue
            payload = json.loads(proc.stdout)
        except Exception:
            continue
        for entry in payload.get("entries") or []:
            url = entry.get("webpage_url") or entry.get("url")
            if not url:
                continue
            videos.append({
                "url": url,
                "technique": node.id,
                "category": node.type,
                "tree_id": node.id,
                "tree_name": node.name,
                "tree_type": node.type,
                "tree_subtype": node.subtype,
                "tree_path_names": node.path_names,
                "practice_types": ["gi"] if node.app == "gi_only" else ["nogi"] if node.app == "nogi_only" else ["gi", "nogi"],
                "level_target": "all_levels",
                "language": args.language,
                "title_override": entry.get("title") or "",
                "notes": f"discovered query: {query}",
            })
    output = {
        "batch_id": args.batch_id,
        "source_tree": str(args.tree_source),
        "videos": videos,
    }
    write_json(args.output, output)
    print(json.dumps({"discovered": len(videos), "output": str(args.output)}, indent=2))
    return 0


def expected_canonical_tags(row: dict[str, Any]) -> set[str]:
    tags = set()
    for value in row.get("practice_types") or []:
        if value:
            tags.add(normalize_tag_name(str(value)))
    for value in (row.get("category"), row.get("technique")):
        if value:
            tags.add(normalize_tag_name(str(value)))
    primary_position = str(row.get("primary_position") or "")
    for value in re.split(r"[,/]+", primary_position):
        value = normalize_tag_name(value)
        if value:
            tags.add(value)
    return {tag for tag in tags if tag}


def normalize_tag_name(value: str) -> str:
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", value.strip().lower())).strip("_")


def psql_query(args: argparse.Namespace, sql: str) -> str:
    command = [
        "docker",
        "exec",
        args.psql_container,
        "psql",
        "-U",
        args.psql_user,
        "-d",
        args.psql_db,
        "-F",
        "\t",
        "-A",
        "-c",
        sql,
    ]
    proc = subprocess.run(command, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or f"psql exited {proc.returncode}")
    return proc.stdout


def psql_exec(args: argparse.Namespace, sql: str) -> None:
    psql_query(args, sql)


def parse_psql_table(output: str) -> list[dict[str, str]]:
    lines = [line for line in output.splitlines() if line and not line.startswith("(")]
    if not lines:
        return []
    headers = lines[0].split("\t")
    rows = []
    for line in lines[1:]:
        values = line.split("\t")
        rows.append({headers[i]: values[i] if i < len(values) else "" for i in range(len(headers))})
    return rows


def sql_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def audit_tags(args: argparse.Namespace) -> int:
    review = load_json(args.review)
    expected_by_url = {}
    for row in review.get("videos") or []:
        url = str(row.get("url") or "")
        if url:
            expected_by_url[canonical_url(url)] = {
                "row": row.get("row"),
                "technique": row.get("technique"),
                "expected_tags": expected_canonical_tags(row),
            }

    sql = f"""
SELECT p.id, p.title, p.videourl, p.status, p.primary_detected_class,
       COALESCE(COUNT(DISTINCT a.id), 0) AS annotations,
       COALESCE(jsonb_array_length(p.combat_story), 0) AS story_blocks,
       COALESCE(string_agg(DISTINCT t.name, ',' ORDER BY t.name), '') AS tags
FROM publication p
LEFT JOIN annotation a ON a.publicationid = p.id
LEFT JOIN publicationtag pt ON pt.publicationid = p.id
LEFT JOIN tag t ON t.id = pt.tagid
WHERE p.dataset_batch_id = {sql_literal(args.batch_id)}
GROUP BY p.id
ORDER BY p.id;
"""
    rows = parse_psql_table(psql_query(args, sql))
    report_rows = []
    for row in rows:
        expected = expected_by_url.get(canonical_url(row.get("videourl"))) or {}
        expected_tags = set(expected.get("expected_tags") or [])
        actual_tags = {tag for tag in (row.get("tags") or "").split(",") if tag}
        missing = sorted(expected_tags - actual_tags)
        extra = sorted(actual_tags - expected_tags)
        annotations = int(row.get("annotations") or 0)
        story_blocks = int(row.get("story_blocks") or 0)
        verdict = "ok"
        reasons = []
        if row.get("status") == "COMPLETED" and annotations <= 0:
            reasons.append("no_annotations")
        if row.get("status") == "COMPLETED" and story_blocks <= 0:
            reasons.append("no_story_blocks")
        if missing:
            reasons.append("missing_expected_tags")
        if extra:
            reasons.append("extra_tags")
        if reasons:
            verdict = "needs_review"
        report_rows.append({
            "publication_id": int(row["id"]),
            "row": expected.get("row"),
            "title": row.get("title"),
            "status": row.get("status"),
            "technique": expected.get("technique"),
            "primary_detected_class": row.get("primary_detected_class"),
            "annotations": annotations,
            "story_blocks": story_blocks,
            "expected_tags": sorted(expected_tags),
            "actual_tags": sorted(actual_tags),
            "missing_expected_tags": missing,
            "extra_tags": extra,
            "verdict": verdict,
            "reasons": reasons,
        })

    if args.repair:
        repair_canonical_tags(args, report_rows)
        report_rows = rerun_after_repair(args)

    payload = {
        "batch_id": args.batch_id,
        "summary": {
            "total": len(report_rows),
            "ok": sum(1 for row in report_rows if row["verdict"] == "ok"),
            "needs_review": sum(1 for row in report_rows if row["verdict"] != "ok"),
            "completed": sum(1 for row in report_rows if row["status"] == "COMPLETED"),
            "repaired": bool(args.repair),
        },
        "publications": report_rows,
    }
    if args.output:
        write_json(args.output, payload)
    if args.csv:
        write_audit_csv(args.csv, report_rows)
    print(json.dumps(payload["summary"], indent=2))
    if args.output:
        print(f"Audit JSON: {args.output}")
    if args.csv:
        print(f"Audit CSV : {args.csv}")
    return 0 if payload["summary"]["needs_review"] == 0 else 2


def audit_analysis(args: argparse.Namespace) -> int:
    review = load_json(args.review)
    expected_by_url = {}
    for row in review.get("videos") or []:
        url = str(row.get("url") or "")
        if url:
            expected_tags = expected_canonical_tags(row)
            expected_by_url[canonical_url(url)] = {
                "row": row.get("row"),
                "technique": row.get("technique"),
                "category": row.get("category"),
                "primary_position": row.get("primary_position"),
                "expected_tags": expected_tags,
                "strong_match_tags": {
                    normalize_tag_name(str(row.get("technique") or "")),
                    normalize_tag_name(str(row.get("category") or "")),
                    *[
                        normalize_tag_name(value)
                        for value in re.split(r"[,/]+", str(row.get("primary_position") or ""))
                    ],
                } - {""},
            }

    publication_sql = f"""
SELECT p.id, p.title, p.videourl, p.status, p.primary_detected_class,
       COALESCE(COUNT(DISTINCT a.id), 0) AS annotations,
       COALESCE(jsonb_array_length(p.combat_story), 0) AS story_blocks,
       COALESCE(string_agg(DISTINCT t.name, ',' ORDER BY t.name), '') AS publication_tags
FROM publication p
LEFT JOIN annotation a ON a.publicationid = p.id
LEFT JOIN publicationtag pt ON pt.publicationid = p.id
LEFT JOIN tag t ON t.id = pt.tagid
WHERE p.dataset_batch_id = {sql_literal(args.batch_id)}
GROUP BY p.id
ORDER BY p.id;
"""
    frame_sql = f"""
SELECT p.id AS publication_id,
       COALESCE(a.detectedclass, '') AS detected_class,
       COALESCE(a.suggestedtags::text, '') AS suggested_tags,
       COUNT(*) AS frame_count
FROM publication p
LEFT JOIN annotation a ON a.publicationid = p.id
WHERE p.dataset_batch_id = {sql_literal(args.batch_id)}
GROUP BY p.id, a.detectedclass, a.suggestedtags
ORDER BY p.id, frame_count DESC;
"""
    publications = parse_psql_table(psql_query(args, publication_sql))
    frame_rows = parse_psql_table(psql_query(args, frame_sql))
    poc_by_pub: dict[int, Counter[str]] = defaultdict(Counter)
    for row in frame_rows:
        publication_id = int(row["publication_id"])
        count = int(row.get("frame_count") or 0)
        detected = normalize_tag_name(row.get("detected_class") or "")
        if detected:
            poc_by_pub[publication_id][detected] += count
        suggested_raw = row.get("suggested_tags") or ""
        for tag in extract_suggested_tag_names(suggested_raw):
            poc_by_pub[publication_id][tag] += count

    ledger_rows = []
    for row in publications:
        publication_id = int(row["id"])
        expected = expected_by_url.get(canonical_url(row.get("videourl"))) or {}
        expected_tags = set(expected.get("expected_tags") or [])
        strong_tags = set(expected.get("strong_match_tags") or [])
        publication_tags = {tag for tag in (row.get("publication_tags") or "").split(",") if tag}
        poc_counter = poc_by_pub.get(publication_id, Counter())
        poc_tags = set(poc_counter)
        overlap = sorted(expected_tags & poc_tags)
        strong_overlap = sorted(strong_tags & poc_tags)
        missing_publication_tags = sorted(expected_tags - publication_tags)
        extra_publication_tags = sorted(publication_tags - expected_tags)
        annotations = int(row.get("annotations") or 0)
        story_blocks = int(row.get("story_blocks") or 0)

        match_level = "not_analyzed"
        if row.get("status") == "COMPLETED":
            if expected_tags and expected_tags <= poc_tags:
                match_level = "full_match"
            elif strong_overlap or overlap:
                match_level = "partial_match"
            else:
                match_level = "mismatch"

        action = "leave_poc_result"
        correction_reasons = []
        if row.get("status") != "COMPLETED":
            action = "pending_analysis"
        elif annotations <= 0:
            action = "correct_to_json_failsafe"
            correction_reasons.append("no_annotations")
        elif story_blocks <= 0:
            action = "correct_to_json_failsafe"
            correction_reasons.append("no_story_blocks")
        elif match_level == "mismatch":
            action = "correct_to_json_failsafe"
            correction_reasons.append("poc_mismatch")
        elif missing_publication_tags or extra_publication_tags:
            action = "correct_publication_tags_only"
            correction_reasons.append("publication_tags_drifted")

        ledger_rows.append({
            "publication_id": publication_id,
            "row": expected.get("row"),
            "title": row.get("title"),
            "status": row.get("status"),
            "technique": expected.get("technique"),
            "category": expected.get("category"),
            "primary_position": expected.get("primary_position"),
            "primary_detected_class": row.get("primary_detected_class"),
            "annotations": annotations,
            "story_blocks": story_blocks,
            "expected_tags": sorted(expected_tags),
            "strong_match_tags": sorted(strong_tags),
            "publication_tags_before": sorted(publication_tags),
            "poc_detected_tags": [tag for tag, _ in poc_counter.most_common(args.max_poc_tags)],
            "poc_overlap_expected": overlap,
            "poc_overlap_strong": strong_overlap,
            "match_level": match_level,
            "action": action,
            "correction_reasons": correction_reasons,
            "publication_tags_missing_expected": missing_publication_tags,
            "publication_tags_extra": extra_publication_tags,
        })

    corrected_rows = [
        row for row in ledger_rows
        if row["action"] in {"correct_to_json_failsafe", "correct_publication_tags_only"}
    ]
    if args.repair:
        repair_canonical_tags(args, corrected_rows)
        for row in ledger_rows:
            if row in corrected_rows:
                row["corrected"] = True
                row["publication_tags_after"] = row["expected_tags"]
            else:
                row["corrected"] = False

    payload = {
        "batch_id": args.batch_id,
        "policy": {
            "full_or_partial_match": "leave_poc_result",
            "mismatch_or_invalid_analysis": "correct_to_json_failsafe",
            "publication_tag_source": "review_json_seed",
        },
        "summary": {
            "total": len(ledger_rows),
            "completed": sum(1 for row in ledger_rows if row["status"] == "COMPLETED"),
            "full_match": sum(1 for row in ledger_rows if row["match_level"] == "full_match"),
            "partial_match": sum(1 for row in ledger_rows if row["match_level"] == "partial_match"),
            "mismatch": sum(1 for row in ledger_rows if row["match_level"] == "mismatch"),
            "not_analyzed": sum(1 for row in ledger_rows if row["match_level"] == "not_analyzed"),
            "corrections_needed": len(corrected_rows),
            "repaired": bool(args.repair),
        },
        "publications": ledger_rows,
    }
    if args.output:
        write_json(args.output, payload)
    if args.csv:
        write_analysis_csv(args.csv, ledger_rows)
    print(json.dumps(payload["summary"], indent=2))
    if args.output:
        print(f"Analysis audit JSON: {args.output}")
    if args.csv:
        print(f"Analysis audit CSV : {args.csv}")
    return 0 if payload["summary"]["mismatch"] == 0 and payload["summary"]["corrections_needed"] == 0 else 2


def extract_suggested_tag_names(raw: str) -> list[str]:
    if not raw:
        return []
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(payload, list):
        return []
    tags = []
    for item in payload:
        if isinstance(item, dict):
            tag = normalize_tag_name(str(item.get("tag") or ""))
            if tag:
                tags.append(tag)
    return tags


def repair_canonical_tags(args: argparse.Namespace, report_rows: list[dict[str, Any]]) -> None:
    statements = ["BEGIN;"]
    for row in report_rows:
        publication_id = int(row["publication_id"])
        expected_tags = row.get("expected_tags") or []
        for tag in expected_tags:
            statements.append(f"INSERT INTO tag(name) VALUES ({sql_literal(tag)}) ON CONFLICT (name) DO NOTHING;")
        statements.append(f"DELETE FROM publicationtag WHERE publicationid = {publication_id};")
        for tag in expected_tags:
            statements.append(
                "INSERT INTO publicationtag(publicationid, tagid) "
                f"SELECT {publication_id}, id FROM tag WHERE name = {sql_literal(tag)} "
                "ON CONFLICT DO NOTHING;"
            )
    statements.append("COMMIT;")
    psql_exec(args, "\n".join(statements))


def rerun_after_repair(args: argparse.Namespace) -> list[dict[str, Any]]:
    next_args = argparse.Namespace(**vars(args))
    next_args.repair = False
    next_args.output = None
    next_args.csv = None
    review = load_json(args.review)
    expected_by_url = {
        canonical_url(str(row.get("url") or "")): {
            "row": row.get("row"),
            "technique": row.get("technique"),
            "expected_tags": expected_canonical_tags(row),
        }
        for row in review.get("videos") or []
    }
    sql = f"""
SELECT p.id, p.title, p.videourl, p.status, p.primary_detected_class,
       COALESCE(COUNT(DISTINCT a.id), 0) AS annotations,
       COALESCE(jsonb_array_length(p.combat_story), 0) AS story_blocks,
       COALESCE(string_agg(DISTINCT t.name, ',' ORDER BY t.name), '') AS tags
FROM publication p
LEFT JOIN annotation a ON a.publicationid = p.id
LEFT JOIN publicationtag pt ON pt.publicationid = p.id
LEFT JOIN tag t ON t.id = pt.tagid
WHERE p.dataset_batch_id = {sql_literal(args.batch_id)}
GROUP BY p.id
ORDER BY p.id;
"""
    report_rows = []
    for row in parse_psql_table(psql_query(args, sql)):
        expected = expected_by_url.get(canonical_url(row.get("videourl"))) or {}
        expected_tags = set(expected.get("expected_tags") or [])
        actual_tags = {tag for tag in (row.get("tags") or "").split(",") if tag}
        missing = sorted(expected_tags - actual_tags)
        extra = sorted(actual_tags - expected_tags)
        annotations = int(row.get("annotations") or 0)
        story_blocks = int(row.get("story_blocks") or 0)
        reasons = []
        if row.get("status") == "COMPLETED" and annotations <= 0:
            reasons.append("no_annotations")
        if row.get("status") == "COMPLETED" and story_blocks <= 0:
            reasons.append("no_story_blocks")
        if missing:
            reasons.append("missing_expected_tags")
        if extra:
            reasons.append("extra_tags")
        report_rows.append({
            "publication_id": int(row["id"]),
            "row": expected.get("row"),
            "title": row.get("title"),
            "status": row.get("status"),
            "technique": expected.get("technique"),
            "primary_detected_class": row.get("primary_detected_class"),
            "annotations": annotations,
            "story_blocks": story_blocks,
            "expected_tags": sorted(expected_tags),
            "actual_tags": sorted(actual_tags),
            "missing_expected_tags": missing,
            "extra_tags": extra,
            "verdict": "needs_review" if reasons else "ok",
            "reasons": reasons,
        })
    return report_rows


def write_audit_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "publication_id", "row", "title", "status", "technique",
        "primary_detected_class", "annotations", "story_blocks",
        "expected_tags", "actual_tags", "missing_expected_tags",
        "extra_tags", "verdict", "reasons",
    ]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: normalize_csv_value(row.get(field)) for field in fields})


def write_analysis_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "publication_id", "row", "title", "status", "technique", "category",
        "primary_position", "primary_detected_class", "annotations",
        "story_blocks", "expected_tags", "strong_match_tags",
        "publication_tags_before", "poc_detected_tags", "poc_overlap_expected",
        "poc_overlap_strong", "match_level", "action", "correction_reasons",
        "publication_tags_missing_expected", "publication_tags_extra",
        "corrected", "publication_tags_after",
    ]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: normalize_csv_value(row.get(field)) for field in fields})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    targets_cmd = sub.add_parser("targets", help="Print the target technique coverage.")
    targets_cmd.add_argument("--targets", type=Path, default=DEFAULT_TARGETS)
    targets_cmd.set_defaults(func=print_targets)

    validate_cmd = sub.add_parser("validate", help="Validate a curated candidate JSON file.")
    validate_cmd.add_argument("--targets", type=Path, default=DEFAULT_TARGETS)
    validate_cmd.add_argument("--candidates", type=Path, required=True)
    validate_cmd.add_argument("--tree-source", type=Path, default=DEFAULT_TREE_SOURCE,
                              help="Optional BJJ tree JSON used to attach canonical tree IDs.")
    validate_cmd.add_argument("--output", type=Path, default=Path("artifacts/dataset/review.json"))
    validate_cmd.add_argument("--csv", type=Path)
    validate_cmd.add_argument("--max-duration", type=int, default=180)
    validate_cmd.add_argument("--timeout", type=int, default=45)
    validate_cmd.add_argument("--backend-url", help="Optional backend URL used to detect already published videos.")
    validate_cmd.add_argument("--backend-page-size", type=int, default=100)
    validate_cmd.add_argument("--title-threshold", type=float, default=0.88,
                              help="Similarity threshold for possible duplicate titles.")
    validate_cmd.add_argument("--no-metadata", action="store_true", help="Skip yt-dlp metadata checks.")
    validate_cmd.set_defaults(func=validate_candidates)

    export_cmd = sub.add_parser("export-csv", help="Export a review JSON to CSV for manual approval.")
    export_cmd.add_argument("--review", type=Path, required=True)
    export_cmd.add_argument("--output", type=Path, required=True)
    export_cmd.set_defaults(func=lambda args: export_csv(args.review, args.output) or 0)

    import_cmd = sub.add_parser("import-approved", help="Import approved review rows as canonical ADMIN publications.")
    import_cmd.add_argument("--review", type=Path, required=True)
    import_cmd.add_argument("--backend-url", default="http://localhost:8080")
    import_cmd.add_argument("--internal-secret", default=os.getenv("INTERNAL_SECRET", "dev-internal-secret-change-in-prod"))
    import_cmd.add_argument("--username", default="ADMIN")
    import_cmd.add_argument("--batch-id", required=True)
    import_cmd.add_argument("--output", type=Path)
    import_cmd.add_argument("--include-candidate-ok", action="store_true",
                            help="Import candidate_ok rows even when approved=false.")
    import_cmd.add_argument("--include-with-reasons", action="store_true",
                            help="Import rows that still have review reasons.")
    import_cmd.set_defaults(func=import_approved)

    discover_cmd = sub.add_parser("discover", help="Discover candidate videos from the BJJ tree with yt-dlp search.")
    discover_cmd.add_argument("--tree-source", type=Path, default=DEFAULT_TREE_SOURCE)
    discover_cmd.add_argument("--output", type=Path, required=True)
    discover_cmd.add_argument("--batch-id", default="canon-tree-v0_6-discovery")
    discover_cmd.add_argument("--max-results-per-node", type=int, default=3)
    discover_cmd.add_argument("--timeout", type=int, default=60)
    discover_cmd.add_argument("--language", default="en")
    discover_cmd.add_argument("--node-types",
                              default="submission,escape,pass,sweep,takedown,back_take,transition,guard,control,position,concept,guard_pull")
    discover_cmd.set_defaults(func=discover_candidates)

    audit_cmd = sub.add_parser("audit-tags", help="Audit canonical publication tags against a review JSON.")
    audit_cmd.add_argument("--review", type=Path, required=True)
    audit_cmd.add_argument("--batch-id", required=True)
    audit_cmd.add_argument("--output", type=Path)
    audit_cmd.add_argument("--csv", type=Path)
    audit_cmd.add_argument("--repair", action="store_true",
                           help="Replace publication tags with canonical tags from the review file.")
    audit_cmd.add_argument("--psql-container", default=DEFAULT_PSQL_CONTAINER)
    audit_cmd.add_argument("--psql-user", default=DEFAULT_PSQL_USER)
    audit_cmd.add_argument("--psql-db", default=DEFAULT_PSQL_DB)
    audit_cmd.set_defaults(func=audit_tags)

    analysis_audit_cmd = sub.add_parser(
        "audit-analysis",
        help="Audit PoC analysis output against review JSON and record correction decisions.",
    )
    analysis_audit_cmd.add_argument("--review", type=Path, required=True)
    analysis_audit_cmd.add_argument("--batch-id", required=True)
    analysis_audit_cmd.add_argument("--output", type=Path)
    analysis_audit_cmd.add_argument("--csv", type=Path)
    analysis_audit_cmd.add_argument("--repair", action="store_true",
                                    help="Repair corrected rows to JSON seed tags and record it in the ledger.")
    analysis_audit_cmd.add_argument("--max-poc-tags", type=int, default=10)
    analysis_audit_cmd.add_argument("--psql-container", default=DEFAULT_PSQL_CONTAINER)
    analysis_audit_cmd.add_argument("--psql-user", default=DEFAULT_PSQL_USER)
    analysis_audit_cmd.add_argument("--psql-db", default=DEFAULT_PSQL_DB)
    analysis_audit_cmd.set_defaults(func=audit_analysis)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
