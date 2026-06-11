"""LLMRouter — task-aware model selection with local/remote policy and fallback."""

import logging

logger = logging.getLogger(__name__)

_LOCAL_TASKS = {"intent", "query_rewrite", "session_summary"}
_REMOTE_TASKS = {"training_plan", "video_debug", "video_debug_complex"}


class LLMRouter:
    def __init__(self, settings):
        self._settings = settings
        self._failed: set[str] = set()

    def get_model(self, task: str, strict: bool = False):
        if task in _LOCAL_TASKS:
            return self._local_or_fallback()
        if task in _REMOTE_TASKS or strict:
            return self._remote_or_fallback()
        return self._default()

    def reset_failures(self):
        self._failed.clear()

    def _default(self):
        provider = getattr(self._settings, "llm_provider", "gemini")
        try:
            if provider == "ollama":
                return self._ollama()
            if provider == "groq":
                return self._groq()
            return self._gemini()
        except Exception as exc:
            logger.warning("Default provider %s failed: %s — falling back", provider, exc)
            return self._remote_or_fallback()

    def _remote_or_fallback(self):
        for factory in (self._gemini, self._groq, self._ollama):
            try:
                return factory()
            except Exception as exc:
                logger.warning("Remote LLM factory failed: %s", exc)
        raise RuntimeError("All LLM providers unavailable")

    def _local_or_fallback(self):
        try:
            return self._ollama()
        except Exception:
            return self._remote_or_fallback()

    def _gemini(self):
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=getattr(self._settings, "gemini_model", "gemini-1.5-flash"),
            google_api_key=getattr(self._settings, "gemini_api_key", ""),
            temperature=getattr(self._settings, "agent_temperature", 0.3),
        )

    def _groq(self):
        from langchain_groq import ChatGroq
        return ChatGroq(
            model=getattr(self._settings, "groq_model", "llama-3.3-70b-versatile"),
            api_key=getattr(self._settings, "groq_api_key", ""),
            temperature=getattr(self._settings, "agent_temperature", 0.3),
        )

    def _ollama(self):
        from langchain_ollama import ChatOllama
        return ChatOllama(
            model=getattr(self._settings, "ollama_model", "gemma3:4b"),
            base_url=getattr(self._settings, "ollama_base_url", "http://host.docker.internal:11434"),
            temperature=getattr(self._settings, "agent_temperature", 0.3),
        )
