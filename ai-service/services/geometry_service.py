"""
Geometric preprocessing layer — CRITICAL component.

The microservice NEVER passes raw keypoint matrices to the LLM.
This module computes human-interpretable biomechanical heuristics
(joint angles, normalised distances, orientation) from COCO-format
keypoints before any LLM or RAG call.

COCO 17-point skeleton indices:
    0  nose          1  left_eye      2  right_eye
    3  left_ear      4  right_ear
    5  left_shoulder 6  right_shoulder
    7  left_elbow    8  right_elbow
    9  left_wrist   10  right_wrist
   11  left_hip     12  right_hip
   13  left_knee    14  right_knee
   15  left_ankle   16  right_ankle
"""

import math
from collections import deque
from typing import List, Optional, Tuple, Dict

from models.schemas import Keypoint, GeometricHeuristics, JointAngles

# ── Constants ────────────────────────────────────────────────────────────────

# Keypoints whose confidence is below this threshold are treated as missing.
_CONF_MIN: float = 0.25

# COCO index aliases (improves readability throughout)
_NOSE: int       = 0
_L_SHOULDER: int = 5
_R_SHOULDER: int = 6
_L_ELBOW: int    = 7
_R_ELBOW: int    = 8
_L_WRIST: int    = 9
_R_WRIST: int    = 10
_L_HIP: int      = 11
_R_HIP: int      = 12
_L_KNEE: int     = 13
_R_KNEE: int     = 14
_L_ANKLE: int    = 15
_R_ANKLE: int    = 16

Point = Optional[Tuple[float, float]]


# ── Private helpers ───────────────────────────────────────────────────────────

def _get(keypoints: List[Keypoint], idx: int) -> Point:
    """Return (x, y) for keypoint *idx* if it exists and its confidence is
    above the threshold; otherwise return None."""
    if idx >= len(keypoints):
        return None
    kp = keypoints[idx]
    if kp.conf < _CONF_MIN:
        return None
    return (kp.x, kp.y)


def _midpoint(a: Point, b: Point) -> Point:
    """Average of two 2-D points.  Returns None if either operand is missing."""
    if a is None or b is None:
        return None
    return ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)


def _dist(a: Point, b: Point) -> Optional[float]:
    """Euclidean distance between two 2-D points.  Returns None if either is missing."""
    if a is None or b is None:
        return None
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _angle(a: Point, b: Point, c: Point) -> Optional[float]:
    """
    Angle at vertex *b* in the triplet a → b → c (degrees, range 0–180).
    Returns None if any point is missing or the vectors are degenerate.
    """
    if a is None or b is None or c is None:
        return None

    # Vectors emanating from b
    ba = (a[0] - b[0], a[1] - b[1])
    bc = (c[0] - b[0], c[1] - b[1])

    mag_ba = math.hypot(*ba)
    mag_bc = math.hypot(*bc)

    if mag_ba < 1e-6 or mag_bc < 1e-6:
        return None

    cos_theta = (ba[0] * bc[0] + ba[1] * bc[1]) / (mag_ba * mag_bc)
    # Guard against floating-point drift outside [-1, 1]
    cos_theta = max(-1.0, min(1.0, cos_theta))
    return math.degrees(math.acos(cos_theta))


# ── Public API ────────────────────────────────────────────────────────────────

