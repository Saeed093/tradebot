import uuid
from datetime import datetime

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import (
    ChartImage, Annotation, ScriptFile, Trade,
    ModelVersion, TrainingRun, TrainingDataset,
)


# --- Chart Images ---

async def create_chart(db: AsyncSession, file_path: str, filename: str, **kwargs) -> ChartImage:
    chart = ChartImage(file_path=file_path, filename=filename, **kwargs)
    db.add(chart)
    await db.flush()
    return chart


async def get_charts(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 50,
    pair: str | None = None,
    annotated_only: bool = False,
) -> list[ChartImage]:
    query = select(ChartImage)
    if pair:
        query = query.where(ChartImage.pair == pair)
    if annotated_only:
        query = query.where(ChartImage.is_annotated == True)
    query = query.order_by(ChartImage.uploaded_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_chart_by_id(db: AsyncSession, chart_id: uuid.UUID) -> ChartImage | None:
    result = await db.execute(
        select(ChartImage).options(selectinload(ChartImage.annotations)).where(ChartImage.id == chart_id)
    )
    return result.scalar_one_or_none()


async def get_dataset_stats(db: AsyncSession) -> dict:
    total = await db.execute(select(func.count(ChartImage.id)))
    annotated = await db.execute(
        select(func.count(ChartImage.id)).where(ChartImage.is_annotated == True)
    )
    return {
        "total_charts": total.scalar_one(),
        "annotated_charts": annotated.scalar_one(),
    }


# --- Annotations ---

async def create_annotation(db: AsyncSession, chart_id: uuid.UUID, **kwargs) -> Annotation:
    annotation = Annotation(chart_id=chart_id, **kwargs)
    db.add(annotation)
    await db.execute(
        select(ChartImage).where(ChartImage.id == chart_id)
    )
    chart = await get_chart_by_id(db, chart_id)
    if chart:
        chart.is_annotated = True
    await db.flush()
    return annotation


# --- Scripts ---

async def create_script(db: AsyncSession, file_path: str, filename: str, language: str, **kwargs) -> ScriptFile:
    script = ScriptFile(file_path=file_path, filename=filename, language=language, **kwargs)
    db.add(script)
    await db.flush()
    return script


async def get_scripts(db: AsyncSession, language: str | None = None) -> list[ScriptFile]:
    query = select(ScriptFile)
    if language:
        query = query.where(ScriptFile.language == language)
    query = query.order_by(ScriptFile.uploaded_at.desc())
    result = await db.execute(query)
    return list(result.scalars().all())


# --- Trades ---

async def create_trade(db: AsyncSession, **kwargs) -> Trade:
    trade = Trade(**kwargs)
    db.add(trade)
    await db.flush()
    return trade


async def get_trades(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 50,
    pair: str | None = None,
    source: str | None = None,
    outcome: str | None = None,
    quality_label: str | None = None,
) -> list[Trade]:
    query = select(Trade)
    filters = []
    if pair:
        filters.append(Trade.pair == pair)
    if source:
        filters.append(Trade.source == source)
    if outcome:
        filters.append(Trade.outcome == outcome)
    if quality_label:
        filters.append(Trade.quality_label == quality_label)
    if filters:
        query = query.where(and_(*filters))
    query = query.order_by(Trade.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


async def label_trade(db: AsyncSession, trade_id: uuid.UUID, quality_label: str) -> Trade | None:
    result = await db.execute(select(Trade).where(Trade.id == trade_id))
    trade = result.scalar_one_or_none()
    if trade:
        trade.quality_label = quality_label
        await db.flush()
    return trade


async def get_trade_stats(db: AsyncSession, source: str | None = None) -> dict:
    base_query = select(Trade)
    if source:
        base_query = base_query.where(Trade.source == source)

    total = await db.execute(select(func.count(Trade.id)).select_from(base_query.subquery()))
    wins = await db.execute(
        select(func.count(Trade.id)).where(Trade.outcome == "win")
    )
    losses = await db.execute(
        select(func.count(Trade.id)).where(Trade.outcome == "loss")
    )
    avg_pnl = await db.execute(select(func.avg(Trade.pnl_pips)))

    total_count = total.scalar_one()
    win_count = wins.scalar_one()

    return {
        "total_trades": total_count,
        "wins": win_count,
        "losses": losses.scalar_one(),
        "win_rate": round(win_count / total_count * 100, 1) if total_count > 0 else 0,
        "avg_pnl_pips": round(avg_pnl.scalar_one() or 0, 2),
    }


# --- Model Versions ---

async def get_active_model(db: AsyncSession) -> ModelVersion | None:
    result = await db.execute(
        select(ModelVersion).where(ModelVersion.is_active == True)
    )
    return result.scalar_one_or_none()


async def activate_model(db: AsyncSession, model_id: uuid.UUID) -> ModelVersion | None:
    await db.execute(
        select(ModelVersion).where(ModelVersion.is_active == True)
    )
    current_active = await get_active_model(db)
    if current_active:
        current_active.is_active = False

    result = await db.execute(select(ModelVersion).where(ModelVersion.id == model_id))
    model = result.scalar_one_or_none()
    if model:
        model.is_active = True
        await db.flush()
    return model


# --- Training Runs ---

async def create_training_run(db: AsyncSession, config: dict, total_epochs: int) -> TrainingRun:
    run = TrainingRun(config=config, total_epochs=total_epochs, status="pending")
    db.add(run)
    await db.flush()
    return run


async def get_training_runs(db: AsyncSession) -> list[TrainingRun]:
    result = await db.execute(
        select(TrainingRun).order_by(TrainingRun.created_at.desc())
    )
    return list(result.scalars().all())
