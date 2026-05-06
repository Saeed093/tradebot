"""ai_market_briefs cache table

Revision ID: 0004_ai_market_briefs
Revises: 0003_research_reports
Create Date: 2026-05-06
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0004_ai_market_briefs"
down_revision = "0003_research_reports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_market_briefs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("generated_at", sa.DateTime(), nullable=False),
        sa.Column("model_name", sa.String(length=120), nullable=False),
        sa.Column("snapshot_captured_at", sa.DateTime(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_market_briefs_generated_at", "ai_market_briefs", ["generated_at"])
    op.create_index(
        "ix_ai_market_briefs_snapshot_captured_at",
        "ai_market_briefs",
        ["snapshot_captured_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_ai_market_briefs_snapshot_captured_at", table_name="ai_market_briefs")
    op.drop_index("ix_ai_market_briefs_generated_at", table_name="ai_market_briefs")
    op.drop_table("ai_market_briefs")
