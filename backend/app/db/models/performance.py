"""ORM model for tracking recommendation performance over time."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.ids import new_id
from app.db.postgres import Base


class RecommendationPerformance(Base):
    __tablename__ = "recommendation_performance"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: new_id("perf")
    )
    run_id: Mapped[str] = mapped_column(
        ForeignKey("analysis_runs.run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ticker: Mapped[str] = mapped_column(String(16), nullable=False)
    exchange: Mapped[str] = mapped_column(String(16), nullable=False)
    action: Mapped[str] = mapped_column(String(8), nullable=False)
    entry_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    # "1w", "1m", "3m"
    horizon: Mapped[str] = mapped_column(String(4), nullable=False)
    current_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_profitable: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    tracked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        UniqueConstraint(
            "run_id", "ticker", "horizon", name="uq_perf_run_ticker_horizon"
        ),
    )
