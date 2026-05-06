import uuid

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.database import get_db
from app.db import crud
from app.models.schemas import InferenceResponse
from app.services import prompt_store
from app.services.model_runtime import get_loaded_model

router = APIRouter(prefix="/api/inference", tags=["inference"])


def _build_extra_context(notes: str | None) -> str | None:
    saved = prompt_store.get_custom_prompt(settings.prompt_dir)
    extra = (notes or "").strip()
    parts = [p for p in [saved, extra] if p]
    if not parts:
        return None
    return "\n\n".join(parts)


@router.post("/analyze", response_model=InferenceResponse)
async def analyze_chart(
    file: UploadFile | None = File(None),
    chart_id: str | None = None,
    notes: str | None = Form(default=None),
    db: AsyncSession = Depends(get_db),
):
    """Run model inference on a chart image.
    Either upload a file directly or reference an existing chart_id from the database.
    Optional `notes` text is appended to the saved custom guidance for this call.
    """
    if not file and not chart_id:
        raise HTTPException(400, "Provide either a file upload or chart_id")

    image_path = None
    if chart_id:
        chart = await crud.get_chart_by_id(db, uuid.UUID(chart_id))
        if not chart:
            raise HTTPException(404, "Chart not found")
        image_path = chart.file_path
    elif file:
        import tempfile
        import shutil
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
        shutil.copyfileobj(file.file, tmp)
        tmp.close()
        image_path = tmp.name

    extra_context = _build_extra_context(notes)
    model = get_loaded_model()
    return InferenceResponse(**model.predict(image_path, extra_context=extra_context))
