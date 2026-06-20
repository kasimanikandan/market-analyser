"""Market-data ORM models.

``ohlcv_bars`` is promoted to a TimescaleDB hypertable in the Alembic migration
(``create_hypertable``); as a plain table it still works on vanilla PostgreSQL
and SQLite (tests). The composite primary key makes provider upserts idempotent.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Index, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.postgres import Base


class OHLCVBar(Base):
    __tablename__ = "ohlcv_bars"

    ticker: Mapped[str] = mapped_column(String, primary_key=True)
    interval: Mapped[str] = mapped_column(String, primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    exchange: Mapped[str] = mapped_column(String, nullable=False, index=True)
    open: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    high: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    low: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    close: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    volume: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    source: Mapped[str] = mapped_column(String, nullable=False, default="unknown")

    __table_args__ = (
        Index("ix_ohlcv_ticker_interval_ts", "ticker", "interval", "ts"),
    )


class Fundamentals(Base):
    __tablename__ = "fundamentals"

    ticker: Mapped[str] = mapped_column(String, primary_key=True)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    exchange: Mapped[str] = mapped_column(String, nullable=False, index=True)
    market_cap: Mapped[float | None] = mapped_column(Numeric(24, 2), nullable=True)
    pe_ratio: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    pb_ratio: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    eps: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    revenue_growth: Mapped[float | None] = mapped_column(Numeric(8, 4), nullable=True)
    debt_to_equity: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    roe: Mapped[float | None] = mapped_column(Numeric(8, 4), nullable=True)
    dividend_yield: Mapped[float | None] = mapped_column(Numeric(8, 4), nullable=True)
    source: Mapped[str] = mapped_column(String, nullable=False, default="unknown")

    __table_args__ = (UniqueConstraint("ticker", "as_of", name="uq_fundamentals_ticker_asof"),)
