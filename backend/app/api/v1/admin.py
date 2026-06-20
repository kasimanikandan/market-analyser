"""Admin-only endpoints for user management, system health, pipelines, usage, and triggers."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.ids import new_id
from app.core.logging import get_logger
from app.core.markets import SUPPORTED_EXCHANGES
from app.core.rate_limit import DefaultRateLimit
from app.db.models.analysis import AnalysisRun
from app.db.models.user import User
from app.db.postgres import get_db
from app.schemas.admin import (
    UpdateRoleRequest,
    UpdateStatusRequest,
    UserAdminItem,
    UserListResponse,
)
from app.services.auth_service import AuthService

log = get_logger(__name__)

router = APIRouter()

AdminOnly = Annotated[User, Depends(require_role("admin"))]


def _to_item(user: User) -> UserAdminItem:
    try:
        email = AuthService.decrypt_user_email(user)
    except Exception:
        email = "[encrypted]"
    try:
        full_name = AuthService.decrypt_user_name(user) if user.full_name_encrypted else None
    except Exception:
        full_name = None
    return UserAdminItem(
        user_id=user.user_id,
        email=email,
        full_name=full_name,
        role=user.role,  # type: ignore[arg-type]
        is_active=user.is_active,
        email_verified=user.email_verified,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


@router.get("/users", response_model=UserListResponse)
async def list_users(
    _admin: AdminOnly,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    role: str | None = Query(None, description="Filter by role: admin or user"),
):
    """Return paginated list of all users. Admin only."""
    base_q = select(User)
    if role:
        base_q = base_q.where(User.role == role)

    total: int = (
        await db.execute(select(func.count()).select_from(base_q.subquery()))
    ).scalar_one()

    rows = (
        await db.execute(
            base_q.order_by(User.created_at.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
    ).scalars().all()

    return UserListResponse(items=[_to_item(u) for u in rows], total=total, page=page, limit=limit)


@router.get("/users/{user_id}", response_model=UserAdminItem)
async def get_user(
    user_id: str,
    _admin: AdminOnly,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Return a single user by ID. Admin only."""
    user = await db.get(User, user_id)
    if not user:
        raise NotFoundError("User")
    return _to_item(user)


