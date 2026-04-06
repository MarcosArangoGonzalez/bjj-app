"""
BJJ domain knowledge constants — Phase 5D inference engine.

Defines the role mapping from ViCoS dataset suffixes and the compatibility
matrix between (RF position_base, role) pairs and Roboflow technique categories.
Used by the inference engine to discard physically impossible signal combinations.

ViCoS dataset suffix convention:
  - Dominant positions (mount, side_control, back, turtle):
      suffix 1 → ATTACKER_TOP (the grappler on top, attacking)
      suffix 2 → DEFENDER_BOTTOM (the grappler on the bottom, defending)
  - Guard positions (closed_guard, open_guard, half_guard):
      suffix 1 → ATTACKER_BOTTOM (the guard player, attacking from below)
      suffix 2 → DEFENDER_TOP (the passer, defending from above)
  - Neutral positions (5050_guard, standing, takedown): NEUTRAL

No I/O, no model loading — pure lookup tables.
"""

from typing import Set, Dict, List


# ---------------------------------------------------------------------------
# Role mapping — ViCoS suffix → semantic role
# ---------------------------------------------------------------------------

POSITION_ROLES: Dict[str, str] = {
    # Dominant positions: suffix 1 = attacker on top, suffix 2 = defender on bottom
    "mount1":        "ATTACKER_TOP",
    "mount2":        "DEFENDER_BOTTOM",
    "side_control1": "ATTACKER_TOP",
    "side_control2": "DEFENDER_BOTTOM",
    "back1":         "ATTACKER_TOP",
    "back2":         "DEFENDER_BOTTOM",
    "turtle1":       "ATTACKER_TOP",
    "turtle2":       "DEFENDER_BOTTOM",
    # Guard positions: suffix 1 = guard player (attacking from bottom),
    #                  suffix 2 = passer (defending from top)
    "closed_guard1": "ATTACKER_BOTTOM",
    "closed_guard2": "DEFENDER_TOP",
    "open_guard1":   "ATTACKER_BOTTOM",
    "open_guard2":   "DEFENDER_TOP",
    "half_guard1":   "ATTACKER_BOTTOM",
    "half_guard2":   "DEFENDER_TOP",
    # Neutral — neither player has a clear attacking advantage
    "5050_guard":    "NEUTRAL",
    "standing":      "NEUTRAL",
    "takedown1":     "NEUTRAL",
    "takedown2":     "NEUTRAL",
}


# ---------------------------------------------------------------------------
# Compatibility matrix
# Maps (position_base, role) → set of Roboflow technique classes
# that are physically possible for that role in that position.
#
# Roboflow model has 5 classes: sweep, guard_pass, takedown, joint_lock, choke
# DEFENDER_BOTTOM positions use set() because escapes/reguards are not
# modelled by the Roboflow 5-class classifier.
# ---------------------------------------------------------------------------

COMPATIBLE_TECHNIQUES: Dict[tuple, Set[str]] = {
    # ── Dominant positions ───────────────────────────────────────────────────
    ("mount",        "ATTACKER_TOP"):    {"joint_lock", "choke"},
    ("mount",        "DEFENDER_BOTTOM"): set(),
    ("side_control", "ATTACKER_TOP"):    {"joint_lock", "choke"},
    ("side_control", "DEFENDER_BOTTOM"): set(),
    ("back",         "ATTACKER_TOP"):    {"choke", "joint_lock"},
    ("back",         "DEFENDER_BOTTOM"): set(),
    ("turtle",       "ATTACKER_TOP"):    {"choke", "joint_lock"},
    ("turtle",       "DEFENDER_BOTTOM"): set(),
    # ── Guard positions ──────────────────────────────────────────────────────
    ("closed_guard", "ATTACKER_BOTTOM"): {"sweep", "joint_lock", "choke"},
    ("closed_guard", "DEFENDER_TOP"):    {"guard_pass"},
    ("open_guard",   "ATTACKER_BOTTOM"): {"sweep", "joint_lock"},
    ("open_guard",   "DEFENDER_TOP"):    {"guard_pass"},
    ("half_guard",   "ATTACKER_BOTTOM"): {"sweep", "joint_lock"},
    ("half_guard",   "DEFENDER_TOP"):    {"guard_pass"},
    # ── Neutral ──────────────────────────────────────────────────────────────
    ("5050_guard",   "NEUTRAL"):         {"joint_lock"},
    ("standing",     "NEUTRAL"):         {"takedown"},
    ("takedown",     "NEUTRAL"):         {"takedown"},
}


# ---------------------------------------------------------------------------
# Specific technique name lookup
# Maps (position_base, technique_class) → list of up to 4 BJJ technique names
# used as suggested_tags when the combination is compatible.
# ---------------------------------------------------------------------------

