"""Redis-backed rate limiting implemented as FastAPI dependencies.

Uses a fixed-window counter keyed by authenticated user (when available) or
client IP. Implemented as a dependency factory returning a plain function so
FastAPI can resolve its annotations and never gets confused by request-signature
introspection (a callable class instance would lack ``__globals__``).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, Request

from app.core.exceptions import RateLimitedError
from app.core.logging import get_logger
from app.db.redis import get_redis

log = get_logger(__name__)


def _client_key(request: Request) -> str:
    user_id = getattr(request.state, "user_id", None)
    if user_id:
        return f"user:{user_id}"
    if request.client:
        return f"ip:{request.client.host}"
    return "ip:unknown"


def rate_limiter(
    limit: int, window_seconds: int, *, scope: str
) -> Callable[[Request], Awaitable[None]]:
    """Build a fixed-window rate-limit dependency."""

    async def _dependency(request: Request) -> None:
        redis = get_redis()
        key = f"ratelimit:{scope}:{_client_key(request)}"
        try:
            current = await redis.incr(key)
            if current == 1:
                await redis.expire(key, window_seconds)
        except Exception as exc:  # noqa: BLE001
            # Fail-open on Redis outage so the API stays available; log loudly.
            log.warning("rate_limit_backend_error", error=str(exc), scope=scope)
            return
        if current > limit:
            raise RateLimitedError(
                f"Rate limit exceeded: {limit} requests per {window_seconds}s for '{scope}'."
            )

    return _dependency


# Pre-configured limiters for common scopes.
RegisterRateLimit = Annotated[None, Depends(rate_limiter(5, 3600, scope="register"))]
LoginRateLimit = Annotated[None, Depends(rate_limiter(10, 60, scope="login"))]
RefreshRateLimit = Annotated[None, Depends(rate_limiter(30, 60, scope="refresh"))]
DefaultRateLimit = Annotated[None, Depends(rate_limiter(100, 60, scope="default"))]
