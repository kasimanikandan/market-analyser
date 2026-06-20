"""Health and readiness probes."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import text

from app.db.mongodb import get_mongo_client
from app.db.postgres import engine
from app.db.redis import get_redis

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    """Liveness probe — process is up."""
    return {"status": "ok"}


@router.get("/ready")
async def ready() -> dict[str, object]:
    """Readiness probe — dependencies are reachable."""
    checks: dict[str, str] = {}

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["postgres"] = "up"
    except Exception:  # noqa: BLE001
        checks["postgres"] = "down"

    try:
        await get_redis().ping()
        checks["redis"] = "up"
    except Exception:  # noqa: BLE001
        checks["redis"] = "down"

    try:
        await get_mongo_client().admin.command("ping")
        checks["mongodb"] = "up"
    except Exception:  # noqa: BLE001
        checks["mongodb"] = "down"

    all_up = all(v == "up" for v in checks.values())
    return {"status": "ready" if all_up else "degraded", "services": checks}
