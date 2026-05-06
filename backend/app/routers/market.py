"""Market intelligence REST endpoints."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import crud_market
from app.db.database import get_db
from app.db.models import AiMarketBrief
from app.models.schemas import (
    ChecklistRunOut,
    IngestRunResponse,
    LeverageBucketSummary,
    LeverageSnapshotOut,
    MarketBriefActionOut,
    MarketBriefOut,
    MarketQuoteOut,
    MarketSnapshotBundle,
    MarketSnapshotOut,
    NccplFlowOut,
    NewsArticleOut,
    PortfolioHoldingIn,
    PortfolioHoldingOut,
    PortfolioRecommendationOut,
    ResearchReportOut,
    ResearchUploadResponse,
)
from app.services.market.brief_builder import build_market_brief_prompts, normalize_brief_payload
from app.services.market.footprint_engine import REFERENCE_LINKS
from app.services.market.orchestrator import run_full_ingest, run_psx_only
from app.services.market.pdf_parser import parse_pdf
from app.services.market.portfolio_analyzer import (
    DEFAULT_BUY_UNIVERSE,
    analyze_portfolio,
    suggest_buys,
)
from app.services.model_runtime import get_loaded_model

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/market", tags=["market"])

UPLOAD_DIR = Path("uploads/research")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


# ---------- Ingest control ------------------------------------------------

@router.post("/ingest/run", response_model=IngestRunResponse)
async def trigger_ingest(background: BackgroundTasks, mode: str = "full"):
    """Trigger an ingest run. mode = 'full' or 'psx_only'."""
    if mode == "psx_only":
        status = await run_psx_only()
    else:
        status = await run_full_ingest()
    return IngestRunResponse(
        psx_indices=status.get("psx_indices", 0),
        psx_quotes=status.get("psx_quotes", 0),
        dps_indices=status.get("dps_indices", 0),
        nccpl_rows=status.get("nccpl_rows", 0),
        news_articles=status.get("news_articles", 0),
        global_snapshots=status.get("global_snapshots", 0),
        errors=status.get("errors", []),
    )


# ---------- Snapshot bundle (the dashboard payload) -----------------------


async def build_market_snapshot_bundle(db: AsyncSession) -> MarketSnapshotBundle:
    psx_idx_rows = await crud_market.latest_psx_indices(db)
    psx_indices_out = [MarketSnapshotOut.model_validate(r) for r in psx_idx_rows
                       if r.asset_class == "psx_index"]
    sector_indices_out = [MarketSnapshotOut.model_validate(r) for r in psx_idx_rows
                          if r.asset_class == "sector_index"]

    global_rows = await crud_market.latest_global_snapshots(db)
    global_out = [MarketSnapshotOut.model_validate(r) for r in global_rows]

    quote_rows = await crud_market.latest_quotes(db)
    quote_dicts = [(q, ((q.current - q.ldcp) / q.ldcp * 100.0) if (q.ldcp and q.current and q.ldcp != 0) else 0.0)
                   for q in quote_rows]
    top_volume = sorted(quote_rows, key=lambda q: (q.volume or 0), reverse=True)[:10]
    top_gainers = [q for q, _ in sorted(quote_dicts, key=lambda t: t[1], reverse=True)[:10] if _ > 0]
    top_losers = [q for q, _ in sorted(quote_dicts, key=lambda t: t[1])[:10] if _ < 0]

    nccpl_rows = await crud_market.latest_nccpl_rows(db, days=5)
    news_rows = await crud_market.latest_news(db, limit=30)
    checklist = await crud_market.latest_checklist(db)

    research_rows = await crud_market.latest_research_reports(db, limit=5)
    leverage_rows = await crud_market.latest_leverage_snapshots(db)
    leverage_buckets = _aggregate_leverage_buckets(leverage_rows)

    return MarketSnapshotBundle(
        captured_at=(psx_idx_rows[0].captured_at if psx_idx_rows
                     else (global_rows[0].captured_at if global_rows else datetime.utcnow())),
        psx_indices=psx_indices_out,
        sector_indices=sector_indices_out,
        global_assets=global_out,
        top_volume=[MarketQuoteOut.model_validate(q) for q in top_volume],
        top_gainers=[MarketQuoteOut.model_validate(q) for q in top_gainers],
        top_losers=[MarketQuoteOut.model_validate(q) for q in top_losers],
        nccpl_latest=[NccplFlowOut.model_validate(r) for r in nccpl_rows],
        news=[NewsArticleOut.model_validate(r) for r in news_rows],
        checklist=ChecklistRunOut.model_validate(checklist) if checklist else None,
        latest_research=[ResearchReportOut.model_validate(r) for r in research_rows],
        leverage_buckets=leverage_buckets,
    )


@router.get("/snapshot", response_model=MarketSnapshotBundle)
async def get_snapshot(db: AsyncSession = Depends(get_db)):
    return await build_market_snapshot_bundle(db)


def _snapshots_align(a: datetime, b: datetime) -> bool:
    """Treat captures as the same if within 2 seconds (DB vs ISO rounding)."""
    ta = a.replace(tzinfo=None) if a.tzinfo else a
    tb = b.replace(tzinfo=None) if b.tzinfo else b
    return abs((ta - tb).total_seconds()) < 2.0


def _ai_brief_row_to_out(row: AiMarketBrief, current_snapshot_at: datetime | None) -> MarketBriefOut:
    payload = row.payload or {}
    is_stale = False
    if current_snapshot_at is not None:
        is_stale = not _snapshots_align(row.snapshot_captured_at, current_snapshot_at)
    actions_raw = payload.get("actions") or []
    actions = [
        MarketBriefActionOut(
            symbol=a.get("symbol", ""),
            action=a.get("action", "HOLD"),
            kind=a.get("kind", "new_buy"),
            confidence=a.get("confidence"),
            target_price=a.get("target_price"),
            stop_loss=a.get("stop_loss"),
            rationale=a.get("rationale"),
            suggested_allocation_pkr=a.get("suggested_allocation_pkr"),
            risk_level=a.get("risk_level"),
            buy_tomorrow_if=a.get("buy_tomorrow_if"),
            sell_when=a.get("sell_when"),
        )
        for a in actions_raw
        if isinstance(a, dict)
    ]
    return MarketBriefOut(
        id=row.id,
        generated_at=row.generated_at,
        snapshot_captured_at=row.snapshot_captured_at,
        model_name=row.model_name,
        is_stale=is_stale,
        overall_bias=str(payload.get("overall_bias", "mixed")),
        summary=str(payload.get("summary", "")),
        sectors_to_buy=list(payload.get("sectors_to_buy") or []),
        sectors_to_avoid=list(payload.get("sectors_to_avoid") or []),
        actions=actions,
        key_risks=list(payload.get("key_risks") or []),
        key_catalysts=list(payload.get("key_catalysts") or []),
    )


@router.post("/brief/generate", response_model=MarketBriefOut)
async def generate_market_brief(db: AsyncSession = Depends(get_db)):
    bundle = await build_market_snapshot_bundle(db)
    holdings = await crud_market.list_holdings(db)
    symbols: set[str] = set()
    for h in holdings:
        symbols.add(h.symbol.upper())
    for sym, _, _ in DEFAULT_BUY_UNIVERSE:
        symbols.add(sym)
    for q in bundle.top_gainers + bundle.top_losers + bundle.top_volume:
        symbols.add(q.symbol.upper())
    for lb in bundle.leverage_buckets:
        for snap in (lb.top_by_value or [])[:8]:
            if snap.symbol and snap.symbol != "OTHERS":
                symbols.add(snap.symbol.upper())

    quotes = await crud_market.quotes_by_symbol(db, list(symbols))
    allowed_symbols = set(symbols)
    holding_dicts = [
        {"symbol": h.symbol, "quantity": h.quantity, "avg_cost": h.avg_cost}
        for h in holdings
    ]
    system, user, schema = build_market_brief_prompts(bundle, holding_dicts, quotes)
    model = get_loaded_model()
    raw = model.analyze_text(system, user, schema)
    norm = normalize_brief_payload(
        raw,
        quotes_by_symbol=quotes,
        allowed_symbols=allowed_symbols,
    )
    row = await crud_market.save_market_brief(
        db,
        model_name=model.name,
        snapshot_captured_at=bundle.captured_at,
        payload=norm,
    )
    return _ai_brief_row_to_out(row, bundle.captured_at)


@router.get("/brief/latest", response_model=MarketBriefOut | None)
async def get_latest_market_brief(
    snapshot_at: datetime | None = Query(
        default=None,
        description="Current Market Pulse snapshot captured_at — used to mark brief stale if mismatch.",
    ),
    db: AsyncSession = Depends(get_db),
):
    row = await crud_market.latest_market_brief(db)
    if row is None:
        return None
    return _ai_brief_row_to_out(row, snapshot_at)


def _aggregate_leverage_buckets(rows) -> list[LeverageBucketSummary]:
    """Group raw leverage rows into per-bucket top-by-value / top-by-volume views.

    The top-N lists exclude the synthetic "OTHERS" bucket — it's an
    aggregate, not a stock — but its values are added to the totals so
    the bucket-level numbers remain correct.
    """
    by_bucket: dict[str, list] = {}
    for r in rows:
        by_bucket.setdefault(r.bucket, []).append(r)
    out: list[LeverageBucketSummary] = []
    for bucket, items in by_bucket.items():
        total_volume = sum((i.volume_mn or 0) for i in items) or None
        total_value = sum((i.value_pkr_mn or 0) for i in items) or None
        stock_items = [i for i in items if i.symbol != "OTHERS"]
        top_by_value = sorted(stock_items, key=lambda i: (i.value_pkr_mn or 0), reverse=True)[:8]
        top_by_volume = sorted(stock_items, key=lambda i: (i.volume_mn or 0), reverse=True)[:8]
        out.append(LeverageBucketSummary(
            bucket=bucket,
            total_volume_mn=total_volume,
            total_value_mn=total_value,
            top_by_value=[LeverageSnapshotOut.model_validate(i) for i in top_by_value],
            top_by_volume=[LeverageSnapshotOut.model_validate(i) for i in top_by_volume],
        ))
    bucket_order = {"TOTAL": 0, "MTS": 1, "MFS": 2, "DFC": 3}
    out.sort(key=lambda b: bucket_order.get(b.bucket, 99))
    return out


# ---------- Granular endpoints --------------------------------------------

@router.get("/indices", response_model=list[MarketSnapshotOut])
async def get_indices(db: AsyncSession = Depends(get_db)):
    rows = await crud_market.latest_psx_indices(db)
    return [MarketSnapshotOut.model_validate(r) for r in rows]


@router.get("/global", response_model=list[MarketSnapshotOut])
async def get_global(db: AsyncSession = Depends(get_db)):
    rows = await crud_market.latest_global_snapshots(db)
    return [MarketSnapshotOut.model_validate(r) for r in rows]


@router.get("/quotes", response_model=list[MarketQuoteOut])
async def get_quotes(sector: str | None = None, db: AsyncSession = Depends(get_db)):
    rows = await crud_market.latest_quotes(db)
    if sector:
        upper = sector.upper()
        rows = [r for r in rows if (r.sector or "").upper() == upper]
    return [MarketQuoteOut.model_validate(r) for r in rows]


@router.get("/nccpl", response_model=list[NccplFlowOut])
async def get_nccpl(days: int = 7, db: AsyncSession = Depends(get_db)):
    rows = await crud_market.latest_nccpl_rows(db, days=days)
    return [NccplFlowOut.model_validate(r) for r in rows]


@router.get("/news", response_model=list[NewsArticleOut])
async def get_news(limit: int = 30, db: AsyncSession = Depends(get_db)):
    rows = await crud_market.latest_news(db, limit=limit)
    return [NewsArticleOut.model_validate(r) for r in rows]


@router.get("/checklist", response_model=ChecklistRunOut | None)
async def get_checklist(db: AsyncSession = Depends(get_db)):
    row = await crud_market.latest_checklist(db)
    return ChecklistRunOut.model_validate(row) if row else None


# ---------- Portfolio -----------------------------------------------------

@router.get("/portfolio", response_model=list[PortfolioHoldingOut])
async def list_portfolio(db: AsyncSession = Depends(get_db)):
    rows = await crud_market.list_holdings(db)
    return [PortfolioHoldingOut.model_validate(r) for r in rows]


@router.post("/portfolio", response_model=PortfolioHoldingOut)
async def upsert_portfolio_item(payload: PortfolioHoldingIn, db: AsyncSession = Depends(get_db)):
    holding = await crud_market.upsert_holding(
        db,
        symbol=payload.symbol,
        quantity=payload.quantity,
        avg_cost=payload.avg_cost,
        notes=payload.notes,
    )
    return PortfolioHoldingOut.model_validate(holding)


@router.delete("/portfolio/{holding_id}")
async def delete_portfolio_item(holding_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    ok = await crud_market.delete_holding(db, holding_id)
    if not ok:
        raise HTTPException(404, "Holding not found")
    return {"deleted": True}


@router.post("/portfolio/analyze", response_model=list[PortfolioRecommendationOut])
async def analyze_my_portfolio(db: AsyncSession = Depends(get_db)):
    holdings = await crud_market.list_holdings(db)
    if not holdings:
        return []
    symbols = [h.symbol for h in holdings]
    quotes = await crud_market.quotes_by_symbol(db, symbols)
    checklist = await crud_market.latest_checklist(db)
    bias = checklist.overall_bias if checklist else "mixed"
    recs = analyze_portfolio(
        holdings=[{"symbol": h.symbol, "quantity": h.quantity, "avg_cost": h.avg_cost} for h in holdings],
        quotes_by_symbol=quotes,
        bias=bias,
    )
    await crud_market.save_recommendations(db, recs)
    return [
        PortfolioRecommendationOut(
            id=uuid.uuid4(),
            symbol=r.symbol,
            action=r.action,
            confidence=r.confidence,
            target_price=r.target_price,
            stop_loss=r.stop_loss,
            rationale=r.rationale,
            checklist=r.checklist,
            generated_at=__import__("datetime").datetime.utcnow(),
        ) for r in recs
    ]


# ---------- Research reports (PDF upload + retrieval) ---------------------

_BROKERAGE_HINTS = {
    "ktrade": ("ktrade", "leverage"),
    "kasb": ("kasb", "morning shout"),
}


def _guess_source(filename: str, payload: dict) -> str:
    name = (filename or "").lower()
    if "ktrade" in name or "leverage" in name or "market wrap" in name:
        return "ktrade"
    if "kasb" in name or "morning" in name:
        return "kasb"
    if "corporate briefing" in name or "briefing" in name:
        return "kasb"
    rtype = payload.get("report_type") if isinstance(payload, dict) else ""
    if rtype == "leverage_report" or rtype == "market_wrap":
        return "ktrade"
    if rtype in {"morning_shout", "corporate_briefing"}:
        return "kasb"
    return "manual"


@router.post("/research/upload", response_model=ResearchUploadResponse)
async def upload_research_report(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Accept a brokerage PDF (Morning Shout / Leverage Report / etc.),
    parse it, persist the structured payload, and ingest leverage rows
    into the dedicated table so the footprint engine can use them.
    """
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Please upload a .pdf file")

    raw = await file.read()
    if not raw:
        raise HTTPException(400, "Empty upload")

    # Persist a copy on disk for audit
    safe_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in file.filename)
    timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
    on_disk = UPLOAD_DIR / f"{timestamp}_{safe_name}"
    try:
        on_disk.write_bytes(raw)
    except OSError as exc:
        logger.warning("Could not persist research PDF to disk: %s", exc)

    try:
        parsed = parse_pdf(raw)
    except Exception as exc:  # noqa: BLE001
        logger.exception("PDF parse failed for %s", file.filename)
        raise HTTPException(422, f"Failed to parse PDF: {exc}")

    payload = parsed.to_payload()
    source = _guess_source(file.filename, payload)

    report = await crud_market.save_research_report(
        db,
        source=source,
        report_type=parsed.report_type,
        title=parsed.title,
        report_date=parsed.report_date,
        file_name=file.filename,
        file_path=str(on_disk),
        payload=payload,
        raw_text=parsed.raw_text[:200_000] if parsed.raw_text else None,
    )

    leverage_rows_saved = 0
    if parsed.leverage_report and parsed.leverage_report.buckets:
        flow_date = parsed.leverage_report.report_date or datetime.utcnow()
        leverage_rows_saved = await crud_market.save_leverage_snapshots(
            db,
            report_id=report.id,
            flow_date=flow_date,
            buckets=parsed.leverage_report.buckets,
        )

    await db.commit()

    detected: dict = {}
    if parsed.morning_shout:
        ms = parsed.morning_shout
        detected = {
            "kse100_metrics": bool(ms.kse100),
            "top_sectors": len(ms.top_sectors),
            "bottom_sectors": len(ms.bottom_sectors),
            "top_gainers": len(ms.top_gainers),
            "top_losers": len(ms.top_losers),
            "volume_leaders": len(ms.volume_leaders),
            "value_leaders": len(ms.value_leaders),
            "intl_markets": len(ms.intl_markets),
            "regional_markets": len(ms.regional_markets),
            "commodities": len(ms.commodities),
            "currencies": len(ms.currencies),
            "interest_rates": len(ms.interest_rates),
            "news_items": len(ms.news_items),
            "market_view_chars": len(ms.market_view or ""),
        }
    elif parsed.leverage_report:
        lev = parsed.leverage_report
        detected = {
            "buckets": [b.bucket for b in lev.buckets],
            "total_leverage_pkr_bn": lev.total_leverage_pkr_bn,
            "cytd_high_pkr_bn": lev.cytd_high_pkr_bn,
            "cytd_low_pkr_bn": lev.cytd_low_pkr_bn,
        }
    elif parsed.market_wrap:
        mw = parsed.market_wrap
        detected = {
            "bullets": len(mw.bullets),
            "indices": len(mw.indices),
            "top_index_gainers": len(mw.top_index_gainers),
            "top_index_losers": len(mw.top_index_losers),
            "top_traded": len(mw.top_traded),
            "sector_index_points": len(mw.sector_index_points),
            "sector_traded_volume": len(mw.sector_traded_volume),
        }
    elif parsed.corporate_briefing:
        cb = parsed.corporate_briefing
        detected = {
            "symbol": cb.symbol,
            "period": cb.period,
            "rating": cb.rating,
            "rating_target": cb.rating_target,
            "bullets": len(cb.bullets),
            "key_metrics": list(cb.key_metrics.keys()),
        }

    return ResearchUploadResponse(
        id=report.id,
        report_type=parsed.report_type,
        title=parsed.title,
        report_date=parsed.report_date,
        detected_sections=detected,
        leverage_rows_saved=leverage_rows_saved,
    )