@router.put("/users/{user_id}/role", response_model=UserAdminItem)
async def update_user_role(
    user_id: str,
    body: UpdateRoleRequest,
    admin: AdminOnly,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Change a user's role. Admin cannot downgrade their own account."""
    if user_id == admin.user_id and body.role != "admin":
        raise ForbiddenError("Admins cannot remove their own admin role.")
    user = await db.get(User, user_id)
    if not user:
        raise NotFoundError("User")
    user.role = body.role
    await db.flush()
    return _to_item(user)


@router.patch("/users/{user_id}/status", response_model=UserAdminItem)
async def update_user_status(
    user_id: str,
    body: UpdateStatusRequest,
    admin: AdminOnly,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Activate or deactivate a user account. Admin cannot deactivate themselves."""
    if user_id == admin.user_id and not body.is_active:
        raise ForbiddenError("Admins cannot deactivate their own account.")
    user = await db.get(User, user_id)
    if not user:
        raise NotFoundError("User")
    user.is_active = body.is_active
    await db.flush()
    return _to_item(user)


# ── System health ─────────────────────────────────────────────────────────────


@router.get("/system/health")
async def system_health(
    _admin: AdminOnly,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """Check connectivity to all backing services. Admin only."""
    results: dict[str, str] = {}

    # PostgreSQL
    try:
        await db.execute(text("SELECT 1"))
        results["postgres"] = "ok"
    except Exception as exc:  # noqa: BLE001
        log.warning("health_postgres_error", error=str(exc))
        results["postgres"] = "error"

    # Redis
    try:
        from app.db.redis import get_redis  # noqa: PLC0415
        await get_redis().ping()
        results["redis"] = "ok"
    except Exception as exc:  # noqa: BLE001
        log.warning("health_redis_error", error=str(exc))
        results["redis"] = "error"

    # MongoDB
    try:
        from app.db.mongodb import get_mongo_db  # noqa: PLC0415
        await get_mongo_db().command("ping")
        results["mongodb"] = "ok"
    except Exception as exc:  # noqa: BLE001
        log.warning("health_mongodb_error", error=str(exc))
        results["mongodb"] = "error"

    # Celery (check broker reachability via Redis ping on the broker DB)
    try:
        from app.core.config import settings as cfg  # noqa: PLC0415
        import redis.asyncio as aioredis  # noqa: PLC0415
        r = aioredis.from_url(cfg.CELERY_BROKER_URL, socket_connect_timeout=2)
        await r.ping()
        await r.aclose()
        results["celery"] = "ok"
    except Exception as exc:  # noqa: BLE001
        log.warning("health_celery_error", error=str(exc))
        results["celery"] = "error"

    return results


# ── Pipeline listing ──────────────────────────────────────────────────────────


@router.get("/pipelines")
async def list_pipelines(
    _admin: AdminOnly,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    status: str | None = Query(None, description="Filter by status: pending/running/completed/failed"),
) -> dict:
    """List recent analysis runs across all users. Admin only."""
    base_q = select(AnalysisRun)
    if status:
        base_q = base_q.where(AnalysisRun.status == status)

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

    items = [
        {
            "run_id": r.run_id,
            "user_id": r.user_id,
            "exchange": r.exchange,
            "status": r.status,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            "input_tokens": r.input_tokens,
            "output_tokens": r.output_tokens,
            "tool_calls": r.tool_calls,
            "error": r.error,
        }
        for r in rows
    ]
    return {"items": items, "total": total, "page": page, "limit": limit}


# ── Usage statistics ──────────────────────────────────────────────────────────


@router.get("/usage")
async def get_usage(
    _admin: AdminOnly,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """Return aggregated token usage statistics. Admin only."""
    # Overall totals
    totals_row = (
        await db.execute(
            select(
                func.count(AnalysisRun.run_id).label("total_runs"),
                func.coalesce(func.sum(AnalysisRun.input_tokens), 0).label("total_input_tokens"),
                func.coalesce(func.sum(AnalysisRun.output_tokens), 0).label("total_output_tokens"),
                func.coalesce(func.sum(AnalysisRun.tool_calls), 0).label("total_tool_calls"),
            )
        )
    ).one()

    # By status
    status_rows = (
        await db.execute(
            select(
                AnalysisRun.status,
                func.count(AnalysisRun.run_id).label("count"),
            ).group_by(AnalysisRun.status)
        )
    ).all()

    # Top exchanges by run count
    exchange_rows = (
        await db.execute(
            select(
                AnalysisRun.exchange,
                func.count(AnalysisRun.run_id).label("count"),
            )
            .group_by(AnalysisRun.exchange)
            .order_by(func.count(AnalysisRun.run_id).desc())
            .limit(10)
        )
    ).all()

    return {
        "total_runs": totals_row.total_runs,
        "total_input_tokens": totals_row.total_input_tokens,
        "total_output_tokens": totals_row.total_output_tokens,
        "total_tool_calls": totals_row.total_tool_calls,
        "by_status": {row.status: row.count for row in status_rows},
        "top_exchanges": [
            {"exchange": row.exchange, "run_count": row.count} for row in exchange_rows
        ],
    }


# ── Admin-triggered analysis ──────────────────────────────────────────────────


@router.post("/analysis/trigger/{user_id}")
async def admin_trigger_analysis(
    user_id: str,
    exchange: str,
    _rl: DefaultRateLimit,
    admin: AdminOnly,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """Trigger an analysis pipeline run for any user. Admin override."""
    from app.core.exceptions import ValidationError  # noqa: PLC0415

    if exchange not in SUPPORTED_EXCHANGES:
        raise ValidationError(f"Unsupported exchange: {exchange}")

    target_user = await db.get(User, user_id)
    if not target_user:
        raise NotFoundError("User")

    run = AnalysisRun(
        run_id=new_id("run"),
        user_id=user_id,
        exchange=exchange,
        status="pending",
    )
    db.add(run)
    await db.flush()

    try:
        from app.tasks.analysis_tasks import run_analysis_task  # noqa: PLC0415
        run_analysis_task.apply_async(
            kwargs={"run_id": run.run_id, "user_id": user_id, "exchange": exchange},
            queue="analysis",
        )
        log.info(
            "admin_triggered_analysis",
            run_id=run.run_id,
            user_id=user_id,
            exchange=exchange,
            admin_id=admin.user_id,
        )
    except Exception as exc:  # noqa: BLE001
        log.warning("celery_unavailable_admin_trigger", error=str(exc))

    return {"run_id": run.run_id, "status": "pending", "user_id": user_id, "exchange": exchange}
