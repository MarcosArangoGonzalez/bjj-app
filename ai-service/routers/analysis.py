"""
Video analysis router — Phase 5C implementation.

Architecture:
POST /api/v1/analyze-video → 202 Accepted → BackgroundTask:
  1. Download video (cv2.VideoCapture)
  2. YOLO pose detection (YOLOv11-pose → 17 keypoints)
  3. RF position classification (95.6% accuracy, 18 classes)
  4. Geometry calculations (6 joint angles)
  5. Detect YOLO/RF contradictions
  6. Vision fallback (Gemini 2.0 Flash) for Gi techniques + low confidence
  7. Fuse detections (Vision > RF > YOLO priority rules)
  8. RAG Agent feedback (LangChain + ChromaDB + Gemini)
  9. Webhook callback to Java with X-Webhook-Secret

Critical: Frame-level errors never crash the pipeline. LLM failure → feedback=None.
"""

import asyncio
import cv2
import httpx
import logging
import os
import re
from collections import Counter, deque
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks
from config import get_settings
from models.schemas import (
    AnalysisRequest,
    DetectedFrameDto,
    WebhookPayload,
)
from services.poc_parity_service import PocParityService
from services.spring_poc_client import SpringPocClient

logger = logging.getLogger(__name__)

# Shared secret read from environment (MUST match Java's project.ai-service.webhook-secret)
# Accept both names while the stack is being migrated; Docker currently injects WEBHOOK_SECRET.
_WEBHOOK_SECRET: str = (
    os.environ.get("WEBHOOK_SECRET")
    or os.environ.get("AI_WEBHOOK_SECRET")
    or "dev-secret-change-in-prod"
)

router = APIRouter()

# Shared storage root — must match the volume mount in docker-compose.yml
_LOCAL_STORAGE_DIR = Path(os.environ.get("LOCAL_STORAGE_DIR", "/app/videos"))


# ---------------------------------------------------------------------------
# Path Translator: video_url → OpenCV-compatible path/URL
# ---------------------------------------------------------------------------

