"""Celery task: track actual market performance of AI recommendations.

Runs daily at 18:00 UTC on weekdays.  For each recommendation horizon (1w, 1m,
3m) it finds completed analysis runs that were created at the appropriate time
in the past, fetches the current market price for each recommended ticker, and
upserts a RecommendationPerformance record with the realised return.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from app.core.ids import new_id
from app.core.logging import get_logger
from app.tasks.celery_app import celery_app

log = get_logger(__name__)


@celery_app.task(name="app.tasks.performance_tracker.update_performance")
def update_performance() -> None:
    """Celery entry-point: bridge sync Celery to the async implementation."""
    asyncio.run(_update_performance())


async def _update_performance() -> None:
    from sqlalchemy import select  # noqa: PLC0415

    from app.db.models.analysis import AnalysisRun  # noqa: PLC0415
    from app.db.models.performance import RecommendationPerformance  # noqa: PLC0415
    from app.db.postgres import AsyncSessionLocal  # noqa: PLC0415
    from app.market.providers.yfinance_provider import YFinanceProvider  # noqa: PLC0415

    provider = YFinanceProvider()
    horizons: dict[str, int] = {"1w": 7, "1m": 30, "3m": 90}

    async with AsyncSessionLocal() as db:
        for horizon, days in horizons.items():
            target_date = datetime.now(timezone.utc) - timedelta(days=days)
            window_start = target_date - timedelta(hours=12)
            window_end = target_date + timedelta(hours=12)

            # Find completed runs whose creation timestamp falls within the
            # ±12 h window around the target date for this horizon.
            runs = (
                await db.execute(
                    select(AnalysisRun).where(
                        AnalysisRun.status == "completed",
                        AnalysisRun.created_at >= window_start,
                        AnalysisRun.created_at <= window_end,
                        AnalysisRun.result.isnot(None),
                    )
                )
            ).scalars().all()

            log.info(
                "performance_tracker_horizon",
                horizon=horizon,
                target_date=target_date.date().isoformat(),
                runs_found=len(runs),
            )

            for run in runs:
                top_10: list[dict] = (run.result or {}).get("top_10", [])
                for pred in top_10:
                    ticker: str | None = pred.get("ticker")
                    entry_price: float | None = pred.get("current_price")
                    if not ticker:
                        continue

                    current_price: float | None = None
                    try:
                        bars = await provider.fetch_ohlcv(
                            ticker, period="5d", interval="1d"
                        )
                        current_price = bars[-1].close if bars else None
                    except Exception as exc:  # noqa: BLE001
                        log.warning(
                            "performance_price_fetch_failed",
                            ticker=ticker,
                            error=str(exc),
                        )

                    return_pct: float | None = None
                    is_profitable: bool | None = None
                    if current_price is not None and entry_price:
                        return_pct = (current_price - entry_price) / entry_price * 100
                        is_profitable = return_pct > 0

                    # Upsert the performance record.
                    existing = await db.scalar(
                        select(RecommendationPerformance).where(
                            RecommendationPerformance.run_id == run.run_id,
                            RecommendationPerformance.ticker == ticker,
                            RecommendationPerformance.horizon == horizon,
                        )
                    )
                    if existing:
                        existing.current_price = current_price
                        existing.return_pct = return_pct
                        existing.is_profitable = is_profitable
                        existing.tracked_at = datetime.now(timezone.utc)
                    else:
                        db.add(
                            RecommendationPerformance(
                                id=new_id("perf"),
                                run_id=run.run_id,
                                ticker=ticker,
                                exchange=run.exchange,
                                action=pred.get("action", ""),
                                entry_price=entry_price,
                                horizon=horizon,
                                current_price=current_price,
                                return_pct=return_pct,
                                is_profitable=is_profitable,
                            )
                        )

        await db.commit()
        log.info("performance_tracker_complete")
