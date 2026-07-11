"""User settings endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.providers import PROVIDER_REGISTRY
from app.api.deps import CurrentUser
from app.core.crypto import decrypt_field, encrypt_field
from app.core.exceptions import NotFoundError
from app.db.models.settings import UserSettings
from app.db.postgres import get_db
from app.schemas.settings import SettingsResponse, SettingsUpdate

router = APIRouter()


def _to_response(s: UserSettings) -> SettingsResponse:
    return SettingsResponse(
        user_id=s.user_id,
        schedule_time=s.schedule_time,
        schedule_timezone=s.schedule_timezone,
        schedule_enabled=s.schedule_enabled,
        markets=s.markets,
        risk_tolerance=s.risk_tolerance,
        confidence_threshold=s.confidence_threshold,
        expertise_level=s.expertise_level,
        data_lookback_days=s.data_lookback_days,
        notify_email=s.notify_email,
        notify_mobile_push=s.notify_mobile_push,
        notify_web_push=s.notify_web_push,
        llm_provider=s.llm_provider,
        llm_model=s.llm_model,
        llm_api_key_set=s.llm_api_key_encrypted is not None,
    )


@router.get("/providers")
async def list_providers() -> dict:
    """Return the registry of supported LLM providers and their available models."""
    return {"providers": PROVIDER_REGISTRY}


@router.get("", response_model=SettingsResponse)
async def get_settings(
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SettingsResponse:
    s = await db.get(UserSettings, user.user_id)
    if s is None:
        raise NotFoundError("Settings")
    return _to_response(s)


@router.put("", response_model=SettingsResponse)
async def update_settings(
    payload: SettingsUpdate,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SettingsResponse:
    # Validate provider+model combination.
    provider_info = PROVIDER_REGISTRY.get(payload.llm_provider)
    if provider_info:
        valid_model_ids = {m["id"] for m in provider_info["models"]}
        if payload.llm_model not in valid_model_ids:
            from app.core.exceptions import ValidationError
            raise ValidationError(
                f"Model '{payload.llm_model}' is not valid for provider '{payload.llm_provider}'. "
                f"Valid models: {sorted(valid_model_ids)}"
            )

    s = await db.get(UserSettings, user.user_id)
    if s is None:
        s = UserSettings(user_id=user.user_id)
        db.add(s)

    s.schedule_time = payload.schedule_time
    s.schedule_timezone = payload.schedule_timezone
    s.schedule_enabled = payload.schedule_enabled
    s.markets = payload.markets
    s.risk_tolerance = payload.risk_tolerance
    s.confidence_threshold = payload.confidence_threshold
    s.expertise_level = payload.expertise_level
    s.data_lookback_days = payload.data_lookback_days
    s.notify_email = payload.notify_email
    s.notify_mobile_push = payload.notify_mobile_push
    s.notify_web_push = payload.notify_web_push
    s.llm_provider = payload.llm_provider
    s.llm_model = payload.llm_model

    # Handle API key: null → keep existing, "" → clear, non-empty string → encrypt and store.
    if payload.llm_api_key is not None:
        if payload.llm_api_key == "":
            s.llm_api_key_encrypted = None
        else:
            s.llm_api_key_encrypted = encrypt_field(payload.llm_api_key)

    await db.flush()
    return _to_response(s)
