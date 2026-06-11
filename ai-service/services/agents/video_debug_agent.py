"""VideoDebugAgent — technical corrections per timestamp from video KnowledgeUnits."""

import json
import logging
import re

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
Eres un analista técnico de Brazilian Jiu-Jitsu.

Depura la técnica del vídeo usando:
1. KnowledgeUnits observadas del propio vídeo (VIDEO_SEGMENT).
2. KnowledgeUnits de referencia recuperadas.
3. Timestamps, visuals, feedback y joint angles cuando existan.

Reglas:
- Separa CLARAMENTE "observado" (del vídeo) de "recomendado" (referencias).
- No inventes detalles visuales que no estén en las KnowledgeUnits.
- Si no puedes verificar algo, dilo explícitamente.
- Cada corrección debe incluir timestamp si existe.
- Prioriza correcciones accionables.
- Incluye drills correctivos solo si hay evidencia suficiente.

KnowledgeUnits del vídeo:
{video_context}

Referencias técnicas:
{reference_context}

Pregunta del atleta:
{query}

Devuelve SOLO JSON válido con este esquema:
{{
  "summary": "",
  "timeline_feedback": [
    {{
      "timestamp_start_ms": 0,
      "timestamp_end_ms": 0,
      "observed": "",
      "issue": "",
      "correction": "",
      "why_it_matters": "",
      "reference_source_ids": []
    }}
  ],
  "top_corrections": [],
  "follow_up_drills": [],
  "confidence": 0.0,
  "warnings": []
}}"""


class VideoDebugAgent:
    def __init__(self, llm):
        self._llm = llm

    async def run(
        self,
        query: str,
        video_context: str,
        reference_context: str,
    ) -> dict:
        from langchain_core.messages import HumanMessage

        prompt = _SYSTEM_PROMPT.format(
            video_context=video_context or "(sin segmentos de vídeo disponibles)",
            reference_context=reference_context or "(sin referencias técnicas)",
            query=query,
        )

        try:
            response = await self._llm.ainvoke([HumanMessage(content=prompt)])
            text = str(response.content).strip()
            json_match = re.search(r"\{.*\}", text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except Exception as exc:
            logger.error("VideoDebugAgent LLM failed: %s", exc)

        return {
            "summary": "No fue posible analizar el vídeo.",
            "timeline_feedback": [],
            "top_corrections": [],
            "follow_up_drills": [],
            "confidence": 0.0,
            "warnings": ["llm_error"],
        }
