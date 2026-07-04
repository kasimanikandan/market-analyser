"""Fix analysis_runs.created_at default from frozen literal to now()

Revision ID: 0006_fix_created_at_default
Revises: 0005_add_sms_settings
"""

from alembic import op

revision: str = "0006_fix_created_at_default"
down_revision: str | None = "0005_add_sms_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE analysis_runs ALTER COLUMN created_at SET DEFAULT now()")


def downgrade() -> None:
    op.execute(
        "ALTER TABLE analysis_runs ALTER COLUMN created_at SET DEFAULT '2026-06-19 15:07:21.08999+00'"
    )
