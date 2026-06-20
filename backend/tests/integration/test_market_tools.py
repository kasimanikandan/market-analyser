"""Integration tests for the MCP tool logic with a fake provider + SQLite store."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db.postgres import Base
from app.market.providers.base import Bar, FundamentalsDTO, NewsItem
from app.market.storage import MarketStore
from app.mcp import tools


class FakeProvider:
    name = "fake"

    def __init__(self, n_bars: int = 120) -> None:
        self.n_bars = n_bars

    async def fetch_ohlcv(self, ticker: str, *, period: str, interval: str) -> list[Bar]:
        base = datetime(2026, 1, 1, tzinfo=timezone.utc)
        bars = []
        for i in range(self.n_bars):
            price = 100 + math.sin(i / 5.0) * 8 + i * 0.3
            bars.append(
                Bar(
                    ts=base + timedelta(days=i),
                    open=price - 0.5,
                    high=price + 1.0,
                    low=price - 1.0,
                    close=price,
                    volume=1_000_000 + i,
                )
            )
        return bars

    async def fetch_fundamentals(self, ticker: str) -> FundamentalsDTO:
        return FundamentalsDTO(ticker=ticker, pe_ratio=18.5, eps=4.2, roe=0.22)

    async def fetch_news(self, ticker: str, *, lookback_hours: int) -> list[NewsItem]:
        return [
            NewsItem(
                title=f"{ticker} beats earnings",
                url="http://example.com/a",
                source="TestWire",
                published_at=datetime.now(timezone.utc),
            )
        ]

    async def list_universe(self, exchange: str, *, limit: int) -> list[str]:
        return []


@pytest_asyncio.fixture
async def store() -> MarketStore:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return MarketStore(session_factory=factory)


@pytest.mark.asyncio
async def test_market_status() -> None:
    status = await tools.get_market_status("NSE")
    assert status["exchange"] == "NSE"
    assert "is_open" in status
    assert status["currency"] == "INR"


@pytest.mark.asyncio
async def test_fetch_then_query_and_indicators(store: MarketStore, monkeypatch) -> None:
    # Avoid touching real Redis on cache invalidation.
    import fakeredis.aioredis

    fake = fakeredis.aioredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr("app.market.storage.get_redis", lambda: fake)

    provider = FakeProvider(n_bars=120)
    fetched = await tools.fetch_ohlcv(provider, store, "TEST.NS", "NSE", period="1y", interval="1d")
    assert fetched["bars_fetched"] == 120
    assert fetched["bars_stored"] == 120

    # Idempotent re-fetch (upsert) keeps the row count stable.
    await tools.fetch_ohlcv(provider, store, "TEST.NS", "NSE", period="1y", interval="1d")
    queried = await tools.query_ohlcv(store, "TEST.NS", interval="1d", limit=500)
    assert queried["count"] == 120

    ind = await tools.compute_indicators(store, "TEST.NS", interval="1d")
    assert ind["rsi_14"] is not None
    assert ind["macd"] is not None
    assert ind["trend"] in {"bullish", "bearish", "neutral"}


@pytest.mark.asyncio
async def test_compute_indicators_insufficient(store: MarketStore, monkeypatch) -> None:
    import fakeredis.aioredis

    fake = fakeredis.aioredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr("app.market.storage.get_redis", lambda: fake)

    provider = FakeProvider(n_bars=10)
    await tools.fetch_ohlcv(provider, store, "SHORT.NS", "NSE", period="1mo", interval="1d")
    ind = await tools.compute_indicators(store, "SHORT.NS", interval="1d")
    assert ind["error"] == "insufficient_history"


@pytest.mark.asyncio
async def test_screen_candidates(store: MarketStore, monkeypatch) -> None:
    import fakeredis.aioredis

    fake = fakeredis.aioredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr("app.market.storage.get_redis", lambda: fake)

    provider = FakeProvider(n_bars=120)
    for t in ["A.NS", "B.NS", "C.NS"]:
        await tools.fetch_ohlcv(provider, store, t, "NSE", period="1y", interval="1d")

    result = await tools.screen_candidates(store, ["A.NS", "B.NS", "C.NS"], top_n=2)
    assert result["screened"] == 3
    assert len(result["candidates"]) == 2
    # Sorted by composite score descending.
    scores = [c["composite_score"] for c in result["candidates"]]
    assert scores == sorted(scores, reverse=True)


@pytest.mark.asyncio
async def test_fetch_fundamentals(store: MarketStore, monkeypatch) -> None:
    import fakeredis.aioredis

    fake = fakeredis.aioredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr("app.market.storage.get_redis", lambda: fake)

    provider = FakeProvider()
    res = await tools.fetch_fundamentals(provider, store, "TEST.NS", "NSE")
    assert res["pe_ratio"] == 18.5
    assert res["roe"] == 0.22
