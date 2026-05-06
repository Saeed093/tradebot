"""research reports + leverage snapshots tables

Revision ID: 0003_research_reports
Revises: 0002_market_intelligence
Create Date: 2026-05-04
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0003_research_reports"
down_revision = "0002_market_intelligence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "research_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("report_type", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("report_date", sa.DateTime(), nullable=True),
        sa.Column("file_name", sa.String(length=255), nullable=True),
        sa.Column("file_path", sa.String(length=500), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("raw_text", sa.Text(), nullable=True),
        sa.Column("uploaded_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_research_reports_source", "research_reports", ["source"])
    op.create_index("ix_research_reports_report_type", "research_reports", ["report_type"])
    op.create_index("ix_research_reports_report_date", "research_reports", ["report_date"])
    op.create_index("ix_research_reports_uploaded_at", "research_reports", ["uploaded_at"])

    op.create_table(
        "leverage_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("flow_date", sa.DateTime(), nullable=False),
        sa.Column("bucket", sa.String(length=20), nullable=False),
        sa.Column("symbol", sa.String(length=20), nullable=False),
        sa.Column("volume_mn", sa.Float(), nullable=True),
        sa.Column("value_pkr_mn", sa.Float(), nullable=True),
        sa.Column("captured_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["report_id"], ["research_reports.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_leverage_snapshots_flow_date", "leverage_snapshots", ["flow_date"])
    op.create_index("ix_leverage_snapshots_bucket", "leverage_snapshots", ["bucket"])
    op.create_index("ix_leverage_snapshots_symbol", "leverage_snapshots", ["symbol"])


def downgrade() -> None:
    op.drop_index("ix_leverage_snapshots_symbol", table_name="leverage_snapshots")
    op.drop_index("ix_leverage_snapshots_bucket", table_name="leverage_snapshots")
    op.drop_index("ix_leverage_snapshots_flow_date", table_name="leverage_snapshots")
    op.drop_table("leverage_snapshots")

    op.drop_index("ix_research_reports_uploaded_at", table_name="research_reports")
    op.drop_index("ix_research_reports_report_date", table_name="research_reports")
    op.drop_index("ix_research_reports_report_type", table_name="research_reports")
    op.drop_index("ix_research_reports_source", table_name="research_reports")
    op.drop_table("research_reports")
