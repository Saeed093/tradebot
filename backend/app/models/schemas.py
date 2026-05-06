import uuid
from datetime import datetime
from pydantic import BaseModel, Field


# --- Chart Schemas ---

class ChartImageOut(BaseModel):
    id: uuid.UUID
    file_path: str
    filename: str
    pair: str | None = None
    timeframe: str | None = None
    chart_date: datetime | None = None
    source: str
    is_annotated: bool
    uploaded_at: datetime

    class Config:
        from_attributes = True


class ChartUploadMeta(BaseModel):
    pair: str | None = None
    timeframe: str | None = None
    chart_date: datetime | None = None


# --- Annotation Schemas ---

class ZoneItem(BaseModel):
    type: str  # order_block, fvg, liquidity, supply, demand
    price_start: float
    price_end: float
    label: str | None = None


class AnnotationCreate(BaseModel):
    chart_id: uuid.UUID
    zones: list[ZoneItem] | None = None
    bias: str | None = None
    trade_type: str | None = None
    entry_price: float | None = None
    stop_loss: float | None = None
    take_profit: float | None = None
    notes: str | None = None


class AnnotationOut(BaseModel):
    id: uuid.UUID
    chart_id: uuid.UUID
    zones: list[dict] | None = None
    bias: str | None = None
    trade_type: str | None = None
    entry_price: float | None = None
    stop_loss: float | None = None
    take_profit: float | None = None
    notes: str | None = None
    created_at: datetime

    class Config:
        from_attributes = True


# --- Script Schemas ---

class ScriptFileOut(BaseModel):
    id: uuid.UUID
    file_path: str
    filename: str
    language: str
    strategy_name: str | None = None
    extracted_logic: str | None = None
    uploaded_at: datetime

    class Config:
        from_attributes = True


# --- Trade Schemas ---

class TradeCreate(BaseModel):
    chart_id: uuid.UUID | None = None
    source: str = "test"
    pair: str
    timeframe: str | None = None
    trade_type: str
    entry_price: float
    stop_loss: float | None = None
    take_profit: float | None = None
    exit_price: float | None = None
    entry_time: datetime | None = None
    exit_time: datetime | None = None
    pnl_pips: float | None = None
    pnl_dollars: float | None = None
    outcome: str | None = None
    model_reasoning: str | None = None
    prediction_raw: dict | None = None


class TradeOut(BaseModel):
    id: uuid.UUID
    chart_id: uuid.UUID | None = None
    model_version_id: uuid.UUID | None = None
    source: str
    pair: str
    timeframe: str | None = None
    trade_type: str
    entry_price: float
    stop_loss: float | None = None
    take_profit: float | None = None
    exit_price: float | None = None
    entry_time: datetime | None = None
    exit_time: datetime | None = None
    pnl_pips: float | None = None
    pnl_dollars: float | None = None
    outcome: str | None = None
    quality_label: str | None = None
    model_reasoning: str | None = None
    prediction_raw: dict | None = None
    created_at: datetime

    class Config:
        from_attributes = True


class TradeLabelUpdate(BaseModel):
    quality_label: str = Field(
        ...,
        pattern="^(good_entry|good_analysis|bad_entry|bad_analysis|false_signal|missed_opportunity)$"
    )


class TradeStatsOut(BaseModel):
    total_trades: int
    wins: int
    losses: int
    win_rate: float
    avg_pnl_pips: float


# --- Model Version Schemas ---

class ModelVersionOut(BaseModel):
    id: uuid.UUID
    training_run_id: uuid.UUID | None = None
    checkpoint_path: str
    epoch: int | None = None
    val_loss: float | None = None
    win_rate: float | None = None
    zone_accuracy: float | None = None
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


# --- Training Run Schemas ---

class TrainingRunCreate(BaseModel):
    config: dict = {}
    total_epochs: int = 5


class TrainingRunOut(BaseModel):
    id: uuid.UUID
    status: str
    config: dict | None = None
    total_samples: int | None = None
    current_epoch: int
    total_epochs: int | None = None
    current_loss: float | None = None
    best_val_loss: float | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime

    class Config:
        from_attributes = True


# --- Dataset Stats ---

class DatasetStatsOut(BaseModel):
    total_charts: int
    annotated_charts: int
    total_scripts: int = 0
    total_trades: int = 0


# --- Inference ---

class InferenceRequest(BaseModel):
    chart_id: uuid.UUID | None = None
    prompt: str = "Analyze this chart using Smart Money Concepts. Identify order blocks, liquidity levels, and fair value gaps. Provide a trade recommendation with entry, stop loss, and take profit."


class InferenceResponse(BaseModel):
    bias: str | None = None
    trade_type: str | None = None
    entry_price: float | None = None
    stop_loss: float | None = None
    take_profit: float | None = None
    reasoning: str
    zones: list[dict] = []
    confidence: float | None = None


# --- Market Intelligence Schemas ---

class MarketSnapshotOut(BaseModel):
    id: uuid.UUID
    asset_class: str
    symbol: str
    name: str | None = None
    last: float | None = None
    change_abs: float | None = None
    change_pct: float | None = None
    volume: float | None = None
    extra: dict | None = None
    source: str
    captured_at: datetime

    class Config:
        from_attributes = True


