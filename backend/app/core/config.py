"""Application configuration loaded from environment variables.

All settings are validated by Pydantic at startup. Secrets must never be
hard-coded — they are injected via environment variables (or a secrets
manager in production).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────────
    APP_NAME: str = "Market Analyser API"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = False
    # Dev convenience: create tables from ORM metadata at startup (non-prod only),
    # so the stack is usable locally before Alembic migrations are generated.
    DEV_AUTO_CREATE_TABLES: bool = False
    SECRET_KEY: str = Field(min_length=32)
    # NoDecode: keep pydantic-settings from JSON-decoding the env value so our
    # comma-splitting validator below handles "a,b,c" strings from the env.
    ALLOWED_ORIGINS: Annotated[list[str], NoDecode] = ["http://localhost:3000"]

    # ── JWT (RS256) ──────────────────────────────────────────────
    JWT_PRIVATE_KEY: str = Field(default="", description="PEM RSA private key")
    JWT_PUBLIC_KEY: str = Field(default="", description="PEM RSA public key")
    JWT_ALGORITHM: str = "RS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    MAX_SESSIONS_PER_USER: int = 5

    # ── Account security ─────────────────────────────────────────
    MAX_LOGIN_ATTEMPTS: int = 5
    LOCKOUT_DURATION_MINUTES: int = 15

    # ── Databases ────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://marketanalyser:devpassword@localhost:5432/marketanalyser"
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10
    REDIS_URL: str = "redis://localhost:6379/0"
    MONGODB_URL: str = "mongodb://localhost:27017"
    MONGODB_DB: str = "marketanalyser"

    # ── Data encryption (AES-256-GCM for PII at rest) ────────────
    FIELD_ENCRYPTION_KEY: str = Field(
        default="",
        description="32-byte urlsafe-base64 key for application-level field encryption",
    )

    # ── AI providers (platform-level keys; users can supply their own) ──────
    ANTHROPIC_API_KEY: str = ""
    CLAUDE_MODEL: str = "claude-opus-4-8"
    OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    GROQ_API_KEY: str = ""
    DAILY_TOKEN_BUDGET: int = 10_000_000
    PER_PIPELINE_TOKEN_BUDGET: int = 500_000

    # ── Market data providers ────────────────────────────────────
    ALPHA_VANTAGE_API_KEY: str = ""
    POLYGON_API_KEY: str = ""
    NEWS_API_KEY: str = ""

    # ── Notifications ────────────────────────────────────────────
    SENDGRID_API_KEY: str = ""
    SENDGRID_FROM_EMAIL: str = "noreply@marketanalyser.com"
    SENDGRID_FROM_NAME: str = "Market Analyser"
    FIREBASE_CREDENTIALS: str = ""
    VAPID_PRIVATE_KEY: str = ""
    VAPID_PUBLIC_KEY: str = ""
    VAPID_CLAIM_EMAIL: str = "admin@marketanalyser.com"
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""

    # ── OAuth2 ───────────────────────────────────────────────────
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    OAUTH_REDIRECT_BASE_URL: str = "http://localhost:8000"
    FRONTEND_BASE_URL: str = "http://localhost:3000"

    # ── Celery ───────────────────────────────────────────────────
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # ── Observability ────────────────────────────────────────────
    SENTRY_DSN: str = ""
    LOG_LEVEL: str = "INFO"

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def split_origins(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (instantiated once per process)."""
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
