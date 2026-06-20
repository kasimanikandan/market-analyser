"""FastAPI application factory and lifespan management."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import admin as admin_routes
from app.api.v1 import analysis as analysis_routes
from app.api.v1 import auth, health, settings as settings_routes
from app.api.v1 import notifications as notification_routes
from app.api.v1 import performance as performance_routes
from app.api.v1 import ws as ws_routes
from app.core.config import settings
from app.core.exceptions import (
    AppException,
    app_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.logging import configure_logging, get_logger
from app.core.middleware import RequestIDMiddleware, SecurityHeadersMiddleware
from app.db.mongodb import close_mongo, init_mongo_indexes
from app.db.redis import close_redis

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ANN201
    configure_logging()
    log.info("app_starting", environment=settings.ENVIRONMENT, version=settings.APP_VERSION)

    if settings.DEV_AUTO_CREATE_TABLES and not settings.is_production:
        # Local-dev only: create tables from ORM metadata (Alembic owns prod).
        import app.db.models  # noqa: F401  (register all models on the metadata)
        from sqlalchemy import text

        from app.db.postgres import Base, engine

        async with engine.begin() as conn:
            # Serialize concurrent gunicorn workers with a transaction-scoped
            # advisory lock so they don't race on CREATE TABLE. The first worker
            # creates the tables; the rest see them (checkfirst) and no-op.
            if conn.dialect.name == "postgresql":
                await conn.execute(text("SELECT pg_advisory_xact_lock(911911)"))
            await conn.run_sync(Base.metadata.create_all)
        log.info("dev_tables_created")

    try:
        await init_mongo_indexes()
    except Exception as exc:  # noqa: BLE001
        log.warning("mongo_index_init_failed", error=str(exc))
    yield
    await close_redis()
    await close_mongo()
    log.info("app_stopped")


def create_app() -> FastAPI:
    if settings.SENTRY_DSN:
        import sentry_sdk  # noqa: PLC0415
        from sentry_sdk.integrations.fastapi import FastApiIntegration  # noqa: PLC0415

        sentry_sdk.init(
            dsn=settings.SENTRY_DSN,
            traces_sample_rate=0.1,
            integrations=[FastApiIntegration()],
        )

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        docs_url="/docs" if not settings.is_production else None,
        redoc_url=None,
        openapi_url="/openapi.json" if not settings.is_production else None,
        lifespan=lifespan,
    )

    # ── Middleware (order matters: last added runs first) ────────
    app.add_middleware(SecurityHeadersMiddleware, is_production=settings.is_production)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestIDMiddleware)

    # ── Exception handlers ───────────────────────────────────────
    app.add_exception_handler(AppException, app_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_exception_handler)

    # ── Routers ──────────────────────────────────────────────────
    app.include_router(health.router)
    app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
    app.include_router(settings_routes.router, prefix="/api/v1/settings", tags=["settings"])
    app.include_router(admin_routes.router, prefix="/api/v1/admin", tags=["admin"])
    app.include_router(analysis_routes.router, prefix="/api/v1/analysis", tags=["analysis"])
    app.include_router(
        notification_routes.router, prefix="/api/v1/notifications", tags=["notifications"]
    )
    app.include_router(
        performance_routes.router, prefix="/api/v1/performance", tags=["performance"]
    )
    app.include_router(ws_routes.router, prefix="/ws", tags=["websocket"])

    return app


app = create_app()
