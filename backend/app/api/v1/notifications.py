"""Notification preferences API: FCM device tokens and web push subscriptions."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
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


@router.post("/device-token", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def register_device_token(
    payload: RegisterTokenRequest,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Register (upsert) an FCM device token for the authenticated user."""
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
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/device-token", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def unregister_device_token(
    payload: UnregisterTokenRequest,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Unregister an FCM device token for the authenticated user."""
    await db.execute(
        delete(DevicePushToken).where(
            DevicePushToken.user_id == user.user_id,
            DevicePushToken.fcm_token == payload.fcm_token,
        )
    )
    log.info("device_token_unregistered", user_id=user.user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/vapid-key")
async def get_vapid_key() -> dict[str, str]:
    """Return the VAPID public key for web push subscription setup."""
    return {"public_key": settings.VAPID_PUBLIC_KEY}


class WebPushSubscription(BaseModel):
    endpoint: str
    keys: dict[str, str]
    device_name: str | None = None


@router.post("/web-push/subscribe", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def web_push_subscribe(
    payload: WebPushSubscription,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Store a web push subscription as a device token entry (platform='web')."""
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
    return Response(status_code=status.HTTP_204_NO_CONTENT)
