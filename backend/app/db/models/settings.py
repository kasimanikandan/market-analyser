"""User settings ORM model."""

from __future__ import annotations

from datetime import datetime, time

from sqlalchemy import (
    ARRAY,
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Time,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.postgres import Base

# Native PostgreSQL ARRAY in production; JSON fallback on SQLite (tests).
_StringArray = ARRAY(String).with_variant(JSON, "sqlite")


class UserSettings(Base):
    __tablename__ = "user_settings"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True
    )

    # Schedule
    schedule_time: Mapped[time] = mapped_column(Time, nullable=False, default=time(8, 0))
    schedule_timezone: Mapped[str] = mapped_column(String, nullable=False, default="UTC")
    schedule_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Markets
    markets: Mapped[list[str]] = mapped_column(
        _StringArray, nullable=False, default=lambda: ["NSE"]
    )

    # Analysis preferences
    risk_tolerance: Mapped[str] = mapped_column(String, nullable=False, default="Moderate")
    confidence_threshold: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    expertise_level: Mapped[str] = mapped_column(String, nullable=False, default="Intermediate")
    data_lookback_days: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # Notification channels
    notify_email: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_mobile_push: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_web_push: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notify_sms: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    phone_number: Mapped[str | None] = mapped_column(String(20), nullable=True, default=None)

    # LLM provider preference
    llm_provider: Mapped[str] = mapped_column(String, nullable=False, default="anthropic")
    llm_model: Mapped[str] = mapped_column(String, nullable=False, default="claude-opus-4-8")
    # User's own API key (AES-256-GCM encrypted); null = use platform key
    llm_api_key_encrypted: Mapped[bytes | None] = mapped_column(
        LargeBinary,
        nullable=True,
        default=None,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="settings")  # noqa: F821