def _resolve_video_source(video_url: str) -> str:
    """
    Translate a video_url value into a path or URL that cv2.VideoCapture can open.

    Cases:
    - local:<filename>  → /app/storage/videos/<filename>  (raises if missing)
    - youtube.com / youtu.be / tiktok.com → extract direct stream URL via yt-dlp
    - anything else     → pass through unchanged (http/https direct link)
    """
    # ── Local file ──
    if video_url.startswith("local:"):
        filename = video_url[len("local:"):]
        local_path = _LOCAL_STORAGE_DIR / filename
        if not local_path.exists():
            raise FileNotFoundError(
                f"Local video file not found: '{local_path}'. "
                f"Ensure the file was uploaded and the shared volume is mounted."
            )
        logger.info("[PathTranslator] Local file resolved: %s", local_path)
        return str(local_path)

    # ── YouTube / TikTok → extract real stream URL via yt-dlp ──
    if any(host in video_url for host in ("youtube.com", "youtu.be", "tiktok.com")):
        try:
            import yt_dlp  # lazy import — only needed for streaming sources
            ydl_opts = {
                "format": "best[ext=mp4]/best",
                "quiet": True,
                "no_warnings": True,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(video_url, download=False)
                stream_url = info.get("url") or info["formats"][-1]["url"]
            logger.info("[PathTranslator] yt-dlp resolved stream for: %s", video_url)
            return stream_url
        except Exception as exc:
            raise ValueError(f"yt-dlp failed to resolve '{video_url}': {exc}") from exc

    # ── Direct URL ── pass through
    logger.debug("[PathTranslator] Direct URL, no translation needed: %s", video_url)
    return video_url


# ---------------------------------------------------------------------------
# Combat story aggregator (FASE 4)
# ---------------------------------------------------------------------------

_NOISE_FRAMES = {"scramble", "technique_unknown", "standing"}
_STORY_HIERARCHY = {"SUBMISSION": 3, "TRANSITION": 2, "POSITION": 1}

# PDF-standard fallback descriptions keyed by (category, position_hint)
_PDF_DESCRIPTIONS: dict = {
    ("POSITION", "mount"):        "The top player has established mount, controlling the opponent's hips with knees pinching the torso.",
    ("POSITION", "side_control"): "The attacker has achieved side control. Chest vectors are perpendicular and the attacker is elevated.",
    ("POSITION", "closed_guard"): "The bottom player establishes guard by wrapping legs around the top player's torso, maintaining space and preventing a dominant position.",
    ("POSITION", "open_guard"):   "Guard position with legs extending to control distance and posture of the top player.",
    ("POSITION", "half_guard"):   "Half guard established. One leg trapped, actively working to complete the guard or initiate a sweep.",
    ("POSITION", "back"):         "Back control secured. Hooks are in and the attacker controls the opponent from behind.",
    ("POSITION", "turtle"):       "Defensive turtle position. The bottom player protects their neck while the top player looks for an entry.",
    ("POSITION", "5050_guard"):   "50/50 guard: both athletes have equal leg entanglement, setting up leg-lock exchanges.",
    ("SUBMISSION", "Armbar"):           "The attacker isolates and extends the opponent's arm. Hips are positioned above the shoulder; hyperextension pressure applied to the elbow joint. [Biomechanical: elbow angle 160-180°]",
    ("SUBMISSION", "Kimura"):           "Figure-four grip secured on the wrist. The attacker controls the elbow and rotates the shoulder into internal rotation. [Biomechanical: elbow <140°, wrist toward hip]",
    ("SUBMISSION", "Americana"):        "Bent-arm lock: wrist pushed toward the head while the elbow is levered upward. Classic from mount or side control. [Biomechanical: elbow <140°, lateral extension]",
    ("SUBMISSION", "Triangle Choke"):   "One leg across the neck and the opposite leg locked behind the knee, squeezing to apply vascular pressure. [Biomechanical: high guard, ankles locked]",
    ("SUBMISSION", "Rear Naked Choke"): "Arms wrapped at neck level from back control. Both wrists high and close, applying carotid pressure. [Biomechanical: wrists at neck, arms high]",
    ("SUBMISSION", "Guillotine"):       "Head-forward posture with clasped hands beneath the chin. Neck compression applied. [Biomechanical: head low, hands joined]",
    ("SUBMISSION", "Leg Lock"):         "Leg entanglement with wrist gripping near the ankle. Reclined torso applies rotational pressure. [Biomechanical: wrist–ankle proximity]",
    ("SUBMISSION", "Arm Triangle"):     "Head-and-arm choke: arm trapped inside the triangle with chest pressure sealing the choke. [Biomechanical: arms close, torso low]",
    ("TRANSITION", "Guard Pass to Mount"):         "Smooth guard pass completed into mount. The bottom player's guard was broken and the top player advanced to mount position.",
    ("TRANSITION", "Guard Pass to Side Control"):  "Guard pass completed to side control. Hip pressure and shoulder control secured the transition.",
    ("TRANSITION", "Sweep / Reversal"):            "Sweep executed. The bottom player used hip elevation and active legs to reverse the top position.",
    ("TRANSITION", "Back Take"):                   "Back take from side control. The attacker used a turn-over to gain back control.",
    ("TRANSITION", "Takedown"):                    "Takedown completed. The attacker achieved ground dominance from standing.",
}


def _story_description(category: str, technique: str, frame_feedback: Optional[str], visuals: list) -> str:
    """
    Return a PDF-standard description for a combat story block.
    Priority: frame_feedback (RAG/heuristic) → PDF lookup → generic fallback.
    """
    if frame_feedback and len(frame_feedback) > 20:
        return frame_feedback
    # Lookup by exact technique name
    lookup = _PDF_DESCRIPTIONS.get((category, technique))
    if lookup:
        return lookup
    # Lookup by position hint (technique may be a position_base string)
    for hint in ["mount", "side_control", "closed_guard", "open_guard", "half_guard", "back", "turtle", "5050"]:
        if hint in technique.lower():
            lookup = _PDF_DESCRIPTIONS.get((category, hint))
            if lookup:
                return lookup
    vis_str = ", ".join(visuals) if visuals else ""
    vis_clause = f" [Visuals: {vis_str}]" if vis_str else ""
    clean = technique.replace("_", " ").title()
    return f"{clean} detected.{vis_clause}"


class CombatStoryAggregator:
    @staticmethod
    def _categorize(label: str) -> str:
        lbl = label.lower()
        if any(x in lbl for x in ["armbar", "kimura", "triangle", "rnc", "choke", "americana",
                                   "guillotine", "lock", "omoplata", "kneebar", "hook"]):
            return "SUBMISSION"
        if any(x in lbl for x in ["pass", "sweep", "reversal", "escape", "takedown"]):
            return "TRANSITION"
        return "POSITION"

    @staticmethod
    def _get_status(category: str) -> str:
        if category == "SUBMISSION":
            return "Attempted"
        if category == "TRANSITION":
            return "Completed"
        return "Secured"

    @classmethod
    def aggregate(cls, frames: list, fps: float) -> list:
        if not frames:
            return []

        # 1. Group frames into 3-second windows
        WINDOW_SIZE = 3.0
        windows: list = []
        current_window: list = []
        window_start = frames[0].timestamp_seconds

        for f in frames:
            if f.timestamp_seconds - window_start >= WINDOW_SIZE:
                windows.append(current_window)
                current_window = [f]
                window_start = f.timestamp_seconds
            else:
                current_window.append(f)
        if current_window:
            windows.append(current_window)

        blocks_raw = []
        for w in windows:
            if not w:
                continue

            # Priority rule 1: if ANY frame in the window has SUBMISSION with conf > 0.6,
            # the whole window is awarded to the highest-confidence submission frame.
            submission_candidates = [
                f for f in w
                if cls._categorize(f.detected_class) == "SUBMISSION" and f.confidence > 0.6
            ]
            if submission_candidates:
                best_frame = max(submission_candidates, key=lambda f: f.confidence)
            else:
                # Standard priority: SUBMISSION(3000+) > TRANSITION(2000+) > POSITION(1000+) > noise(0)
                best_frame = None
                best_score = -1
                for f in w:
                    if f.detected_class in _NOISE_FRAMES:
                        score = 0.0
                    else:
                        cat = cls._categorize(f.detected_class)
                        score = _STORY_HIERARCHY.get(cat, 0) * 1000 + f.confidence
                    if score > best_score:
                        best_score = score
                        best_frame = f

            if best_frame:
                blocks_raw.append({
                    "frame": best_frame,
                    "start": w[0].timestamp_seconds,
                    "end": w[-1].timestamp_seconds,
                })

        # 2. Merge adjacent windows with the same label; skip all-noise windows
        blocks = []
        for raw in blocks_raw:
            f = raw["frame"]
            lbl = f.detected_class

            # Noise windows are discarded entirely — they must never be primary_detected_class
            if lbl in _NOISE_FRAMES:
                continue

            cat = cls._categorize(lbl)
            if not blocks:
                blocks.append({
                    "category": cat,
                    "technique": lbl,
                    "label": lbl,
                    "status": cls._get_status(cat),
                    "description": _story_description(cat, lbl, f.feedback, f.visuals),
                    "visuals": f.visuals,
                    "confidence": int(f.confidence * 100),
                    "start_timestamp": round(raw["start"], 1),
                    "end_cursor": raw["end"],
                })
            elif blocks[-1]["label"] == lbl:
                # Extend existing block
                blocks[-1]["end_cursor"] = raw["end"]
                blocks[-1]["confidence"] = max(blocks[-1]["confidence"], int(f.confidence * 100))
                if not blocks[-1]["description"] and f.feedback:
                    blocks[-1]["description"] = f.feedback
                if f.visuals and not blocks[-1]["visuals"]:
                    blocks[-1]["visuals"] = f.visuals
            else:
                blocks.append({
                    "category": cat,
                    "technique": lbl,
                    "label": lbl,
                    "status": cls._get_status(cat),
                    "description": _story_description(cat, lbl, f.feedback, f.visuals),
                    "visuals": f.visuals,
                    "confidence": int(f.confidence * 100),
                    "start_timestamp": round(raw["start"], 1),
                    "end_cursor": raw["end"],
                })

        # 3. Final cleanup: compute duration, remove internal cursor
        for b in blocks:
            b["duration"] = round(b.pop("end_cursor") - b["start_timestamp"], 2)
            if b["duration"] < 0.1:
                b["duration"] = 1.0

        return blocks


_aggregate_combat_story = CombatStoryAggregator.aggregate


def _normalize_story_category(raw_category: str | None) -> str:
    value = str(raw_category or "").strip().upper().replace(" ", "_")
    if value in {"SUBMISSION", "SWEEP", "CHOKE", "JOINT_LOCK"}:
        return "SUBMISSION" if value != "SWEEP" else "TRANSITION"
    if value in {"PASS", "TRANSITION", "TAKEDOWN", "REVERSAL"}:
        return "TRANSITION"
    return "POSITION"


def _canonicalize_story_label(label: str | None) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "_", str(label or "").strip().lower()).strip("_")
    aliases = {
        "triangle_choke": "triangle",
        "triangle": "triangle",
        "rear_naked_choke": "rear_naked_choke",
        "back_control": "back",
        "guard": "closed_guard",
        "closed_guard": "closed_guard",
        "open_guard": "open_guard",
        "half_guard": "half_guard",
        "side_control": "side_control",
        "guillotine_choke": "guillotine",
        "takedown_entry": "takedown",
        "takedown_attempt": "takedown",
        "double_leg_takedown": "takedown",
        "single_leg_takedown": "takedown",
        "guard_pass_to_side_control": "guard_pass",
        "guard_pass_to_mount": "guard_pass",
    }
    return aliases.get(normalized, normalized)


