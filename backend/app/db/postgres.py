"""PostgreSQL async engine, session factory, and the declarative base.

Sessions are provided via the ``get_db`` FastAPI dependency, which commits on
success and rolls back on error.

Celery workers call ``asyncio.run()`` per task, which creates a new event loop
each time. asyncpg connections are bound to the event loop that created them,
so pooled connections from a previous loop cannot be reused. We detect the
Celery context via the ``CELERY_WORKER`` env var and switch to ``NullPool``
(no pooling) so every session creates a fresh, loop-safe connection.
"""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.core.config import settings

_in_celery = os.environ.get("CELERY_WORKER") == "true"

# SQLite (used in tests) does not accept QueuePool sizing arguments, so only
# pass them for server-backed dialects such as PostgreSQL.
_engine_kwargs: dict[str, object] = {"echo": settings.DEBUG, "pool_pre_ping": True}
if _in_celery:
    # NullPool: no connection reuse across asyncio.run() calls — avoids
    # "Future attached to a different loop" errors in Celery thread workers.
    _engine_kwargs["poolclass"] = NullPool
elif not settings.DATABASE_URL.startswith("sqlite"):
    _engine_kwargs["pool_size"] = settings.DB_POOL_SIZE
    _engine_kwargs["max_overflow"] = settings.DB_MAX_OVERFLOW

engine = create_async_engine(settings.DATABASE_URL, **_engine_kwargs)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding a transactional database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
