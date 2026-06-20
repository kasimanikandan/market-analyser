"""Anthropic Claude provider — full MCP + tool_runner pipeline."""

from __future__ import annotations

from datetime import datetime, timezone

from app.agents.providers.base import LLMProvider, SYSTEM_PROMPT
from app.agents.schemas import AnalysisResult, RunMetadata
from app.core.logging import get_logger

log = get_logger(__name__)

_PREDICT_INSTRUCTION = (
    "Based on all the data you have gathered via the tools, "
    "produce the final structured analysis: a ranked Top 10 with action, confidence, "
    "risk, price targets, stop-loss, position sizing, key factors, and a concise "
    "rationale for each. Set data_quality to 'degraded' if any provider data was "
    "missing or stale."
)


class AnthropicProvider(LLMProvider):
    provider_name = "anthropic"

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
        from anthropic import AsyncAnthropic
        from anthropic.lib.tools.mcp import async_mcp_tool
        from mcp import ClientSession
        from mcp.client.stdio import StdioServerParameters, stdio_client

        meta = self._new_meta(user_id=user_id, exchange=exchange)
        client = AsyncAnthropic(api_key=self._api_key)

        server = StdioServerParameters(command="python", args=["-m", "app.mcp.server"])
        try:
            async with stdio_client(server) as (read, write):
                async with ClientSession(read, write) as mcp_session:
                    await mcp_session.initialize()
                    tools_result = await mcp_session.list_tools()
                    wrapped = [async_mcp_tool(t, mcp_session) for t in tools_result.tools]

                    user_msg = (
                        f"Analyze exchange {exchange}. Candidate tickers: "
                        f"{', '.join(candidate_tickers)}. Risk tolerance: {risk_tolerance}. "
                        f"Explain at a {expertise_level} level."
                    )

                    runner = client.beta.messages.tool_runner(
                        model=self._model,
                        max_tokens=16000,
                        thinking={"type": "adaptive"},
                        system=SYSTEM_PROMPT,
                        tools=wrapped,
                        messages=[{"role": "user", "content": user_msg}],
                    )
                    transcript: list = [{"role": "user", "content": user_msg}]
                    async for message in runner:
                        meta.input_tokens += message.usage.input_tokens
                        meta.output_tokens += message.usage.output_tokens
                        meta.tool_calls += sum(
                            1 for b in message.content if getattr(b, "type", None) == "tool_use"
                        )
                        transcript.append({"role": "assistant", "content": message.content})

                    transcript.append({"role": "user", "content": _PREDICT_INSTRUCTION})
                    parsed = await client.messages.parse(
                        model=self._model,
                        max_tokens=8000,
                        system=SYSTEM_PROMPT,
                        messages=transcript,
                        output_format=AnalysisResult,
                    )
                    meta.input_tokens += parsed.usage.input_tokens
                    meta.output_tokens += parsed.usage.output_tokens

                    result = parsed.parsed_output
                    if result is None:
                        raise RuntimeError("Structured prediction returned no parsed output.")
                    result.exchange = exchange

                    meta.status = "completed"
                    meta.completed_at = datetime.now(timezone.utc)
                    log.info(
                        "analysis_completed",
                        provider="anthropic",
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
            log.error("analysis_failed", provider="anthropic", run_id=meta.run_id, error=str(exc))
            raise
