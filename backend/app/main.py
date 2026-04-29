from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.db.database import init_db
from app.routers import upload, dataset, trades, training, inference, live
from app.services.model_runtime import load_default_model


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    load_default_model(
        model_dir=settings.model_dir,
        qwen_model=settings.qwen_model,
        ollama_base_url=settings.ollama_base_url,
        inference_backend=settings.inference_backend,
    )
    yield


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


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "version": "0.1.0"}
