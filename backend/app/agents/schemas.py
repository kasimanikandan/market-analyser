"""Pydantic schemas for AI analysis output (structured prediction)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class PriceTargets(BaseModel):
    one_week: float | None = Field(default=None, description="1-week price target")
    one_month: float | None = Field(default=None, description="1-month price target")
    three_month: float | None = Field(default=None, description="3-month price target")


class StockPrediction(BaseModel):
    rank: int = Field(ge=1, le=10)
    ticker: str
    company_name: str | None = None
    sector: str | None = None
    action: Literal["Buy", "Hold", "Watch"]
    confidence: int = Field(ge=0, le=100, description="Signal-confluence confidence 0-100")
    risk: Literal["Low", "Medium", "High"]
    current_price: float | None = None
    price_targets: PriceTargets = Field(default_factory=PriceTargets)
    stop_loss: float | None = None
    position_size_pct: float | None = Field(
        default=None, ge=0, le=100, description="Suggested % of portfolio"
    )
    key_factors: list[str] = Field(default_factory=list, max_length=3)
    rationale: str = Field(description="2-4 sentence evidence summary")


class AnalysisResult(BaseModel):
    """The full structured output of one analysis run."""

    exchange: str
    market_summary: str = Field(description="Brief market context for the day")
    predictions: list[StockPrediction] = Field(max_length=10)
    data_quality: Literal["full", "degraded"] = "full"
    disclaimer: str = (
        "AI-generated analysis for informational purposes only. Not financial advice."
    )


class RunMetadata(BaseModel):
    run_id: str
    user_id: str | None = None
    exchange: str
    started_at: datetime
    completed_at: datetime | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    tool_calls: int = 0
    status: Literal["running", "completed", "failed"] = "running"
    error: str | None = None
