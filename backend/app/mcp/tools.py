"""Market-data tool implementations.

These are plain async functions (provider + store injected) so they can be unit
tested directly with a fake provider and an in-memory store, independent of the
MCP transport. ``app/mcp/server.py`` wraps them as FastMCP tools.

Tools return compact, model-friendly dicts — latest indicator values and short
series rather than full multi-year histories — to keep token usage bounded.
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.core.markets import get_exchange
from app.market import indicators
from app.market.providers.base import MarketDataProvider
from app.market.storage import MarketStore


async def get_market_status(exchange: str) -> dict:
    """Return whether an exchange is currently open and its trading window."""
    ex = get_exchange(exchange)
    from zoneinfo import ZoneInfo

    now_local = datetime.now(ZoneInfo(ex.timezone))
    is_weekday = now_local.weekday() < 5
    is_open = is_weekday and ex.open_time <= now_local.time() <= ex.close_time
    return {
        "exchange": ex.code,
        "name": ex.name,
        "timezone": ex.timezone,
        "currency": ex.currency,
        "is_open": is_open,
        "local_time": now_local.isoformat(),
        "session": {"open": ex.open_time.isoformat(), "close": ex.close_time.isoformat()},
        "index_symbols": list(ex.index_symbols),
    }


async def fetch_ohlcv(
    provider: MarketDataProvider,
    store: MarketStore,
    ticker: str,
    exchange: str,
    *,
    period: str = "1y",
    interval: str = "1d",
) -> dict:
    """Fetch OHLCV from the provider and write it through to the store."""
    bars = await provider.fetch_ohlcv(ticker, period=period, interval=interval)
    written = await store.upsert_bars(ticker, exchange, interval, provider.name, bars)
    recent = bars[-5:]
    return {
        "ticker": ticker,
        "interval": interval,
        "bars_fetched": len(bars),
        "bars_stored": written,
        "latest_close": bars[-1].close if bars else None,
        "recent": [
            {"ts": b.ts.isoformat(), "close": b.close, "volume": b.volume} for b in recent
        ],
        "source": provider.name,
    }


async def query_ohlcv(
    store: MarketStore,
    ticker: str,
    *,
    interval: str = "1d",
    limit: int = 250,
) -> dict:
    """Read stored bars (no provider call)."""
    bars = await store.query_bars(ticker, interval, limit=limit)
    return {
        "ticker": ticker,
        "interval": interval,
        "count": len(bars),
        "bars": [
            {
                "ts": b.ts.isoformat(),
                "open": float(b.open),
                "high": float(b.high),
                "low": float(b.low),
                "close": float(b.close),
                "volume": b.volume,
            }
            for b in bars
        ],
    }


async def compute_indicators(
    store: MarketStore,
    ticker: str,
    *,
    interval: str = "1d",
) -> dict:
    """Compute the standard indicator suite from stored bars."""
    bars = await store.query_bars(ticker, interval, limit=300)
    if len(bars) < 30:
        return {
            "ticker": ticker,
            "error": "insufficient_history",
            "bars_available": len(bars),
        }
    closes = [float(b.close) for b in bars]
    highs = [float(b.high) for b in bars]
    lows = [float(b.low) for b in bars]
    macd_res = indicators.macd(closes)
    boll = indicators.bollinger(closes)
    return {
        "ticker": ticker,
        "interval": interval,
        "as_of": bars[-1].ts.isoformat(),
        "last_close": closes[-1],
        "rsi_14": indicators.rsi(closes),
        "sma_20": indicators.sma(closes, 20),
        "sma_50": indicators.sma(closes, 50),
        "sma_200": indicators.sma(closes, 200),
        "ema_20": indicators.ema(closes, 20),
        "macd": (
            {"macd": macd_res.macd, "signal": macd_res.signal, "histogram": macd_res.histogram}
            if macd_res
            else None
        ),
        "bollinger": (
            {"upper": boll.upper, "middle": boll.middle, "lower": boll.lower, "percent_b": boll.percent_b}
            if boll
            else None
        ),
        "atr_14": indicators.atr(highs, lows, closes),
        "trend": indicators.trend_signal(closes),
    }


async def fetch_fundamentals(
    provider: MarketDataProvider,
    store: MarketStore,
    ticker: str,
    exchange: str,
) -> dict:
    """Fetch fundamentals from the provider, write through, and return them."""
    dto = await provider.fetch_fundamentals(ticker)
    await store.upsert_fundamentals(
        exchange, provider.name, datetime.now(timezone.utc), dto
    )
    return {
        "ticker": dto.ticker,
        "market_cap": dto.market_cap,
        "pe_ratio": dto.pe_ratio,
        "pb_ratio": dto.pb_ratio,
        "eps": dto.eps,
        "revenue_growth": dto.revenue_growth,
        "debt_to_equity": dto.debt_to_equity,
        "roe": dto.roe,
        "dividend_yield": dto.dividend_yield,
        "source": provider.name,
    }


async def fetch_news(
    provider: MarketDataProvider,
    ticker: str,
    *,
    lookback_hours: int = 48,
) -> dict:
    items = await provider.fetch_news(ticker, lookback_hours=lookback_hours)
    return {
        "ticker": ticker,
        "lookback_hours": lookback_hours,
        "count": len(items),
        "headlines": [
            {
                "title": n.title,
                "source": n.source,
                "url": n.url,
                "published_at": n.published_at.isoformat(),
            }
            for n in items[:15]
        ],
    }


async def screen_candidates(
    store: MarketStore,
    tickers: list[str],
    *,
    interval: str = "1d",
    top_n: int = 20,
) -> dict:
    """Quick composite screen over stored bars: rank by a momentum/RSI blend.

    Cheap first-pass filter so the LLM deep-dives only the strongest names.
    """
    scored: list[dict] = []
    for ticker in tickers:
        closes = await store.latest_closes(ticker, interval, 200)
        if len(closes) < 50:
            continue
        rsi_val = indicators.rsi(closes) or 50.0
        sma20 = indicators.sma(closes, 20)
        sma50 = indicators.sma(closes, 50)
        if sma20 is None or sma50 is None:
            continue
        momentum = (closes[-1] / closes[-20] - 1.0) * 100.0 if closes[-20] else 0.0
        # Favor uptrends with RSI in a healthy (not overbought) band.
        rsi_score = 100.0 - abs(rsi_val - 60.0)
        trend_score = 100.0 if sma20 > sma50 else 40.0
        composite = 0.4 * rsi_score + 0.3 * trend_score + 0.3 * max(0.0, momentum)
        scored.append(
            {
                "ticker": ticker,
                "composite_score": round(composite, 2),
                "rsi_14": round(rsi_val, 2),
                "momentum_20d_pct": round(momentum, 2),
                "trend": "bullish" if sma20 > sma50 else "bearish",
            }
        )
    scored.sort(key=lambda x: x["composite_score"], reverse=True)
    return {"screened": len(scored), "candidates": scored[:top_n]}
