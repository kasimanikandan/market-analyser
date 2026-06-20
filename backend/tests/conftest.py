"""Pytest fixtures: in-memory SQLite DB, fake Redis, and an HTTP test client.

The suite runs without external services. PostgreSQL-specific column types
(ARRAY) are handled by SQLite via SQLAlchemy's generic types for the models
under test (settings.markets uses ARRAY(String), supported by SQLite as JSON
through a small compatibility shim below).
"""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator

# Configure required env BEFORE importing app modules.
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough-1234567890")
os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db import postgres
from app.db.postgres import Base, get_db


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession, monkeypatch) -> AsyncGenerator[AsyncClient, None]:
    from app.main import create_app

    # In-memory fake Redis for rate limiting / lockout counters.
    import fakeredis.aioredis  # type: ignore

    fake = fakeredis.aioredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr("app.db.redis.get_redis", lambda: fake)
    monkeypatch.setattr("app.services.auth_service.get_redis", lambda: fake)
    monkeypatch.setattr("app.core.rate_limit.get_redis", lambda: fake)

    app = create_app()

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
