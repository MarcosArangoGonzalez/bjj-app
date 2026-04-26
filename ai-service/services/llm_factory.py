"""
LLM cascade factory: Gemini → Groq (Llama 3.3 70B) → Ollama (gemma3:4b).

Provider selection:
- llm_provider="gemini" (default): tries Gemini first, then Groq, then Ollama.
- llm_provider="groq": uses Groq directly, falls back to Ollama.
- llm_provider="ollama": uses Ollama directly, no cloud calls.

The `excluded` parameter lets callers skip providers that already failed at
runtime (e.g. Gemini 429): pass excluded={"gemini"} to start from Groq.
"""

import logging

import httpx
from langchain_core.language_models.chat_models import BaseChatModel

logger = logging.getLogger(__name__)


def get_llm(settings, excluded: set | None = None) -> BaseChatModel:
    model, _ = _get_llm_with_name(settings, excluded)
    return model


def get_llm_with_name(settings, excluded: set | None = None) -> tuple[BaseChatModel, str]:
    return _get_llm_with_name(settings, excluded)


def _get_llm_with_name(settings, excluded: set | None) -> tuple[BaseChatModel, str]:
    excluded = excluded or set()
    provider = getattr(settings, "llm_provider", "gemini")

    if provider == "ollama":
        order = [("ollama", _try_ollama), ("groq", _try_groq)]
    elif provider == "groq":
        order = [("groq", _try_groq), ("ollama", _try_ollama)]
    else:
        # Default cascade: Gemini → Groq → Ollama
        # Groq before Ollama: Ollama requires manual OLLAMA_HOST=0.0.0.0 for Docker access
        order = [("gemini", _try_gemini), ("groq", _try_groq), ("ollama", _try_ollama)]

    last_exc = None
    for name, factory in order:
        if name in excluded:
            logger.info("Skipping excluded provider: %s", name)
            continue
        try:
            llm = factory(settings)
            logger.info("LLM provider active: %s", name)
            return llm, name
        except Exception as exc:
            logger.warning("Provider %s unavailable: %s", name, exc)
            last_exc = exc

    raise RuntimeError(f"All LLM providers failed. Last error: {last_exc}")


def _try_gemini(settings) -> BaseChatModel:
    if not getattr(settings, "gemini_api_key", ""):
        raise ValueError("No GEMINI_API_KEY configured")
    from langchain_google_genai import ChatGoogleGenerativeAI
    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.gemini_api_key,
        temperature=settings.agent_temperature,
        max_retries=1,  # fail fast on 429 so our cascade takes over immediately
    )


def _try_groq(settings) -> BaseChatModel:
    api_key = getattr(settings, "groq_api_key", "")
    if not api_key:
        raise ValueError("No GROQ_API_KEY configured")
    from langchain_groq import ChatGroq
    model = getattr(settings, "groq_model", "llama-3.3-70b-versatile")
    return ChatGroq(
        model=model,
        api_key=api_key,
        temperature=getattr(settings, "agent_temperature", 0.3),
    )


def _try_ollama(settings) -> BaseChatModel:
    base_url = getattr(settings, "ollama_base_url", "http://localhost:11434")
    # Probe from host perspective (factory runs inside container, but check via localhost too)
    probe_url = base_url.replace("host.docker.internal", "localhost") + "/api/tags"
    try:
        httpx.get(probe_url, timeout=2.0).raise_for_status()
    except Exception:
        # Also try the original URL (works when running outside Docker)
        httpx.get(base_url + "/api/tags", timeout=2.0).raise_for_status()

    from langchain_ollama import ChatOllama
    model = getattr(settings, "ollama_model", "gemma3:4b")
    return ChatOllama(
        model=model,
        base_url=base_url,
        temperature=getattr(settings, "agent_temperature", 0.3),
    )
