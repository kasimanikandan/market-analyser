"""Performance tracking API: hit rates and return statistics for recommendations."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import Integer, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser
from app.db.models.analysis import AnalysisRun
from app.db.models.performance import RecommendationPerformance
from app.db.postgres import get_db

router = APIRouter()


@router.get("/summary")
async def performance_summary(
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """Return hit rate and average return grouped by horizon.

    Only includes performance records belonging to the authenticated user's runs.
    """
    # Join RecommendationPerformance to AnalysisRun to scope to current user.
    # Cast the boolean is_profitable to an integer so we can SUM it portably.
    rows = (
        await db.execute(
            select(
                RecommendationPerformance.horizon,
                func.count(RecommendationPerformance.id).label("total"),
                func.sum(
                    cast(RecommendationPerformance.is_profitable, Integer)
                ).label("profitable"),
                func.avg(RecommendationPerformance.return_pct).label("avg_return"),
            )
            .join(
                AnalysisRun,
                RecommendationPerformance.run_id == AnalysisRun.run_id,
            )
            .where(AnalysisRun.user_id == user.user_id)
            .where(RecommendationPerformance.return_pct.isnot(None))
            .group_by(RecommendationPerformance.horizon)
        )
    ).all()

    summary: dict[str, dict] = {}
    for row in rows:
        total = row.total or 0
        profitable = int(row.profitable or 0)
        avg_return = float(row.avg_return) if row.avg_return is not None else None
        summary[row.horizon] = {
            "total": total,
            "profitable": profitable,
            "hit_rate_pct": round(profitable / total * 100, 2) if total else None,
            "avg_return_pct": round(avg_return, 4) if avg_return is not None else None,
        }

    return {"by_horizon": summary}


@router.get("/history")
async def performance_history(
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    horizon: str = Query("1m", description="Horizon filter: 1w, 1m, or 3m"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
) -> dict:
    """Paginated list of individual recommendation performance records for the current user."""
    base_q = (
        select(RecommendationPerformance)
        .join(AnalysisRun, RecommendationPerformance.run_id == AnalysisRun.run_id)
        .where(AnalysisRun.user_id == user.user_id)
        .where(RecommendationPerformance.horizon == horizon)
    )

    total: int = (
        await db.execute(select(func.count()).select_from(base_q.subquery()))
    ).scalar_one()

    rows = (
        await db.execute(
            base_q.order_by(RecommendationPerformance.tracked_at.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
    ).scalars().all()

    items = [
        {
            "id": r.id,
            "run_id": r.run_id,
            "ticker": r.ticker,
            "exchange": r.exchange,
            "action": r.action,
            "entry_price": r.entry_price,
            "current_price": r.current_price,
            "return_pct": r.return_pct,
            "is_profitable": r.is_profitable,
            "horizon": r.horizon,
            "tracked_at": r.tracked_at.isoformat() if r.tracked_at else None,
        }
        for r in rows
    ]

    return {"items": items, "total": total, "page": page, "limit": limit, "horizon": horizon}
