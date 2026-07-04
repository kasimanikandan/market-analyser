"""LLM analysis client — thin dispatcher to the configured provider.

Callers pass `provider_name` and `model` (read from UserSettings).
Key resolution: user's own encrypted key → platform env key.
"""

from __future__ import annotations

from app.agents.providers import get_provider
from app.agents.schemas import AnalysisResult, RunMetadata


async def run_analysis(
    exchange: str,
    candidate_tickers: list[str],
    *,
    user_id: str | None = None,
    risk_tolerance: str = "Moderate",
    expertise_level: str = "Intermediate",
    data_lookback_days: int = 1,
    provider_name: str = "anthropic",
    model: str = "claude-opus-4-8",
    user_api_key: str | None = None,
) -> tuple[AnalysisResult, RunMetadata]:
    """Run one full analysis for an exchange and return predictions + metadata."""
    provider = get_provider(provider_name, model, user_api_key=user_api_key)
    return await provider.run_analysis(
        exchange,
        candidate_tickers,
        user_id=user_id,
        risk_tolerance=risk_tolerance,
        expertise_level=expertise_level,
        data_lookback_days=data_lookback_days,
    )
