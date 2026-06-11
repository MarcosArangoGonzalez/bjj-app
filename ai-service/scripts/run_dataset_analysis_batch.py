#!/usr/bin/env python3
"""Run canonical dataset video analysis with resumable checkpoints."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


TERMINAL_STATUSES = {"COMPLETED", "ERROR"}
PUBLICATION_TERMINAL_TO_CHECKPOINT = {
    "COMPLETED": "completed",
    "ERROR": "failed",
}


def env_value(name: str) -> str | None:
    value = os.getenv(name)
    if value:
        return value
    env_path = Path(".env")
    if not env_path.exists():
        return None
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, raw_value = stripped.split("=", 1)
        if key.strip() == name:
            return raw_value.strip().strip("'\"")
    return None


def default_internal_secret() -> str:
    return (
        env_value("AI_INTERNAL_SECRET")
        or env_value("INTERNAL_SECRET")
        or "dev-internal-secret-change-in-prod"
    )


def log(args: argparse.Namespace, message: str, *, always: bool = False) -> None:
    if not always and not args.verbose:
        return
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{now}] {message}", flush=True)


def state_log(args: argparse.Namespace, event: str, payload: dict[str, Any]) -> None:
    state_log_path = getattr(args, "state_log", "")
    if not state_log_path:
        return
    path = Path(state_log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "batchId": getattr(args, "batch_id", ""),
        "event": event,
        **payload,
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")


def request_json(
    method: str,
    base_url: str,
    path: str,
    secret: str | None = None,
    body: dict[str, Any] | None = None,
    *,
    retries: int = 4,
    retry_sleep_seconds: float = 2.0,
) -> Any:
    data = None
    headers = {"Accept": "application/json"}
    if secret:
        headers["X-Internal-Secret"] = secret
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = Request(f"{base_url.rstrip('/')}{path}", data=data, headers=headers, method=method)
    for attempt in range(1, retries + 1):
        try:
            with urlopen(req, timeout=60) as response:
                raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else None
        except HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            if exc.code < 500 or attempt == retries:
                raise RuntimeError(f"HTTP {exc.code}: {raw}") from exc
        except (ConnectionResetError, TimeoutError, URLError, OSError) as exc:
            if attempt == retries:
                raise RuntimeError(f"{type(exc).__name__}: {exc}") from exc
        time.sleep(retry_sleep_seconds * attempt)
    raise RuntimeError(f"request failed after {retries} attempts: {method} {path}")


class BatchLock:
    def __init__(self, args: argparse.Namespace):
        lock_dir = Path(args.lock_dir)
        lock_dir.mkdir(parents=True, exist_ok=True)
        safe_batch = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in args.batch_id)
        self.path = lock_dir / f"dataset-{safe_batch}.lock"
        self.handle = None

    def __enter__(self) -> "BatchLock":
        self.handle = self.path.open("w", encoding="utf-8")
        try:
            fcntl.flock(self.handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError(f"another runner is already active for this batch: {self.path}") from None
        self.handle.write(f"pid={os.getpid()}\nstarted_at={datetime.now().isoformat()}\n")
        self.handle.flush()
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        if self.handle is None:
            return
        fcntl.flock(self.handle.fileno(), fcntl.LOCK_UN)
        self.handle.close()


def list_checkpoints(args: argparse.Namespace) -> list[dict[str, Any]]:
    rows = request_json(
        "GET",
        args.backend_url,
        f"/api/v1/internal/dataset-checkpoints?batchId={args.batch_id}",
        args.internal_secret,
    )
    state_log(args, "checkpoint_snapshot", {
        "count": len(rows),
        "status": dict(Counter(row.get("status") for row in rows)),
        "rows": rows,
    })
    return rows


def update_checkpoint(args: argparse.Namespace, publication_id: int, status: str, attempts: int, error: str = "", payload: dict[str, Any] | None = None) -> None:
    body = {
        "batchId": args.batch_id,
        "publicationId": publication_id,
        "status": status,
        "attempts": attempts,
        "lastError": error,
        "checkpointPayload": payload or {},
    }
    response = request_json(
        "PUT",
        args.backend_url,
        "/api/v1/internal/dataset-checkpoints",
        args.internal_secret,
        body,
    )
    state_log(args, "checkpoint_update", {
        "publicationId": publication_id,
        "request": body,
        "response": response,
    })


def print_status(args: argparse.Namespace) -> int:
    reconcile_completed(args)
    rows = list_checkpoints(args)
    counts = Counter(row.get("status") for row in rows)
    print(json.dumps({"batch_id": args.batch_id, "total": len(rows), "status": counts}, indent=2), flush=True)
    state_log(args, "status_command", {
        "total": len(rows),
        "status": dict(counts),
        "rows": rows,
    })
    for row in rows:
        if row.get("status") in {"failed", "needs_review"}:
            print(f"{row['publicationId']}\t{row['status']}\t{row.get('treeId', '')}\t{row.get('lastError', '')[:160]}", flush=True)
    return 0


def get_publication_status(args: argparse.Namespace, publication_id: int) -> dict[str, Any]:
    status = request_json(
        "GET",
        args.backend_url,
        f"/api/v1/internal/dataset-checkpoints/{publication_id}/status",
        args.internal_secret,
    )
    state_log(args, "publication_status", {
        "publicationId": publication_id,
        "response": status,
    })
    return status


def poll_publication(args: argparse.Namespace, publication_id: int) -> dict[str, Any]:
    deadline = time.monotonic() + args.timeout_minutes * 60
    poll_count = 0
    while True:
        status = get_publication_status(args, publication_id)
        poll_count += 1
        log(args, f"publication={publication_id} poll={poll_count} backend_status={status.get('status')}", always=args.verbose)
        if status.get("status") in TERMINAL_STATUSES:
            return status
        if time.monotonic() >= deadline:
            raise TimeoutError(f"publication {publication_id} did not finish within {args.timeout_minutes} minutes")
        time.sleep(args.poll_seconds)


def reconcile_completed(args: argparse.Namespace) -> None:
    reconciled = Counter()
    for row in list_checkpoints(args):
        if row.get("status") in {"completed", "skipped", "needs_review"}:
            continue
        publication_id = int(row["publicationId"])
        try:
            status = get_publication_status(args, publication_id)
        except Exception:
            continue
        publication_status = status.get("status")
        checkpoint_status = PUBLICATION_TERMINAL_TO_CHECKPOINT.get(publication_status)
        if checkpoint_status:
            update_checkpoint(
                args,
                publication_id,
                checkpoint_status,
                int(row.get("attempts") or 0),
                error="" if checkpoint_status == "completed" else f"publication_status_{publication_status}",
                payload={"phase": "reconciled", "publicationStatus": status},
            )
            reconciled[checkpoint_status] += 1
    if reconciled:
        log(args, f"reconciled checkpoints: {dict(reconciled)}", always=True)


def should_process(row: dict[str, Any], args: argparse.Namespace) -> bool:
    status = row.get("status")
    attempts = int(row.get("attempts") or 0)
    if args.failed_only:
        return status == "failed" and (attempts < args.max_attempts or args.force)
    if status in {"completed", "skipped", "needs_review"} and not args.force:
        return False
    if status == "running" and not args.force_running and not args.force:
        return False
    if status == "failed" and not args.retry_failed and not args.force:
        return False
    if attempts >= args.max_attempts and not args.force:
        return False
    return status in {"queued", "failed", "running"} or args.force


def run_batch(args: argparse.Namespace) -> int:
    if args.concurrency != 1:
        log(args, "concurrency > 1 is intentionally not enabled for the first PoC dataset runner; using sequential execution.", always=True)

    reconcile_completed(args)
    all_rows = list_checkpoints(args)
    initial_counts = Counter(row.get("status") for row in all_rows)
    rows = [row for row in all_rows if should_process(row, args)]
    if args.limit:
        rows = rows[: args.limit]
    state_log(args, "run_selection", {
        "initialStatus": dict(initial_counts),
        "limit": args.limit,
        "selectedCount": len(rows),
        "selectedPublicationIds": [row.get("publicationId") for row in rows],
        "allRows": all_rows,
    })

    log(
        args,
        f"batch={args.batch_id} selected={len(rows)} limit={args.limit} initial_status={dict(initial_counts)}",
        always=True,
    )
    if not rows:
        log(args, "nothing to process", always=True)
        return 0

    completed = failed = skipped = 0
    total_selected = len(rows)
    for index, row in enumerate(rows, start=1):
        publication_id = int(row["publicationId"])
        attempts = int(row.get("attempts") or 0) + 1
        tree_id = row.get("treeId") or ""
        log(
            args,
            f"[{index}/{total_selected}] start publication={publication_id} tree_id={tree_id} previous_status={row.get('status')} attempt={attempts}",
            always=True,
        )
        try:
            update_checkpoint(args, publication_id, "running", attempts, payload={"phase": "start_analysis"})
            log(args, f"publication={publication_id} checkpoint set to running", always=True)
            dispatch_result = request_json(
                "POST",
                args.backend_url,
                f"/api/v1/internal/dataset-checkpoints/{publication_id}/start-analysis",
                args.internal_secret,
                {"autoTag": True, "biometricTracking": False},
            )
            state_log(args, "analysis_dispatch", {
                "publicationId": publication_id,
                "response": dispatch_result,
            })
            log(args, f"publication={publication_id} start-analysis response={dispatch_result}", always=True)
            if dispatch_result and dispatch_result.get("status") == "already_completed":
                update_checkpoint(args, publication_id, "completed", attempts, payload=dispatch_result)
                completed += 1
                log(args, f"publication={publication_id} reconciled as already_completed", always=True)
                continue
            if dispatch_result and dispatch_result.get("status") == "already_processing":
                log(args, f"publication={publication_id} already processing in backend; polling existing job", always=True)
            log(args, f"publication={publication_id} analysis dispatched/already running; polling every {args.poll_seconds}s", always=True)
            final_status = poll_publication(args, publication_id)
            if final_status.get("status") == "COMPLETED":
                update_checkpoint(args, publication_id, "completed", attempts, payload=final_status)
                completed += 1
                log(args, f"publication={publication_id} completed", always=True)
            else:
                update_checkpoint(args, publication_id, "failed", attempts, error="analysis_status_ERROR", payload=final_status)
                failed += 1
                log(args, f"publication={publication_id} failed with analysis_status_ERROR payload={final_status}", always=True)
        except Exception as exc:
            state_log(args, "publication_exception", {
                "publicationId": publication_id,
                "error": str(exc),
                "errorType": type(exc).__name__,
            })
            update_checkpoint(args, publication_id, "failed", attempts, error=str(exc), payload={"phase": "exception"})
            failed += 1
            log(args, f"publication={publication_id} failed exception={exc}", always=True)
        if args.cooldown_seconds > 0:
            log(args, f"cooldown {args.cooldown_seconds}s", always=True)
            time.sleep(args.cooldown_seconds)

    skipped = len(list_checkpoints(args)) - completed - failed
    summary = {"completed_this_run": completed, "failed_this_run": failed, "skipped_or_not_selected": skipped}
    state_log(args, "run_summary", summary)
    print(json.dumps(summary, indent=2), flush=True)
    return 0 if failed == 0 else 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend-url", default="http://localhost:8080")
    parser.add_argument("--internal-secret", default=default_internal_secret())
    parser.add_argument("--batch-id", required=True)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--timeout-minutes", type=int, default=8)
    parser.add_argument("--poll-seconds", type=int, default=5)
    parser.add_argument("--cooldown-seconds", type=int, default=10)
    parser.add_argument("--max-attempts", type=int, default=2)
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument("--failed-only", action="store_true", help="Only process checkpoints currently marked failed.")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--force-running", action="store_true", help="Allow processing checkpoints that are already marked running.")
    parser.add_argument("--lock-dir", default="artifacts/dataset/.locks")
    parser.add_argument("--no-lock", action="store_true", help="Disable per-batch lock; use only for manual recovery.")
    parser.add_argument("--state-log", default="", help="Append machine-readable JSONL status/events to this file.")
    parser.add_argument("--no-state-log", action="store_true", help="Disable the default JSONL state log.")
    parser.add_argument("--verbose", action="store_true", help="Print every poll response, not only high-level progress.")
    parser.add_argument("--status", action="store_true")
    args = parser.parse_args()
    if not args.state_log and not args.no_state_log:
        args.state_log = f"artifacts/dataset/logs/{args.batch_id}-state.jsonl"
    if args.state_log:
        state_log(args, "runner_started", {
            "pid": os.getpid(),
            "argv": sys.argv,
            "backendUrl": args.backend_url,
            "statusOnly": args.status,
        })

    if args.status:
        return print_status(args)
    if args.no_lock:
        return run_batch(args)
    try:
        with BatchLock(args):
            return run_batch(args)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr, flush=True)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
