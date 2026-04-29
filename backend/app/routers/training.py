from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db import crud
from app.models.schemas import TrainingRunCreate, TrainingRunOut, ModelVersionOut

router = APIRouter(prefix="/api/training", tags=["training"])


@router.post("/start", response_model=TrainingRunOut)
async def start_training(data: TrainingRunCreate, db: AsyncSession = Depends(get_db)):
    run = await crud.create_training_run(db, config=data.config, total_epochs=data.total_epochs)
    # TODO: trigger actual training job in background
    return run


@router.get("/runs", response_model=list[TrainingRunOut])
async def list_training_runs(db: AsyncSession = Depends(get_db)):
    return await crud.get_training_runs(db)


@router.get("/status/{run_id}", response_model=TrainingRunOut)
async def get_training_status(run_id: str, db: AsyncSession = Depends(get_db)):
    import uuid
    runs = await crud.get_training_runs(db)
    for run in runs:
        if str(run.id) == run_id:
            return run
    raise HTTPException(404, "Training run not found")


@router.get("/models", response_model=list[ModelVersionOut])
async def list_models(db: AsyncSession = Depends(get_db)):
    from sqlalchemy import select
    from app.db.models import ModelVersion
    result = await db.execute(select(ModelVersion).order_by(ModelVersion.created_at.desc()))
    return list(result.scalars().all())


@router.post("/models/{model_id}/activate", response_model=ModelVersionOut)
async def activate_model(model_id: str, db: AsyncSession = Depends(get_db)):
    import uuid
    model = await crud.activate_model(db, uuid.UUID(model_id))
    if not model:
        raise HTTPException(404, "Model not found")
    return model
