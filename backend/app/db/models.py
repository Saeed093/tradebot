import uuid
from datetime import datetime

from sqlalchemy import String, Text, Float, Integer, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from app.db.database import Base


def gen_uuid():
    return uuid.uuid4()


class ChartImage(Base):
    __tablename__ = "chart_images"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    pair: Mapped[str | None] = mapped_column(String(20))
    timeframe: Mapped[str | None] = mapped_column(String(10))
    chart_date: Mapped[datetime | None] = mapped_column(DateTime)
    source: Mapped[str] = mapped_column(String(50), default="tradingview")
    is_annotated: Mapped[bool] = mapped_column(Boolean, default=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    annotations: Mapped[list["Annotation"]] = relationship(back_populates="chart", cascade="all, delete-orphan")
    trades: Mapped[list["Trade"]] = relationship(back_populates="chart")


class Annotation(Base):
    __tablename__ = "annotations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    chart_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("chart_images.id"), nullable=False)
    zones: Mapped[dict | None] = mapped_column(JSON)
    bias: Mapped[str | None] = mapped_column(String(20))
    trade_type: Mapped[str | None] = mapped_column(String(10))
    entry_price: Mapped[float | None] = mapped_column(Float)
    stop_loss: Mapped[float | None] = mapped_column(Float)
    take_profit: Mapped[float | None] = mapped_column(Float)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    chart: Mapped["ChartImage"] = relationship(back_populates="annotations")


class ScriptFile(Base):
    __tablename__ = "script_files"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    language: Mapped[str] = mapped_column(String(20), nullable=False)
    strategy_name: Mapped[str | None] = mapped_column(String(200))
    extracted_logic: Mapped[str | None] = mapped_column(Text)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Trade(Base):
    __tablename__ = "trades"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    chart_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("chart_images.id"))
    model_version_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("model_versions.id"))
    source: Mapped[str] = mapped_column(String(20), nullable=False)  # test, backtest, live_demo, live_real
    pair: Mapped[str] = mapped_column(String(20), nullable=False)
    timeframe: Mapped[str | None] = mapped_column(String(10))
    trade_type: Mapped[str] = mapped_column(String(10), nullable=False)  # BUY or SELL
    entry_price: Mapped[float] = mapped_column(Float, nullable=False)
    stop_loss: Mapped[float | None] = mapped_column(Float)
    take_profit: Mapped[float | None] = mapped_column(Float)
    exit_price: Mapped[float | None] = mapped_column(Float)
    entry_time: Mapped[datetime | None] = mapped_column(DateTime)
    exit_time: Mapped[datetime | None] = mapped_column(DateTime)
    pnl_pips: Mapped[float | None] = mapped_column(Float)
    pnl_dollars: Mapped[float | None] = mapped_column(Float)
    outcome: Mapped[str | None] = mapped_column(String(20))  # win, loss, breakeven
    quality_label: Mapped[str | None] = mapped_column(String(30))
    model_reasoning: Mapped[str | None] = mapped_column(Text)
    prediction_raw: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    chart: Mapped["ChartImage | None"] = relationship(back_populates="trades")
    model_version: Mapped["ModelVersion | None"] = relationship(back_populates="trades")


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    training_run_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("training_runs.id"))
    checkpoint_path: Mapped[str] = mapped_column(String(500), nullable=False)
    epoch: Mapped[int | None] = mapped_column(Integer)
    val_loss: Mapped[float | None] = mapped_column(Float)
    win_rate: Mapped[float | None] = mapped_column(Float)
    zone_accuracy: Mapped[float | None] = mapped_column(Float)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    training_run: Mapped["TrainingRun | None"] = relationship(back_populates="model_versions")
    trades: Mapped[list["Trade"]] = relationship(back_populates="model_version")


class TrainingRun(Base):
    __tablename__ = "training_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, running, completed, failed
    config: Mapped[dict | None] = mapped_column(JSON)
    total_samples: Mapped[int | None] = mapped_column(Integer)
    current_epoch: Mapped[int] = mapped_column(Integer, default=0)
    total_epochs: Mapped[int | None] = mapped_column(Integer)
    current_loss: Mapped[float | None] = mapped_column(Float)
    best_val_loss: Mapped[float | None] = mapped_column(Float)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    model_versions: Mapped[list["ModelVersion"]] = relationship(back_populates="training_run")
    dataset_entries: Mapped[list["TrainingDataset"]] = relationship(back_populates="training_run")


class TrainingDataset(Base):
    __tablename__ = "training_datasets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    training_run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("training_runs.id"), nullable=False)
    chart_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("chart_images.id"), nullable=False)
    split: Mapped[str] = mapped_column(String(10), nullable=False)  # train, val, test

    training_run: Mapped["TrainingRun"] = relationship(back_populates="dataset_entries")
    chart: Mapped["ChartImage"] = relationship()


# --- Market Intelligence Tables ---

