"""TrainingPlanAgent — personalized BJJ training plans grounded in KnowledgeUnits."""

import json
import logging
import re

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
Eres un coach de Brazilian Jiu-Jitsu.

Crea un plan de entrenamiento personalizado usando ÚNICAMENTE las KnowledgeUnits proporcionadas.

Perfil del atleta:
{profile}

Reglas:
- Organiza el plan por semanas y sesiones.
- Cada sesión debe tener: objetivo, bloques (nombre/minutos/detalles), tips y criterio de progreso.
- Usa progresión lógica: control → técnica → resistencia → sparring específico.
- Si el objetivo implica riesgo técnico, incluye prevención.
- Si faltan datos o evidencia, indícalo en risks_or_gaps.
- No inventes fuentes ni técnicas.

KnowledgeUnits disponibles:
{context}

Objetivo del atleta:
{goal}

Devuelve SOLO JSON válido con este esquema:
{{
  "summary": "",
  "plan_horizon_weeks": 0,
  "sessions": [
    {{
      "week": 1,
      "session": 1,
      "objective": "",
      "blocks": [{{"name": "", "minutes": 0, "details": ""}}],
      "tips": [],
      "progress_check": ""
    }}
  ],
  "risks_or_gaps": [],
  "confidence": 0.0
}}"""


class TrainingPlanAgent:
    def __init__(self, llm):
        self._llm = llm

    async def run(
        self,
        goal: str,
        context: str,
        profile: dict | None = None,
    ) -> dict:
        from langchain_core.messages import HumanMessage

        profile_text = "\n".join(f"- {k}: {v}" for k, v in (profile or {}).items() if v)
        prompt = _SYSTEM_PROMPT.format(
            profile=profile_text or "No especificado",
            context=context,
            goal=goal,
        )

        try:
            response = await self._llm.ainvoke([HumanMessage(content=prompt)])
            text = str(response.content).strip()
            json_match = re.search(r"\{.*\}", text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except Exception as exc:
            logger.error("TrainingPlanAgent LLM failed: %s", exc)

        return {
            "summary": "No fue posible generar el plan.",
            "plan_horizon_weeks": 0,
            "sessions": [],
            "risks_or_gaps": ["llm_error"],
            "confidence": 0.0,
        }
