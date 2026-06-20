"""MongoDB async client (Motor) for storing large AI analysis documents."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import settings

_client: AsyncIOMotorClient | None = None


def get_mongo_client() -> AsyncIOMotorClient:
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(settings.MONGODB_URL, uuidRepresentation="standard")
    return _client


def get_mongo_db() -> AsyncIOMotorDatabase:
    return get_mongo_client()[settings.MONGODB_DB]


async def init_mongo_indexes() -> None:
    """Create MongoDB indexes idempotently at startup."""
    db = get_mongo_db()
    await db.analysis_runs.create_index([("user_id", 1), ("analysis_date", -1)])
    await db.analysis_runs.create_index([("exchange", 1), ("analysis_date", -1)])
    await db.news_cache.create_index([("tickers_mentioned", 1), ("published_at", -1)])
    # 7-day TTL on cached news.
    await db.news_cache.create_index("fetched_at", expireAfterSeconds=604_800)


async def close_mongo() -> None:
    global _client
    if _client is not None:
        _client.close()
        _client = None
