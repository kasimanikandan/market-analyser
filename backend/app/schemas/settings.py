"""Pydantic schemas for user settings."""

from __future__ import annotations

import re
from datetime import time
from zoneinfo import ZoneInfo, available_timezones

from pydantic import BaseModel, Field, field_validator

from app.agents.providers import DEFAULT_MODELS, PROVIDER_REGISTRY
from app.core.markets import SUPPORTED_EXCHANGES

_RISK_LEVELS = {"Conservative", "Moderate", "Aggressive"}
_EXPERTISE_LEVELS = {"Beginner", "Intermediate", "Advanced"}
_VALID_TZ = available_timezones()
_E164_RE = re.compile(r"^\+[1-9]\d{6,14}$")


class SettingsBase(BaseModel):
    schedule_time: time = Field(default=time(8, 0))
    schedule_timezone: str = Field(default="UTC")
    schedule_enabled: bool = True
    markets: list[str] = Field(default_factory=lambda: ["NSE"], min_length=1, max_length=8)
    risk_tolerance: str = "Moderate"
    confidence_threshold: int = Field(default=60, ge=0, le=100)
    expertise_level: str = "Intermediate"
    data_lookback_days: int = Field(default=1, ge=1, le=365)
    notify_email: bool = True
    notify_mobile_push: bool = True
    notify_web_push: bool = False
    notify_sms: bool = False
    phone_number: str | None = None
    # LLM provider preference
    llm_provider: str = "anthropic"
    llm_model: str = "claude-opus-4-8"

    @field_validator("schedule_time")
    @classmethod
    def validate_quarter_hour(cls, v: time) -> time:
        if v.minute % 15 != 0 or v.second != 0:
            raise ValueError("Schedule time must align to 15-minute increments.")
        return v

    @field_validator("schedule_timezone")
    @classmethod
    def validate_timezone(cls, v: str) -> str:
        if v not in _VALID_TZ:
            raise ValueError(f"Unknown timezone: {v}")
        ZoneInfo(v)
        return v

    @field_validator("markets")
    @classmethod
    def validate_markets(cls, v: list[str]) -> list[str]:
        invalid = [m for m in v if m not in SUPPORTED_EXCHANGES]
        if invalid:
            raise ValueError(f"Unsupported exchange(s): {', '.join(invalid)}")
        return sorted(set(v))

    @field_validator("risk_tolerance")
    @classmethod
    def validate_risk(cls, v: str) -> str:
        if v not in _RISK_LEVELS:
            raise ValueError(f"risk_tolerance must be one of {_RISK_LEVELS}")
        return v

    @field_validator("expertise_level")
    @classmethod
    def validate_expertise(cls, v: str) -> str:
        if v not in _EXPERTISE_LEVELS:
            raise ValueError(f"expertise_level must be one of {_EXPERTISE_LEVELS}")
        return v

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: str | None) -> str | None:
        if v is None or v == "":
            return None
        if not _E164_RE.match(v):
            raise ValueError("phone_number must be E.164 format (e.g. +14155552671)")
        return v

    @field_validator("llm_provider")
    @classmethod
    def validate_provider(cls, v: str) -> str:
        if v not in PROVIDER_REGISTRY:
            raise ValueError(f"Unsupported provider. Choose from: {list(PROVIDER_REGISTRY)}")
        return v

    @field_validator("llm_model")
    @classmethod
    def validate_model(cls, v: str) -> str:
        # We validate provider+model combination in the API layer (needs both fields).
        # Here we just ensure it's a non-empty string.
        if not v.strip():
            raise ValueError("llm_model cannot be empty")
        return v.strip()


class SettingsUpdate(SettingsBase):
    """Full replacement of settings (PUT semantics).

    `llm_api_key` is write-only — encrypted before storage, never returned.
    Pass null to keep the existing key; pass empty string "" to clear it.
    """
    llm_api_key: str | None = Field(
        default=None,
        description="Your own API key for the selected provider (write-only, AES-256 encrypted at rest)",
    )


class SettingsResponse(SettingsBase):
    user_id: str
    # True if user has stored their own API key for the current provider.
    llm_api_key_set: bool = False
