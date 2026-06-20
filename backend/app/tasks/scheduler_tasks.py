"""Celery beat task: dispatch per-user scheduled analyses.

Runs every minute. For each user whose schedule_time matches the current
UTC minute (converted from their timezone), enqueues a run_analysis_task
for each of their configured markets.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from app.core.logging import get_logger
from app.tasks.celery_app import celery_app

log = get_logger(__name__)


async def _dispatch() -> None:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    from sqlalchemy import select

    from app.core.ids import new_id
    from app.db.models.analysis import AnalysisRun
    from app.db.models.settings import UserSettings
    from app.db.postgres import AsyncSessionLocal
    from app.tasks.analysis_tasks import run_analysis_task

    now_utc = datetime.now(timezone.utc)

    async with AsyncSessionLocal() as db:
        rows = (
            await db.execute(
                select(UserSettings).where(UserSettings.schedule_enabled.is_(True))
            )
        ).scalars().all()

        for s in rows:
            try:
                tz = ZoneInfo(s.schedule_timezone or "UTC")
            except ZoneInfoNotFoundError:
                tz = ZoneInfo("UTC")

            now_local = now_utc.astimezone(tz)
            scheduled = s.schedule_time  # datetime.time in user's timezone
            if now_local.hour != scheduled.hour or now_local.minute != scheduled.minute:
                continue

            for exchange in (s.markets or ["NSE"]):
                run = AnalysisRun(
                    run_id=new_id("run"),
                    user_id=s.user_id,
                    exchange=exchange,
                    status="pending",
                )
                db.add(run)
                await db.flush()
                run_analysis_task.apply_async(
                    kwargs={
                        "run_id": run.run_id,
                        "user_id": s.user_id,
                        "exchange": exchange,
                    },
                    queue="analysis",
                )
                log.info(
                    "scheduled_analysis_dispatched",
                    user_id=s.user_id,
                    exchange=exchange,
                    run_id=run.run_id,
                )
        await db.commit()


@celery_app.task(name="app.tasks.scheduler_tasks.dispatch_scheduled_analyses")
def dispatch_scheduled_analyses() -> None:
    asyncio.run(_dispatch())