TECHNIQUE_TAGS: Dict[tuple, List[str]] = {
    ("mount", "joint_lock"):        ["armbar", "americana", "kimura"],
    ("mount", "choke"):             ["ezekiel_choke", "arm_triangle", "collar_choke"],
    ("side_control", "joint_lock"): ["americana", "kimura", "straight_armbar"],
    ("side_control", "choke"):      ["baseball_bat_choke", "arm_triangle"],
    ("back", "choke"):              ["rear_naked_choke", "bow_and_arrow", "collar_choke"],
    ("back", "joint_lock"):         ["kimura", "shoulder_lock"],
    ("closed_guard", "joint_lock"): ["armbar_from_guard", "triangle_armbar", "kimura"],
    ("closed_guard", "choke"):      ["triangle_choke", "guillotine", "ezekiel_choke"],
    ("closed_guard", "sweep"):      ["hip_bump_sweep", "scissor_sweep", "pendulum_sweep"],
    ("open_guard", "joint_lock"):   ["heel_hook", "ankle_lock", "toe_hold"],
    ("open_guard", "sweep"):        ["de_la_riva_sweep", "spider_guard_sweep", "berimbolo"],
    ("half_guard", "sweep"):        ["deep_half_sweep", "dogfight_sweep", "shaolin_sweep"],
    ("half_guard", "guard_pass"):   ["knee_slice", "smash_pass", "toreando"],
    ("5050_guard", "joint_lock"):   ["heel_hook", "ankle_lock", "kneebar"],
    ("turtle", "choke"):            ["darce_choke", "guillotine", "anaconda"],
    ("turtle", "joint_lock"):       ["kimura", "leg_lock"],
    ("standing", "takedown"):       ["double_leg", "single_leg", "hip_throw"],
    ("takedown", "takedown"):       ["double_leg", "single_leg", "foot_sweep"],
}


# ---------------------------------------------------------------------------
# Fallback tags — used when no technique signal is available (position only)
# ---------------------------------------------------------------------------

POSITION_FALLBACK_TAGS: Dict[str, List[str]] = {
    "mount":        ["Mount control", "High Mount", "Sumisión pendiente"],
    "side_control": ["Control lateral", "Transición pendiente"],
    "back":         ["Control de espalda", "Sumisión pendiente"],
    "closed_guard": ["Guardia cerrada", "Ataque pendiente"],
    "open_guard":   ["Guardia abierta", "Leg lock pendiente"],
    "half_guard":   ["Media guardia", "Barrido pendiente"],
    "5050_guard":   ["Guardia 50/50", "Heel hook pendiente"],
    "standing":     ["De pie", "Derribo pendiente"],
    "takedown":     ["Derribo en curso"],
    "turtle":       ["Posición de tortuga", "Choke pendiente"],
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_position_base(rf_position: str) -> str:
    """
    Strip numeric suffix from RF position name.

    Examples:
        "mount2"     → "mount"
        "mount1"     → "mount"
        "5050_guard" → "5050_guard"   (no suffix)
        ""           → ""
    """
    if not rf_position:
        return ""
    return rf_position.rstrip("12")


def get_role(rf_position: str) -> str:
    """
    Return the semantic role for a full RF position label.

    Uses the ViCoS suffix convention encoded in POSITION_ROLES.
    Returns "NEUTRAL" for unknown or suffix-free labels.

    Examples:
        "mount1"        → "ATTACKER_TOP"
        "closed_guard2" → "DEFENDER_TOP"
        "5050_guard"    → "NEUTRAL"
        ""              → "NEUTRAL"
    """
    return POSITION_ROLES.get(rf_position or "", "NEUTRAL")


def validate_inference(position: str, technique: str, role: str = "NEUTRAL") -> bool:
    """
    Return True if technique is physically compatible with position AND role.

    Looks up (position_base, role) in COMPATIBLE_TECHNIQUES.
    Fallback: if the exact role has no entry, tries NEUTRAL for the same base
    to avoid over-discarding when role detection is uncertain.

    Args:
        position:  RF position label (e.g. "mount1", "closed_guard2")
        technique: Roboflow technique class (e.g. "joint_lock", "sweep")
        role:      Semantic role — "ATTACKER_TOP" | "DEFENDER_BOTTOM" |
                   "ATTACKER_BOTTOM" | "DEFENDER_TOP" | "NEUTRAL"
    """
    pos_base = get_position_base(position)
    compatible = COMPATIBLE_TECHNIQUES.get((pos_base, role), set())
    # Fallback to NEUTRAL set when role has no explicit entry
    if not compatible and role != "NEUTRAL":
        compatible = COMPATIBLE_TECHNIQUES.get((pos_base, "NEUTRAL"), set())
    return technique in compatible
