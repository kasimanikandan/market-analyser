"""Abstract LLM provider interface + shared market context builder.

Non-Anthropic providers (OpenAI, Gemini, Groq) use _build_market_context() to
assemble a rich text context from YFinance data, then pass it to their LLM as
a structured prompt rather than running MCP tool calls inside the LLM.

Anthropic uses the full MCP + tool_runner pipeline (see AnthropicProvider).
"""

from __future__ import annotations

import asyncio
import json
from abc import ABC, abstractmethod
from datetime import datetime, timezone

from app.agents.schemas import AnalysisResult, RunMetadata
from app.core.ids import new_id
from app.core.logging import get_logger

log = get_logger(__name__)

# ── System prompt shared across all providers ─────────────────────────────────

SYSTEM_PROMPT = """You are a quantitative equity analyst. Analyze the market data \
provided and produce a ranked Top 10 stock recommendation list. For each pick provide: \
action (Buy/Hold/Watch), confidence (0-100), risk (Low/Medium/High), price targets \
(1w/1m/3m), stop-loss, position size %, key factors (max 3), and a 2-4 sentence \
rationale grounded in the data. Also write a brief market summary. \
This is informational analysis only — NOT financial advice."""

JSON_SCHEMA_HINT = """
Respond with ONLY valid JSON matching this exact schema — no markdown, no preamble:
{
  "exchange": "<string>",
  "market_summary": "<string>",
  "data_quality": "full" | "degraded",
  "disclaimer": "<string>",
  "predictions": [
    {
      "rank": <1-10>,
      "ticker": "<string>",
      "company_name": "<string or null>",
      "sector": "<string or null>",
      "action": "Buy" | "Hold" | "Watch",
      "confidence": <0-100>,
      "risk": "Low" | "Medium" | "High",
      "current_price": <float or null>,
      "price_targets": { "one_week": <float|null>, "one_month": <float|null>, "three_month": <float|null> },
      "stop_loss": <float or null>,
      "position_size_pct": <float or null>,
      "key_factors": ["<str>", ...],
      "rationale": "<string>"
    }
  ]
}
"""


# ── Market context builder ────────────────────────────────────────────────────

async def _build_market_context(
    exchange: str,
    candidate_tickers: list[str],
    *,
    limit: int = 25,
) -> str:
    """Fetch OHLCV + fundamentals for up to `limit` tickers and format as text."""
    from app.market.providers.yfinance_provider import YFinanceProvider

    provider = YFinanceProvider()
    tickers = candidate_tickers[:limit]
    sections: list[str] = [f"Exchange: {exchange}", f"Analysis date: {datetime.now(timezone.utc).date()}", ""]

    async def _ticker_data(ticker: str) -> str:
        lines: list[str] = [f"## {ticker}"]
        try:
            bars = await provider.fetch_ohlcv(ticker, period="3mo", interval="1d")
            if bars:
                latest = bars[-1]
                prev = bars[-2] if len(bars) >= 2 else bars[-1]
                pct = ((latest.close - prev.close) / prev.close * 100) if prev.close else 0
                week_ago = bars[-5].close if len(bars) >= 5 else bars[0].close
                month_ago = bars[-21].close if len(bars) >= 21 else bars[0].close
                hi_52 = max(b.high for b in bars)
                lo_52 = min(b.low for b in bars)
                avg_vol = sum(b.volume for b in bars) / len(bars)
                lines += [
                    f"  Current: {latest.close:.2f}  Day Chg: {pct:+.2f}%",
                    f"  1W Chg: {((latest.close-week_ago)/week_ago*100):+.2f}%"
                    f"  1M Chg: {((latest.close-month_ago)/month_ago*100):+.2f}%",
                    f"  52W High: {hi_52:.2f}  52W Low: {lo_52:.2f}",
                    f"  Avg Volume: {avg_vol:,.0f}",
                ]
        except Exception:  # noqa: BLE001
            lines.append("  Price data unavailable")
        try:
            f = await provider.fetch_fundamentals(ticker)
            parts = []
            if f.market_cap:
                parts.append(f"MktCap: {f.market_cap/1e9:.1f}B")
            if f.pe_ratio:
                parts.append(f"P/E: {f.pe_ratio:.1f}")
            if f.pb_ratio:
                parts.append(f"P/B: {f.pb_ratio:.1f}")
            if f.roe:
                parts.append(f"ROE: {f.roe*100:.1f}%")
            if f.debt_to_equity:
                parts.append(f"D/E: {f.debt_to_equity:.2f}")
            if f.dividend_yield:
                parts.append(f"Div: {f.dividend_yield*100:.2f}%")
            if parts:
                lines.append("  " + "  ".join(parts))
        except Exception:  # noqa: BLE001
            pass
        return "\n".join(lines)

    results = await asyncio.gather(*[_ticker_data(t) for t in tickers], return_exceptions=True)
    for r in results:
        if isinstance(r, str):
            sections.append(r)
    return "\n".join(sections)


# ── Abstract base ─────────────────────────────────────────────────────────────

class LLMProvider(ABC):
    provider_name: str

    @abstractmethod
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
        ...

    def _new_meta(self, *, user_id: str | None, exchange: str) -> RunMetadata:
        return RunMetadata(
            run_id=new_id("run"),
            user_id=user_id,
            exchange=exchange,
            started_at=datetime.now(timezone.utc),
        )

    def _parse_json_result(self, text: str, exchange: str) -> AnalysisResult:
        """Parse LLM JSON text → AnalysisResult. Strips markdown fences if present."""
        cleaned = text.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            cleaned = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        return AnalysisResult.model_validate(json.loads(cleaned))
