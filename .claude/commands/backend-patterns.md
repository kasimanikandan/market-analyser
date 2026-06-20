# Backend Patterns Skill — Market Analyser

FastAPI + Celery + PostgreSQL patterns specific to this project.

## FastAPI Project Structure

```
backend/app/
├── main.py                    # FastAPI app factory
├── core/
│   ├── config.py              # Settings via pydantic-settings
│   ├── security.py            # JWT, password hashing
│   ├── middleware.py          # Rate limiting, CORS, request ID
│   └── exceptions.py          # AppException hierarchy
├── db/
│   ├── postgres.py            # SQLAlchemy async engine + session
│   ├── redis.py               # Redis connection pool
│   ├── mongodb.py             # Motor async client
│   └── models/                # SQLAlchemy ORM models
├── api/v1/
│   ├── __init__.py
│   ├── auth.py                # /auth/* routes
│   ├── recommendations.py     # /recommendations/* routes
│   ├── settings.py            # /settings/* routes
│   ├── admin.py               # /admin/* routes
│   └── websocket.py           # WebSocket endpoint
├── agents/                    # AI agent implementations
├── services/                  # Business logic layer
│   ├── auth_service.py
│   ├── recommendation_service.py
│   ├── notification_service.py
│   └── market_data_service.py
├── tasks/                     # Celery tasks
│   ├── celery_app.py
│   └── analysis_tasks.py
└── notifications/
    ├── email_sender.py        # SendGrid
    ├── push_sender.py         # FCM + Web Push
    └── templates/             # HTML email Jinja2 templates
```

## App Factory

```python
# backend/app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.middleware import RequestIDMiddleware, RateLimitMiddleware
from app.api.v1 import auth, recommendations, settings, admin, websocket
from app.core.config import settings as config

def create_app() -> FastAPI:
    app = FastAPI(
        title="Market Analyser API",
        version="1.0.0",
        docs_url="/docs" if config.DEBUG else None,
        redoc_url=None,
    )

    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )
    app.add_middleware(RateLimitMiddleware)

    app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
    app.include_router(recommendations.router, prefix="/api/v1/recommendations", tags=["recommendations"])
    app.include_router(settings.router, prefix="/api/v1/settings", tags=["settings"])
    app.include_router(admin.router, prefix="/api/v1/admin", tags=["admin"])
    app.include_router(websocket.router, prefix="/ws", tags=["websocket"])

    return app

app = create_app()
```

## Authentication Dependency

```python
# backend/app/core/security.py
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt

bearer = HTTPBearer()

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.JWT_PUBLIC_KEY,
            algorithms=["RS256"],
        )
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

    user = await user_service.get_by_id(db, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    return user

async def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
    return user
```

## Rate Limiting

```python
# Uses slowapi (FastAPI-compatible Limits)
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

@router.post("/auth/login")
@limiter.limit("5/minute")  # strict on auth endpoints
async def login(request: Request, ...):
    ...

@router.get("/recommendations")
@limiter.limit("60/minute")  # standard for read endpoints
async def get_recommendations(request: Request, ...):
    ...
```

## Celery Configuration

```python
# backend/app/tasks/celery_app.py
from celery import Celery
from app.core.config import settings

app = Celery("market_analyser")
app.config_from_object({
    "broker_url": settings.REDIS_URL,
    "result_backend": settings.REDIS_URL,
    "task_serializer": "json",
    "result_serializer": "json",
    "accept_content": ["json"],
    "timezone": "UTC",
    "enable_utc": True,
    "task_acks_late": True,
    "task_reject_on_worker_lost": True,
    "worker_prefetch_multiplier": 1,  # one task at a time per AI worker (expensive)
    "task_soft_time_limit": 1200,    # 20 min soft limit
    "task_time_limit": 1500,         # 25 min hard limit
    "beat_scheduler": "redbeat.RedBeatScheduler",  # Redis-backed scheduler
    "redbeat_redis_url": settings.REDIS_URL,
})
```

## Error Handling

```python
# backend/app/core/exceptions.py
from fastapi import Request
from fastapi.responses import JSONResponse

class AppException(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message

class NotFoundError(AppException):
    def __init__(self, resource: str):
        super().__init__(404, "NOT_FOUND", f"{resource} not found")

class UnauthorizedError(AppException):
    def __init__(self):
        super().__init__(401, "UNAUTHORIZED", "Authentication required")

async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}},
        headers={"X-Request-ID": request.state.request_id},
    )
```

## Structured Logging

```python
# backend/app/core/logging.py
import structlog

structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer(),
    ],
)

log = structlog.get_logger()

# Usage in routes / services:
log.info("analysis.started", user_id=user_id, exchange=exchange, run_id=run_id)
log.error("pipeline.failed", user_id=user_id, error=str(exc), run_id=run_id)
```

## Database Session Dependency

```python
# backend/app/db/postgres.py
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

engine = create_async_engine(
    settings.DATABASE_URL,
    pool_size=20,
    max_overflow=10,
    pool_pre_ping=True,
    echo=settings.DEBUG,
)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
```
