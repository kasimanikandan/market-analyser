"""OpenAI GPT provider — structured JSON output via chat completions."""

from __future__ import annotations

from datetime import datetime, timezone

from app.agents.providers.base import (
    JSON_SCHEMA_HINT,
    LLMProvider,
    SYSTEM_PROMPT,
    _build_market_context,
)
from app.agents.schemas import AnalysisResult, RunMetadata
from app.core.logging import get_logger

log = get_logger(__name__)


class OpenAIProvider(LLMProvider):
    provider_name = "openai"

    def __init__(self, *, api_key: str, model: str) -> None:
        self._api_key = api_key
        self._model = model

    async def run_analysis(
        self,
        exchange: str,
        candidate_tickers: list[str],
        *,
        user_id: str | None = None,
        risk_tolerance: str = "Moderate",
        expertise_level: str = "Intermediate",
    ) -> tuple[AnalysisResult, RunMetadata]:
        from openai import AsyncOpenAI

        meta = self._new_meta(user_id=user_id, exchange=exchange)
        client = AsyncOpenAI(api_key=self._api_key)

        try:
            context = await _build_market_context(exchange, candidate_tickers)
            user_msg = (
                f"Market data:\n{context}\n\n"
                f"Risk tolerance: {risk_tolerance}. Expertise level: {expertise_level}.\n\n"
                f"Produce the top 10 ranked stock recommendations for {exchange}.\n{JSON_SCHEMA_HINT}"
            )

            response = await client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg},
                ],
                response_format={"type": "json_object"},
                max_tokens=8000,
                temperature=0.3,
            )

            usage = response.usage
            if usage:
                meta.input_tokens = usage.prompt_tokens
                meta.output_tokens = usage.completion_tokens

            content = response.choices[0].message.content or ""
            result = self._parse_json_result(content, exchange)
            result.exchange = exchange

            meta.status = "completed"
            meta.completed_at = datetime.now(timezone.utc)
            log.info(
                "analysis_completed",
                provider="openai",
                model=self._model,
                run_id=meta.run_id,
                exchange=exchange,
                input_tokens=meta.input_tokens,
                output_tokens=meta.output_tokens,
            )
            return result, meta
        except Exception as exc:
            meta.status = "failed"
            meta.completed_at = datetime.now(timezone.utc)
            meta.error = str(exc)
            log.error("analysis_failed", provider="openai", run_id=meta.run_id, error=str(exc))
            raise
