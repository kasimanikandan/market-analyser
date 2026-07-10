"""Celery tasks for the AI analysis pipeline.

Each task runs one full analysis for one user/exchange pair:
  1. Fetch user settings (risk_tolerance, markets, expertise_level).
  2. Get seed tickers for the exchange.
  3. Call run_analysis() (async, bridged via asyncio.run).
  4. Persist the AnalysisRun record with the structured result.
  5. Fire notifications (email + push) if enabled.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from app.core.logging import get_logger
from app.tasks.celery_app import celery_app

log = get_logger(__name__)


# ── Pure async core (called by both Celery and inline fallback) ───────────────

async def _publish(run_id: str, event: dict) -> None:
    """Publish a pipeline step event to Redis pub/sub (non-blocking, fail-open)."""
    import json  # noqa: PLC0415
    try:
        from app.db.redis import get_redis  # noqa: PLC0415
        await get_redis().publish(f"pipeline:{run_id}", json.dumps(event))
    except Exception:  # noqa: BLE001
        pass


async def _execute_analysis(run_id: str, user_id: str, exchange: str) -> None:
    """Full async pipeline: fetch settings → run AI → persist → notify."""
    from sqlalchemy import select

    from app.agents.analysis_client import run_analysis
    from app.core.config import settings as cfg
    from app.core.markets import get_exchange
    from app.db.models.analysis import AnalysisRun
    from app.db.models.settings import UserSettings
    from app.db.postgres import AsyncSessionLocal
    from app.market.universe import seed_universe
    from app.services.notification_service import send_analysis_notifications

    # ── Transaction 1: mark running + load settings (commit immediately so UI sees it) ──
    async with AsyncSessionLocal() as db:
        run: AnalysisRun | None = await db.get(AnalysisRun, run_id)
        if not run:
            log.error("analysis_run_not_found", run_id=run_id)
            return

        run.status = "running"
        await db.commit()
        await _publish(run_id, {"type": "step_update", "step": "Market Status Check", "status": "running"})

        user_settings = (
            await db.execute(select(UserSettings).where(UserSettings.user_id == user_id))
        ).scalar_one_or_none()
        risk_tolerance = user_settings.risk_tolerance if user_settings else "Moderate"
        expertise_level = user_settings.expertise_level if user_settings else "Intermediate"
        data_lookback_days = user_settings.data_lookback_days if user_settings else 1
        llm_provider = user_settings.llm_provider if user_settings else "anthropic"
        llm_model = user_settings.llm_model if user_settings else cfg.CLAUDE_MODEL

        user_api_key: str | None = None
        if user_settings and user_settings.llm_api_key_encrypted:
            try:
                from app.core.crypto import decrypt_field  # noqa: PLC0415
                user_api_key = decrypt_field(user_settings.llm_api_key_encrypted)
            except Exception:  # noqa: BLE001
                pass

        exc_meta = get_exchange(exchange)
        currency = exc_meta.currency if exc_meta else "USD"

    # ── Transaction 2: run the full pipeline, persist result ──────────────────
    tickers = seed_universe(exchange)
    log.info("analysis_starting", run_id=run_id, exchange=exchange, tickers=len(tickers))
    await _publish(run_id, {"type": "step_update", "step": "Market Status Check", "status": "complete"})
    await _publish(run_id, {"type": "step_update", "step": "Data Collection", "status": "running"})
    async with AsyncSessionLocal() as db:
        run = await db.get(AnalysisRun, run_id)
        if not run:
            log.error("analysis_run_not_found", run_id=run_id)
            return

        try:
            await _publish(run_id, {"type": "step_update", "step": "Data Collection", "status": "complete"})
            await _publish(run_id, {"type": "step_update", "step": "Technical Analysis", "status": "running"})
            await _publish(run_id, {"type": "step_update", "step": "Fundamental Analysis", "status": "running"})
            await _publish(run_id, {"type": "step_update", "step": "Sentiment Analysis", "status": "running"})
            await _publish(run_id, {"type": "step_update", "step": "AI Prediction Engine", "status": "running"})
            agent_result, meta = await asyncio.wait_for(
                run_analysis(
                    exchange,
                    tickers,
                    user_id=user_id,
                    risk_tolerance=risk_tolerance,
                    expertise_level=expertise_level,
                    data_lookback_days=data_lookback_days,
                    provider_name=llm_provider,
                    model=llm_model,
                    user_api_key=user_api_key,
                ),
                timeout=600.0,  # 10-minute hard ceiling
            )

            duration = (
                (meta.completed_at - meta.started_at).total_seconds()
                if meta.completed_at
                else 0.0
            )

            # Build the serialisable result dict that matches AnalysisResultResponse.
            top_10 = []
            for p in agent_result.predictions:
                top_10.append({
                    "ticker": p.ticker,
                    "company_name": p.company_name,
                    "exchange": exchange,
                    "sector": p.sector,
                    "current_price": p.current_price,
                    "currency": currency,
                    "action": p.action,
                    "confidence": p.confidence,
                    "risk_level": p.risk,
                    "price_target_1w": p.price_targets.one_week,
                    "price_target_1m": p.price_targets.one_month,
                    "price_target_3m": p.price_targets.three_month,
                    "stop_loss": p.stop_loss,
                    "rationale": p.rationale,
                    "technical_score": 0,
                    "fundamental_score": 0,
                    "sentiment_score": 0,
                })

            result_dict = {
                "run_id": run_id,
                "exchange": exchange,
                "analysis_date": meta.started_at.date().isoformat(),
                "market_regime": "Neutral",
                "macro_summary": agent_result.market_summary,
                "sector_rotation": {},
                "top_10": top_10,
                "total_tokens_used": meta.input_tokens + meta.output_tokens,
                "duration_seconds": duration,
                "model": cfg.CLAUDE_MODEL,
            }

            await _publish(run_id, {"type": "step_update", "step": "Technical Analysis", "status": "complete"})
            await _publish(run_id, {"type": "step_update", "step": "Fundamental Analysis", "status": "complete"})
            await _publish(run_id, {"type": "step_update", "step": "Sentiment Analysis", "status": "complete"})
            await _publish(run_id, {"type": "step_update", "step": "AI Prediction Engine", "status": "complete"})
            await _publish(run_id, {"type": "step_update", "step": "Report Generation", "status": "running"})

            run.status = "completed"
            run.result = result_dict
            run.input_tokens = meta.input_tokens
            run.output_tokens = meta.output_tokens
            run.tool_calls = meta.tool_calls
            run.completed_at = datetime.now(timezone.utc)
            await db.commit()
            log.info("analysis_saved", run_id=run_id, predictions=len(top_10))
            await _publish(run_id, {"type": "step_update", "step": "Report Generation", "status": "complete"})
            await _publish(run_id, {"type": "run_complete", "status": "completed"})

            # Send notifications (non-blocking; failures don't fail the run).
            if user_settings:
                await send_analysis_notifications(
                    user_id=user_id,
                    run_id=run_id,
                    exchange=exchange,
                    top_10=top_10,
                    user_settings=user_settings,
                )

        except Exception as exc:  # noqa: BLE001
            run.status = "failed"
            run.error = str(exc)
            run.completed_at = datetime.now(timezone.utc)
            await db.commit()
            log.error("analysis_failed", run_id=run_id, error=str(exc))
            await _publish(run_id, {"type": "run_complete", "status": "failed", "error": str(exc)})
            raise


# ── Celery task (sync wrapper) ────────────────────────────────────────────────

@celery_app.task(
    name="app.tasks.analysis_tasks.run_analysis_task",
    bind=True,
    max_retries=0,
    acks_late=False,
)
def run_analysis_task(self, *, run_id: str, user_id: str, exchange: str) -> None:
    """Celery entry-point: bridges sync Celery world to async pipeline."""
    log.info("celery_task_started", run_id=run_id, task_id=self.request.id)
    try:
        asyncio.run(_execute_analysis(run_id, user_id, exchange))
    except Exception as exc:  # noqa: BLE001
        log.error("celery_task_error", run_id=run_id, error=str(exc))
        raise
