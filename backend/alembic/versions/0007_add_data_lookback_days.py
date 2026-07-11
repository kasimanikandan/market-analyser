"""Add data_lookback_days to user_settings

Revision ID: 0007_add_data_lookback_days
Revises: 0006_fix_created_at_default
"""

from alembic import op
import sqlalchemy as sa

revision: str = "0007_add_data_lookback_days"
down_revision: str | None = "0006_fix_created_at_default"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "user_settings",
        sa.Column("data_lookback_days", sa.Integer(), nullable=False, server_default="1"),
    )


def downgrade() -> None:
    op.drop_column("user_settings", "data_lookback_days")
