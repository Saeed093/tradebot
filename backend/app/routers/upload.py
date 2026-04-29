import uuid
import shutil
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.database import get_db
from app.db import crud
from app.models.schemas import ChartImageOut, ScriptFileOut

router = APIRouter(prefix="/api/upload", tags=["upload"])

ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
ALLOWED_SCRIPT_EXTENSIONS = {".pine", ".mq5", ".mq4", ".ex5"}


def _save_upload(file: UploadFile, subdir: str) -> str:
    ext = Path(file.filename).suffix.lower()
    unique_name = f"{uuid.uuid4().hex}{ext}"
    dest_dir = settings.upload_path / subdir
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / unique_name
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)
    return str(dest)


@router.post("/charts", response_model=list[ChartImageOut])
async def upload_charts(
    files: list[UploadFile] = File(...),
    pair: str | None = Form(None),
    timeframe: str | None = Form(None),
    db: AsyncSession = Depends(get_db),
):
    results = []
    for file in files:
        ext = Path(file.filename).suffix.lower()
        if ext not in ALLOWED_IMAGE_EXTENSIONS:
            raise HTTPException(400, f"Invalid image format: {ext}")

        file_path = _save_upload(file, "charts")
        chart = await crud.create_chart(
            db,
            file_path=file_path,
            filename=file.filename,
            pair=pair,
            timeframe=timeframe,
        )
        results.append(chart)
    return results


@router.post("/scripts", response_model=list[ScriptFileOut])
async def upload_scripts(
    files: list[UploadFile] = File(...),
    strategy_name: str | None = Form(None),
    db: AsyncSession = Depends(get_db),
):
    results = []
    for file in files:
        ext = Path(file.filename).suffix.lower()
        if ext not in ALLOWED_SCRIPT_EXTENSIONS:
            raise HTTPException(400, f"Invalid script format: {ext}")

        language = "pinescript" if ext == ".pine" else "mq5"
        file_path = _save_upload(file, language)
        script = await crud.create_script(
            db,
            file_path=file_path,
            filename=file.filename,
            language=language,
            strategy_name=strategy_name,
        )
        results.append(script)
    return results


@router.post("/history")
async def upload_trade_history(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    ext = Path(file.filename).suffix.lower()
    if ext not in {".csv", ".xlsx"}:
        raise HTTPException(400, "Only CSV and XLSX files are supported")

    file_path = _save_upload(file, "mt5_history")
    return {"message": "Trade history uploaded", "file_path": file_path, "filename": file.filename}
