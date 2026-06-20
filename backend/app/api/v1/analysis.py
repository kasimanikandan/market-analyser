"""Analysis pipeline API: trigger, poll status, list history."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser
from app.core.exceptions import NotFoundError, ValidationError
from app.core.ids import new_id
from app.core.logging import get_logger
from app.core.markets import SUPPORTED_EXCHANGES
from app.db.models.analysis import AnalysisRun
from app.db.postgres import get_db
from app.schemas.analysis import (
    AnalysisResultResponse,
    AnalysisRunListResponse,
    AnalysisRunResponse,
    StockPredictionResponse,
    TriggerRequest,
    TriggerResponse,
)

router = APIRouter()
log = get_logger(__name__)


def _run_to_response(run: AnalysisRun) -> AnalysisRunResponse:
    result_resp: AnalysisResultResponse | None = None
    if run.result:
        top_10 = [StockPredictionResponse(**p) for p in run.result.get("top_10", [])]
        result_resp = AnalysisResultResponse(
            run_id=run.result.get("run_id", run.run_id),
            exchange=run.result.get("exchange", run.exchange),
            analysis_date=run.result.get("analysis_date", ""),
            market_regime=run.result.get("market_regime", "Neutral"),
            macro_summary=run.result.get("macro_summary", ""),
            sector_rotation=run.result.get("sector_rotation", {}),
            top_10=top_10,
            total_tokens_used=run.result.get("total_tokens_used", 0),
            duration_seconds=run.result.get("duration_seconds", 0.0),
            model=run.result.get("model", ""),
        )
    return AnalysisRunResponse(
        run_id=run.run_id,
        user_id=run.user_id,
        exchange=run.exchange,
        status=run.status,  # type: ignore[arg-type]
        created_at=run.created_at,
        completed_at=run.completed_at,
        result=result_resp,
        error=run.error,
    )


@router.post("/trigger", response_model=TriggerResponse, status_code=202)
async def trigger_analysis(
    body: TriggerRequest,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TriggerResponse:
    """Queue a fresh analysis run for the given exchange. Returns immediately."""
    if body.exchange not in SUPPORTED_EXCHANGES:
        raise ValidationError(f"Unsupported exchange: {body.exchange}")

    run = AnalysisRun(
        run_id=new_id("run"),
        user_id=user.user_id,
        exchange=body.exchange,
        status="pending",
    )
    db.add(run)
    await db.flush()

    # Dispatch to Celery (import here to avoid circular at startup).
    try:
        from app.tasks.analysis_tasks import run_analysis_task  # noqa: PLC0415
        run_analysis_task.apply_async(
            kwargs={"run_id": run.run_id, "user_id": user.user_id, "exchange": body.exchange},
            queue="analysis",
        )
        log.info("analysis_queued", run_id=run.run_id, exchange=body.exchange, user_id=user.user_id)
    except Exception as exc:  # noqa: BLE001
        # Celery not available (no broker) — run inline for dev convenience.
        log.warning("celery_unavailable_running_inline", error=str(exc))
        run.status = "running"
        await db.flush()
        from app.tasks.analysis_tasks import _execute_analysis  # noqa: PLC0415
        import asyncio  # noqa: PLC0415
        asyncio.create_task(_execute_analysis(run.run_id, user.user_id, body.exchange))

    return TriggerResponse(run_id=run.run_id)


@router.get("/latest", response_model=AnalysisRunResponse)
async def get_latest_run(
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    exchange: str | None = Query(None),
) -> AnalysisRunResponse:
    """Return the most recent completed analysis run for this user."""
    q = (
        select(AnalysisRun)
        .where(AnalysisRun.user_id == user.user_id)
        .order_by(AnalysisRun.created_at.desc())
    )
    if exchange:
        q = q.where(AnalysisRun.exchange == exchange)

    run = (await db.execute(q.limit(1))).scalar_one_or_none()
    if not run:
        raise NotFoundError("AnalysisRun")
    return _run_to_response(run)


@router.get("/history", response_model=AnalysisRunListResponse)
async def list_runs(
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
) -> AnalysisRunListResponse:
    """Paginated list of all analysis runs for this user."""
    base_q = select(AnalysisRun).where(AnalysisRun.user_id == user.user_id)
    total: int = (
        await db.execute(select(func.count()).select_from(base_q.subquery()))
    ).scalar_one()
    rows = (
        await db.execute(
            base_q.order_by(AnalysisRun.created_at.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
    ).scalars().all()
    return AnalysisRunListResponse(
        items=[_run_to_response(r) for r in rows],
        total=total,
        page=page,
        limit=limit,
    )


@router.get("/{run_id}", response_model=AnalysisRunResponse)
async def get_run(
    run_id: str,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AnalysisRunResponse:
    """Return a single run by ID (must belong to the requesting user)."""
    run = await db.get(AnalysisRun, run_id)
    if not run or run.user_id != user.user_id:
        raise NotFoundError("AnalysisRun")
    return _run_to_response(run)
