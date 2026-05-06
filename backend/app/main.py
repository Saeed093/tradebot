from contextlib import asynccontextmanager
import asyncio
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.db.database import init_db
from app.routers import upload, dataset, trades, training, inference, live, prompt, market
from app.services.market.scheduler import start_scheduler, stop_scheduler
from app.services.model_runtime import OllamaQwenModel, load_default_model

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    model = load_default_model(
        model_dir=settings.model_dir,
        qwen_model=settings.qwen_model,
        ollama_base_url=settings.ollama_base_url,
        inference_backend=settings.inference_backend,
        ollama_timeout_sec=settings.ollama_timeout_sec,
    )
    if isinstance(model, OllamaQwenModel):
        try:
            # Do not block API startup forever if Ollama/model load is slow.
            await asyncio.wait_for(asyncio.to_thread(model.warm_up), timeout=20)
        except asyncio.TimeoutError:
            logger.warning("Model warm-up timed out; continuing startup.")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Model warm-up failed: %s; continuing startup.", exc)
    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()


app = FastAPI(
    title="Trading Bot API",
    description="LLM-powered Smart Money Concepts trading bot",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload.router)
app.include_router(dataset.router)
app.include_router(trades.router)
app.include_router(training.router)
app.include_router(inference.router)
app.include_router(live.router)
app.include_router(prompt.router)
app.include_router(market.router)


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "version": "0.1.0"}
