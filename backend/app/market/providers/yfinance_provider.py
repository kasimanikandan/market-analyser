"""yfinance-backed market data provider.

yfinance is synchronous and blocking, so every call is dispatched to a thread
pool via ``asyncio.to_thread`` — this keeps the event loop free and lets many
per-user pipelines fetch concurrently without blocking each other.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from app.core.logging import get_logger
from app.market.providers.base import Bar, FundamentalsDTO, NewsItem

log = get_logger(__name__)


class YFinanceProvider:
    name = "yfinance"

    def __init__(self) -> None:
        import yfinance as yf
        # Docker containers often lack a writable /app/.cache; redirect to /tmp
        # so yfinance can persist its TzCache and CookieCache (needed for Yahoo
        # Finance CloudFlare cookie bypass).
        try:
            yf.set_tz_cache_location("/tmp/py-yfinance")
        except Exception:
            pass

    async def fetch_ohlcv(self, ticker: str, *, period: str, interval: str) -> list[Bar]:
        return await asyncio.wait_for(
            asyncio.to_thread(self._fetch_ohlcv_sync, ticker, period, interval),
            timeout=30.0,
        )

    def _fetch_ohlcv_sync(self, ticker: str, period: str, interval: str) -> list[Bar]:
        import yfinance as yf

        df = yf.Ticker(ticker).history(period=period, interval=interval, auto_adjust=False)
        bars: list[Bar] = []
        for ts, row in df.iterrows():
            py_ts = ts.to_pydatetime()
            if py_ts.tzinfo is None:
                py_ts = py_ts.replace(tzinfo=timezone.utc)
            bars.append(
                Bar(
                    ts=py_ts,
                    open=float(row["Open"]),
                    high=float(row["High"]),
                    low=float(row["Low"]),
                    close=float(row["Close"]),
                    volume=int(row["Volume"]),
                )
            )
        return bars

    async def fetch_fundamentals(self, ticker: str) -> FundamentalsDTO:
        return await asyncio.wait_for(
            asyncio.to_thread(self._fetch_fundamentals_sync, ticker),
            timeout=30.0,
        )

    def _fetch_fundamentals_sync(self, ticker: str) -> FundamentalsDTO:
        import yfinance as yf

        info = yf.Ticker(ticker).info
        return FundamentalsDTO(
            ticker=ticker,
            market_cap=_num(info.get("marketCap")),
            pe_ratio=_num(info.get("trailingPE")),
            pb_ratio=_num(info.get("priceToBook")),
            eps=_num(info.get("trailingEps")),
            revenue_growth=_num(info.get("revenueGrowth")),
            debt_to_equity=_num(info.get("debtToEquity")),
            roe=_num(info.get("returnOnEquity")),
            dividend_yield=_num(info.get("dividendYield")),
        )

    async def fetch_news(self, ticker: str, *, lookback_hours: int) -> list[NewsItem]:
        return await asyncio.wait_for(
            asyncio.to_thread(self._fetch_news_sync, ticker, lookback_hours),
            timeout=20.0,
        )

    def _fetch_news_sync(self, ticker: str, lookback_hours: int) -> list[NewsItem]:
        import yfinance as yf

        items: list[NewsItem] = []
        for art in yf.Ticker(ticker).news or []:
            ts = art.get("providerPublishTime")
            published = (
                datetime.fromtimestamp(ts, tz=timezone.utc)
                if ts
                else datetime.now(timezone.utc)
            )
            items.append(
                NewsItem(
                    title=art.get("title", ""),
                    url=art.get("link", ""),
                    source=art.get("publisher", "yfinance"),
                    published_at=published,
                )
            )
        return items

    async def list_universe(self, exchange: str, *, limit: int) -> list[str]:
        # yfinance has no universe listing endpoint; a real deployment sources
        # the constituent list from the exchange / a reference-data provider.
        # Returning an empty list signals callers to use a configured seed list.
        return []


def _num(value: object) -> float | None:
    try:
        return float(value) if value is not None else None  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
