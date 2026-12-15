"""LLM wrapper

Owner: Role 1 - Project Lead / Architect
Does: The only place that creates LLM clients.

    from app.agents.llm import get_llm
    llm = get_llm("generation")   # content and slides
    llm = get_llm("grading")      # temperature 0

The provider comes from DEFAULT_LLM_PROVIDER in .env: groq | gemini | nvidia | openai.
Retries are done by the client itself (max_retries), so the returned object is a plain
chat model and .with_structured_output(...) keeps working.
"""

from __future__ import annotations

from functools import lru_cache

from app.core.config import settings

TEMPERATURE = {"generation": 0.4, "grading": 0.0, "qa": 0.2}


class LLMConfigError(RuntimeError):
    """The provider in .env is unknown, its package is missing, or its API key is empty."""


def _need(key: str | None, name: str) -> str:
    if not key:
        raise LLMConfigError(f"{name} is empty in .env")
    return key


@lru_cache(maxsize=16)
def get_llm(purpose: str = "generation", provider: str | None = None):
    provider = (provider or settings.DEFAULT_LLM_PROVIDER).lower()
    temperature = TEMPERATURE.get(purpose, 0.3)
    retries, timeout = settings.LLM_MAX_RETRIES, settings.LLM_TIMEOUT_SECONDS
    try:
        if provider == "groq":
            from langchain_groq import ChatGroq

            return ChatGroq(model=settings.GROQ_MODEL, temperature=temperature, max_retries=retries,
                            timeout=timeout, api_key=_need(settings.GROQ_API_KEY, "GROQ_API_KEY"))
        if provider in ("gemini", "google"):
            from langchain_google_genai import ChatGoogleGenerativeAI

            return ChatGoogleGenerativeAI(model=settings.GEMINI_MODEL, temperature=temperature,
                                          max_retries=retries, timeout=timeout,
                                          google_api_key=_need(settings.GOOGLE_API_KEY, "GOOGLE_API_KEY"))
        if provider in ("nvidia", "openai"):
            from langchain_openai import ChatOpenAI

            if provider == "nvidia":  # NVIDIA NIM speaks the OpenAI API
                return ChatOpenAI(model=settings.NVIDIA_MODEL, temperature=temperature, max_retries=retries,
                                  timeout=timeout, base_url="https://integrate.api.nvidia.com/v1",
                                  api_key=_need(settings.NVIDIA_API_KEY, "NVIDIA_API_KEY"))
            return ChatOpenAI(model=settings.OPENAI_MODEL, temperature=temperature, max_retries=retries,
                              timeout=timeout, api_key=_need(settings.OPENAI_API_KEY, "OPENAI_API_KEY"))
    except ImportError as err:
        raise LLMConfigError(f"The package for provider '{provider}' is not installed: {err.name}") from err
    raise LLMConfigError(f"Unknown DEFAULT_LLM_PROVIDER '{provider}'. Use groq, gemini, nvidia or openai.")


def model_name(provider: str | None = None) -> str:
    provider = (provider or settings.DEFAULT_LLM_PROVIDER).lower()
    return {
        "groq": settings.GROQ_MODEL, "gemini": settings.GEMINI_MODEL, "google": settings.GEMINI_MODEL,
        "nvidia": settings.NVIDIA_MODEL, "openai": settings.OPENAI_MODEL,
    }.get(provider, provider)