def _default_story_status(category: str, confidence: float) -> str:
    if category == "SUBMISSION":
        return "Secured" if confidence >= 0.85 else "Attempted"
    if category == "TRANSITION":
        return "Completed"
    return "Secured"


def _parse_spring_tag(tag: Dict) -> Dict | None:
    raw_name = str(tag.get("tagName", "")).strip()
    if not raw_name:
        return None

    match = re.match(
        r"^(?P<category>[A-Z_ ]+):\s*(?P<label>.+?)(?:\s+\((?P<status>[^)]+)\))?(?::\s*(?P<body>.*))?$",
        raw_name,
    )
    if not match:
        return None

    category = _normalize_story_category(match.group("category"))
    label = (match.group("label") or "").strip()
    body = (match.group("body") or "").strip()
    visuals: List[str] = []
    visuals_match = re.search(r"\[Visuals:\s*(.*?)\]\s*$", body)
    if visuals_match:
        visuals = [item.strip() for item in visuals_match.group(1).split(",") if item.strip()]
        body = body[:visuals_match.start()].strip()

    confidence = int(round(float(tag.get("confidence", 0.0) or 0.0) * 100))
    timestamp = round(float(tag.get("timestampSeconds", 0.0) or 0.0), 1)
    technique = _canonicalize_story_label(label)

    return {
        "category": category,
        "technique": technique,
        "label": label,
        "status": (match.group("status") or _default_story_status(category, confidence / 100.0)).strip(),
        "description": body,
        "visuals": visuals,
        "confidence": confidence,
        "start_timestamp": timestamp,
        "duration": 1.0,
    }


