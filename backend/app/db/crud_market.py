"""CRUD operations for market intelligence tables."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Iterable

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    AiMarketBrief,
    ChecklistRun,
    LeverageSnapshot,
    MarketQuote,
    MarketSnapshot,
    NccplFlow,
    NewsArticle,
    PortfolioHolding,
    PortfolioRecommendation,
    ResearchReport,
)


# ---------- Saving ---------------------------------------------------------

async def save_psx_indices(db: AsyncSession, indices: Iterable) -> int:
    """`indices` is an iterable of PsxIndex dataclasses."""
    now = datetime.utcnow()
    count = 0
    for ix in indices:
        db.add(MarketSnapshot(
            asset_class="psx_index" if ix.symbol in {"KSE100", "KSE30", "ALLSHR", "KMI30", "KMIALLSHR"} else "sector_index",
            symbol=ix.symbol,
            name=ix.symbol,
            last=ix.last,
            change_abs=ix.change_abs,
            change_pct=ix.change_pct,
            source="psx",
            captured_at=now,
        ))
        count += 1
    await db.flush()
    return count


async def save_psx_quotes(db: AsyncSession, quotes: Iterable) -> int:
    """`quotes` is an iterable of PsxQuote dataclasses."""
    today = datetime.utcnow()
    count = 0
    for q in quotes:
        db.add(MarketQuote(
            symbol=q.symbol,
            name=q.name,
            sector=q.sector,
            ldcp=q.ldcp,
            open_px=q.open_px,
            high=q.high,
            low=q.low,
            current=q.current,
            change_abs=q.change_abs,
            volume=q.volume,
            trade_date=today,
        ))
        count += 1
    await db.flush()
    return count


async def save_global_snapshots(db: AsyncSession, quotes: Iterable) -> int:
    """`quotes` is an iterable of GlobalQuote dataclasses."""
    count = 0
    for q in quotes:
        db.add(MarketSnapshot(
            asset_class=q.asset_class,
            symbol=q.symbol,
            name=q.name,
            last=q.last,
            change_abs=q.change_abs,
            change_pct=q.change_pct,
            volume=q.volume,
            extra=q.extra,
            source=q.source,
            captured_at=q.captured_at,
        ))
        count += 1
    await db.flush()
    return count


async def save_nccpl_rows(db: AsyncSession, rows: Iterable) -> int:
    """`rows` is iterable of NccplRow dataclasses."""
    count = 0
    now = datetime.utcnow()
    for r in rows:
        db.add(NccplFlow(
            flow_date=r.flow_date,
            investor_type=r.investor_type,
            gross_buy=r.gross_buy,
            gross_sell=r.gross_sell,
            net=r.net,
            raw=r.raw,
            captured_at=now,
        ))
        count += 1
    await db.flush()
    return count


async def save_news_articles(db: AsyncSession, items: Iterable[dict]) -> int:
    """`items` is iterable of dicts with keys matching NewsArticle columns."""
    rows = list(items)
    if not rows:
        return 0
    stmt = pg_insert(NewsArticle).values([
        {
            "id": uuid.uuid4(),
            "source": r["source"],
            "url": r["url"],
            "title": r["title"][:500],
            "summary": r.get("summary"),
            "published_at": r.get("published_at"),
            "tags": r.get("tags"),
            "impact": r.get("impact"),
            "related_symbols": r.get("related_symbols"),
            "fetched_at": datetime.utcnow(),
        } for r in rows
    ])
    stmt = stmt.on_conflict_do_nothing(index_elements=["url"])
    result = await db.execute(stmt)
    return result.rowcount or 0


async def save_checklist_run(db: AsyncSession, result) -> ChecklistRun:
    run = ChecklistRun(
        run_date=datetime.utcnow(),
        overall_bias=result.overall_bias,
        score=result.score,
        items=[it.as_dict() for it in result.items],
        summary=result.summary,
    )
    db.add(run)
    await db.flush()
    return run


# ---------- Fetching -------------------------------------------------------

async def latest_psx_indices(db: AsyncSession) -> list[MarketSnapshot]:
    cutoff = datetime.utcnow() - timedelta(days=1)
    rows = await db.execute(
        select(MarketSnapshot)
        .where(MarketSnapshot.asset_class.in_(["psx_index", "sector_index"]))
        .where(MarketSnapshot.captured_at >= cutoff)
        .order_by(MarketSnapshot.captured_at.desc())
    )
    seen: dict[str, MarketSnapshot] = {}
    for row in rows.scalars().all():
        if row.symbol not in seen:
            seen[row.symbol] = row
    return list(seen.values())


async def latest_global_snapshots(db: AsyncSession) -> list[MarketSnapshot]:
    cutoff = datetime.utcnow() - timedelta(days=1)
    rows = await db.execute(
        select(MarketSnapshot)
        .where(MarketSnapshot.asset_class.in_([
            "commodity", "crypto", "global_index", "fx", "rate",
        ]))
        .where(MarketSnapshot.captured_at >= cutoff)
        .order_by(MarketSnapshot.captured_at.desc())
    )
    seen: dict[str, MarketSnapshot] = {}
    for row in rows.scalars().all():
        if row.symbol not in seen:
            seen[row.symbol] = row
    return list(seen.values())


async def latest_quotes(db: AsyncSession) -> list[MarketQuote]:
    """Most recent quote per symbol from the last 24h."""
    cutoff = datetime.utcnow() - timedelta(days=1)
    rows = await db.execute(
        select(MarketQuote)
        .where(MarketQuote.trade_date >= cutoff)
        .order_by(MarketQuote.trade_date.desc())
    )
    seen: dict[str, MarketQuote] = {}
    for row in rows.scalars().all():
        if row.symbol not in seen:
            seen[row.symbol] = row
    return list(seen.values())


async def quotes_by_symbol(db: AsyncSession, symbols: Iterable[str]) -> dict[str, dict]:
    syms = [s.upper() for s in symbols]
    if not syms:
        return {}
    cutoff = datetime.utcnow() - timedelta(days=2)
    rows = await db.execute(
        select(MarketQuote)
        .where(MarketQuote.symbol.in_(syms))
        .where(MarketQuote.trade_date >= cutoff)
        .order_by(MarketQuote.trade_date.desc())
    )
    out: dict[str, dict] = {}
    for r in rows.scalars().all():
        if r.symbol in out:
            continue
        out[r.symbol] = {
            "symbol": r.symbol,
            "name": r.name,
            "sector": r.sector,
            "ldcp": r.ldcp,
            "current": r.current,
            "change_abs": r.change_abs,
            "high": r.high,
            "low": r.low,
            "open_px": r.open_px,
            "volume": r.volume,
        }
    return out


async def latest_nccpl_rows(db: AsyncSession, days: int = 7) -> list[NccplFlow]:
    cutoff = datetime.utcnow() - timedelta(days=days)
    rows = await db.execute(
        select(NccplFlow)
        .where(NccplFlow.flow_date >= cutoff)
        .order_by(NccplFlow.flow_date.desc(), NccplFlow.investor_type.asc())
    )
    return list(rows.scalars().all())


async def latest_nccpl_rows_dict(db: AsyncSession, days: int = 5) -> list[dict]:
    rows = await latest_nccpl_rows(db, days=days)
    return [
        {
            "flow_date": r.flow_date,
            "investor_type": r.investor_type,
            "gross_buy": r.gross_buy,
            "gross_sell": r.gross_sell,
            "net": r.net,
        } for r in rows
    ]


async def latest_news(db: AsyncSession, limit: int = 30) -> list[NewsArticle]:
    rows = await db.execute(
        select(NewsArticle).order_by(NewsArticle.fetched_at.desc()).limit(limit)
    )
    return list(rows.scalars().all())


async def latest_checklist(db: AsyncSession) -> ChecklistRun | None:
    row = await db.execute(
        select(ChecklistRun).order_by(ChecklistRun.run_date.desc()).limit(1)
    )
    return row.scalar_one_or_none()


def quote_to_dict(q: MarketQuote) -> dict:
    return {
        "id": q.id,
        "symbol": q.symbol,
        "name": q.name,
        "sector": q.sector,
        "ldcp": q.ldcp,
        "open_px": q.open_px,
        "high": q.high,
        "low": q.low,
        "current": q.current,
        "change_abs": q.change_abs,
        "volume": q.volume,
        "trade_date": q.trade_date,
    }


# ---------- Portfolio CRUD -----------------------------------------------

async def list_holdings(db: AsyncSession) -> list[PortfolioHolding]:
    rows = await db.execute(select(PortfolioHolding).order_by(PortfolioHolding.symbol.asc()))
    return list(rows.scalars().all())


async def upsert_holding(db: AsyncSession, symbol: str, quantity: float,
                         avg_cost: float | None = None, notes: str | None = None) -> PortfolioHolding:
    sym = symbol.upper().strip()
    existing = await db.execute(select(PortfolioHolding).where(PortfolioHolding.symbol == sym))
    holding = existing.scalar_one_or_none()
    if holding is None:
        holding = PortfolioHolding(symbol=sym, quantity=quantity, avg_cost=avg_cost, notes=notes)
        db.add(holding)
    else:
        holding.quantity = quantity
        if avg_cost is not None:
            holding.avg_cost = avg_cost
        if notes is not None:
            holding.notes = notes
    await db.flush()
    return holding


async def delete_holding(db: AsyncSession, holding_id: uuid.UUID) -> bool:
    res = await db.execute(delete(PortfolioHolding).where(PortfolioHolding.id == holding_id))
    return (res.rowcount or 0) > 0


async def save_recommendations(db: AsyncSession, recs: Iterable) -> int:
    n = 0
    for r in recs:
        db.add(PortfolioRecommendation(
            symbol=r.symbol,
            action=r.action,
            confidence=r.confidence,
            target_price=r.target_price,
            stop_loss=r.stop_loss,
            rationale=r.rationale,
            checklist=r.checklist,
            generated_at=datetime.utcnow(),
        ))
        n += 1
    await db.flush()
    return n


async def latest_recommendations(db: AsyncSession, limit: int = 50) -> list[PortfolioRecommendation]:
    rows = await db.execute(
        select(PortfolioRecommendation)
        .order_by(PortfolioRecommendation.generated_at.desc())
        .limit(limit)
    )
    return list(rows.scalars().all())


# ---------- Research reports + leverage ----------------------------------

async def save_research_report(
    db: AsyncSession,
    *,
    source: str,
    report_type: str,
    title: str | None,
    report_date: datetime | None,
    file_name: str | None,
    file_path: str | None,
    payload: dict | None,
    raw_text: str | None,
) -> ResearchReport:
    row = ResearchReport(
        source=source,
        report_type=report_type,
        title=(title or "")[:255] if title else None,
        report_date=report_date,
        file_name=(file_name or "")[:255] if file_name else None,
        file_path=(file_path or "")[:500] if file_path else None,
        payload=payload,
        raw_text=raw_text,
        uploaded_at=datetime.utcnow(),
    )
    db.add(row)
    await db.flush()
    return row


async def save_leverage_snapshots(
    db: AsyncSession,
    report_id: uuid.UUID,
    flow_date: datetime,
    buckets: Iterable,
) -> int:
    """Persist top-N stocks per bucket into the leverage_snapshots table.

    `buckets` is iterable of LeverageBucket dataclasses (from pdf_parser).
    """
    n = 0
    now = datetime.utcnow()
    for b in buckets:
        # Index by symbol so we can merge volume + value rows
        merged: dict[str, dict] = {}
        for sr in (b.by_volume or []):
            merged.setdefault(sr.symbol, {"volume_mn": None, "value_pkr_mn": None})
            merged[sr.symbol]["volume_mn"] = sr.value
        for sr in (b.by_value or []):
            merged.setdefault(sr.symbol, {"volume_mn": None, "value_pkr_mn": None})
            merged[sr.symbol]["value_pkr_mn"] = sr.value
        for symbol, vals in merged.items():
            db.add(LeverageSnapshot(
                report_id=report_id,
                flow_date=flow_date,
                bucket=b.bucket,
                symbol=symbol,
                volume_mn=vals["volume_mn"],
                value_pkr_mn=vals["value_pkr_mn"],
                captured_at=now,
            ))
            n += 1
    await db.flush()
    return n


async def latest_research_reports(db: AsyncSession, limit: int = 10) -> list[ResearchReport]:
    rows = await db.execute(
        select(ResearchReport).order_by(ResearchReport.uploaded_at.desc()).limit(limit)
    )
    return list(rows.scalars().all())


async def latest_leverage_snapshots(db: AsyncSession, limit_per_bucket: int = 10) -> list[LeverageSnapshot]:
    """Return the most recent flow_date's snapshots, all rows."""
    most_recent = await db.execute(
        select(func.max(LeverageSnapshot.flow_date))
    )
    flow_date = most_recent.scalar_one_or_none()
    if flow_date is None:
        return []
    rows = await db.execute(
        select(LeverageSnapshot)
        .where(LeverageSnapshot.flow_date == flow_date)
        .order_by(LeverageSnapshot.bucket.asc(), LeverageSnapshot.value_pkr_mn.desc().nullslast())
    )
    return list(rows.scalars().all())


# ---------- AI Market Brief -------------------------------------------------


async def save_market_brief(
    db: AsyncSession,
    *,
    model_name: str,
    snapshot_captured_at: datetime,
    payload: dict,
) -> AiMarketBrief:
    row = AiMarketBrief(
        model_name=model_name[:120],
        snapshot_captured_at=snapshot_captured_at,
        payload=payload,
        generated_at=datetime.utcnow(),
    )
    db.add(row)
    await db.flush()
    return row


async def latest_market_brief(db: AsyncSession) -> AiMarketBrief | None:
    row = await db.execute(
        select(AiMarketBrief).order_by(AiMarketBrief.generated_at.desc()).limit(1)
    )
    return row.scalar_one_or_none()
