# SMC Trading Bot

LLM-powered trading bot using Smart Money Concepts (SMC) and Supply & Demand analysis. Built with Qwen2.5-VL-7B fine-tuned via QLoRA for chart pattern recognition and trade signal generation.

## Architecture

- **Frontend**: React + TypeScript + TailwindCSS + TradingView Lightweight Charts
- **Backend**: FastAPI + SQLAlchemy + PostgreSQL
- **ML Pipeline**: PyTorch + Transformers + PEFT (QLoRA)
- **Live Trading**: MetaTrader 5 Python API

## Quick Start

### Prerequisites

- Python 3.10+
- Node.js 18+
- Docker & Docker Compose (for PostgreSQL)
- NVIDIA GPU with 16GB+ VRAM (for training)

### 1. Start Database

```bash
docker compose up postgres -d
```

### 2. Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate  # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

### 4. ML Pipeline (when ready to train)

```bash
cd ml
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python src/training/train.py --config-dir config
```

## Workflow

1. **Ingest Data** - Upload TradingView chart screenshots, PineScript/MQ5 files, and MT5 trade history via the web UI
2. **Annotate** - Mark SMC zones (order blocks, FVGs, liquidity) on charts
3. **Train** - Fine-tune Qwen2.5-VL-7B on your annotated dataset
4. **Test** - Feed test charts to the model and evaluate predictions
5. **Label Trades** - Tag trade outcomes as good/bad for retraining
6. **Live Trade** - Connect to MT5 for automated execution (after validation)

## Project Structure

```
trading-bot/
├── backend/          # FastAPI server + PostgreSQL
├── frontend/         # React dashboard
├── ml/              # Training & inference pipeline
├── data/            # Raw uploads & processed datasets
├── outputs/         # Model predictions & annotated charts
└── docker-compose.yaml
```