def _spring_tag_to_frame(tag: Dict, auto_tag: bool, frame_index: int) -> DetectedFrameDto | None:
    block = _parse_spring_tag(tag)
    if block is None:
        return None
    confidence = float(tag.get("confidence", 0.0) or 0.0)
    detected_class = str(block["technique"] or "scramble")
    return DetectedFrameDto(
        frame_index=frame_index,
        timestamp_seconds=float(tag.get("timestampSeconds", 0.0) or 0.0),
        detected_class=detected_class,
        confidence=confidence,
        joint_angles=None,
        feedback=str(block.get("description") or ""),
        visuals=block.get("visuals") or [],
        suggested_tags=PocParityService._suggested_tags(auto_tag, detected_class, confidence),
        player_role=PocParityService._infer_player_role(detected_class),
    )


def _compute_primary_class(combat_story: list) -> str:
    """
    Return the highest-hierarchy technique from the aggregated combat story.

    Priority: SUBMISSION (3) > TRANSITION (2) > POSITION (1).
    Within the same category, the block with the highest confidence wins.
    Falls back to 'Scramble' if the story is empty.
    """
    if not combat_story:
        return "Scramble"
    best = max(
        combat_story,
        key=lambda b: _STORY_HIERARCHY.get(b.get("category", "POSITION"), 0) * 1000
                      + b.get("confidence", 0),
    )
    return best.get("technique") or best.get("label") or "Scramble"


def _geo_first_classify(
    geometry_result: list,
    rf_result: Optional[Dict],
    transition_label: Optional[str],
) -> tuple:
    """
    Geometry-first deterministic classifier (PoC logic ported).

    Priority ladder (first match wins):
    1. Geometry submission  ≥ 0.70  → absolute truth, overrides RF + Gemini
    2. Geometry sweep       ≥ 0.65  → detected from guard elevation
    3. Position transition          → sequence-level event from geometry_service
    4. RF position base             → fallback when no technique signal
    5. scramble                     → true last resort (no signal anywhere)

    Returns (final_class, confidence, source_label).
    """
    # 1. Geometry submission (winner-takes-all)
    if geometry_result:
        for geo in geometry_result:
            if geo.get("type") == "submission" and geo.get("confidence", 0.0) >= 0.70:
                logger.debug(
                    "geo_first: submission '%s' (%.2f) → absolute truth",
                    geo["name"], geo["confidence"],
                )
                return geo["name"], geo["confidence"], "geometry_submission"

    # 2. Geometry sweep (guard positions only — already filtered by detect_geometric_submissions)
    if geometry_result:
        for geo in geometry_result:
            if geo.get("type") == "sweep" and geo.get("confidence", 0.0) >= 0.65:
                logger.debug(
                    "geo_first: sweep '%s' (%.2f)", geo["name"], geo["confidence"]
                )
                return geo["name"], geo["confidence"], "geometry_sweep"

    # 3. Sequence transition (detected from position history, high confidence by definition)
    if transition_label:
        return transition_label, 0.85, "position_transition"

    # 4. RF position label (base truth when no technique signal)
    if rf_result:
        pos = rf_result.get("position_base") or rf_result.get("position", "scramble")
        conf = rf_result.get("confidence", 0.0)
        return pos, conf, "random_forest"

    return "scramble", 0.0, "no_signal"


def _generate_visuals(joint_angles_dict: Optional[dict], geometry_result: list) -> List[str]:
    """
    Produce human-readable biomechanical milestone cues from joint angles and geometry.

    Sources (priority order):
    1. detect_geometric_submissions() reasoning strings (already validated heuristics)
    2. Angle-threshold milestones mapped to PDF standard descriptions
    """
    visuals: List[str] = []

    # 1. Geometry-detected technique cues (up to 2)
    if geometry_result:
        for r in geometry_result[:2]:
            if r.get("reasoning"):
                visuals.append(r["reasoning"])

    # 2. Joint angle milestones
    if joint_angles_dict:
        le = joint_angles_dict.get("left_elbow_angle")
        re = joint_angles_dict.get("right_elbow_angle")
        lk = joint_angles_dict.get("left_knee_angle")
        rk = joint_angles_dict.get("right_knee_angle")
        hs = joint_angles_dict.get("hip_spine_angle")
        st = joint_angles_dict.get("spine_tilt_angle")

        elbow_vals = [e for e in (le, re) if e is not None]
        knee_vals  = [k for k in (lk, rk) if k is not None]

        # Armbar indicator: arm hyperextended past 160°
        if elbow_vals and max(elbow_vals) > 160:
            visuals.append(f"Brazo aislado y extendido ({max(elbow_vals):.0f}° — Hito Biomecánico)")

        # Kimura/bent-arm indicator: elbow tightly flexed under 90°
        if elbow_vals and min(elbow_vals) < 90:
            visuals.append(f"Codo flexionado ({min(elbow_vals):.0f}°)")

        # Triangle/guard compression: knee under 70°
        if knee_vals and min(knee_vals) < 70:
            visuals.append(f"Rodilla comprimida ({min(knee_vals):.0f}°)")

        # Hip open indicator
        if hs is not None and hs < 60:
            visuals.append(f"Cadera abierta ({hs:.0f}°)")

        # Spine tilt (takedown / scramble indicator)
        if st is not None and abs(st) > 45:
            visuals.append(f"Inclinación de columna ({abs(st):.0f}° del vertical)")

    # Deduplicate (preserve order), cap at 3 cues
    seen: set = set()
    unique: List[str] = []
    for v in visuals:
        if v not in seen:
            seen.add(v)
            unique.append(v)
        if len(unique) == 3:
            break
    return unique


