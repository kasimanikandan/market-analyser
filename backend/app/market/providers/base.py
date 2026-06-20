"""Market-data provider protocol and shared DTOs.

Providers are pluggable and mockable: the storage layer and MCP tools depend on
the ``MarketDataProvider`` protocol, never on a concrete vendor SDK. This keeps
tools testable (inject a fake provider) and lets us fail over between vendors.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class Bar:
    ts: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int


@dataclass(frozen=True, slots=True)
class FundamentalsDTO:
    ticker: str
    market_cap: float | None = None
    pe_ratio: float | None = None
    pb_ratio: float | None = None
    eps: float | None = None
    revenue_growth: float | None = None
    debt_to_equity: float | None = None
    roe: float | None = None
    dividend_yield: float | None = None


@dataclass(frozen=True, slots=True)
class NewsItem:
    title: str
    url: str
    source: str
    published_at: datetime
    summary: str | None = None


@runtime_checkable
class MarketDataProvider(Protocol):
    """Async interface every concrete provider implements."""

    name: str

    async def fetch_ohlcv(
        self, ticker: str, *, period: str, interval: str
    ) -> list[Bar]:
        """Return OHLCV bars for ``ticker`` over ``period`` at ``interval``."""
        ...

    async def fetch_fundamentals(self, ticker: str) -> FundamentalsDTO:
        ...

    async def fetch_news(self, ticker: str, *, lookback_hours: int) -> list[NewsItem]:
        ...

    async def list_universe(self, exchange: str, *, limit: int) -> list[str]:
        ...
