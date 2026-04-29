import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db import crud
from app.models.schemas import TradeCreate, TradeOut, TradeLabelUpdate, TradeStatsOut

router = APIRouter(prefix="/api/trades", tags=["trades"])


@router.get("", response_model=list[TradeOut])
async def list_trades(
    skip: int = 0,
    limit: int = 50,
    pair: str | None = None,
    source: str | None = None,
    outcome: str | None = None,
    quality_label: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    return await crud.get_trades(
        db, skip=skip, limit=limit, pair=pair,
        source=source, outcome=outcome, quality_label=quality_label,
    )


@router.post("", response_model=TradeOut)
async def create_trade(data: TradeCreate, db: AsyncSession = Depends(get_db)):
    trade = await crud.create_trade(db, **data.model_dump(exclude_none=True))
    return trade


@router.post("/{trade_id}/label", response_model=TradeOut)
async def label_trade(
    trade_id: uuid.UUID,
    data: TradeLabelUpdate,
    db: AsyncSession = Depends(get_db),
):
    trade = await crud.label_trade(db, trade_id, data.quality_label)
    if not trade:
        raise HTTPException(404, "Trade not found")
    return trade


@router.get("/stats", response_model=TradeStatsOut)
async def trade_stats(source: str | None = None, db: AsyncSession = Depends(get_db)):
    return await crud.get_trade_stats(db, source=source)


@router.get("/export")
async def export_trades_for_retrain(
    quality_labels: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Export labeled trades as a dataset for retraining.
    quality_labels: comma-separated list e.g. 'good_entry,good_analysis'
    """
    labels = quality_labels.split(",") if quality_labels else None
    trades = await crud.get_trades(db, limit=10000)

    if labels:
        trades = [t for t in trades if t.quality_label in labels]

    export_data = []
    for trade in trades:
        export_data.append({
            "id": str(trade.id),
            "chart_id": str(trade.chart_id) if trade.chart_id else None,
            "pair": trade.pair,
            "trade_type": trade.trade_type,
            "entry_price": trade.entry_price,
            "stop_loss": trade.stop_loss,
            "take_profit": trade.take_profit,
            "outcome": trade.outcome,
            "quality_label": trade.quality_label,
            "model_reasoning": trade.model_reasoning,
        })

    return {"total": len(export_data), "trades": export_data}