# ---------------------------------------------------------------------------
# Webhook callback (from POC - proven implementation)
# ---------------------------------------------------------------------------

async def _send_webhook_callback(
    callback_url: str,
    publication_id: int,
    status: str,
    frames: List[DetectedFrameDto] | None = None,
    error_message: str | None = None,
    combat_story: List[Dict] | None = None,
    primary_detected_class: str | None = None,
) -> None:
    """
    POST analysis results to the Spring Boot webhook endpoint with X-Webhook-Secret header.

    Args:
        callback_url: Java backend webhook endpoint
        publication_id: Publication ID from Java
        status: "completed" | "error"
        frames: List of DetectedFrameDto objects (None for error status)
        error_message: Error description (None for success status)
    """
    payload = WebhookPayload(
        publication_id=publication_id,
        status=status,
        frames=frames,
        error_message=error_message,
        combat_story=combat_story,
        primary_detected_class=primary_detected_class,
    )

    headers = {"Content-Type": "application/json"}
    if _WEBHOOK_SECRET:
        headers["X-Webhook-Secret"] = _WEBHOOK_SECRET
    else:
        logger.warning("WEBHOOK_SECRET not set - webhook may be rejected by Java")

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                callback_url,
                json=payload.model_dump(mode="json"),
                headers=headers
            )
            response.raise_for_status()
        logger.info(
            "[webhook] Callback delivered to %s — HTTP %d (publication_id=%d, status=%s)",
            callback_url, response.status_code, publication_id, status
        )
    except httpx.HTTPError as exc:
        logger.error(
            "[webhook] Failed to deliver callback to %s: %s",
            callback_url, exc
        )


# ---------------------------------------------------------------------------
# Video processing pipeline (Phase 5B)
# ---------------------------------------------------------------------------

