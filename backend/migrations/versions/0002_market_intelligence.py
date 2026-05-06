"""market intelligence tables

Revision ID: 0002_market_intelligence
Revises: 0001_initial_schema
Create Date: 2026-05-04
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0002_market_intelligence"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "market_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_class", sa.String(length=30), nullable=False),
        sa.Column("symbol", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=True),
        sa.Column("last", sa.Float(), nullable=True),
        sa.Column("change_abs", sa.Float(), nullable=True),
        sa.Column("change_pct", sa.Float(), nullable=True),
        sa.Column("volume", sa.Float(), nullable=True),
        sa.Column("extra", sa.JSON(), nullable=True),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("captured_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_market_snapshots_symbol", "market_snapshots", ["symbol"])
    op.create_index("ix_market_snapshots_captured_at", "market_snapshots", ["captured_at"])

    op.create_table(
        "market_quotes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("symbol", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=True),
        sa.Column("sector", sa.String(length=60), nullable=True),
        sa.Column("ldcp", sa.Float(), nullable=True),
        sa.Column("open_px", sa.Float(), nullable=True),
        sa.Column("high", sa.Float(), nullable=True),
        sa.Column("low", sa.Float(), nullable=True),
        sa.Column("current", sa.Float(), nullable=True),
        sa.Column("change_abs", sa.Float(), nullable=True),
        sa.Column("volume", sa.Float(), nullable=True),
        sa.Column("trade_date", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_market_quotes_symbol", "market_quotes", ["symbol"])
    op.create_index("ix_market_quotes_sector", "market_quotes", ["sector"])
    op.create_index("ix_market_quotes_trade_date", "market_quotes", ["trade_date"])

    op.create_table(
        "nccpl_flows",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("flow_date", sa.DateTime(), nullable=False),
        sa.Column("investor_type", sa.String(length=40), nullable=False),
        sa.Column("gross_buy", sa.Float(), nullable=True),
        sa.Column("gross_sell", sa.Float(), nullable=True),
        sa.Column("net", sa.Float(), nullable=True),
        sa.Column("raw", sa.JSON(), nullable=True),
        sa.Column("captured_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_nccpl_flows_flow_date", "nccpl_flows", ["flow_date"])

    op.create_table(
        "news_articles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("tags", sa.JSON(), nullable=True),
        sa.Column("impact", sa.String(length=20), nullable=True),
        sa.Column("related_symbols", sa.JSON(), nullable=True),
        sa.Column("fetched_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("url", name="uq_news_articles_url"),
    )
    op.create_index("ix_news_articles_source", "news_articles", ["source"])
    op.create_index("ix_news_articles_published_at", "news_articles", ["published_at"])

    op.create_table(
        "portfolio_holdings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("symbol", sa.String(length=20), nullable=False),
        sa.Column("quantity", sa.Float(), nullable=False),
        sa.Column("avg_cost", sa.Float(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_portfolio_holdings_symbol", "portfolio_holdings", ["symbol"])

    op.create_table(
        "portfolio_recommendations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("symbol", sa.String(length=20), nullable=False),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("target_price", sa.Float(), nullable=True),
        sa.Column("stop_loss", sa.Float(), nullable=True),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("checklist", sa.JSON(), nullable=True),
        sa.Column("generated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_portfolio_recommendations_symbol", "portfolio_recommendations", ["symbol"])
    op.create_index("ix_portfolio_recommendations_generated_at", "portfolio_recommendations", ["generated_at"])

    op.create_table(
        "checklist_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_date", sa.DateTime(), nullable=False),
        sa.Column("overall_bias", sa.String(length=20), nullable=True),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.Column("items", sa.JSON(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_checklist_runs_run_date", "checklist_runs", ["run_date"])


def downgrade() -> None:
    op.drop_index("ix_checklist_runs_run_date", table_name="checklist_runs")
    op.drop_table("checklist_runs")

    op.drop_index("ix_portfolio_recommendations_generated_at", table_name="portfolio_recommendations")
    op.drop_index("ix_portfolio_recommendations_symbol", table_name="portfolio_recommendations")
    op.drop_table("portfolio_recommendations")

    op.drop_index("ix_portfolio_holdings_symbol", table_name="portfolio_holdings")
    op.drop_table("portfolio_holdings")

    op.drop_index("ix_news_articles_published_at", table_name="news_articles")
    op.drop_index("ix_news_articles_source", table_name="news_articles")
    op.drop_table("news_articles")

    op.drop_index("ix_nccpl_flows_flow_date", table_name="nccpl_flows")
    op.drop_table("nccpl_flows")

    op.drop_index("ix_market_quotes_trade_date", table_name="market_quotes")
    op.drop_index("ix_market_quotes_sector", table_name="market_quotes")
    op.drop_index("ix_market_quotes_symbol", table_name="market_quotes")
    op.drop_table("market_quotes")

    op.drop_index("ix_market_snapshots_captured_at", table_name="market_snapshots")
    op.drop_index("ix_market_snapshots_symbol", table_name="market_snapshots")
    op.drop_table("market_snapshots")
