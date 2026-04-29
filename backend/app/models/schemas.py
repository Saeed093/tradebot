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
