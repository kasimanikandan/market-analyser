"""Pydantic request/response schemas for the analysis pipeline API."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.core.markets import SUPPORTED_EXCHANGES


class TriggerRequest(BaseModel):
    exchange: str = Field(description="Exchange code, e.g. NSE, NASDAQ")

    def model_post_init(self, __context: object) -> None:
        if self.exchange not in SUPPORTED_EXCHANGES:
            raise ValueError(
                f"Unsupported exchange '{self.exchange}'. "
                f"Supported: {sorted(SUPPORTED_EXCHANGES)}"
            )


class TriggerResponse(BaseModel):
    run_id: str
    status: str = "pending"
    message: str = "Analysis queued."


class StockPredictionResponse(BaseModel):
    ticker: str
    company_name: str | None = None
    exchange: str
    sector: str | None = None
    current_price: float | None = None
    currency: str = "USD"
    action: Literal["Buy", "Hold", "Watch", "Avoid"]
    confidence: int = Field(ge=0, le=100)
    risk_level: Literal["Low", "Medium", "High"]
    price_target_1w: float | None = None
    price_target_1m: float | None = None
    price_target_3m: float | None = None
    stop_loss: float | None = None
    rationale: str
    technical_score: int = 0
    fundamental_score: int = 0
    sentiment_score: int = 0


class AnalysisResultResponse(BaseModel):
    run_id: str
    exchange: str
    analysis_date: str
    market_regime: str = "Neutral"
    macro_summary: str
    sector_rotation: dict[str, str] = {}
    top_10: list[StockPredictionResponse]
    total_tokens_used: int = 0
    duration_seconds: float = 0.0
    model: str


class AnalysisRunResponse(BaseModel):
    run_id: str
    user_id: str
    exchange: str
    status: Literal["pending", "running", "completed", "failed"]
    created_at: datetime
    completed_at: datetime | None = None
    result: AnalysisResultResponse | None = None
    error: str | None = None


class AnalysisRunListResponse(BaseModel):
    items: list[AnalysisRunResponse]
    total: int
    page: int
    limit: int
