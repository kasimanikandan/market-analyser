"""Anthropic Claude provider — manual MCP tool loop (compatible with anthropic >=0.40)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from app.agents.providers.base import LLMProvider, SYSTEM_PROMPT, JSON_SCHEMA_HINT
from app.agents.schemas import AnalysisResult, RunMetadata
from app.core.logging import get_logger

log = get_logger(__name__)

_PREDICT_INSTRUCTION = (
    "Based on all the data you have gathered via the tools, "
    "produce the final structured analysis as a JSON object matching this schema:\n"
    + JSON_SCHEMA_HINT
    + "\nReturn ONLY the JSON object, no markdown fences."
)


def _mcp_tool_to_anthropic(tool: Any) -> dict:
    """Convert an mcp.types.Tool to the Anthropic tool param dict."""
    schema = tool.inputSchema if hasattr(tool, "inputSchema") else {}
    return {
        "name": tool.name,
        "description": tool.description or "",
        "input_schema": schema,
    }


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
                    tools = [_mcp_tool_to_anthropic(t) for t in tools_result.tools]

                    user_msg = (
                        f"Analyze exchange {exchange}. Candidate tickers: "
                        f"{', '.join(candidate_tickers)}. Risk tolerance: {risk_tolerance}. "
                        f"Explain at a {expertise_level} level."
                    )
                    messages: list[dict] = [{"role": "user", "content": user_msg}]

                    # ── Manual tool-use loop ──────────────────────────────
                    while True:
                        response = await client.messages.create(
                            model=self._model,
                            max_tokens=16000,
                            thinking={"type": "adaptive"},
                            system=SYSTEM_PROMPT,
                            tools=tools,  # type: ignore[arg-type]
                            messages=messages,  # type: ignore[arg-type]
                        )
                        meta.input_tokens += response.usage.input_tokens
                        meta.output_tokens += response.usage.output_tokens

                        # Collect tool-use blocks
                        tool_uses = [b for b in response.content if b.type == "tool_use"]
                        meta.tool_calls += len(tool_uses)

                        messages.append({"role": "assistant", "content": response.content})

                        if response.stop_reason != "tool_use" or not tool_uses:
                            break

                        # Execute each tool call via MCP and collect results
                        tool_results = []
                        for block in tool_uses:
                            try:
                                result = await mcp_session.call_tool(
                                    block.name, arguments=block.input  # type: ignore[arg-type]
                                )
                                content = result.content[0].text if result.content else ""
                            except Exception as exc:
                                content = f"Error calling tool {block.name}: {exc}"
                            tool_results.append(
                                {
                                    "type": "tool_result",
                                    "tool_use_id": block.id,
                                    "content": content,
                                }
                            )

                        messages.append({"role": "user", "content": tool_results})

                    # ── Structured prediction pass ────────────────────────
                    messages.append({"role": "user", "content": _PREDICT_INSTRUCTION})
                    final = await client.messages.create(
                        model=self._model,
                        max_tokens=8000,
                        system=SYSTEM_PROMPT,
                        messages=messages,  # type: ignore[arg-type]
                    )
                    meta.input_tokens += final.usage.input_tokens
                    meta.output_tokens += final.usage.output_tokens

                    raw_text = "".join(
                        b.text for b in final.content if hasattr(b, "text") and b.text
                    )
                    result = self._parse_json_result(raw_text)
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
