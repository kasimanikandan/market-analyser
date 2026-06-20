"""Notification preferences API: FCM device tokens and web push subscriptions."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser
from app.core.config import settings
from app.core.ids import new_id
from app.core.logging import get_logger
from app.db.models.device_token import DevicePushToken
from app.db.postgres import get_db

router = APIRouter()
log = get_logger(__name__)


# ── Schemas ───────────────────────────────────────────────────────────────────


class RegisterTokenRequest(BaseModel):
    fcm_token: str
    device_name: str | None = None
    platform: str = "unknown"  # ios / android / web


class UnregisterTokenRequest(BaseModel):
    fcm_token: str


# ── Endpoints ─────────────────────────────────────────────────────────────────


@router.post("/device-token", status_code=status.HTTP_204_NO_CONTENT)
async def register_device_token(
    payload: RegisterTokenRequest,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Register (upsert) an FCM device token for the authenticated user."""
    # Try to find an existing row for (user_id, fcm_token) and update it;
    # otherwise insert a new one. We fall back to a plain select+insert because
    # SQLite (used in tests) does not support ON CONFLICT DO UPDATE via
    # sqlalchemy dialects consistently — real Postgres uses pg_insert.
    existing = await db.scalar(
        select(DevicePushToken).where(
            DevicePushToken.user_id == user.user_id,
            DevicePushToken.fcm_token == payload.fcm_token,
        )
    )
    if existing:
        existing.device_name = payload.device_name
        existing.platform = payload.platform
    else:
        db.add(
            DevicePushToken(
                id=new_id("dpt"),
                user_id=user.user_id,
                fcm_token=payload.fcm_token,
                device_name=payload.device_name,
                platform=payload.platform,
            )
        )
    log.info(
        "device_token_registered",
        user_id=user.user_id,
        platform=payload.platform,
    )


@router.delete("/device-token", status_code=status.HTTP_204_NO_CONTENT)
async def unregister_device_token(
    payload: UnregisterTokenRequest,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Unregister an FCM device token for the authenticated user."""
    await db.execute(
        delete(DevicePushToken).where(
            DevicePushToken.user_id == user.user_id,
            DevicePushToken.fcm_token == payload.fcm_token,
        )
    )
    log.info("device_token_unregistered", user_id=user.user_id)


@router.get("/vapid-key")
async def get_vapid_key() -> dict[str, str]:
    """Return the VAPID public key for web push subscription setup."""
    return {"public_key": settings.VAPID_PUBLIC_KEY}


class WebPushSubscription(BaseModel):
    endpoint: str
    keys: dict[str, str]
    device_name: str | None = None


@router.post("/web-push/subscribe", status_code=status.HTTP_204_NO_CONTENT)
async def web_push_subscribe(
    payload: WebPushSubscription,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Store a web push subscription as a device token entry (platform='web').

    The endpoint URL is used as the FCM token placeholder so it can be stored
    in the shared device_push_tokens table and looked up later.
    """
    endpoint = payload.endpoint
    existing = await db.scalar(
        select(DevicePushToken).where(
            DevicePushToken.user_id == user.user_id,
            DevicePushToken.fcm_token == endpoint,
        )
    )
    if existing:
        existing.device_name = payload.device_name
    else:
        db.add(
            DevicePushToken(
                id=new_id("dpt"),
                user_id=user.user_id,
                fcm_token=endpoint,
                device_name=payload.device_name,
                platform="web",
            )
        )
    log.info("web_push_subscribed", user_id=user.user_id)
