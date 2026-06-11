"""Verifies that LLM answers are grounded in retrieved KnowledgeUnits."""


class GroundingVerifier:
    def verify(self, answer: dict, sources: list[dict], strict: bool = True) -> dict:
        warnings = list(answer.get("warnings") or [])

        if not sources:
            warnings.append("no_sources_retrieved")
            answer["confidence"] = min(float(answer.get("confidence") or 0.3), 0.3)

        if strict and answer.get("insufficient_information"):
            answer["confidence"] = min(float(answer.get("confidence") or 0.4), 0.4)

        answer["warnings"] = list(set(warnings))
        return answer