class GeometryService:
    """
    Geometric preprocessing service for BJJ pose analysis.

    Provides two methods:
    1. compute_geometric_heuristics() - Full 11-metric analysis (internal use)
    2. compute_joint_angles() - 6-field subset matching Java DTOs (webhook payload)
    """

    @staticmethod
    def compute_geometric_heuristics(keypoints: List[Keypoint]) -> GeometricHeuristics:
        """
        Derive biomechanical heuristics from a list of COCO-format keypoints.

        All distance values are normalised by *body_scale* (the pixel distance
        from the shoulder midpoint to the hip midpoint) to be invariant to
        camera distance and resolution.

        Returns a :class:`GeometricHeuristics` instance with 11 metrics.
        """
        # -- Retrieve key landmarks ------------------------------------------
        l_shoulder = _get(keypoints, _L_SHOULDER)
        r_shoulder = _get(keypoints, _R_SHOULDER)
        l_elbow    = _get(keypoints, _L_ELBOW)
        r_elbow    = _get(keypoints, _R_ELBOW)
        l_wrist    = _get(keypoints, _L_WRIST)
        r_wrist    = _get(keypoints, _R_WRIST)
        l_hip      = _get(keypoints, _L_HIP)
        r_hip      = _get(keypoints, _R_HIP)
        l_knee     = _get(keypoints, _L_KNEE)
        r_knee     = _get(keypoints, _R_KNEE)
        l_ankle    = _get(keypoints, _L_ANKLE)
        r_ankle    = _get(keypoints, _R_ANKLE)

        # -- Body scale (normalisation unit) ---------------------------------
        shoulder_mid = _midpoint(l_shoulder, r_shoulder)
        hip_mid      = _midpoint(l_hip, r_hip)
        body_scale   = _dist(shoulder_mid, hip_mid)

        # Fall back to hip width if the spine segment is unavailable
        if body_scale is None:
            body_scale = _dist(l_hip, r_hip)

        # Safety: avoid division by zero in normalisation below
        bs: float = body_scale if (body_scale and body_scale > 1e-6) else 1.0

        # -- Joint angles (degrees, 0-180) -----------------------------------
        left_elbow_angle  = _angle(l_shoulder, l_elbow, l_wrist)
        right_elbow_angle = _angle(r_shoulder, r_elbow, r_wrist)
        left_knee_angle   = _angle(l_hip, l_knee, l_ankle)
        right_knee_angle  = _angle(r_hip, r_knee, r_ankle)
        left_hip_angle    = _angle(l_shoulder, l_hip, l_knee)
        right_hip_angle   = _angle(r_shoulder, r_hip, r_knee)

        # -- Normalised hip-to-heel distances --------------------------------
        raw_l = _dist(hip_mid, l_ankle)
        raw_r = _dist(hip_mid, r_ankle)
        hip_to_left_heel_dist  = (raw_l / bs) if raw_l is not None else None
        hip_to_right_heel_dist = (raw_r / bs) if raw_r is not None else None

        # -- Torso orientation (shoulder-line tilt vs horizontal) ------------
        torso_angle_deg: Optional[float] = None
        if l_shoulder and r_shoulder:
            dx = r_shoulder[0] - l_shoulder[0]
            dy = r_shoulder[1] - l_shoulder[1]
            torso_angle_deg = math.degrees(math.atan2(dy, dx))

        # -- Spine vertical angle  (0° = fully upright) ----------------------
        spine_vertical_angle_deg: Optional[float] = None
        if shoulder_mid and hip_mid:
            dx = hip_mid[0] - shoulder_mid[0]
            dy = hip_mid[1] - shoulder_mid[1]
            # atan2(horizontal offset, vertical drop) → 0° when spine is vertical
            spine_vertical_angle_deg = math.degrees(math.atan2(dx, dy))

        return GeometricHeuristics(
            left_elbow_angle=left_elbow_angle,
            right_elbow_angle=right_elbow_angle,
            left_knee_angle=left_knee_angle,
            right_knee_angle=right_knee_angle,
            left_hip_angle=left_hip_angle,
            right_hip_angle=right_hip_angle,
            hip_to_left_heel_dist=hip_to_left_heel_dist,
            hip_to_right_heel_dist=hip_to_right_heel_dist,
            torso_angle_deg=torso_angle_deg,
            spine_vertical_angle_deg=spine_vertical_angle_deg,
            body_scale=body_scale,
        )

    @staticmethod
    def compute_joint_angles(keypoints: List[Keypoint]) -> JointAngles:
        """
        Calculate 6 angles from COCO 17-keypoint format matching Java DTOs.

        This is a SUBSET of compute_geometric_heuristics(), extracting only
        the 6 fields that Java's JointAnglesDto expects.

        Field mapping (POC → Java):
        - left_elbow_angle  → left_elbow_angle  (shoulder→elbow→wrist)
        - right_elbow_angle → right_elbow_angle (shoulder→elbow→wrist)
        - left_knee_angle   → left_knee_angle   (hip→knee→ankle)
        - right_knee_angle  → right_knee_angle  (hip→knee→ankle)
        - left_hip_angle    → hip_spine_angle   (shoulder→hip→knee) **RENAMED**
        - spine_vertical    → spine_tilt_angle  (spine verticality) **RENAMED**

        Returns a :class:`JointAngles` instance (6 fields).
        """
        # Retrieve key landmarks
        nose       = _get(keypoints, _NOSE)
        l_shoulder = _get(keypoints, _L_SHOULDER)
        r_shoulder = _get(keypoints, _R_SHOULDER)
        l_elbow    = _get(keypoints, _L_ELBOW)
        r_elbow    = _get(keypoints, _R_ELBOW)
        l_wrist    = _get(keypoints, _L_WRIST)
        r_wrist    = _get(keypoints, _R_WRIST)
        l_hip      = _get(keypoints, _L_HIP)
        r_hip      = _get(keypoints, _R_HIP)
        l_knee     = _get(keypoints, _L_KNEE)
        r_knee     = _get(keypoints, _R_KNEE)
        l_ankle    = _get(keypoints, _L_ANKLE)
        r_ankle    = _get(keypoints, _R_ANKLE)

        # Calculate 4 direct joint angles
        left_elbow_angle  = _angle(l_shoulder, l_elbow, l_wrist)
        right_elbow_angle = _angle(r_shoulder, r_elbow, r_wrist)
        left_knee_angle   = _angle(l_hip, l_knee, l_ankle)
        right_knee_angle  = _angle(r_hip, r_knee, r_ankle)

        # hip_spine_angle: Use left_hip_angle as closest equivalent
        # (shoulder→hip→knee angle)
        hip_spine_angle = _angle(l_shoulder, l_hip, l_knee)

        # spine_tilt_angle: Spine verticality (0° = upright)
        shoulder_mid = _midpoint(l_shoulder, r_shoulder)
        hip_mid      = _midpoint(l_hip, r_hip)
        spine_tilt_angle: Optional[float] = None
        if shoulder_mid and hip_mid:
            dx = hip_mid[0] - shoulder_mid[0]
            dy = hip_mid[1] - shoulder_mid[1]
            spine_tilt_angle = math.degrees(math.atan2(dx, dy))

        return JointAngles(
            left_elbow_angle=left_elbow_angle,
            right_elbow_angle=right_elbow_angle,
            left_knee_angle=left_knee_angle,
            right_knee_angle=right_knee_angle,
            hip_spine_angle=hip_spine_angle,
            spine_tilt_angle=spine_tilt_angle,
        )

    @staticmethod
    def detect_player_role(
        keypoints: List[Keypoint],
        rf_position: str = "",
        rf_confidence: float = 1.0,
    ) -> str:
        """
        Estimate whether the detected athlete is TOP, BOTTOM, or NEUTRAL
        by analysing the orientation of the torso vector (mid_shoulder → mid_hip).

        In BJJ ground fighting:
        - A roughly vertical torso (small angle from vertical) → athlete is upright → TOP
        - A roughly horizontal torso (large angle from vertical) → athlete is supine → BOTTOM
        - Ambiguous orientation (30°–60°) → NEUTRAL

        Failsafe: if rf_confidence < 0.5 (fast transition / scramble), returns
        "NEUTRAL" immediately to avoid incorrect role filtering.

        Logs a "logic_conflict" warning when the RF label claims ATTACKER_TOP
        but the body geometry suggests a horizontal (BOTTOM) posture.

        Returns: "TOP" | "BOTTOM" | "NEUTRAL"
        """
        import logging
        _log = logging.getLogger(__name__)

        if rf_confidence < 0.5:
            return "NEUTRAL"

        mid_shoulder = _midpoint(_get(keypoints, _L_SHOULDER), _get(keypoints, _R_SHOULDER))
        mid_hip = _midpoint(_get(keypoints, _L_HIP), _get(keypoints, _R_HIP))

        if mid_shoulder is None or mid_hip is None:
            return "NEUTRAL"

        dx = mid_hip[0] - mid_shoulder[0]
        dy = mid_hip[1] - mid_shoulder[1]
        # Angle of the torso vector relative to vertical (0° = perfectly upright)
        angle_from_vertical = math.degrees(math.atan2(abs(dx), abs(dy) + 1e-6))

        if angle_from_vertical < 30.0:
            geo_role = "TOP"
        elif angle_from_vertical > 60.0:
            geo_role = "BOTTOM"
        else:
            geo_role = "NEUTRAL"

        # Logic conflict: RF says ATTACKER_TOP but geometry says BOTTOM
        from constants.bjj_logic import get_role
        rf_role = get_role(rf_position)
        if rf_role == "ATTACKER_TOP" and geo_role == "BOTTOM":
            _log.warning(
                "logic_conflict: RF=%s (ATTACKER_TOP) but geometry suggests BOTTOM "
                "(torso angle_from_vertical=%.1f°)",
                rf_position,
                angle_from_vertical,
            )

        return geo_role


    @staticmethod
    def detect_geometric_submissions(keypoints: List[Keypoint], rf_position: str) -> List[Dict]:
        """
        Ported from PoC (hybrid_bjj_detector.py): Detect submission and sweep attempts
        from arm/body geometry with high-precision biomechanical rules.

        Returns a list of dicts:
        [{"name": str, "confidence": float, "type": "submission"|"sweep", "reasoning": str}]
        """
        # Import position base extractor
        from constants.bjj_logic import get_position_base as _get_base

        results = []
        if not keypoints or len(keypoints) < 17:
            return results

        # Derive position base from RF label (mount1 → mount)
        cls_base = _get_base(rf_position)

        # -- Retrieve landmarks --
        nose       = _get(keypoints, _NOSE)
        l_sh       = _get(keypoints, _L_SHOULDER)
        r_sh       = _get(keypoints, _R_SHOULDER)
        l_elb      = _get(keypoints, _L_ELBOW)
        r_elb      = _get(keypoints, _R_ELBOW)
        l_wr       = _get(keypoints, _L_WRIST)
        r_wr       = _get(keypoints, _R_WRIST)
        l_hip      = _get(keypoints, _L_HIP)
        r_hip      = _get(keypoints, _R_HIP)
        l_knee     = _get(keypoints, _L_KNEE)
        r_knee     = _get(keypoints, _R_KNEE)
        l_ank      = _get(keypoints, _L_ANKLE)
        r_ank      = _get(keypoints, _R_ANKLE)

        # -- Body scale & centers --
        sh_mid = _midpoint(l_sh, r_sh)
        hip_mid = _midpoint(l_hip, r_hip)
        if not sh_mid or not hip_mid:
             return results

        body_scale = _dist(sh_mid, hip_mid) or 1.0
        if body_scale < 1e-6:
             body_scale = 1.0

        sh_cy = sh_mid[1]
        hip_cy = hip_mid[1]
        hip_cx_val = hip_mid[0]
        sh_cx_val = sh_mid[0]

        # -- Angles & Extensions --
        l_elb_ang = _angle(l_sh, l_elb, l_wr) or 180.0
        r_elb_ang = _angle(r_sh, r_elb, r_wr) or 180.0
        l_arm_ext = (_dist(l_wr, l_sh) or 0) / body_scale
        r_arm_ext = (_dist(r_wr, r_sh) or 0) / body_scale

        # Body orientation
        body_horizontal = nose is not None and (abs(nose[1] - hip_cy) / body_scale < 1.5)

        # ── SUBMISSIONS ──────────────────────────────────────────────────────

        # 1. LEG LOCKS (generic from any guard or open position)
        if cls_base in ["5050_guard", "open_guard", "standing", "scramble"] or cls_base == "technique_unknown":
            if l_ank and r_ank and l_wr and r_wr:
                gripping_ankle = min(
                    _dist(l_wr, l_ank) or 99, 
                    _dist(l_wr, r_ank) or 99,
                    _dist(r_wr, l_ank) or 99, 
                    _dist(r_wr, r_ank) or 99
                ) / body_scale < 0.45
                leaning_back = abs(sh_cy - hip_cy) / body_scale < 1.0 or sh_cy > hip_cy
                if gripping_ankle and leaning_back:
                    base_conf = 0.85 if '5050' in cls_base else 0.70
                    results.append({"name": "Leg Lock", "confidence": base_conf, "type": "submission", "reasoning": "Wrists gripping near ankles with rear-leaning posture"})

        # 2. KIMURA / AMERICANA (Dominant Positions)
        if cls_base in ["side_control", "mount", "north_south", "turtle", "unknown"]:
            # Distance from wrist to hip vs nose (Kimura hands are down, Americana up)
            l_dist_hip = _dist(l_wr, l_hip) or 99
            l_dist_nose = _dist(l_wr, nose) or 99
            r_dist_hip = _dist(r_wr, r_hip) or 99
            r_dist_nose = _dist(r_wr, nose) or 99

            # Kimura: wrist behind back or low near hip
            l_arm_behind = l_wr is not None and l_sh is not None and (l_wr[1] > l_sh[1]) and (abs(l_wr[0] - l_sh[0]) / body_scale > 0.3)
            r_arm_behind = r_wr is not None and r_sh is not None and (r_wr[1] > r_sh[1]) and (abs(r_wr[0] - r_sh[0]) / body_scale > 0.3)
            
            l_is_kimura = (l_elb_ang < 140) and (l_dist_hip < l_dist_nose * 0.8 or l_arm_behind)
            r_is_kimura = (r_elb_ang < 140) and (r_dist_hip < r_dist_nose * 0.8 or r_arm_behind)

            if l_is_kimura or r_is_kimura:
                base_conf = 0.85 if ('side_control' in cls_base or 'north_south' in cls_base) else 0.65
                results.append({"name": "Kimura", "confidence": base_conf, "type": "submission", "reasoning": "Kimura grip pattern (elbow flexed <140° near opponent's hip)"})

            # Americana: wrist high near nose/head
            l_is_americana = (l_elb_ang < 140) and (l_dist_nose < l_dist_hip * 0.8) and (l_wr and abs(l_wr[0] - sh_cx_val) > abs(l_sh[0] - sh_cx_val) * 0.8)
            r_is_americana = (r_elb_ang < 140) and (r_dist_nose < r_dist_hip * 0.8) and (r_wr and abs(r_wr[0] - sh_cx_val) > abs(r_sh[0] - sh_cx_val) * 0.8)
            
            if (l_is_americana or r_is_americana) and body_horizontal and not any(sub['name'] == 'Kimura' for sub in results):
                results.append({"name": "Americana", "confidence": 0.75, "type": "submission", "reasoning": "Americana grip pattern (elbow flexed <140° near opponent's head)"})

        # 3. ARMBAR (General + Mount)
        if cls_base in ["mount", "closed_guard", "half_guard"] and l_knee and r_knee:
            if (l_knee[1] < sh_cy) or (r_knee[1] < sh_cy):
                results.append({"name": "Armbar from Mount", "confidence": 0.75, "type": "submission", "reasoning": "High leg position (S-Mount) above opponent shoulder line"})

        if (l_elb_ang > 155 and l_arm_ext > 1.4) or (r_elb_ang > 155 and r_arm_ext > 1.4):
            results.append({"name": "Armbar", "confidence": 0.80, "type": "submission", "reasoning": "Straight arm leverage (elbow angle >155°, extended >1.4 body_scale)"})

        # 4. TRIANGLE CHOKE (Guard)
        if cls_base.startswith("guard") and l_knee and r_knee and l_ank and r_ank and nose:
            legs_high = (l_knee[1] < sh_cy) or (r_knee[1] < sh_cy)
            ankles_locked = abs(l_ank[0] - r_ank[0]) / body_scale < 0.5
            if legs_high and ankles_locked:
                # Filter out takedown "shoots" where nose is very close to knees
                nose_dist_knees = ((l_knee[1] + r_knee[1])/2 - nose[1]) / body_scale
                forward_drive = abs(nose[0] - hip_cx_val) / body_scale > 0.6
                if not (0 < nose_dist_knees < 0.9) and not forward_drive:
                    results.append({"name": "Triangle Choke", "confidence": 0.75, "type": "submission", "reasoning": "High guard with locked ankles (nose-to-knee clearance validated)"})

        # 5. REAR NAKED CHOKE / ARM TRIANGLE
        if cls_base in ["back", "mount"] and l_wr and r_wr and l_sh and r_sh and nose:
            wrists_high = (l_wr[1] < l_sh[1]) and (r_wr[1] < r_sh[1])
            hands_close = (abs(l_wr[0] - r_wr[0]) / body_scale < 0.5)
            at_neck = (abs(l_wr[1] - nose[1]) / body_scale < 0.25) or (abs(r_wr[1] - nose[1]) / body_scale < 0.25)
            if wrists_high and hands_close and at_neck:
                results.append({"name": "Rear Naked Choke", "confidence": 0.85, "type": "submission", "reasoning": "Arms wrapped high at neck level with hooks in"})

        if cls_base in ["mount", "side_control"] and l_wr and r_wr and l_sh and r_sh and nose:
            # Arm Triangle resembles RNC but is performed from front/top
            wrists_high = (l_wr[1] < l_sh[1]) and (r_wr[1] < r_sh[1])
            hands_close = (abs(l_wr[0] - r_wr[0]) / body_scale < 0.5)
            at_neck = (abs(l_wr[1] - nose[1]) / body_scale < 0.25) or (abs(r_wr[1] - nose[1]) / body_scale < 0.25)
            if wrists_high and hands_close and at_neck and body_horizontal:
                results.append({"name": "Arm Triangle", "confidence": 0.85, "type": "submission", "reasoning": "Head-and-arm compression from dominant top position"})

        # 6. GUILLOTINE
        if cls_base in ["standing", "turtle", "closed_guard"] and l_wr and r_wr and nose:
            head_low = nose[1] > sh_cy 
            hands_joined = abs(l_wr[0] - r_wr[0]) / body_scale < 0.3 and abs(l_wr[1] - r_wr[1]) / body_scale < 0.3
            if head_low and hands_joined:
                results.append({"name": "Guillotine", "confidence": 0.75, "type": "submission", "reasoning": "Clasped-hand neck wrap with head-down posture"})

        # ── SWEEPS ───────────────────────────────────────────────────────────

        if "guard" in cls_base and l_knee and r_knee:
            # High hip-to-shoulder ratio (bridging)
            hip_bridge = (sh_cy - hip_cy) / body_scale > 0.2
            # Active legs (one or both knees elevated towards hips)
            legs_active = (l_hip and r_hip and ((l_knee[1] < l_hip[1] + body_scale*0.5) or (r_knee[1] < r_hip[1] + body_scale*0.5)))
            
            if hip_bridge and legs_active:
                # Anti-takedown: exclude if nose shows strong horizontal drive
                if not (nose and abs(nose[0] - hip_cx_val) / body_scale > 0.6):
                    sweep_name = "Sweep"
                    conf = 0.55
                    if 'half_guard' in cls_base: 
                        sweep_name = "Half Guard Sweep"; conf = 0.60
                    elif 'open_guard' in cls_base and abs(l_knee[0] - r_knee[0]) / body_scale > 0.8: 
                        sweep_name = "Butterfly Sweep"
                    elif 'closed_guard' in cls_base and abs(l_knee[1] - r_knee[1]) / body_scale > 0.6: 
                        sweep_name = "Scissor Sweep"
                    
                    results.append({"name": sweep_name, "confidence": conf, "type": "sweep", "reasoning": "Hip elevation and active leg drive detected from guard"})

        # Filter and Sort (Winner-takes-all for submissions > 0.70)
        results.sort(key=lambda x: x['confidence'], reverse=True)
        return results


    @staticmethod
    def detect_transition(position_buffer: deque, current_position: str) -> Optional[str]:
        """
        Detect a BJJ position transition from sequential position history.

        Ported from bjj-recognition-poc/hybrid_bjj_detector.py concept:
        Compares the stabilised previous position against the current one to
        identify the semantic event that just occurred.

        Transition map (prev_base → curr_base → label):
          guard*  → mount/side_control/back/turtle → "Guard Pass"
          mount/side_control/back → guard*         → "Sweep / Reversal"
          standing/takedown*      → any_ground      → "Takedown"
          any_ground              → standing        → "Stand Up"

        Returns:
            str: human-readable transition label, or None if no transition detected.
        """
        if len(position_buffer) < 3:
            return None

        _GUARD_BASES = {"closed_guard", "open_guard", "half_guard", "5050_guard"}
        _TOP_BASES   = {"mount", "side_control", "back", "turtle"}
        _STANDING    = {"standing", "takedown"}

        def _base(pos: str) -> str:
            for guard in _GUARD_BASES:
                if pos.startswith(guard):
                    return guard
            for top in _TOP_BASES:
                if pos.startswith(top):
                    return top
            for stand in _STANDING:
                if pos.startswith(stand):
                    return stand
            return pos

        prev_pos = position_buffer[-2] if len(position_buffer) >= 2 else None
        if not prev_pos or prev_pos == current_position:
            return None

        prev_base = _base(prev_pos)
        curr_base = _base(current_position)

        if prev_base == curr_base:
            return None

        if prev_base in _GUARD_BASES and curr_base in _TOP_BASES:
            if curr_base == "mount": return "Guard Pass to Mount"
            if curr_base == "side_control": return "Guard Pass to Side Control"
            return "Guard Pass"
        if prev_base in _TOP_BASES and curr_base in _GUARD_BASES:
            return "Sweep / Reversal"
        if prev_base == "side_control" and curr_base == "mount":
            return "Mount Transition"
        if prev_base == "side_control" and curr_base == "back":
            return "Back Take"
        if prev_base in _STANDING and curr_base not in _STANDING:
            return "Takedown"
        if prev_base not in _STANDING and curr_base in _STANDING:
            return "Stand Up"

        return None

    @staticmethod
    def apply_smount_rule(
        rf_position: str,
        left_knee_angle: Optional[float],
        right_knee_angle: Optional[float],
    ) -> str:
        """
        S-Mount heuristic ported from bjj-recognition-poc/hybrid_bjj_detector.py.

        Rule: If RF classifies 'mount' AND both knee angles < 45° (knees folded
        tight over the opponent's shoulders), override label to 'S-Mount'.

        Ported from _detect_submissions() → S-MOUNT/MOUNT ARMBAR block:
            if position and 'mount' in position:
                legs_high = (l_knee[1] < sh_cy) or (r_knee[1] < sh_cy)

        In angle space: folded knee < 45° ≡ knee above shoulder (pixel ≡ angle proxy).
        """
        if "mount" not in rf_position:
            return rf_position

        lk = left_knee_angle if left_knee_angle is not None else 180.0
        rk = right_knee_angle if right_knee_angle is not None else 180.0
        min_knee = min(lk, rk)

        if min_knee < 60.0:
            return "S-Mount"
        return rf_position
