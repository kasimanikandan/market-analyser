"""Shared FastAPI dependencies: authentication and authorization."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.jwt import decode_access_token
from app.db.models.user import User
from app.db.postgres import get_db

_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    if credentials is None:
        raise UnauthorizedError("Missing bearer token.")

    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Invalid token subject.")

    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("User not found or inactive.")

    # Expose user_id for per-user rate limiting.
    request.state.user_id = user.user_id
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*allowed_roles: str):
    """Dependency factory enforcing that the user has one of the given roles."""

    async def _checker(user: CurrentUser) -> User:
        if user.role not in allowed_roles:
            raise ForbiddenError()
        return user

    return _checker


async def get_verified_user(user: CurrentUser) -> User:
    if not user.email_verified:
        raise ForbiddenError("Email verification required.")
    return user


VerifiedUser = Annotated[User, Depends(get_verified_user)]