class MarketSnapshot(Base):
    """Per-instrument time-series snapshot. Covers PSX indices, sector indices,
    global benchmarks (Brent/WTI/Gold/BTC), and FX (USD/PKR)."""
    __tablename__ = "market_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    asset_class: Mapped[str] = mapped_column(String(30), nullable=False)  # psx_index, sector_index, equity, commodity, crypto, fx, rate
    symbol: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    name: Mapped[str | None] = mapped_column(String(120))
    last: Mapped[float | None] = mapped_column(Float)
    change_abs: Mapped[float | None] = mapped_column(Float)
    change_pct: Mapped[float | None] = mapped_column(Float)
    volume: Mapped[float | None] = mapped_column(Float)
    extra: Mapped[dict | None] = mapped_column(JSON)  # high/low/open/etc.
    source: Mapped[str] = mapped_column(String(40), nullable=False)  # psx, yahoo, coinmarketcap, sbp, manual
    captured_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class MarketQuote(Base):
    """End-of-day quote for an individual PSX scrip."""
    __tablename__ = "market_quotes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    name: Mapped[str | None] = mapped_column(String(120))
    sector: Mapped[str | None] = mapped_column(String(60), index=True)
    ldcp: Mapped[float | None] = mapped_column(Float)
    open_px: Mapped[float | None] = mapped_column(Float)
    high: Mapped[float | None] = mapped_column(Float)
    low: Mapped[float | None] = mapped_column(Float)
    current: Mapped[float | None] = mapped_column(Float)
    change_abs: Mapped[float | None] = mapped_column(Float)
    volume: Mapped[float | None] = mapped_column(Float)
    trade_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class NccplFlow(Base):
    """Daily NCCPL FIPI / LIPI flow data."""
    __tablename__ = "nccpl_flows"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    flow_date: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    investor_type: Mapped[str] = mapped_column(String(40), nullable=False)  # FIPI, Individuals, Companies, Banks/DFI, Mutual Funds, NBFC, Brokers, Insurance, Other
    gross_buy: Mapped[float | None] = mapped_column(Float)
    gross_sell: Mapped[float | None] = mapped_column(Float)
    net: Mapped[float | None] = mapped_column(Float)
    raw: Mapped[dict | None] = mapped_column(JSON)
    captured_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class NewsArticle(Base):
    """Scraped business news from PSX-relevant publishers."""
    __tablename__ = "news_articles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    source: Mapped[str] = mapped_column(String(40), nullable=False, index=True)  # brecorder, thenews, dawn, tribune, propakistani
    url: Mapped[str] = mapped_column(String(500), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    tags: Mapped[list | None] = mapped_column(JSON)  # ["energy", "psx", "hormuz", ...]
    impact: Mapped[str | None] = mapped_column(String(20))  # bullish, bearish, neutral
    related_symbols: Mapped[list | None] = mapped_column(JSON)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class PortfolioHolding(Base):
    """User portfolio holdings (manual entry or imported)."""
    __tablename__ = "portfolio_holdings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    avg_cost: Mapped[float | None] = mapped_column(Float)
    notes: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class PortfolioRecommendation(Base):
    """Generated buy / sell / hold / trim per symbol with reasoning."""
    __tablename__ = "portfolio_recommendations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(20), nullable=False)  # BUY, ADD, HOLD, TRIM, SELL
    confidence: Mapped[float | None] = mapped_column(Float)
    target_price: Mapped[float | None] = mapped_column(Float)
    stop_loss: Mapped[float | None] = mapped_column(Float)
    rationale: Mapped[str | None] = mapped_column(Text)
    checklist: Mapped[dict | None] = mapped_column(JSON)
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class ChecklistRun(Base):
    """Daily 8-point footprint checklist evaluation."""
    __tablename__ = "checklist_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    run_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    overall_bias: Mapped[str | None] = mapped_column(String(20))  # risk_on, risk_off, mixed
    score: Mapped[int | None] = mapped_column(Integer)  # 0..8 green points
    items: Mapped[list | None] = mapped_column(JSON)  # detailed checklist
    summary: Mapped[str | None] = mapped_column(Text)


class ResearchReport(Base):
    """Parsed brokerage research report (Morning Shout, Leverage Report, etc.)."""
    __tablename__ = "research_reports"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    source: Mapped[str] = mapped_column(String(40), nullable=False, index=True)  # ktrade, kasb, manual
    report_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)  # morning_shout, leverage_report, unknown
    title: Mapped[str | None] = mapped_column(String(255))
    report_date: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    file_name: Mapped[str | None] = mapped_column(String(255))
    file_path: Mapped[str | None] = mapped_column(String(500))
    payload: Mapped[dict | None] = mapped_column(JSON)  # parsed structured data
    raw_text: Mapped[str | None] = mapped_column(Text)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class LeverageSnapshot(Base):
    """Daily leverage exposure per stock per product (MTS / MFS / DFC / TOTAL)."""
    __tablename__ = "leverage_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    report_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("research_reports.id"))
    flow_date: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    bucket: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # TOTAL, MTS, MFS, DFC
    symbol: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    volume_mn: Mapped[float | None] = mapped_column(Float)
    value_pkr_mn: Mapped[float | None] = mapped_column(Float)
    captured_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AiMarketBrief(Base):
    """Cached Qwen-generated market pulse brief tied to a snapshot timestamp."""
    __tablename__ = "ai_market_briefs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    snapshot_captured_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
