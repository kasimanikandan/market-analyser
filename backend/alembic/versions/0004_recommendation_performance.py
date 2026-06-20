"""recommendation_performance — track prediction accuracy over time.

Revision ID: 0004_recommendation_performance
Revises: 0003_device_push_tokens
Create Date: 2026-06-20
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_recommendation_performance"
down_revision: str | None = "0003_device_push_tokens"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "recommendation_performance",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("run_id", sa.String(), nullable=False),
        sa.Column("ticker", sa.String(16), nullable=False),
        sa.Column("exchange", sa.String(16), nullable=False),
        sa.Column("action", sa.String(8), nullable=False),
        sa.Column("entry_price", sa.Float(), nullable=True),
        sa.Column("horizon", sa.String(4), nullable=False),
        sa.Column("current_price", sa.Float(), nullable=True),
        sa.Column("return_pct", sa.Float(), nullable=True),
        sa.Column("is_profitable", sa.Boolean(), nullable=True),
        sa.Column(
            "tracked_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["analysis_runs.run_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "run_id", "ticker", "horizon", name="uq_perf_run_ticker_horizon"
        ),
    )
    op.create_index(
        "ix_recommendation_performance_run_id",
        "recommendation_performance",
        ["run_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_recommendation_performance_run_id",
        table_name="recommendation_performance",
    )
    op.drop_table("recommendation_performance")