class MarketQuoteOut(BaseModel):
    id: uuid.UUID
    symbol: str
    name: str | None = None
    sector: str | None = None
    ldcp: float | None = None
    open_px: float | None = None
    high: float | None = None
    low: float | None = None
    current: float | None = None
    change_abs: float | None = None
    volume: float | None = None
    trade_date: datetime

    class Config:
        from_attributes = True


class NccplFlowOut(BaseModel):
    id: uuid.UUID
    flow_date: datetime
    investor_type: str
    gross_buy: float | None = None
    gross_sell: float | None = None
    net: float | None = None

    class Config:
        from_attributes = True


class NewsArticleOut(BaseModel):
    id: uuid.UUID
    source: str
    url: str
    title: str
    summary: str | None = None
    published_at: datetime | None = None
    tags: list | None = None
    impact: str | None = None
    related_symbols: list | None = None
    fetched_at: datetime

    class Config:
        from_attributes = True


class PortfolioHoldingIn(BaseModel):
    symbol: str
    quantity: float
    avg_cost: float | None = None
    notes: str | None = None


class PortfolioHoldingOut(BaseModel):
    id: uuid.UUID
    symbol: str
    quantity: float
    avg_cost: float | None = None
    notes: str | None = None
    updated_at: datetime
    created_at: datetime

    class Config:
        from_attributes = True


class PortfolioRecommendationOut(BaseModel):
    id: uuid.UUID
    symbol: str
    action: str
    confidence: float | None = None
    target_price: float | None = None
    stop_loss: float | None = None
    rationale: str | None = None
    checklist: dict | None = None
    generated_at: datetime

    class Config:
        from_attributes = True


class ChecklistItem(BaseModel):
    key: str
    question: str
    status: str  # green, amber, red
    reading: str
    implication: str


class ChecklistRunOut(BaseModel):
    id: uuid.UUID
    run_date: datetime
    overall_bias: str | None = None
    score: int | None = None
    items: list[ChecklistItem] | None = None
    summary: str | None = None

    class Config:
        from_attributes = True


class ResearchReportOut(BaseModel):
    id: uuid.UUID
    source: str
    report_type: str
    title: str | None = None
    report_date: datetime | None = None
    file_name: str | None = None
    payload: dict | None = None
    uploaded_at: datetime

    class Config:
        from_attributes = True


class LeverageSnapshotOut(BaseModel):
    id: uuid.UUID
    flow_date: datetime
    bucket: str
    symbol: str
    volume_mn: float | None = None
    value_pkr_mn: float | None = None

    class Config:
        from_attributes = True


class LeverageBucketSummary(BaseModel):
    """Aggregated leverage view per bucket for the dashboard."""
    bucket: str
    total_volume_mn: float | None = None
    total_value_mn: float | None = None
    top_by_value: list[LeverageSnapshotOut] = []
    top_by_volume: list[LeverageSnapshotOut] = []


class MarketSnapshotBundle(BaseModel):
    """Single payload powering the dashboard."""
    captured_at: datetime
    psx_indices: list[MarketSnapshotOut]
    sector_indices: list[MarketSnapshotOut]
    global_assets: list[MarketSnapshotOut]
    top_volume: list[MarketQuoteOut]
    top_gainers: list[MarketQuoteOut]
    top_losers: list[MarketQuoteOut]
    nccpl_latest: list[NccplFlowOut]
    news: list[NewsArticleOut]
    checklist: ChecklistRunOut | None = None
    latest_research: list[ResearchReportOut] = []
    leverage_buckets: list[LeverageBucketSummary] = []


class IngestRunResponse(BaseModel):
    psx_indices: int = 0
    psx_quotes: int = 0
    dps_indices: int = 0
    nccpl_rows: int = 0
    news_articles: int = 0
    global_snapshots: int = 0
    errors: list[str] = []


class ResearchUploadResponse(BaseModel):
    id: uuid.UUID
    report_type: str
    title: str | None = None
    report_date: datetime | None = None
    detected_sections: dict = {}
    leverage_rows_saved: int = 0


# --- AI Market Brief (Qwen / Ollama) ---


class MarketBriefActionOut(BaseModel):
    symbol: str
    action: str
    kind: str  # portfolio | new_buy
    confidence: float | None = None
    target_price: float | None = None
    stop_loss: float | None = None
    rationale: str | None = None
    suggested_allocation_pkr: float | None = None
    risk_level: str | None = None
    buy_tomorrow_if: str | None = None
    sell_when: str | None = None


class MarketBriefOut(BaseModel):
    id: uuid.UUID
    generated_at: datetime
    snapshot_captured_at: datetime
    model_name: str
    is_stale: bool = False
    overall_bias: str
    summary: str
    sectors_to_buy: list[str] = []
    sectors_to_avoid: list[str] = []
    actions: list[MarketBriefActionOut] = []
    key_risks: list[str] = []
    key_catalysts: list[str] = []
