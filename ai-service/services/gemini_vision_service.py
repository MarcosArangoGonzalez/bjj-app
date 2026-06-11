"""
Gemini Vision Service — Phase 5C
Fallback vision analysis for techniques YOLO cannot detect reliably.

Activates when:
- YOLO confidence < 0.5
- Contradiction detected between YOLO and RF
- Technique outside YOLO_RELIABLE_CLASSES (Lapel Choke, Forward Roll)
"""
import base64
import cv2
import json
import logging
from typing import Dict, Optional, Tuple
from config import settings

logger = logging.getLogger(__name__)

YOLO_RELIABLE_CLASSES = {
    "armbar", "triangle", "rear_naked_choke", "kimura", "guard",
    "mount", "side_control", "back_control", "half_guard", "turtle",
    "standing", "takedown", "heel_hook", "omoplata", "guillotine"
}

VISION_PROMPT = """You are an expert BJJ analyst reviewing a sparring frame.

Identify the most significant BJJ event visible. Respond ONLY with valid JSON (no markdown):
{
  "type": "POSITION|SUBMISSION|TRANSITION|TAKEDOWN",
  "technique": "exact technique name (e.g. Kimura, Triangle Choke, Lateral Drop)",
  "status": "Attempted|Secured|Completed",
  "description": "2-3 sentence technical description",
  "visuals": ["specific visual cue 1", "specific visual cue 2"],
  "confidence": 0.0-1.0,
  "safety_alert": null or "specific injury risk"
}

Biomechanical rules for classification:
- MOUNT: Top player's hips are directly above the defender's torso center.
- SIDE CONTROL: Attacker's chest vector is perpendicular to the defender's chest vector.
- BACK CONTROL: Attacker is behind the defender, with legs hooked around defender's hips/thighs.
- GUARD: Bottom player's legs are wrapped or framed against the top player's torso or hips.

Be specific: say "Kimura" not "joint_lock", "Triangle Choke" not "choke", "Rear Naked Choke" not "choke".
Focus on Gi-specific techniques (lapel grips, collar chokes), transitions (forward rolls, inversions),
and positions that may be occluded in standard YOLO pose detection.
If confidence < 0.5, set technique to "Scramble" and lower confidence accordingly."""


