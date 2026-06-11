"""
POC parity adapter.

Runs the proven `python/yolov8_service.py` pipeline from the original PoC as a
subprocess and translates its output into the webhook DTOs used by bjj-app.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from config import Settings
from models.schemas import DetectedFrameDto

logger = logging.getLogger(__name__)

NOISE_LABELS = {"scramble", "technique_unknown", "standing", "unknown", "ground_position", "no_data"}
MIN_TECHNIQUE_CONFIDENCE = 0.65
TECHNIQUE_TYPE_PRIORITY = {
    "submission": 4,
    "sweep": 3,
    "transition": 3,
    "takedown": 3,
    "position": 1,
}

POSITION_ALIASES = {
    "mount1": "mount",
    "mount2": "mount",
    "back1": "back",
    "back2": "back",
    "back_control": "back",
    "side_control1": "side_control",
    "side_control2": "side_control",
    "closed_guard1": "closed_guard",
    "closed_guard2": "closed_guard",
    "open_guard1": "open_guard",
    "open_guard2": "open_guard",
    "half_guard1": "half_guard",
    "half_guard2": "half_guard",
    "turtle1": "turtle",
    "turtle2": "turtle",
    "5050_guard": "5050_guard",
    "guard": "closed_guard",
}

TECHNIQUE_ALIASES = {
    "triangle_choke": "triangle",
    "armbar_from_mount": "armbar",
    "triangle_armbar": "armbar",
    "armbar_from_guard": "armbar",
    "straight_armbar": "armbar",
    "sweep_to_mount": "sweep",
    "half_guard_sweep": "sweep",
    "butterfly_sweep": "sweep",
    "scissor_sweep": "sweep",
    "guard_pass_to_mount": "guard_pass",
    "guard_pass_to_side_control": "guard_pass",
    "mount_transition": "mount",
    "back_take_from_side_control": "back_take",
    "takedown_entry": "takedown",
    "takedown_attempt": "takedown",
    "double_leg_takedown": "takedown",
    "single_leg_takedown": "takedown",
    "takedown_(frontal)": "takedown",
    "straight_ankle_lock": "straight_foot_lock",
    "ankle_lock": "straight_foot_lock",
    "foot_lock": "straight_foot_lock",
}

POSITION_COMPATIBILITY = {
    "closed_guard": {"triangle", "armbar", "kimura", "guillotine", "sweep", "guard_pass"},
    "open_guard": {"triangle", "armbar", "kimura", "guillotine", "sweep", "guard_pass"},
    "half_guard": {"kimura", "guillotine", "sweep", "guard_pass"},
    "mount": {"armbar", "kimura", "americana", "rear_naked_choke", "guard_pass"},
    "side_control": {"kimura", "americana", "armbar", "guard_pass", "back_take"},
    "back": {"rear_naked_choke", "kimura", "armbar"},
    "turtle": {"guillotine", "kimura", "back_take"},
    "standing": {"takedown"},
}

FIFTY_FIFTY_LEG_LOCKS = {"heel_hook", "straight_foot_lock", "kneebar", "leg_lock"}


class PocParityService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.poc_python_dir = Path(settings.poc_python_dir)

    def is_available(self) -> bool:
        return (self.poc_python_dir / "yolov8_service.py").exists()

    def analyze_local_video(
        self,
        video_path: str,
        auto_tag: bool,
        biometric_tracking: bool,
        publication_id: int | None = None,
    ) -> List[DetectedFrameDto]:
        raw_frames = self._run_poc(video_path, publication_id=publication_id)
        return self._build_detected_frames(raw_frames, auto_tag, biometric_tracking)

    def _run_poc(self, video_path: str, publication_id: int | None = None) -> List[Dict[str, Any]]:
        workdir = Path(tempfile.mkdtemp(prefix="poc-parity-"))
        env = os.environ.copy()
        model_path = Path(self.settings.yolo_model_path)
        rf_model_path = Path(self.settings.rf_model_path)
        mapping_path = Path(self.settings.rf_label_mapping_path)
        env.update(
            {
                "MODEL_PATH": str(model_path if model_path.is_absolute() else self.poc_python_dir / model_path),
                "LOCAL_MODEL_PATH": str(rf_model_path if rf_model_path.is_absolute() else self.poc_python_dir / rf_model_path),
                "LABEL_MAPPING_PATH": str(mapping_path if mapping_path.is_absolute() else self.poc_python_dir / mapping_path),
                "USE_GPU": env.get("USE_GPU", "true"),
            }
        )

        command = [
            self.settings.poc_python_bin,
            "-c",
            (
                "import json, os, sys; "
                    "sys.path.insert(0, sys.argv[3]); "
                    "import yolov8_service; "
                    "result = yolov8_service.analyze_video_file(sys.argv[1], float(sys.argv[2])); "
                    "print(json.dumps(result))"
                ),
                video_path,
                str(self.settings.yolo_analysis_fps),
                str(self.poc_python_dir),
            ]

        timeout_seconds = float(getattr(self.settings, "poc_subprocess_timeout_seconds", 900.0))
        logger.info(
            "[POC parity] Running yolov8_service.py for %s at %.2f fps (timeout %.0fs)",
            Path(video_path).name,
            float(self.settings.yolo_analysis_fps),
            timeout_seconds,
        )
        try:
            try:
                completed = subprocess.run(
                    command,
                    cwd=str(workdir),
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=timeout_seconds,
                )
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError(
                    "POC parity subprocess timed out "
                    f"after {timeout_seconds:.0f}s for {Path(video_path).name}"
                ) from exc
        finally:
            # Best-effort cleanup of temporary frame dumps created by the PoC service.
            for path in sorted(workdir.rglob("*"), reverse=True):
                try:
                    if path.is_file() or path.is_symlink():
                        path.unlink()
                    elif path.is_dir():
                        path.rmdir()
                except OSError:
                    pass
            try:
                workdir.rmdir()
            except OSError:
                pass

        if completed.returncode != 0:
            raise RuntimeError(
                "POC parity subprocess failed: "
                f"returncode={completed.returncode} "
                f"stderr={completed.stderr.strip() or '<empty>'} "
                f"stdout={completed.stdout.strip() or '<empty>'}"
            )

        lines = [line for line in completed.stdout.splitlines() if line.strip()]
        if not lines:
            raise RuntimeError("POC parity subprocess produced no JSON output")

        payload = json.loads(lines[-1])
        self._persist_raw_payload(payload, video_path, publication_id)
        return list(payload.get("frames", []) or [])

    def _persist_raw_payload(self, payload: Dict[str, Any], video_path: str, publication_id: int | None) -> None:
        raw_log_path = Path(getattr(self.settings, "raw_poc_json_log_path", "") or "")
        if not raw_log_path:
            return
        try:
            raw_log_path.parent.mkdir(parents=True, exist_ok=True)
            entry = {
                "ts": datetime.now(timezone.utc).isoformat(),
                "publicationId": publication_id,
                "video": Path(video_path).name,
                "analysisFps": float(self.settings.yolo_analysis_fps),
                "source": "python_poc_yolov8_service",
                "rawPocResult": payload,
            }
            with raw_log_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
            logger.info(
                "[POC parity] Raw PoC JSON persisted for publication_id=%s at %s",
                publication_id,
                raw_log_path,
            )
        except OSError as exc:
            logger.warning("[POC parity] Could not persist raw PoC JSON at %s: %s", raw_log_path, exc)

    def _build_detected_frames(
        self,
        raw_frames: List[Dict[str, Any]],
        auto_tag: bool,
        biometric_tracking: bool,
    ) -> List[DetectedFrameDto]:
        frames: List[DetectedFrameDto] = []

        for frame in raw_frames:
            detected_class, confidence = self._select_primary_detection(frame)
            feedback, visuals = self._description_for(detected_class)
            joint_angles = frame.get("joint_angles") if biometric_tracking else None
            frames.append(
                DetectedFrameDto(
                    frame_index=int(frame.get("sourceFrameIndex", frame.get("frameNumber", 0))),
                    timestamp_seconds=float(frame.get("timestampSeconds", 0.0) or 0.0),
                    detected_class=detected_class,
                    confidence=confidence,
                    joint_angles=joint_angles,
                    feedback=feedback,
                    visuals=visuals,
                    suggested_tags=self._suggested_tags(auto_tag, detected_class, confidence),
                    player_role=self._infer_player_role(detected_class),
                )
            )

        return self._stabilize_non_position_labels(frames)

    @classmethod
    def _select_primary_detection(cls, frame: Dict[str, Any]) -> Tuple[str, float]:
        position = cls._normalize_position_label(frame.get("predictedPosition"))
        techniques = list(frame.get("allTechniques", []) or [])
        if techniques:
            confident_candidates = [
                item for item in techniques
                if float(item.get("confidence", 0.0) or 0.0) >= MIN_TECHNIQUE_CONFIDENCE
            ]
            filtered = [
                item for item in confident_candidates
                if cls._is_compatible(item, position)
            ]
            if filtered:
                best = max(
                    filtered,
                    key=lambda item: (
                        TECHNIQUE_TYPE_PRIORITY.get(str(item.get("type", "")).lower(), 0),
                        float(item.get("confidence", 0.0) or 0.0),
                    ),
                )
                label = cls._normalize_label(best.get("name"))
                confidence = float(best.get("confidence", 0.0) or 0.0)
                if label and label not in NOISE_LABELS:
                    return label, confidence

        confidence = float(frame.get("positionConfidence", frame.get("confidence", 0.0)) or 0.0)
        return position or "scramble", confidence

    @staticmethod
    def _normalize_position_label(label: Any) -> str:
        normalized = str(label or "").strip().lower().replace(" ", "_")
        return POSITION_ALIASES.get(normalized, normalized)

    @staticmethod
    def _normalize_label(label: Any) -> str:
        normalized = str(label or "").strip().lower().replace(" ", "_")
        normalized = POSITION_ALIASES.get(normalized, normalized)
        return TECHNIQUE_ALIASES.get(normalized, normalized)

    @classmethod
    def _is_compatible(cls, item: Dict[str, Any], position: str) -> bool:
        label = cls._normalize_label(item.get("name"))
        if not label or label in NOISE_LABELS:
            return False
        if position == "5050_guard":
            return label in FIFTY_FIFTY_LEG_LOCKS or str(item.get("type", "")).lower() == "position"
        if label == position:
            return True
        item_type = str(item.get("type", "")).lower()
        if item_type == "position":
            return True
        if not position:
            return True
        allowed = POSITION_COMPATIBILITY.get(position)
        return allowed is None or label in allowed

    @classmethod
    def _stabilize_non_position_labels(cls, frames: List[DetectedFrameDto]) -> List[DetectedFrameDto]:
        category_scores: Dict[str, Dict[str, float]] = {}
        for frame in frames:
            label = cls._normalize_label(frame.detected_class)
            if label == "5050_guard":
                frame.detected_class = label
                continue
            frame.detected_class = label
            category = cls._category_for(label)
            if category == "position":
                continue
            category_scores.setdefault(category, {})
            category_scores[category][label] = category_scores[category].get(label, 0.0) + frame.confidence

        dominant_labels = {
            category: max(scores.items(), key=lambda item: item[1])[0]
            for category, scores in category_scores.items()
            if scores
        }

        for frame in frames:
            category = cls._category_for(frame.detected_class)
            dominant = dominant_labels.get(category)
            if dominant:
                frame.detected_class = dominant

        return frames

    @staticmethod
    def _category_for(label: str) -> str:
        value = label.lower()
        if any(token in value for token in ("armbar", "kimura", "triangle", "choke", "guillotine", "lock", "americana")):
            return "submission"
        if any(token in value for token in ("pass", "sweep", "reversal", "takedown", "back_take", "transition")):
            return "transition"
        return "position"

    @staticmethod
    def _suggested_tags(enabled: bool, detected_class: str, confidence: float) -> List[Dict[str, Any]] | None:
        if not enabled:
            return None
        if confidence < 0.60 and any(
            token in detected_class.lower()
            for token in ("armbar", "kimura", "triangle", "choke", "guillotine", "lock", "americana", "pass", "sweep", "reversal", "takedown")
        ):
            return None
        return [{"tag": detected_class, "confidence": round(confidence, 3)}]

    @staticmethod
    def _infer_player_role(detected_class: str) -> str | None:
        label = detected_class.lower()
        if any(token in label for token in ("mount", "side_control", "back")):
            return "ATTACKER_TOP"
        if "guard" in label:
            return "ATTACKER_BOTTOM"
        return None

    @staticmethod
    def _description_for(detected_class: str) -> Tuple[str, List[str]]:
        readable = detected_class.replace("_", " ").strip().title()
        if any(token in detected_class.lower() for token in ("armbar", "kimura", "triangle", "choke", "guillotine", "lock", "americana")):
            return (
                f"{readable} detected by the PoC hybrid pipeline using local position classification and rule-based technique inference.",
                [f"Primary detection: {readable}"],
            )
        if any(token in detected_class.lower() for token in ("pass", "sweep", "reversal", "takedown", "transition")):
            return (
                f"{readable} detected from the temporal sequence produced by the PoC analysis pipeline.",
                [f"Transition cue: {readable}"],
            )
        return (
            f"{readable} stabilized by the PoC majority-vote position pipeline.",
            [f"Position stabilized: {readable}"],
        )
