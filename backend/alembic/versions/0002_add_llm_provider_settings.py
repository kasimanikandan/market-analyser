"""add_llm_provider_settings — add llm_provider, llm_model, llm_api_key_encrypted.

Revision ID: 0002_add_llm_provider_settings
Revises: 0001_initial_schema
Create Date: 2026-06-20
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_add_llm_provider_settings"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "user_settings",
        sa.Column("llm_provider", sa.String(), nullable=False, server_default="anthropic"),
    )
    op.add_column(
        "user_settings",
        sa.Column("llm_model", sa.String(), nullable=False, server_default="claude-opus-4-8"),
    )
    op.add_column(
        "user_settings",
        sa.Column("llm_api_key_encrypted", sa.LargeBinary(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("user_settings", "llm_api_key_encrypted")
    op.drop_column("user_settings", "llm_model")
    op.drop_column("user_settings", "llm_provider")