class GeminiVisionService:
    """
    Gemini 2.0 Flash vision analysis for BJJ techniques.

    Provides fallback detection for:
    - Gi-specific techniques: Lapel Choke, Bow-and-Arrow
    - Transitions: Forward Roll, Inverting movement
    - Occluded positions: North-South, Deep Half Guard
    """

    def __init__(self):
        """Initialize Gemini Vision with API key from settings."""
        self.model = None
        self.is_available = False
        self._frame_call_count = 0
        self._sample_rate = settings.gemini_vision_frame_sample_rate
        import time as _time
        self._last_api_call_ts: float = 0.0          # monotonic timestamp of last real call
        self._hard_cooldown_s: float = 15.0           # hard cooldown between API calls

        try:
            if not settings.gemini_vision_enabled:
                logger.warning("⚠️  GEMINI_VISION_ENABLED=false — Vision fallback disabled")
                return

            if not settings.gemini_api_key:
                logger.warning("⚠️  Gemini API key not configured - Vision fallback disabled")
                return

            import google.generativeai as genai
            genai.configure(api_key=settings.gemini_api_key)
            self.model = genai.GenerativeModel(settings.gemini_model)
            self.is_available = True
            logger.info(
                "✓ GeminiVisionService initialized (%s, sample_rate=%d)",
                settings.gemini_model, self._sample_rate
            )

        except Exception as e:
            logger.error(f"✗ GeminiVisionService initialization failed: {e}")
            self.is_available = False

    def needs_vision_fallback(
        self,
        has_contradiction: bool,
        rf_conf: float = 0.0,
        technique_conf: float = 0.0,
        yolo_class: str = None,
        yolo_confidence: float = None,
    ) -> bool:
        """
        Determine if Gemini Vision fallback is needed.

        Skip Vision when RF conf > 0.6 AND Roboflow conf > 0.5 — geometry +
        _subcategorize_technique already resolves the technique in that case.

        Activation rules:
        1. RF insecure (rf_conf < 0.4) → activate
        2. Roboflow signal present but weak (0 < technique_conf < 0.5) → activate
        3. Contradiction detected → activate
        Gate: RF conf > 0.6 AND Roboflow conf > 0.5 → skip (geometry sufficient)
        """
        if not self.is_available:
            return False

        # Gate: both RF and Roboflow are confident — geometry resolves without Vision
        if rf_conf > 0.6 and technique_conf > 0.5:
            logger.debug(
                "Vision skipped: RF=%.2f > 0.6 and Roboflow=%.2f > 0.5 — geometry sufficient",
                rf_conf, technique_conf,
            )
            return False

        if rf_conf < 0.4:
            logger.debug("Vision fallback: RF conf %.2f < 0.4", rf_conf)
            return True

        if 0 < technique_conf < 0.5:
            logger.debug("Vision fallback: Roboflow weak (%.2f)", technique_conf)
            return True

        if has_contradiction:
            logger.debug("Vision fallback: YOLO/RF contradiction")
            return True

        return False

    def analyze_frame(
        self,
        frame_bgr,
        yolo_context: dict = None,
        joint_angles: dict = None,
        user_belt: str = 'white',
        geometry_result: Optional[list] = None,
    ) -> Optional[Dict]:
        """
        Args:
            image_data: JPEG encoded image bytes
            yolo_context: dict containing 'detected_class' and 'confidence'
            geometry_result: optional list of detected submissions from PoC logic
        """
        import time as _time

        if not self.is_available:
            logger.warning("Vision analyze_frame called but service unavailable")
            return None

        # ── Hard cooldown gate (10 s between real API calls) ──────────────────
        if _time.monotonic() - self._last_api_call_ts < self._hard_cooldown_s:
            logger.debug(
                "Vision hard-cooldown active (%.1f s avg) — skipping frame",
                self._hard_cooldown_s - (_time.monotonic() - self._last_api_call_ts)
            )
            # If we skip, generate synthetic output from geometry if available
            if geometry_result and len(geometry_result) > 0:
                top_geo = geometry_result[0]
                return {
                    "type": top_geo.get("type", "SUBMISSION").upper(),
                    "detected_class": top_geo["name"],
                    "status": "Attempted" if top_geo.get("type") == "submission" else "Completed",
                    "description": f"Detectado por heurística geométrica (confidencia {int(top_geo['confidence']*100)}%). El sistema de visión está en cooldown profundo preventivo.",
                    "visuals": [top_geo.get("reasoning", "Alineación biomecánica detectada.")],
                    "confidence": top_geo["confidence"]
                }
            return None

        # ── Frame sampling: skip Vision call if not on the Nth frame ─────────
        if self._sample_rate > 0:
            self._frame_call_count += 1
            if self._frame_call_count % self._sample_rate != 0:
                return None

        try:
            # Encode frame as JPEG with quality 85%
            encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 85]
            success, buf = cv2.imencode('.jpg', frame_bgr, encode_param)

            if not success:
                logger.error("Failed to encode frame to JPEG")
                return None

            img_b64 = base64.b64encode(buf).decode('utf-8')
            prompt = VISION_PROMPT
            if yolo_context and yolo_context.get("detected_class"):
                yolo_class_hint = yolo_context['detected_class']
                yolo_conf = yolo_context.get('confidence', 0.0)
                prompt += f"\n\nYOLO detected '{yolo_class_hint}' at {yolo_conf:.0%}. Verify or correct this prediction."

            # ── Real API call — stamp timestamp BEFORE to count latency ──────
            self._last_api_call_ts = _time.monotonic()
            return self._call_and_parse_api(img_b64, prompt, geometry_result)
        
        except Exception as e:
            logger.error("Gemini Vision unexpected outer error: %s", e)
            return None

    def _call_and_parse_api(self, img_b64: str, prompt: str, geometry_result: Optional[list]) -> Optional[Dict]:
        import time as _time
        text = ""
        try:
            response = self.model.generate_content([
                {"mime_type": "image/jpeg", "data": img_b64},
                prompt
            ])

            if not response or not response.text:
                logger.error("Gemini Vision returned empty response")
                return None

            text = response.text.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
            result = json.loads(text)

            if "technique" in result and "detected_class" not in result:
                result["detected_class"] = result["technique"]

            logger.info(
                "Vision analysis: %s (conf=%.2f, type=%s)",
                result.get("technique") or result.get("detected_class", "unknown"),
                result.get("confidence", 0.0),
                result.get("type", result.get("technique_family", "unknown")),
            )
            return result

        except json.JSONDecodeError as e:
            logger.error("Gemini Vision JSON parse error: %s | Response: %s", e, text[:200])
            return None
        except Exception as e:
            logger.error("Gemini Vision analysis failed (possible 429): %s", e)
            self._last_api_call_ts = _time.monotonic()
            if geometry_result and len(geometry_result) > 0:
                top_geo = geometry_result[0]
                return {
                    "type": top_geo.get("type", "SUBMISSION").upper(),
                    "detected_class": top_geo["name"],
                    "status": "Attempted" if top_geo.get("type") == "submission" else "Completed",
                    "description": "Detectado por heurística geométrica. LLM retornó error (o cuota excedida).",
                    "visuals": [top_geo.get("reasoning", "Alineación biomecánica detectada.")],
                    "confidence": top_geo["confidence"]
                }
            return None