async def process_video_task(request: AnalysisRequest) -> None:
    """
    Background task: orchestrate the Phase 5C video analysis pipeline.

    Pipeline:
        Video URL → YOLO → RF Position → Geometry → Vision Fallback → Fuse → RAG Agent → Webhook

    Phase 5C additions:
    - RF classifier for position detection (95.6% accuracy)
    - Contradiction detection between YOLO and RF
    - Gemini Vision fallback for Gi techniques (Lapel Choke, Forward Roll)
    - Detection fusion with priority rules (Vision > YOLO > RF)
    - Enhanced agent context with Vision + RF results

    Frame-level error handling:
    - YOLO fails on frame → skip frame
    - RF fails → rf_result = None, pipeline continues
    - Geometry fails → joint_angles = all None
    - Agent fails → feedback = None

    NEVER raise an exception that crashes the pipeline. Always send webhook.
    """
    publication_id_int = int(request.publication_id)
    logger.info(
        "[publication_id=%d] Analysis started — video_url=%s, auto_tag=%s, biometric_tracking=%s",
        publication_id_int,
        request.video_url,
        request.auto_tag,
        request.biometric_tracking
    )

    try:
        # Import services from main.py's app.state (avoid circular imports)
        from main import app

        settings = get_settings()

        frames: List[DetectedFrameDto] = []

        # Translate video_url to a path/URL that OpenCV can open
        video_source = _resolve_video_source(request.video_url)

        if settings.spring_poc_enabled:
            if not Path(video_source).exists():
                raise RuntimeError(
                    "Spring PoC parity requires a local video file mounted in the shared volume. "
                    f"Resolved source='{video_source}'."
                )
            logger.info(
                "[publication_id=%d] Using Spring PoC wrapper at %s",
                publication_id_int,
                settings.spring_poc_base_url,
            )
            spring_result = SpringPocClient(settings).analyze_video(video_source)
            tags = list(spring_result.get("tags", []) or [])
            combat_story = [block for block in (_parse_spring_tag(tag) for tag in tags) if block is not None]
            frames = [
                frame
                for frame in (
                    _spring_tag_to_frame(tag, bool(request.auto_tag), index)
                    for index, tag in enumerate(tags)
                )
                if frame is not None
            ]
            await _send_webhook_callback(
                callback_url=request.callback_url,
                publication_id=publication_id_int,
                status="completed",
                frames=frames,
                combat_story=combat_story,
                primary_detected_class=_compute_primary_class(combat_story),
            )
            return

        # POC parity path: run the proven yolov8_service.py pipeline for local files.
        # This restores the architecture that previously produced the expected results.
        poc_parity = PocParityService(settings)
        if settings.python_parity_mode and Path(video_source).exists() and poc_parity.is_available():
            logger.info(
                "[publication_id=%d] Using POC parity sidecar at %s",
                publication_id_int,
                poc_parity.poc_python_dir,
            )
            frames = poc_parity.analyze_local_video(
                video_source,
                auto_tag=bool(request.auto_tag),
                biometric_tracking=bool(request.biometric_tracking),
            )
            combat_story = CombatStoryAggregator.aggregate(frames, settings.yolo_analysis_fps or 2.0)
            await _send_webhook_callback(
                callback_url=request.callback_url,
                publication_id=publication_id_int,
                status="completed",
                frames=frames,
                combat_story=combat_story,
                primary_detected_class=_compute_primary_class(combat_story),
            )
            return

        if settings.python_parity_mode:
            raise RuntimeError(
                "Python parity mode is enabled, but the PoC pipeline is not available for this video source. "
                f"Resolved source='{video_source}', poc_dir='{poc_parity.poc_python_dir}'."
            )

        yolo_service = app.state.yolo_service
        rf_service = app.state.rf_service
        geometry_service = app.state.geometry_service
        agent_service = app.state.agent_service

        # Download and process video
        cap = cv2.VideoCapture(video_source)
        if not cap.isOpened():
            raise ValueError(f"Failed to open video source: {video_source} (original: {request.video_url})")

        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        frame_index = 0
        processed_count = 0
        skipped_count = 0

        # Turbo Mode: analyse at most ANALYSIS_FPS frames per second regardless of source FPS.
        ANALYSIS_FPS = 5
        frame_interval = max(1, int(fps / ANALYSIS_FPS))

        # Temporal buffer: smooths RF position across last 10 frames.
        # Requires >60% majority to avoid false transitions.
        from constants.bjj_logic import get_position_base as _get_base
        _position_buffer: deque = deque(maxlen=10)
        _stable_position: str = ""  # last position that had a clear majority — never regresses to noise

        # Role hysteresis: only commit to a new role after 5 consecutive identical detections.
        _role_buffer: deque = deque(maxlen=5)
        _current_role: str = "NEUTRAL"

        # Tracks last logged position — used for INFO-level position change events.
        _last_logged_position: str = ""

        while cap.isOpened():
            ret, frame_image = cap.read()
            if not ret:
                break

            if frame_index % frame_interval != 0:
                frame_index += 1
                continue

            try:
                # Step 1: YOLO pose detection (17 COCO keypoints)
                keypoints = yolo_service.detect_poses(frame_image)
                if keypoints is None:
                    skipped_count += 1
                    frame_index += 1
                    continue

                # Step 2: Technique classification (YOLO)
                detected_class, confidence = yolo_service.classify_technique(keypoints)

                # Step 3: RF position classification (Phase 5C)
                rf_result = rf_service.classify_position(keypoints) if rf_service.is_available else None

                # Step 3.5: Temporal smoothing — suppress single-frame noise.
                # When no clear majority, hold the last stable position (hysteresis).
                # This prevents rapid oscillation between similar positions.
                if rf_result:
                    _position_buffer.append(rf_result["position"])
                    if len(_position_buffer) >= 5:
                        counts = Counter(_position_buffer)
                        most_common_pos, most_count = counts.most_common(1)[0]
                        if most_count / len(_position_buffer) > 0.60:
                            _stable_position = most_common_pos  # commit new stable position
                        # No clear majority → hold last stable; fallback to current if no stable yet
                        effective_pos = _stable_position if _stable_position else rf_result["position"]
                        if effective_pos != rf_result["position"]:
                            logger.debug(
                                "[publication_id=%d] Frame %d: temporal smooth %s → %s (stable=%s)",
                                publication_id_int, frame_index,
                                rf_result["position"], effective_pos, _stable_position,
                            )
                            rf_result = {
                                **rf_result,
                                "position": effective_pos,
                                "position_base": _get_base(effective_pos),
                            }

                # Step 3.7: S-Mount override (PoC heuristic)
                if rf_result:
                    joint_angles_quick = geometry_service.compute_joint_angles(keypoints)
                    smount_label = geometry_service.apply_smount_rule(
                        rf_position=rf_result["position"],
                        left_knee_angle=joint_angles_quick.left_knee_angle,
                        right_knee_angle=joint_angles_quick.right_knee_angle,
                    )
                    if smount_label != rf_result["position"]:
                        logger.info(
                            "[pub=%d] Frame %d: S-Mount override (%s → S-Mount, min_knee=%.1f°)",
                            publication_id_int, frame_index,
                            rf_result["position"],
                            min(
                                joint_angles_quick.left_knee_angle or 180,
                                joint_angles_quick.right_knee_angle or 180,
                            ),
                        )
                        rf_result = {**rf_result, "position": smount_label, "position_base": "mount"}

                # Step 3.6: Detect position transition (Guard Pass, Sweep, Takedown…)
                transition_label: Optional[str] = None
                if rf_result:
                    transition_label = geometry_service.detect_transition(
                        _position_buffer, rf_result["position"]
                    )
                    if transition_label:
                        logger.info(
                            "[pub=%d] Transition: %s → %s (%s) at t=%.1fs",
                            publication_id_int,
                            _position_buffer[-2] if len(_position_buffer) >= 2 else "?",
                            rf_result["position_base"],
                            transition_label,
                            frame_index / fps,
                        )

                # Step 4: Geometry calculations (joint angles for webhook + heuristic detection)
                joint_angles = geometry_service.compute_joint_angles(keypoints)

                # Step 5: Detect submissions/sweeps from pose geometry (PoC deterministic rules)
                # This is the PRIMARY source of truth — no Gemini, no Roboflow, no 429 errors.
                geometry_result = []
                if rf_result:
                    geometry_result = geometry_service.detect_geometric_submissions(
                        keypoints, rf_result["position"]
                    )
                    if geometry_result:
                        top_geo = geometry_result[0]
                        logger.debug(
                            "[pub=%d] Frame %d: Geo='%s' (conf=%.2f, type=%s)",
                            publication_id_int, frame_index,
                            top_geo["name"], top_geo["confidence"], top_geo.get("type", "?"),
                        )

                # Step 6: Geometry-first deterministic classification.
                # Submission ≥ 0.70 → absolute truth. Overrides RF + Gemini unconditionally.
                final_class, final_confidence, detection_source = _geo_first_classify(
                    geometry_result=geometry_result,
                    rf_result=rf_result,
                    transition_label=transition_label,
                )

                # Step 9: Detect player role from torso geometry + apply hysteresis.
                # Raw role changes only commit when 5 consecutive frames agree (consensus).
                # At startup (<5 frames) the raw value is used directly.
                raw_role = geometry_service.detect_player_role(
                    keypoints=keypoints,
                    rf_position=rf_result["position"] if rf_result else "",
                    rf_confidence=rf_result["confidence"] if rf_result else 0.0,
                )
                _role_buffer.append(raw_role)
                if len(_role_buffer) == 5 and len(set(_role_buffer)) == 1:
                    _current_role = _role_buffer[0]
                elif len(_role_buffer) < 5:
                    _current_role = raw_role
                player_role = _current_role

                # Step 7: Frame context (slim — geometry-only sources)
                rf_pos_base = rf_result["position_base"] if rf_result else None
                frame_context = {
                    "detected_class": final_class,
                    "confidence": final_confidence,
                    "detection_source": detection_source,
                    "rf_position_base": rf_pos_base,
                    "rf_confidence": rf_result["confidence"] if rf_result else 0.0,
                    "dominant_athlete": rf_result.get("dominant_athlete") if rf_result else None,
                    "player_role": player_role,
                    "transition": transition_label,
                }

                # Step 8: Biomechanical visuals (geometry reasoning + angle milestones)
                visuals_list = _generate_visuals(joint_angles.model_dump(), geometry_result)

                # Step 9: Local heuristic feedback only — no Gemini/RAG → eliminates 429
                feedback = agent_service.generate_heuristic_feedback(
                    rf_position=rf_pos_base,
                    joint_angles={**joint_angles.model_dump(), 'geometry_result': geometry_result},
                    dominant_athlete=frame_context.get("dominant_athlete"),
                )

                # Step 10: Local inference tags (only if auto_tag is enabled)
                suggested_tags = None
                if request.auto_tag:
                    inference = agent_service.infer_technique_tags(
                        rf_position=rf_pos_base,
                        technique_signal=None,
                        technique_confidence=0.0,
                        joint_angles={**joint_angles.model_dump(), 'geometry_result': geometry_result},
                        rf_confidence=frame_context.get("rf_confidence", 0.0),
                        player_role=player_role,
                    )
                    suggested_tags = inference.get("suggested_tags")

                # Structured logs (INFO for position/technique changes, DEBUG for frame detail)
                if rf_result:
                    pos_base = rf_result.get("position_base", "")
                    if pos_base and pos_base != _last_logged_position:
                        logger.info(
                            "[pub=%d] Position: %s → %s (t=%.1fs)",
                            publication_id_int,
                            _last_logged_position or "(start)",
                            pos_base,
                            frame_index / fps,
                        )
                        _last_logged_position = pos_base

                if final_confidence >= 0.70 and final_class not in _NOISE_FRAMES:
                    logger.info(
                        "[pub=%d] Technique: %s (%.0f%%, src=%s, t=%.1fs)",
                        publication_id_int,
                        final_class,
                        final_confidence * 100,
                        detection_source,
                        frame_index / fps,
                    )

                logger.debug(
                    "[pub=%d] Frame %d [%.1fs]: RF='%s'(%.2f) Geo='%s'(%.2f) → %s(%.2f) role=%s",
                    publication_id_int, frame_index, frame_index / fps,
                    rf_result["position_base"] if rf_result else "N/A",
                    rf_result["confidence"] if rf_result else 0.0,
                    geometry_result[0]["name"] if geometry_result else "none",
                    geometry_result[0]["confidence"] if geometry_result else 0.0,
                    final_class, final_confidence, player_role,
                )

                # Build DetectedFrameDto for webhook payload (use FINAL fused predictions)
                # biometric_tracking flag controls whether joint_angles are sent to Java
                new_frame = DetectedFrameDto(
                    frame_index=frame_index,
                    timestamp_seconds=frame_index / fps,
                    detected_class=final_class,
                    confidence=final_confidence,
                    joint_angles=joint_angles if request.biometric_tracking else None,
                    feedback=feedback,
                    visuals=visuals_list,
                    suggested_tags=suggested_tags,
                    player_role=player_role,
                )
                frames.append(new_frame)

                processed_count += 1

            except Exception as exc:
                logger.error(
                    "[publication_id=%d] Frame %d failed: %s",
                    publication_id_int, frame_index, exc
                )
                skipped_count += 1

            frame_index += 1

        cap.release()

        # Build combat story from internally-accumulated frames
        combat_story = CombatStoryAggregator.aggregate(frames, fps)

        # Log frame-level detail here (not sent to Java — slim payload)
        logger.info(
            "[publication_id=%d] Completed — %d frames processed, %d skipped, %d story blocks — %s",
            publication_id_int, processed_count, skipped_count, len(combat_story),
            " → ".join(b["label"] for b in combat_story[:5]) or "(none)",
        )
        if frames:
            logger.debug(
                "[publication_id=%d] Frame log (first 30): %s",
                publication_id_int,
                " | ".join(
                    f"t{f.timestamp_seconds:.1f}s:{f.detected_class}({f.confidence:.0%})"
                    for f in frames[:30]
                ),
            )

        # Filter frame data based on user settings (privacy + feature toggles)
        def _filter_frame_by_settings(frame: DetectedFrameDto) -> DetectedFrameDto:
            """
            Apply user settings to frame data before sending to Java.
            - biometric_tracking=False: Remove joint_angles (privacy)
            - auto_tag=False: Remove suggested_tags (feature toggle)
            """
            return DetectedFrameDto(
                frame_index=frame.frame_index,
                timestamp_seconds=frame.timestamp_seconds,
                detected_class=frame.detected_class,
                confidence=frame.confidence,
                joint_angles=frame.joint_angles if request.biometric_tracking else None,
                feedback=frame.feedback,
                visuals=frame.visuals,
                suggested_tags=frame.suggested_tags if request.auto_tag else None,
                player_role=frame.player_role,
            )

        filtered_frames = [_filter_frame_by_settings(f) for f in frames]

        # Send webhook with filtered frames (respecting user settings)
        await _send_webhook_callback(
            callback_url=request.callback_url,
            publication_id=publication_id_int,
            status="completed",
            frames=filtered_frames,  # ✅ Filtered by user settings
            combat_story=combat_story,
            primary_detected_class=_compute_primary_class(combat_story),
        )

    except Exception as exc:
        logger.exception(
            "[publication_id=%d] Pipeline failed: %s",
            publication_id_int, exc
        )

        # Build combat_story from whatever frames were processed before the crash
        # This ensures the frontend always receives the partial local analysis
        partial_story = CombatStoryAggregator.aggregate(frames, fps) if frames else []
        if partial_story:
            logger.info(
                "[publication_id=%d] Sending partial combat_story (%d blocks) with error webhook",
                publication_id_int, len(partial_story)
            )

        # Filter partial frames by settings before error webhook
        def _filter_frame_by_settings(frame: DetectedFrameDto) -> DetectedFrameDto:
            """Apply user settings (privacy + feature toggles)."""
            return DetectedFrameDto(
                frame_index=frame.frame_index,
                timestamp_seconds=frame.timestamp_seconds,
                detected_class=frame.detected_class,
                confidence=frame.confidence,
                joint_angles=frame.joint_angles if request.biometric_tracking else None,
                feedback=frame.feedback,
                visuals=frame.visuals,
                suggested_tags=frame.suggested_tags if request.auto_tag else None,
                player_role=frame.player_role,
            )

        filtered_error_frames = [_filter_frame_by_settings(f) for f in frames] if frames else None

        # Error webhook with filtered partial frames if available
        await _send_webhook_callback(
            callback_url=request.callback_url,
            publication_id=publication_id_int,
            status="error",
            frames=filtered_error_frames,  # ✅ Filtered by user settings
            error_message=str(exc),
            combat_story=partial_story if partial_story else None,
            primary_detected_class=_compute_primary_class(partial_story) if partial_story else None,
        )


# ---------------------------------------------------------------------------
# API endpoint
# ---------------------------------------------------------------------------

@router.post(
    "/api/v1/analyze-video",
    status_code=202,
    tags=["analysis"],
    summary="Queue a video for BJJ technique analysis",
)
async def analyze_video(
    request: AnalysisRequest,
    background_tasks: BackgroundTasks,
):
    """
    Accept a video URL and schedule background analysis.
    Returns 202 Accepted immediately. Results delivered via webhook.
    """
    publication_id_int = int(request.publication_id)

    # Log the parsed payload — Pydantic has already validated it at this point
    logger.info("[analyze_video] publication_id=%d payload: %s", publication_id_int, request.model_dump())

    background_tasks.add_task(process_video_task, request)

    logger.info(
        "[publication_id=%d] Request accepted — video_url=%s, callback_url=%s",
        publication_id_int, request.video_url, request.callback_url
    )

    return {
        "status": "accepted",
        "publication_id": publication_id_int,
        "message": "Analysis queued. Results will be sent to callback_url."
    }
