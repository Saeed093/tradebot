import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db import crud
from app.models.schemas import (
    ChartImageOut, AnnotationCreate, AnnotationOut, DatasetStatsOut, ScriptFileOut,
)

router = APIRouter(prefix="/api/dataset", tags=["dataset"])


@router.get("/stats", response_model=DatasetStatsOut)
async def get_dataset_stats(db: AsyncSession = Depends(get_db)):
    stats = await crud.get_dataset_stats(db)
    scripts = await crud.get_scripts(db)
    return DatasetStatsOut(
        total_charts=stats["total_charts"],
        annotated_charts=stats["annotated_charts"],
        total_scripts=len(scripts),
    )


@router.get("/charts", response_model=list[ChartImageOut])
async def list_charts(
    skip: int = 0,
    limit: int = 50,
    pair: str | None = None,
    annotated_only: bool = False,
    db: AsyncSession = Depends(get_db),
):
    return await crud.get_charts(db, skip=skip, limit=limit, pair=pair, annotated_only=annotated_only)


@router.get("/charts/{chart_id}", response_model=ChartImageOut)
async def get_chart(chart_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    chart = await crud.get_chart_by_id(db, chart_id)
    if not chart:
        raise HTTPException(404, "Chart not found")
    return chart


@router.post("/annotate", response_model=AnnotationOut)
async def annotate_chart(data: AnnotationCreate, db: AsyncSession = Depends(get_db)):
    chart = await crud.get_chart_by_id(db, data.chart_id)
    if not chart:
        raise HTTPException(404, "Chart not found")

    annotation = await crud.create_annotation(
        db,
        chart_id=data.chart_id,
        zones=[z.model_dump() for z in data.zones] if data.zones else None,
        bias=data.bias,
        trade_type=data.trade_type,
        entry_price=data.entry_price,
        stop_loss=data.stop_loss,
        take_profit=data.take_profit,
        notes=data.notes,
    )
    return annotation


@router.get("/scripts", response_model=list[ScriptFileOut])
async def list_scripts(
    language: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    return await crud.get_scripts(db, language=language)


@router.post("/build")
async def build_training_dataset(db: AsyncSession = Depends(get_db)):
    charts = await crud.get_charts(db, limit=10000, annotated_only=True)
    if not charts:
        raise HTTPException(400, "No annotated charts found")
    return {
        "message": f"Dataset build queued with {len(charts)} annotated charts",
        "total_samples": len(charts),
    }