_SUBMISSION_TECHNIQUES = {"joint_lock", "choke"}
_HARD_POSITIONS = {"5050_guard", "turtle", "takedown"}
_MIN_RF_CONF_HARD = 0.40
_MIN_CONFIDENCE = 0.50

_LEG_LOCK_CANONICAL_LABELS = {
    "heel_hook": "Heel Hook",
    "inside_heel_hook": "Heel Hook",
    "outside_heel_hook": "Heel Hook",
    "straight_foot_lock": "Straight Foot Lock",
    "straight_ankle_lock": "Straight Foot Lock",
    "ankle_lock": "Straight Foot Lock",
    "foot_lock": "Straight Foot Lock",
    "kneebar": "Kneebar",
    "leg_lock": "Leg Lock",
}


def _canonical_leg_lock_label(label: str | None) -> str:
    normalized = str(label or "").strip().lower().replace(" ", "_")
    return _LEG_LOCK_CANONICAL_LABELS.get(normalized, "Leg Lock")

def _resolve_joint_lock(pos_base: str, joint_angles: Optional[Dict]) -> str:
    if pos_base == "5050_guard":
        return "Leg Lock"
    le = joint_angles.get("left_elbow_angle") if joint_angles else None
    re = joint_angles.get("right_elbow_angle") if joint_angles else None
    candidates = [a for a in [le, re] if a is not None]
    max_elbow = max(candidates) if candidates else None
    if max_elbow is not None and max_elbow > 160:
        return "Armbar"
    if max_elbow is not None and max_elbow < 100:
        if pos_base == "back": return "Kimura from Back"
        if pos_base == "side_control": return "Kimura"
        if pos_base == "mount": return "Americana"
    return "Joint Lock"


def _subcategorize_technique(
    tech_class: str,
    joint_angles: Optional[Dict],
    rf_result: Optional[Dict],
) -> str:
    """
    Refine Roboflow category to specific technique name using geometry + RF position.

    joint_lock:
      - max_elbow > 160° → Armbar (arm hyperextended)
      - max_elbow < 100° + back → Kimura from Back
      - max_elbow < 100° + side_control → Kimura (default from side control)
      - max_elbow < 100° + mount → Americana
      - fallback → Joint Lock

    choke:
      - back → Rear Naked Choke
      - closed_guard / open_guard → Triangle Choke
      - mount / side_control → Arm Triangle
      - turtle → Darce Choke
      - half_guard → Guillotine
      - fallback → Choke

    sweep:
      - half_guard → Half Guard Sweep
      - closed_guard → Hip Bump Sweep
      - open_guard → De La Riva Sweep
      - fallback → Sweep

    guard_pass:
      - half_guard → Half Guard Pass
      - open_guard → Torreando Pass
      - fallback → Guard Pass

    takedown:
      - always → Takedown (no angle disambiguation available)
    """
    pos_base = rf_result.get("position_base", "") if rf_result else ""

    if tech_class == "joint_lock":
        return _resolve_joint_lock(pos_base, joint_angles)

    if tech_class == "choke":
        _CHOKE_MAP = {
            "back":         "Rear Naked Choke",
            "closed_guard": "Triangle Choke",
            "open_guard":   "Triangle Choke",
            "mount":        "Arm Triangle",
            "side_control": "Arm Triangle",
            "turtle":       "Darce Choke",
            "half_guard":   "Guillotine",
        }
        return _CHOKE_MAP.get(pos_base, "Choke")

    if tech_class == "sweep":
        _SWEEP_MAP = {
            "half_guard":   "Half Guard Sweep",
            "closed_guard": "Hip Bump Sweep",
            "open_guard":   "De La Riva Sweep",
        }
        return _SWEEP_MAP.get(pos_base, "Sweep")

    if tech_class == "guard_pass":
        _PASS_MAP = {
            "half_guard": "Half Guard Pass",
            "open_guard": "Torreando Pass",
        }
        return _PASS_MAP.get(pos_base, "Guard Pass")

    if tech_class == "takedown":
        return "Takedown"

    return tech_class


def _check_hard_position(rf_result: Optional[Dict]) -> Optional[Tuple[str, float, str]]:
    if rf_result:
        pos_base = rf_result.get("position_base", "")
        rf_conf = rf_result.get("confidence", 0.0)
        if pos_base in _HARD_POSITIONS and rf_conf < _MIN_RF_CONF_HARD:
            logger.debug("Confidence Gate: hard position '%s' with RF conf=%.2f < %.2f → scramble", pos_base, rf_conf, _MIN_RF_CONF_HARD)
            return "scramble", rf_conf, "confidence_gate"
    return None