@router.get("/research", response_model=list[ResearchReportOut])
async def list_research(limit: int = 20, db: AsyncSession = Depends(get_db)):
    rows = await crud_market.latest_research_reports(db, limit=limit)
    return [ResearchReportOut.model_validate(r) for r in rows]


@router.get("/leverage", response_model=list[LeverageBucketSummary])
async def get_leverage(db: AsyncSession = Depends(get_db)):
    rows = await crud_market.latest_leverage_snapshots(db)
    return _aggregate_leverage_buckets(rows)


@router.get("/reference-links")
async def reference_links():
    """Return the canonical list of reference data sources used by the
    checklist — exposed so the UI can render them as footnotes."""
    return {"links": REFERENCE_LINKS}


# ---------- Portfolio (cont'd) -------------------------------------------


@router.get("/portfolio/suggest-buys", response_model=list[PortfolioRecommendationOut])
async def suggest_buy_universe(limit: int = 5, db: AsyncSession = Depends(get_db)):
    holdings = await crud_market.list_holdings(db)
    held = [h.symbol for h in holdings]
    universe_symbols = [
        "OGDC", "PPL", "MARI", "FFC", "ENGRO", "MCB", "MEBL", "UBL",
        "HUBC", "SYS", "LUCK", "INDU",
    ]
    quotes = await crud_market.quotes_by_symbol(db, list(set(held) | set(universe_symbols)))
    checklist = await crud_market.latest_checklist(db)
    bias = checklist.overall_bias if checklist else "mixed"
    recs = suggest_buys(held_symbols=held, quotes_by_symbol=quotes, bias=bias, limit=limit)
    return [
        PortfolioRecommendationOut(
            id=uuid.uuid4(),
            symbol=r.symbol,
            action=r.action,
            confidence=r.confidence,
            target_price=r.target_price,
            stop_loss=r.stop_loss,
            rationale=r.rationale,
            checklist=r.checklist,
            generated_at=__import__("datetime").datetime.utcnow(),
        ) for r in recs
    ]
