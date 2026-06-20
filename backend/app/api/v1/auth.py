"""Authentication endpoints: register, login, refresh, logout, me, email verification, password reset."""

from __future__ import annotations

import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser
from app.core.config import settings
from app.core.exceptions import UnauthorizedError
from app.core.rate_limit import DefaultRateLimit, LoginRateLimit, RefreshRateLimit, RegisterRateLimit
from app.db.models.user import User
from app.db.postgres import get_db
from app.schemas.auth import (
    AccessTokenResponse,
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserPublic,
)
from app.services.auth_service import AuthService

router = APIRouter()

_REFRESH_COOKIE = "refresh_token"


def _user_public(service: AuthService, user: User) -> UserPublic:
    return UserPublic(
        user_id=user.user_id,
        email=service.decrypt_user_email(user),
        full_name=service.decrypt_user_name(user),
        role=user.role,
        email_verified=user.email_verified,
        mfa_enabled=user.mfa_enabled,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=_REFRESH_COOKIE,
        value=token,
        httponly=True,
        secure=settings.is_production,
        samesite="strict",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )


@router.post("/register", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
async def register(
    _rl: RegisterRateLimit,
    payload: RegisterRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserPublic:
    service = AuthService(db)
    user = await service.register(payload.email, payload.password, payload.full_name)
    await db.flush()
    # Fire-and-forget: send verification email without blocking the response.
    asyncio.create_task(service.send_verification_email(user))
    return _user_public(service, user)


@router.post("/login", response_model=TokenResponse)
async def login(
    _rl: LoginRateLimit,
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    service = AuthService(db)
    user, access_token, refresh_token = await service.authenticate(
        payload.email,
        payload.password,
        device_name=payload.device_name,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    _set_refresh_cookie(response, refresh_token)
    return TokenResponse(
        access_token=access_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        refresh_token=refresh_token,
        user=_user_public(service, user),
    )


@router.post("/refresh", response_model=AccessTokenResponse)
async def refresh(
    _rl: RefreshRateLimit,
    request: Request,
    response: Response,
    payload: RefreshRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AccessTokenResponse:
    raw_token = payload.refresh_token or request.cookies.get(_REFRESH_COOKIE)
    if not raw_token:
        raise UnauthorizedError("Missing refresh token.")

    service = AuthService(db)
    _user, access_token, new_refresh = await service.rotate_refresh_token(raw_token)
    _set_refresh_cookie(response, new_refresh)
    return AccessTokenResponse(
        access_token=access_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    payload: RefreshRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    raw_token = payload.refresh_token or request.cookies.get(_REFRESH_COOKIE)
    if raw_token:
        await AuthService(db).logout(raw_token)
    response.delete_cookie(_REFRESH_COOKIE, path="/api/v1/auth")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UserPublic)
async def me(
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserPublic:
    return _user_public(AuthService(db), user)


@router.post("/verify-email", status_code=status.HTTP_204_NO_CONTENT)
async def verify_email(
    db: Annotated[AsyncSession, Depends(get_db)],
    token: str = Query(..., description="Email verification token from the link"),
) -> Response:
    """Verify a user's email address using the token sent to their inbox."""
    await AuthService(db).verify_email(token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/password/reset/request", status_code=status.HTTP_204_NO_CONTENT)
async def password_reset_request(
    _rl: DefaultRateLimit,
    payload: PasswordResetRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Request a password-reset OTP sent to the given email address."""
    await AuthService(db).request_password_reset(str(payload.email))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/password/reset/confirm", status_code=status.HTTP_204_NO_CONTENT)
async def password_reset_confirm(
    _rl: DefaultRateLimit,
    payload: PasswordResetConfirm,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Confirm a password reset using the OTP and set a new password."""
    await AuthService(db).confirm_password_reset(
        str(payload.email), payload.otp, payload.new_password
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
