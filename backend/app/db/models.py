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
