"""Market intelligence orchestrator — runs the daily ingestion cycle and
persists everything via the market_crud module.

Designed to be safe to call from both the APScheduler and from on-demand
endpoints. Each upstream source is wrapped in try/except so that one failure
does not poison the whole run.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.database import async_session
from app.db import crud_market

from .dps_scraper import fetch_dps_snapshot
from .footprint_engine import evaluate
from .global_scraper import fetch_global_assets
from .nccpl_scraper import fetch_all_nccpl
from .news_scraper import fetch_news, tag_item
from .psx_scraper import fetch_market_summary, filter_change_pct, top_n_by

logger = logging.getLogger(__name__)


async def _ingest_psx(db: AsyncSession) -> tuple[int, int, int, int]:
    """Returns (indices_saved, quotes_saved, advancers, decliners)."""
    summary = await fetch_market_summary()
    indices_saved = await crud_market.save_psx_indices(db, summary.indices)
    quotes_saved = await crud_market.save_psx_quotes(db, summary.quotes)

    pct_pairs = filter_change_pct(summary.quotes)
    advancers = sum(1 for _, p in pct_pairs if p > 0)
    decliners = sum(1 for _, p in pct_pairs if p < 0)
    return indices_saved, quotes_saved, advancers, decliners


async def _ingest_dps(db: AsyncSession) -> int:
    """Augment indices with DPS portal data (1Y change, 52w range, …).

    DPS data goes into the same `market_snapshots` table but with
    `source="dps_psx"` and richer `extra` payload, so the dashboard can
    surface 1Y / YTD / 52-week-range chrome alongside the live print.
    """
    from datetime import datetime as _dt

    from app.db.models import MarketSnapshot
    from .dps_scraper import index_to_market_snapshot_dict

    snap = await fetch_dps_snapshot()
    if not snap.indices:
        return 0
    saved = 0
    for ix in snap.indices:
        payload = index_to_market_snapshot_dict(ix)
        db.add(MarketSnapshot(
            asset_class="psx_index" if ix.symbol in {"KSE100", "KSE30", "ALLSHR", "KMI30", "KMIALLSHR"} else "sector_index",
            symbol=payload["symbol"],
            name=payload["symbol"],
            last=payload["last"],
            change_abs=payload["change_abs"],
            change_pct=payload["change_pct"],
            extra=payload["extra"],
            source="dps_psx",
            captured_at=snap.captured_at or _dt.utcnow(),
        ))
        saved += 1
    await db.flush()
    return saved


async def _latest_leverage_summary(db: AsyncSession) -> dict | None:
    """Compose a compact summary for the footprint engine."""
    reports = await crud_market.latest_research_reports(db, limit=10)
    leverage_report = next(
        (r for r in reports if r.report_type == "leverage_report" and r.payload),
        None,
    )
    if not leverage_report:
        return None
    payload = leverage_report.payload.get("leverage_report") or {}
    buckets = payload.get("buckets") or []
    total_bucket = next((b for b in buckets if b.get("bucket") == "TOTAL"), None)
    return {
        "total_leverage_pkr_bn": payload.get("total_leverage_pkr_bn"),
        "cytd_high_pkr_bn": payload.get("cytd_high_pkr_bn"),
        "cytd_low_pkr_bn": payload.get("cytd_low_pkr_bn"),
        "top_by_value_total": (total_bucket or {}).get("by_value", [])[:10],
    }


async def _ingest_nccpl(db: AsyncSession) -> int:
    rows = await fetch_all_nccpl()
    return await crud_market.save_nccpl_rows(db, rows)


async def _ingest_global(db: AsyncSession) -> int:
    quotes = await fetch_global_assets()
    return await crud_market.save_global_snapshots(db, quotes)


async def _ingest_news(db: AsyncSession) -> int:
    items = await fetch_news()
    enriched: list[dict[str, Any]] = []
    for it in items:
        tagged = tag_item(it)
        enriched.append({
            "source": it.source,
            "url": it.url,
            "title": it.title,
            "summary": it.summary,
            "published_at": it.published_at,
            "tags": tagged["tags"],
            "impact": tagged["impact"],
            "related_symbols": tagged["related_symbols"],
        })
    return await crud_market.save_news_articles(db, enriched)


async def _build_checklist(db: AsyncSession, advancers: int, decliners: int) -> None:
    psx_indices = await crud_market.latest_psx_indices(db)
    global_assets = await crud_market.latest_global_snapshots(db)
    nccpl_rows = await crud_market.latest_nccpl_rows_dict(db)
    leverage_summary = await _latest_leverage_summary(db)

    psx_idx_dict = {row.symbol: {"last": row.last, "change_pct": row.change_pct, "change_abs": row.change_abs}
                    for row in psx_indices}
    global_dict = {row.symbol: {"last": row.last, "change_pct": row.change_pct, "change_abs": row.change_abs}
                   for row in global_assets}

    result = evaluate(
        global_by_symbol=global_dict,
        psx_indices=psx_idx_dict,
        advancers=advancers,
        decliners=decliners,
        nccpl_rows=nccpl_rows,
        leverage_summary=leverage_summary,
    )
    await crud_market.save_checklist_run(db, result)


async def run_full_ingest() -> dict:
    """Run all sources and rebuild the daily checklist. Returns a status dict."""
    started = datetime.utcnow()
    status: dict[str, Any] = {
        "started_at": started.isoformat(),
        "psx_indices": 0,
        "psx_quotes": 0,
        "nccpl_rows": 0,
        "news_articles": 0,
        "global_snapshots": 0,
        "skipped_sources": [],
        "errors": [],
    }
    advancers = decliners = 0

    async with async_session() as db:
        try:
            indices, quotes, advancers, decliners = await _ingest_psx(db)
            status["psx_indices"] = indices
            status["psx_quotes"] = quotes
        except Exception as exc:  # noqa: BLE001
            logger.exception("PSX ingest failed")
            status["errors"].append(f"psx: {exc}")

        try:
            dps_count = await _ingest_dps(db)
            status["dps_indices"] = dps_count
        except Exception as exc:  # noqa: BLE001
            logger.exception("DPS portal ingest failed")
            status["errors"].append(f"dps: {exc}")

        if settings.market_skip_nccpl:
            logger.info("Skipping NCCPL ingest (MARKET_SKIP_NCCPL=true)")
            status["nccpl_rows"] = 0
            status["skipped_sources"].append("nccpl")
        else:
            try:
                status["nccpl_rows"] = await _ingest_nccpl(db)
            except Exception as exc:  # noqa: BLE001
                logger.exception("NCCPL ingest failed")
                status["errors"].append(f"nccpl: {exc}")

        if settings.market_skip_global_quotes:
            logger.info("Skipping global quotes ingest (MARKET_SKIP_GLOBAL_QUOTES=true)")
            status["global_snapshots"] = 0
            status["skipped_sources"].append("global_quotes")
        else:
            try:
                status["global_snapshots"] = await _ingest_global(db)
            except Exception as exc:  # noqa: BLE001
                logger.exception("Global feed ingest failed")
                status["errors"].append(f"global: {exc}")

        try:
            status["news_articles"] = await _ingest_news(db)
        except Exception as exc:  # noqa: BLE001
            logger.exception("News ingest failed")
            status["errors"].append(f"news: {exc}")

        try:
            await _build_checklist(db, advancers, decliners)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Checklist build failed")
            status["errors"].append(f"checklist: {exc}")

        await db.commit()

    status["finished_at"] = datetime.utcnow().isoformat()
    logger.info("Market ingest run complete: %s", status)
    return status


async def run_psx_only() -> dict:
    """Lighter intra-day refresh — PSX + DPS + checklist only."""
    status: dict[str, Any] = {"errors": []}
    advancers = decliners = 0
    async with async_session() as db:
        try:
            indices, quotes, advancers, decliners = await _ingest_psx(db)
            status["psx_indices"] = indices
            status["psx_quotes"] = quotes
        except Exception as exc:  # noqa: BLE001
            logger.exception("PSX ingest failed")
            status["errors"].append(f"psx: {exc}")
        try:
            status["dps_indices"] = await _ingest_dps(db)
        except Exception as exc:  # noqa: BLE001
            logger.exception("DPS portal ingest failed")
            status["errors"].append(f"dps: {exc}")
        try:
            await _build_checklist(db, advancers, decliners)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Checklist rebuild failed")
            status["errors"].append(f"checklist: {exc}")
        await db.commit()
    return status
