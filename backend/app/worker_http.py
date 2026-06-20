"""HTTP worker entrypoint for the Cloud Run analysis worker.

Cloud Tasks / Pub/Sub push a per-user analysis request to ``POST /run``. This
keeps the serverless (Cloud Run) deployment free of an always-on Celery broker:
the queue is Cloud Tasks, and Cloud Run autoscales this service on push load.

On GKE we instead run Celery workers (see deploy/gcp/gke) — the underlying
``run_analysis`` call is identical; only the trigger differs.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, status
from pydantic import BaseModel

from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.market.universe import seed_universe

configure_logging()
log = get_logger(__name__)

app = FastAPI(title="Market Analyser Worker", docs_url=None, openapi_url=None)


class RunRequest(BaseModel):
    user_id: str | None = None
    exchange: str
    risk_tolerance: str = "Moderate"
    expertise_level: str = "Intermediate"


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/run", status_code=status.HTTP_202_ACCEPTED)
async def run(
    payload: RunRequest,
    x_cloudtasks_queuename: Annotated[str | None, Header()] = None,
) -> dict[str, str]:
    """Execute one analysis run. Invoked by Cloud Tasks (push)."""
    # Defense in depth: in production, also verify the OIDC token on the request
    # (Cloud Run can enforce this at the ingress with --no-allow-unauthenticated).
    if settings.is_production and x_cloudtasks_queuename is None:
        raise HTTPException(status_code=403, detail="Forbidden")

    from app.agents.analysis_client import run_analysis

    tickers = seed_universe(payload.exchange)
    result, meta = await run_analysis(
        payload.exchange,
        tickers,
        user_id=payload.user_id,
        risk_tolerance=payload.risk_tolerance,
        expertise_level=payload.expertise_level,
    )
    # Persistence + notification dispatch happen here (recommendation phase).
    log.info(
        "worker_run_complete",
        run_id=meta.run_id,
        exchange=payload.exchange,
        predictions=len(result.predictions),
    )
    return {"run_id": meta.run_id, "status": meta.status}
