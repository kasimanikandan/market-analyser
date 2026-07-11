"""add_sms_settings — phone_number + notify_sms on user_settings.

Revision ID: 0005_add_sms_settings
Revises: 0004_recommendation_performance
Create Date: 2026-06-21
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_add_sms_settings"
down_revision: str | None = "0004_recommendation_performance"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "user_settings",
        sa.Column("phone_number", sa.String(20), nullable=True),
    )
    op.add_column(
        "user_settings",
        sa.Column(
            "notify_sms",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )


def downgrade() -> None:
    op.drop_column("user_settings", "notify_sms")
    op.drop_column("user_settings", "phone_number")