def _check_geometry_override(joint_angles: Optional[Dict]) -> Optional[Tuple[str, float, str]]:
    if joint_angles and "geometry_result" in joint_angles and isinstance(joint_angles["geometry_result"], list):
        geo_res = joint_angles["geometry_result"]
        if geo_res and len(geo_res) > 0:
            top_geo = geo_res[0]
            if top_geo.get("confidence", 0.0) >= 0.70:
                logger.debug("Rule 0.5: Geometry specific heuristic '%s' (conf=%.2f) overrides Vision", top_geo["name"], top_geo["confidence"])
                return top_geo["name"], top_geo["confidence"], "geometry_heuristic"
    return None

def _check_roboflow_submission(tech_class: Optional[str], tech_conf: float, joint_angles: Optional[Dict], rf_result: Optional[Dict]) -> Optional[Tuple[str, float, str]]:
    if tech_class in _SUBMISSION_TECHNIQUES and tech_conf >= 0.60:
        specific = _subcategorize_technique(tech_class, joint_angles, rf_result)
        logger.debug("Rule 1: Roboflow submission '%s' → '%s' (conf=%.2f)", tech_class, specific, tech_conf)
        return specific, tech_conf, "roboflow_heuristic"
    return None

def _check_vision_override(vision_result: Optional[Dict]) -> Optional[Tuple[str, float, str]]:
    if vision_result:
        v_technique = vision_result.get("technique") or vision_result.get("detected_class", "")
        v_conf = float(vision_result.get("confidence", 0.0))
        rf_result = vision_result.get("rf_result") if isinstance(vision_result.get("rf_result"), dict) else None
        pos_base = rf_result.get("position_base", "") if rf_result else ""
        if pos_base == "5050_guard":
            v_technique = _canonical_leg_lock_label(v_technique)
        if v_technique and v_technique.lower() != "technique_unknown" and v_conf > 0.65:
            logger.debug("Rule 2: Vision '%s' (conf=%.2f) wins", v_technique, v_conf)
            return v_technique, v_conf, "gemini_vision"
    return None

def _check_roboflow_rf_fusion(tech_class: Optional[str], tech_conf: float, rf_result: Optional[Dict]) -> Optional[Tuple[str, float, str]]:
    if tech_class and tech_conf >= _MIN_CONFIDENCE and rf_result:
        from constants.bjj_logic import TECHNIQUE_TAGS
        pos_base = rf_result.get("position_base", "")
        if pos_base == "5050_guard" and tech_class == "joint_lock":
            score = round(tech_conf * 0.6 + rf_result.get("confidence", 0.0) * 0.4, 3)
            logger.debug("Rule 3: 50/50 joint lock kept generic as Leg Lock (score=%.3f)", score)
            return "Leg Lock", score, "rf_roboflow_5050_guard"
        specific_tags = TECHNIQUE_TAGS.get((pos_base, tech_class), [])
        if specific_tags:
            rf_conf = rf_result.get("confidence", 0.0)
            if tech_conf > 0.70:
                score = round(tech_conf * 0.9 + rf_conf * 0.1, 3)
            else:
                score = round(tech_conf * 0.6 + rf_conf * 0.4, 3)
            logger.debug("Rule 3: RF+Roboflow '%s' → '%s' (score=%.3f)", tech_class, specific_tags[0], score)
            return specific_tags[0], score, "rf_roboflow"
        return tech_class, tech_conf, "roboflow_technique"
    return None

def _check_rf_only(rf_result: Optional[Dict]) -> Optional[Tuple[str, float, str]]:
    if rf_result and rf_result.get("confidence", 0.0) >= _MIN_RF_CONF_HARD:
        pos_base = rf_result.get("position_base", rf_result.get("position", "unknown"))
        rf_conf = rf_result.get("confidence", 0.0)
        logger.debug("Rule 4: RF position '%s' (conf=%.2f)", pos_base, rf_conf)
        return pos_base, rf_conf, "random_forest"
    return None

def fuse_detections(
    rf_result: Optional[Dict],
    vision_result: Optional[Dict],
    technique_result: Optional[Dict],
    joint_angles: Optional[Dict] = None,
) -> Tuple[str, float, str]:
    """
    Fuse RF, Vision, and Roboflow technique predictions.
    Delegates to various rule-check methods to evaluate the outcome prioritizing heuristics.
    """
    tech_class = technique_result.get("technique") if technique_result else None
    tech_conf = float(technique_result.get("confidence", 0.0)) if technique_result else 0.0

    if res := _check_geometry_override(joint_angles): return res
    if res := _check_hard_position(rf_result): return res
    if res := _check_roboflow_submission(tech_class, tech_conf, joint_angles, rf_result): return res
    if res := _check_vision_override(vision_result): return res
    if res := _check_roboflow_rf_fusion(tech_class, tech_conf, rf_result): return res
    if res := _check_rf_only(rf_result): return res

    logger.debug("Confidence Gate final: no source passed thresholds → scramble")
    return "scramble", 0.0, "confidence_gate"
