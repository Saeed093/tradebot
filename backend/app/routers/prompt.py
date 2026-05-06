from fastapi import APIRouter
from pydantic import BaseModel

from app.config import settings
from app.services import prompt_store

router = APIRouter(prefix="/api/prompt", tags=["prompt"])


class CustomPromptIn(BaseModel):
    content: str = ""


class FeedbackIn(BaseModel):
    note: str


class CustomPromptOut(BaseModel):
    content: str


@router.get("/custom", response_model=CustomPromptOut)
async def read_custom_prompt():
    content = prompt_store.get_custom_prompt(settings.prompt_dir)
    return CustomPromptOut(content=content)


@router.post("/custom", response_model=CustomPromptOut)
async def write_custom_prompt(payload: CustomPromptIn):
    saved = prompt_store.set_custom_prompt(payload.content, settings.prompt_dir)
    return CustomPromptOut(content=saved)


@router.post("/feedback", response_model=CustomPromptOut)
async def append_feedback(payload: FeedbackIn):
    saved = prompt_store.append_feedback(payload.note, settings.prompt_dir)
    return CustomPromptOut(content=saved)
