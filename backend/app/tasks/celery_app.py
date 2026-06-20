"""Celery application factory.

Workers: ``celery -A app.tasks.celery_app worker -Q analysis --loglevel=info``
Beat:    ``celery -A app.tasks.celery_app beat --scheduler redbeat.RedBeatScheduler``
"""

from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "market_analyser",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.tasks.analysis_tasks",
        "app.tasks.scheduler_tasks",
        "app.tasks.performance_tracker",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={
        "app.tasks.analysis_tasks.run_analysis_task": {"queue": "analysis"},
        "app.tasks.scheduler_tasks.dispatch_scheduled_analyses": {"queue": "default"},
    },
    # RedBeat dynamic beat schedule (per-user cron jobs are managed in the DB).
    redbeat_redis_url=settings.CELERY_BROKER_URL,
    beat_schedule={
        # Dispatcher runs every minute and fires per-user tasks when the user's
        # configured schedule_time matches the current minute.
        "dispatch-scheduled-analyses": {
            "task": "app.tasks.scheduler_tasks.dispatch_scheduled_analyses",
            "schedule": crontab(minute="*"),
        },
        # Performance tracker runs weekdays at 18:00 UTC to update realised
        # returns for past recommendations across all horizons (1w/1m/3m).
        "update-performance": {
            "task": "app.tasks.performance_tracker.update_performance",
            "schedule": crontab(hour=18, minute=0, day_of_week="1-5"),
        },
    },
)
