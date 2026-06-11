import re

TECHNIQUE_ALIASES: dict[str, str] = {
    "guardia cerrada": "closed_guard",
    "closed guard": "closed_guard",
    "llave recta": "armbar",
    "llave recta de brazo": "armbar",
    "arm bar": "armbar",
    "triangulo": "triangle",
    "triangle choke": "triangle",
    "triangle_choke": "triangle",
    "guillotina": "guillotine",
    "guillotine choke": "guillotine",
    "estrangulamiento trasero": "rear_naked_choke",
    "rear naked choke": "rear_naked_choke",
    "rnc": "rear_naked_choke",
    "kimura lock": "kimura",
    "americana lock": "americana",
    "heel hook": "heel_hook",
    "kneebar": "knee_bar",
    "knee bar": "knee_bar",
    "berimbolo": "berimbolo",
    "single leg": "single_leg",
    "single_leg takedown": "single_leg",
    "double leg": "double_leg",
    "double_leg takedown": "double_leg",
    "hip throw": "hip_throw",
    "guard pass": "guard_pass",
    "arm triangle": "arm_triangle",
    "arm triangle choke": "arm_triangle",
    "d'arce": "darce",
    "anaconda choke": "anaconda",
    "butterfly guard": "butterfly_guard",
    "half guard": "half_guard",
    "de la riva": "de_la_riva",
    "dela riva": "de_la_riva",
    "spider guard": "spider_guard",
    "x guard": "x_guard",
    "mount": "mount",
    "side control": "side_control",
    "back mount": "back_mount",
    "back take": "back_take",
    "turtle": "turtle",
    "north south": "north_south",
}

CATEGORY_ALIASES: dict[str, str] = {
    "submission": "submission",
    "sumisión": "submission",
    "sumision": "submission",
    "guard": "guard",
    "guardia": "guard",
    "guard pass": "guard_pass",
    "pase de guardia": "guard_pass",
    "takedown": "takedown",
    "derribo": "takedown",
    "sweep": "sweep",
    "barrido": "sweep",
    "position": "position",
    "posición": "position",
    "posicion": "position",
    "transition": "transition",
    "transición": "transition",
    "transicion": "transition",
    "escape": "escape",
    "escapar": "escape",
    "escaparse": "escape",
    "escapar del": "escape",
    "salir del": "escape",
    "defense": "defense",
    "defensa": "defense",
    "defender": "defense",
}


def _to_key(value: str) -> str:
    return re.sub(r"[\s_-]+", " ", value.strip().lower())


def normalize_technique(value: str | None) -> str | None:
    if not value:
        return None
    key = _to_key(value)
    result = TECHNIQUE_ALIASES.get(key)
    if result:
        return result
    return re.sub(r"\s+", "_", key)


def normalize_category(value: str | None) -> str | None:
    if not value:
        return None
    key = _to_key(value)
    result = CATEGORY_ALIASES.get(key)
    if result:
        return result
    return re.sub(r"\s+", "_", key)
