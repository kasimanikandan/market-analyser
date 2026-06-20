"""Google Gemini provider — structured JSON output via generativeai."""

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


class GeminiProvider(LLMProvider):
    provider_name = "gemini"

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
        import asyncio
        import google.generativeai as genai  # type: ignore[import-untyped]

        meta = self._new_meta(user_id=user_id, exchange=exchange)

        try:
            genai.configure(api_key=self._api_key)
            model = genai.GenerativeModel(
                model_name=self._model,
                system_instruction=SYSTEM_PROMPT,
                generation_config=genai.GenerationConfig(
                    response_mime_type="application/json",
                    temperature=0.3,
                    max_output_tokens=8000,
                ),
            )

            context = await _build_market_context(exchange, candidate_tickers)
            prompt = (
                f"Market data:\n{context}\n\n"
                f"Risk tolerance: {risk_tolerance}. Expertise level: {expertise_level}.\n\n"
                f"Produce the top 10 ranked stock recommendations for {exchange}.\n{JSON_SCHEMA_HINT}"
            )

            # Gemini SDK is sync; bridge to async with to_thread.
            response = await asyncio.to_thread(model.generate_content, prompt)

            if response.usage_metadata:
                meta.input_tokens = response.usage_metadata.prompt_token_count or 0
                meta.output_tokens = response.usage_metadata.candidates_token_count or 0

            content = response.text or ""
            result = self._parse_json_result(content, exchange)
            result.exchange = exchange

            meta.status = "completed"
            meta.completed_at = datetime.now(timezone.utc)
            log.info(
                "analysis_completed",
                provider="gemini",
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
            log.error("analysis_failed", provider="gemini", run_id=meta.run_id, error=str(exc))
            raise
