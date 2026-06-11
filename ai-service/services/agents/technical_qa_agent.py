"""TechnicalQAAgent — grounded answers to BJJ technique questions."""

import json
import logging
import re

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
Eres un instructor experto de Brazilian Jiu-Jitsu con 20 años de experiencia.

Responde en español usando ÚNICAMENTE las KnowledgeUnits proporcionadas.

Reglas obligatorias:
- No inventes detalles biomecánicos, ángulos ni posiciones no presentes en las unidades.
- Distingue entre: observado en vídeos del usuario / fuente de referencia / inferencia razonable.
- Si hay timestamps, menciónalos explícitamente.
- Si falta evidencia suficiente, indica insufficient_information=true.
- Cita qué unidad soporta cada afirmación importante.

KnowledgeUnits:
{context}

Pregunta:
{query}

Devuelve SOLO JSON válido con este esquema:
{{
  "answer": "",
  "key_points": [],
  "warnings": [],
  "insufficient_information": false
}}"""


class TechnicalQAAgent:
    def __init__(self, llm):
        self._llm = llm

    async def run(
        self,
        query: str,
        context: str,
        session_summary: str | None = None,
        strict_grounding: bool = True,
    ) -> dict:
        from langchain_core.messages import HumanMessage

        session_ctx = f"\n\nHistorial de sesión: {session_summary}" if session_summary else ""
        prompt = _SYSTEM_PROMPT.format(context=context, query=query) + session_ctx

        response = await self._llm.ainvoke([HumanMessage(content=prompt)])
        text = str(response.content).strip()
        try:
            json_match = re.search(r"\{.*\}", text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except Exception as exc:
            logger.error("TechnicalQAAgent JSON parse failed: %s", exc)

        return {
            "answer": "No tengo información suficiente sobre esto en la base de conocimiento actual.",
            "key_points": [],
            "warnings": [],
            "insufficient_information": True,
        }
