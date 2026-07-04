"""Anthropic Claude provider — manual MCP tool loop (compatible with anthropic >=0.40)."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from contextlib import contextmanager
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


@contextmanager
def _real_stdio():
    """Temporarily restore sys.stdout/stderr to real file handles.

    Celery replaces sys.stdout/stderr with a LoggingProxy that has no .fileno().
    MCP's stdio_client (via anyio.open_process) inherits the parent stderr by
    calling .fileno() on sys.stderr — this crashes inside a Celery worker.
    We swap in the original handles around the subprocess spawn so the OS gets
    real file descriptors, then restore Celery's proxies on exit.
    """
    saved_out, saved_err = sys.stdout, sys.stderr
    sys.stdout = sys.__stdout__ or saved_out
    sys.stderr = sys.__stderr__ or saved_err
    try:
        yield
    finally:
        sys.stdout, sys.stderr = saved_out, saved_err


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

    @staticmethod
    def _days_to_period(days: int) -> str:
        if days <= 1:
            return "1d"
        if days <= 5:
            return "5d"
        if days <= 30:
            return "1mo"
        if days <= 90:
            return "3mo"
        if days <= 180:
            return "6mo"
        return "1y"

    async def run_analysis(
        self,
        exchange: str,
        candidate_tickers: list[str],
        *,
        user_id: str | None = None,
        risk_tolerance: str = "Moderate",
        expertise_level: str = "Intermediate",
        data_lookback_days: int = 1,
    ) -> tuple[AnalysisResult, RunMetadata]:
        from anthropic import AsyncAnthropic
        from mcp import ClientSession
        from mcp.client.stdio import StdioServerParameters, stdio_client

        meta = self._new_meta(user_id=user_id, exchange=exchange)
        client = AsyncAnthropic(api_key=self._api_key)

        # Pass the full environment explicitly — MCP's get_default_environment()
        # allowlists only HOME/PATH/SHELL/TERM/USER/LOGNAME and drops all app
        # env vars (SECRET_KEY, DATABASE_URL, ANTHROPIC_API_KEY, etc.), which
        # causes the MCP server subprocess to fail Pydantic Settings validation.
        server = StdioServerParameters(
            command="python",
            args=["-m", "app.mcp.server"],
            env=dict(os.environ),
        )
        try:
            # Restore real stdio handles before spawning the MCP subprocess.
            # Celery replaces sys.stderr with LoggingProxy (no .fileno()), which
            # breaks anyio.open_process when it tries to inherit the parent stderr.
            with _real_stdio():
                async with stdio_client(server) as (read, write):
                    async with ClientSession(read, write) as mcp_session:
                        await mcp_session.initialize()
                        tools_result = await mcp_session.list_tools()
                        tools = [_mcp_tool_to_anthropic(t) for t in tools_result.tools]

                        period = self._days_to_period(data_lookback_days)
                        user_msg = (
                            f"Analyze exchange {exchange}. Candidate tickers: "
                            f"{', '.join(candidate_tickers)}. Risk tolerance: {risk_tolerance}. "
                            f"Explain at a {expertise_level} level. "
                            f"When calling fetch_ohlcv use period='{period}' (user selected {data_lookback_days} day(s) of history)."
                        )
                        messages: list[dict] = [{"role": "user", "content": user_msg}]

                        # ── Manual tool-use loop ──────────────────────────────
                        while True:
                            response = await client.messages.create(
                                model=self._model,
                                max_tokens=16000,
                                system=SYSTEM_PROMPT,
                                tools=tools,  # type: ignore[arg-type]
                                messages=messages,  # type: ignore[arg-type]
                            )
                            meta.input_tokens += response.usage.input_tokens
                            meta.output_tokens += response.usage.output_tokens

                            tool_uses = [b for b in response.content if b.type == "tool_use"]
                            meta.tool_calls += len(tool_uses)

                            messages.append({"role": "assistant", "content": response.content})

                            if response.stop_reason != "tool_use" or not tool_uses:
                                break

                            # Execute all tool calls in parallel — sequential was 8×30s = 4 min
                            async def _call_tool(block: Any) -> dict:
                                try:
                                    result = await asyncio.wait_for(
                                        mcp_session.call_tool(
                                            block.name, arguments=block.input  # type: ignore[arg-type]
                                        ),
                                        timeout=30.0,
                                    )
                                    content = result.content[0].text if result.content else ""
                                except asyncio.TimeoutError:
                                    content = f"Tool {block.name} timed out — no data available, skip."
                                except Exception as exc:
                                    content = f"Error calling tool {block.name}: {exc}"
                                return {"type": "tool_result", "tool_use_id": block.id, "content": content}

                            tool_results = list(await asyncio.gather(*[_call_tool(b) for b in tool_uses]))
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
                        result = self._parse_json_result(raw_text, exchange)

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
