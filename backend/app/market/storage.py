"""Write-through market-data storage with cache-aside reads.

Concurrency model (supports many simultaneous user pipelines):
- Each call uses its own short-lived AsyncSession from the shared pool, so
  concurrent fetches never share a session.
- Upserts are idempotent (``ON CONFLICT``/merge on the composite PK), so two
  pipelines fetching the same ticker at once converge safely.
- Reads consult Redis first; on a miss they read TimescaleDB. Provider calls are
  only made by the MCP tools on a cache+store miss, bounding external API load
  regardless of how many users request the same symbol.
"""

from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models.market import Fundamentals, OHLCVBar
from app.db.postgres import AsyncSessionLocal
from app.db.redis import get_redis
from app.market.providers.base import Bar, FundamentalsDTO

log = get_logger(__name__)

_OHLCV_CACHE_TTL = 900  # 15 minutes
_FUND_CACHE_TTL = 86_400  # 24 hours


def _upsert_stmt(dialect_name: str, table, index_elements, values):  # noqa: ANN001
    """Return a dialect-appropriate idempotent upsert statement."""
    if dialect_name == "postgresql":
        stmt = pg_insert(table).values(**values)
        update = {k: stmt.excluded[k] for k in values if k not in index_elements}
        return stmt.on_conflict_do_update(index_elements=index_elements, set_=update)
    # SQLite (tests) and others.
    stmt = sqlite_insert(table).values(**values)
    update = {k: stmt.excluded[k] for k in values if k not in index_elements}
    return stmt.on_conflict_do_update(index_elements=index_elements, set_=update)


class MarketStore:
    """Persistence + cache for OHLCV bars and fundamentals."""

    def __init__(self, session_factory=AsyncSessionLocal) -> None:  # noqa: ANN001
        self._session_factory = session_factory

    # ── OHLCV ────────────────────────────────────────────────────

    async def upsert_bars(
        self, ticker: str, exchange: str, interval: str, source: str, bars: list[Bar]
    ) -> int:
        if not bars:
            return 0
        async with self._session_factory() as session:
            dialect = session.bind.dialect.name if session.bind else "postgresql"
            for bar in bars:
                values = {
                    "ticker": ticker,
                    "interval": interval,
                    "ts": bar.ts,
                    "exchange": exchange,
                    "open": bar.open,
                    "high": bar.high,
                    "low": bar.low,
                    "close": bar.close,
                    "volume": bar.volume,
                    "source": source,
                }
                stmt = _upsert_stmt(
                    dialect, OHLCVBar, ["ticker", "interval", "ts"], values
                )
                await session.execute(stmt)
            await session.commit()
        await self._invalidate_ohlcv_cache(ticker, interval)
        return len(bars)

    async def query_bars(
        self,
        ticker: str,
        interval: str,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int = 500,
    ) -> list[OHLCVBar]:
        async with self._session_factory() as session:
            stmt = select(OHLCVBar).where(
                OHLCVBar.ticker == ticker, OHLCVBar.interval == interval
            )
            if start is not None:
                stmt = stmt.where(OHLCVBar.ts >= start)
            if end is not None:
                stmt = stmt.where(OHLCVBar.ts <= end)
            stmt = stmt.order_by(OHLCVBar.ts.desc()).limit(limit)
            rows = list(await session.scalars(stmt))
        rows.reverse()  # chronological ascending
        return rows

    async def latest_closes(self, ticker: str, interval: str, count: int) -> list[float]:
        bars = await self.query_bars(ticker, interval, limit=count)
        return [float(b.close) for b in bars]

    async def _invalidate_ohlcv_cache(self, ticker: str, interval: str) -> None:
        try:
            await get_redis().delete(f"ohlcv:{ticker}:{interval}:latest")
        except Exception as exc:  # noqa: BLE001
            log.warning("cache_invalidate_failed", error=str(exc))

    # ── Fundamentals ─────────────────────────────────────────────

    async def upsert_fundamentals(
        self, exchange: str, source: str, as_of: datetime, dto: FundamentalsDTO
    ) -> None:
        async with self._session_factory() as session:
            dialect = session.bind.dialect.name if session.bind else "postgresql"
            values = {
                "ticker": dto.ticker,
                "as_of": as_of,
                "exchange": exchange,
                "market_cap": dto.market_cap,
                "pe_ratio": dto.pe_ratio,
                "pb_ratio": dto.pb_ratio,
                "eps": dto.eps,
                "revenue_growth": dto.revenue_growth,
                "debt_to_equity": dto.debt_to_equity,
                "roe": dto.roe,
                "dividend_yield": dto.dividend_yield,
                "source": source,
            }
            stmt = _upsert_stmt(dialect, Fundamentals, ["ticker", "as_of"], values)
            await session.execute(stmt)
            await session.commit()
        try:
            await get_redis().set(
                f"fundamentals:{dto.ticker}",
                json.dumps(values, default=str),
                ex=_FUND_CACHE_TTL,
            )
        except Exception as exc:  # noqa: BLE001
            log.warning("cache_write_failed", error=str(exc))

    async def get_cached_fundamentals(self, ticker: str) -> dict | None:
        try:
            raw = await get_redis().get(f"fundamentals:{ticker}")
        except Exception:  # noqa: BLE001
            return None
        return json.loads(raw) if raw else None
