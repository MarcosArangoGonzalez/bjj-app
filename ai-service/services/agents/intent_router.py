"""Intent classification for the agentic RAG system."""

_INTENT_RULES: dict[str, list[str]] = {
    "out_of_scope": [
        "weather", "tiempo hoy", "clima", "stock", "bitcoin", "crypto",
        "presidente", "politics", "política", "receta", "recipe", "football",
        "fútbol", "movie", "película",
    ],
    "video_debug": [
        "analiza", "analizar", "analízame", "corrige", "corregir", "corrígeme",
        "mi técnica", "mi video", "mi vídeo", "fallo en", "qué hago mal",
        "debug", "revisar mi", "revisa mi", "depura",
    ],
    "training_plan": [
        "plan de entrenamiento", "plan semanal", "rutina", "semana de entreno",
        "entrenamiento semanal", "programa", "sparring esta semana",
        "semanas", "sesiones por semana", "competición", "preparar mi",
    ],
    "recommendation": [
        "recomienda", "recomiéndame", "qué debería", "mejor técnica",
        "mejor posición", "qué técnica usar", "consejo", "tip",
    ],
    "technique_question": [
        "cómo", "como ", "qué es", "que es ", "explica", "diferencia entre",
        "cuándo", "cuando ", "por qué", "por que ", "enseñame", "enséñame",
        "how", "what is", "explain", "when to", "defender", "atacar", "mejorar",
    ],
}

_MIN_WORDS = 3


def classify_intent(query: str, has_publication_id: bool = False) -> str:
    q = query.lower().strip()

    if len(q.split()) < _MIN_WORDS:
        return "insufficient"

    if has_publication_id and any(x in q for x in _INTENT_RULES["video_debug"]):
        return "video_debug"

    for intent, keywords in _INTENT_RULES.items():
        for kw in keywords:
            if kw in q:
                return intent

    return "technique_question"
