"""LLM provider registry and factory.

Supported providers and their available models. This dict is the single source
of truth consumed by the API (/api/v1/settings/providers) and the frontend.
"""

from __future__ import annotations

from typing import TypedDict

from app.agents.providers.base import LLMProvider


class ModelInfo(TypedDict):
    id: str
    name: str


class ProviderInfo(TypedDict):
    name: str
    models: list[ModelInfo]


PROVIDER_REGISTRY: dict[str, ProviderInfo] = {
    "anthropic": {
        "name": "Anthropic Claude",
        "models": [
            {"id": "claude-opus-4-8", "name": "Claude Opus 4.8 (Most capable)"},
            {"id": "claude-sonnet-4-6", "name": "Claude Sonnet 4.6 (Balanced)"},
            {"id": "claude-haiku-4-5", "name": "Claude Haiku 4.5 (Fast)"},
        ],
    },
    "openai": {
        "name": "OpenAI",
        "models": [
            {"id": "gpt-4o", "name": "GPT-4o (Most capable)"},
            {"id": "gpt-4o-mini", "name": "GPT-4o Mini (Fast & cheap)"},
            {"id": "gpt-4-turbo", "name": "GPT-4 Turbo"},
        ],
    },
    "gemini": {
        "name": "Google Gemini",
        "models": [
            {"id": "gemini-2.0-flash", "name": "Gemini 2.0 Flash (Fast)"},
            {"id": "gemini-1.5-pro", "name": "Gemini 1.5 Pro"},
        ],
    },
    "groq": {
        "name": "Groq (Ultra-fast)",
        "models": [
            {"id": "llama-3.3-70b-versatile", "name": "Llama 3.3 70B"},
            {"id": "mixtral-8x7b-32768", "name": "Mixtral 8x7B"},
        ],
    },
}

DEFAULT_MODELS: dict[str, str] = {
    "anthropic": "claude-opus-4-8",
    "openai": "gpt-4o",
    "gemini": "gemini-2.0-flash",
    "groq": "llama-3.3-70b-versatile",
}


def get_provider(
    provider_name: str,
    model: str,
    *,
    user_api_key: str | None = None,
) -> LLMProvider:
    """Instantiate the appropriate LLMProvider.

    Key resolution order:
      1. user_api_key (user's own key stored encrypted in DB)
      2. Platform-level env var key
      3. Raise ConfigurationError if neither is set
    """
    from app.core.config import settings
    from app.core.exceptions import AppException

    provider_name = provider_name.lower()
    if provider_name not in PROVIDER_REGISTRY:
        raise AppException(f"Unknown provider: {provider_name}", status_code=400)

    if provider_name == "anthropic":
        api_key = user_api_key or settings.ANTHROPIC_API_KEY
        if not api_key:
            raise AppException("Anthropic API key not configured", status_code=400)
        from app.agents.providers.anthropic_provider import AnthropicProvider
        return AnthropicProvider(api_key=api_key, model=model)

    if provider_name == "openai":
        api_key = user_api_key or settings.OPENAI_API_KEY
        if not api_key:
            raise AppException("OpenAI API key not configured", status_code=400)
        from app.agents.providers.openai_provider import OpenAIProvider
        return OpenAIProvider(api_key=api_key, model=model)

    if provider_name == "gemini":
        api_key = user_api_key or settings.GEMINI_API_KEY
        if not api_key:
            raise AppException("Gemini API key not configured", status_code=400)
        from app.agents.providers.gemini_provider import GeminiProvider
        return GeminiProvider(api_key=api_key, model=model)

    if provider_name == "groq":
        api_key = user_api_key or settings.GROQ_API_KEY
        if not api_key:
            raise AppException("Groq API key not configured", status_code=400)
        from app.agents.providers.groq_provider import GroqProvider
        return GroqProvider(api_key=api_key, model=model)

    raise AppException(f"Unknown provider: {provider_name}", status_code=400)
