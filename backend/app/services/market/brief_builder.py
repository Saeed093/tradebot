"""Build prompts + JSON schema for AI Market Brief (Qwen via Ollama)."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.models.schemas import MarketSnapshotBundle
from app.services.market.portfolio_analyzer import DEFAULT_BUY_UNIVERSE


def market_brief_json_schema() -> dict[str, Any]:
    """Ollama `format` JSON schema for structured market brief output."""
    action_item = {
        "type": "object",
        "properties": {
            "symbol": {"type": "string"},
            "action": {"type": "string"},
            "kind": {"type": "string"},
            "confidence": {"type": "number"},
            "target_price": {"type": "number"},
            "stop_loss": {"type": "number"},
            "rationale": {"type": "string"},
            "suggested_allocation_pkr": {"type": "number"},
            "risk_level": {"type": "string"},
            "buy_tomorrow_if": {"type": "string"},
            "sell_when": {"type": "string"},
        },
        "required": ["symbol", "action", "kind", "confidence", "rationale", "buy_tomorrow_if", "sell_when"],
    }
    return {
        "type": "object",
        "properties": {
            "overall_bias": {"type": "string"},
            "summary": {"type": "string"},
            "sectors_to_buy": {"type": "array", "items": {"type": "string"}},
            "sectors_to_avoid": {"type": "array", "items": {"type": "string"}},
            "actions": {"type": "array", "items": action_item},
            "key_risks": {"type": "array", "items": {"type": "string"}},
            "key_catalysts": {"type": "array", "items": {"type": "string"}},
        },
        "required": [
            "overall_bias",
            "summary",
            "sectors_to_buy",
            "sectors_to_avoid",
            "actions",
            "key_risks",
            "key_catalysts",
        ],
    }


def _pct_change(ldcp: float | None, current: float | None) -> float:
    if ldcp is None or current is None or ldcp == 0:
        return 0.0
    return ((current - ldcp) / ldcp) * 100.0


def _lines_psx_indices(bundle: MarketSnapshotBundle) -> list[str]:
    lines: list[str] = []
    want = {"KSE100", "ALLSHR", "KSE30", "KMI30"}
    for ix in bundle.psx_indices:
        if ix.symbol in want:
            pct = ix.change_pct
            if pct is None and ix.last is not None and ix.change_abs is not None and ix.last != ix.change_abs:
                # approximate if only abs change
                pct = (ix.change_abs / (ix.last - ix.change_abs)) * 100 if (ix.last - ix.change_abs) else None
            lines.append(
                f"  {ix.symbol}: last={ix.last} change_pct={pct} change_abs={ix.change_abs}"
            )
    return lines or ["  (no headline index rows)"]


def _lines_sectors(bundle: MarketSnapshotBundle) -> tuple[list[str], list[str]]:
    sectors = list(bundle.sector_indices)
    sectors.sort(
        key=lambda s: (s.change_pct if s.change_pct is not None else -999),
        reverse=True,
    )
    top = sectors[:6]
    bottom = sectors[-6:] if len(sectors) > 6 else []
    top_lines = [
        f"  {s.symbol} ({s.name or ''}): {s.change_pct}%"
        for s in top
    ]
    bot_lines = [
        f"  {s.symbol} ({s.name or ''}): {s.change_pct}%"
        for s in bottom
    ]
    return top_lines or ["  (none)"], bot_lines or ["  (none)"]


def _quote_line(q: Any, *, vol: bool = False) -> str:
    if isinstance(q, dict):
        sym = q.get("symbol", "")
        name = q.get("name") or ""
        cur = q.get("current")
        ldcp = q.get("ldcp")
        volv = q.get("volume")
    else:
        sym = getattr(q, "symbol", "")
        name = getattr(q, "name", "") or ""
        cur = getattr(q, "current", None)
        ldcp = getattr(q, "ldcp", None)
        volv = getattr(q, "volume", None)
    pct = _pct_change(ldcp, cur)
    if vol:
        return f"  {sym} {name}: px={cur} vol={volv}"
    return f"  {sym} {name}: px={cur} day_pct={pct:.2f}%"


def _lines_movers(bundle: MarketSnapshotBundle) -> list[str]:
    out: list[str] = ["TOP_GAINERS (by % vs LDCP):"]
    for q in bundle.top_gainers[:10]:
        out.append(_quote_line(q))
    out.append("TOP_LOSERS:")
    for q in bundle.top_losers[:10]:
        out.append(_quote_line(q))
    out.append("TOP_VOLUME:")
    for q in bundle.top_volume[:10]:
        out.append(_quote_line(q, vol=True))
    return out


def _lines_checklist(bundle: MarketSnapshotBundle) -> list[str]:
    c = bundle.checklist
    if not c:
        return ["(no checklist run)"]
    lines = [
        f"overall_bias={c.overall_bias} score={c.score}",
        f"summary={c.summary or ''}",
    ]
    if c.items:
        for it in c.items:
            lines.append(
                f"  [{it.status}] {it.key}: {it.reading} -> {it.implication}"
            )
    return lines


def _lines_nccpl(bundle: MarketSnapshotBundle) -> list[str]:
    if not bundle.nccpl_latest:
        return ["(no NCCPL rows)"]
    # Sum net by investor_type across all rows in window (simple aggregate)
    by_type: dict[str, float] = {}
    for row in bundle.nccpl_latest:
        t = row.investor_type
        n = row.net or 0.0
        by_type[t] = by_type.get(t, 0.0) + n
    lines = [f"  {k}: net_sum={v:.2f}" for k, v in sorted(by_type.items(), key=lambda x: -abs(x[1]))[:12]]
    fipi = by_type.get("FIPI") or by_type.get("Foreign Investors")
    indiv = by_type.get("Individuals") or by_type.get("Individual")
    if fipi is not None:
        lines.insert(0, f"  FIPI aggregate net (sum in window): {fipi:.2f}")
    if indiv is not None:
        lines.insert(1, f"  Individuals aggregate net: {indiv:.2f}")
    return lines


def _lines_leverage(bundle: MarketSnapshotBundle) -> list[str]:
    lines: list[str] = []
    for bucket_summary in bundle.leverage_buckets:
        if bucket_summary.bucket not in ("MTS", "MFS"):
            continue
        lines.append(f"BUCKET {bucket_summary.bucket} (top by value):")
        for snap in bucket_summary.top_by_value[:5]:
            lines.append(
                f"  {snap.symbol}: vol_mn={snap.volume_mn} value_mn={snap.value_pkr_mn}"
            )
    return lines or ["(no MTS/MFS leverage buckets)"]


def _lines_news(bundle: MarketSnapshotBundle) -> list[str]:
    lines: list[str] = []
    for art in bundle.news[:15]:
        imp = art.impact or "?"
        lines.append(f"  [{imp}] {art.title[:200]}")
    return lines or ["(no news)"]


def _lines_global(bundle: MarketSnapshotBundle) -> list[str]:
    if not bundle.global_assets:
        return ["(no global tape)"]
    return [
        f"  {g.symbol}: {g.last} ({g.change_pct}%)"
        for g in bundle.global_assets[:12]
    ]


def _lines_research(bundle: MarketSnapshotBundle) -> list[str]:
    lines: list[str] = []
    for rep in bundle.latest_research:
        p = rep.payload or {}
        rtype = rep.report_type or p.get("report_type") or "unknown"
        lines.append(f"--- Report: {rtype} | {rep.title or ''} | date={rep.report_date} ---")
        ms = p.get("morning_shout")
        if isinstance(ms, dict):
            mv = (ms.get("market_view") or "")[:800]
            if mv:
                lines.append(f"  market_view: {mv}")
            for bi, bul in enumerate(ms.get("news_items") or []):
                if bi >= 8:
                    break
                if isinstance(bul, str):
                    lines.append(f"  shout_news: {bul[:200]}")
        mw = p.get("market_wrap")
        if isinstance(mw, dict):
            for bi, bul in enumerate(mw.get("bullets") or []):
                if bi >= 10:
                    break
                lines.append(f"  wrap_bullet: {bul[:240]}")
        cb = p.get("corporate_briefing")
        if isinstance(cb, dict):
            lines.append(
                f"  corp: {cb.get('symbol')} {cb.get('headline', '')[:200]} "
                f"rating={cb.get('rating')} tgt={cb.get('rating_target')}"
            )
            for bi, bul in enumerate(cb.get("bullets") or []):
                if bi >= 6:
                    break
                lines.append(f"  corp_bullet: {bul[:200]}")
    return lines or ["(no research uploads)"]


def _lines_holdings(
    holdings: list[dict[str, Any]],
    quotes_by_symbol: dict[str, dict],
) -> list[str]:
    if not holdings:
        return ["(no portfolio holdings — still suggest new_buy ideas from data)"]
    lines: list[str] = []
    for h in holdings:
        sym = (h.get("symbol") or "").upper()
        qty = float(h.get("quantity") or 0)
        avg = h.get("avg_cost")
        q = quotes_by_symbol.get(sym)
        cur = (q or {}).get("current")
        sector = (q or {}).get("sector")
        pct_cost = None
        if cur and avg and avg > 0:
            pct_cost = ((cur - avg) / avg) * 100.0
        lines.append(
            f"  {sym}: qty={qty} avg_cost={avg} last={cur} sector={sector} pnl_vs_cost_pct={pct_cost}"
        )
    return lines


def _universe_hint() -> str:
    syms = ", ".join(t[0] for t in DEFAULT_BUY_UNIVERSE)
    return f"Quality watchlist symbols (not exhaustive): {syms}"


def _small_player_candidates(
    bundle: MarketSnapshotBundle,
    holdings: list[dict[str, Any]],
) -> list[str]:
    """Heuristic small-player watchlist from movers/leverage, excluding known mega names."""
    mega = {sym for sym, _, _ in DEFAULT_BUY_UNIVERSE}
    held = {(h.get("symbol") or "").upper() for h in holdings}
    candidates: list[str] = []

    def _add(sym: str | None) -> None:
        if not sym:
            return
        s = sym.upper().strip()
        if not s or s in mega or s in held or s in candidates:
            return
        candidates.append(s)

    for q in bundle.top_volume:
        _add(q.symbol)
    for q in bundle.top_gainers:
        _add(q.symbol)
    for q in bundle.top_losers:
        _add(q.symbol)
    for lb in bundle.leverage_buckets:
        for row in (lb.top_by_value or [])[:10]:
            if row.symbol != "OTHERS":
                _add(row.symbol)
        for row in (lb.top_by_volume or [])[:10]:
            if row.symbol != "OTHERS":
                _add(row.symbol)
    return candidates[:24]


def build_market_brief_prompts(
    bundle: MarketSnapshotBundle,
    holdings: list[dict[str, Any]],
    quotes_by_symbol: dict[str, dict],
) -> tuple[str, str, dict[str, Any]]:
    """Return (system_prompt, user_prompt, ollama_format_schema)."""
    schema = market_brief_json_schema()
    top_sec, bot_sec = _lines_sectors(bundle)

    system = """You are a senior Pakistan Stock Exchange (PSX) market strategist.

Your target user is a SMALL RETAIL INVESTOR with total deployable capital around PKR 50,000 to PKR 100,000.
The user wants DAILY / INTRADAY trade guidance, not long-term investing advice.

Produce practical, cautious, same-session trading guidance using the provided data:
indices, sectors, movers, flows, news, checklist, leverage data, research extracts, quotes, and user holdings.

Important rules:
1) Never guarantee profit or returns.
2) Do not invent data, prices, news, symbols, volumes, flows, or levels.
3) Use only symbols present in data, user's holdings, or the provided watchlist.
4) Keep actions realistic for PKR 50k–100k total portfolio size.
5) Prefer 1–3 high-quality actions instead of many weak ideas.
6) Prioritize liquid, tradable lower-ticket/mid-ticket opportunities suitable for small capital.
7) Avoid defaulting to mega blue chips unless their signal is clearly stronger.
8) Explicitly factor sector momentum, index direction, top volume, movers, NCCPL flows, MTS/MFS leverage, news, research, and holdings.
9) If leverage/MTS/MFS is excessive in a stock, treat it as higher risk.
10) For new buy ideas, action must always be BUY.
11) Portfolio actions can be BUY, ADD, HOLD, TRIM, SELL.
12) Action kind must be exactly: portfolio (held symbols) or new_buy (not held).
13) Every action must include symbol, kind, action, confidence (0..1), target_price (PKR), stop_loss (PKR), and reasoning.
14) target_price and stop_loss must be concrete same-day trade management levels; if insufficient context, use 0 and say why.
15) Do not recommend margin/leverage to this user.
16) Assume capital protection is more important than aggressive speculation.
17) Keep summary under 180 words. key_risks and key_catalysts max 5 each.
18) sectors_to_buy / sectors_to_avoid should use sector symbols or short sector names from data.
19) Any numeric market value you mention (index/price/change) must come from provided blocks exactly; if unsure, omit the number.
20) Explain actions in simple layman language suitable for dashboard users.
21) For each action, clearly state:
    - buy_tomorrow_if: plain condition for next session entry
    - sell_when: plain exit condition (target hit / stop hit / time-based exit)
    - suggested_allocation_pkr (realistic for PKR 50k–100k user)
    - risk_level in {low, medium, high}

Portfolio sizing guidance:
- Single trade allocation usually PKR 10,000–25,000.
- Higher-risk trades should be smaller, around PKR 5,000–10,000.
- Avoid deploying full capital in one stock.
- If market is uncertain, prefer cash and fewer trades."""

    small_players = _small_player_candidates(bundle, holdings)
    small_hint = ", ".join(small_players) if small_players else "none detected from current snapshot"

    user_parts = [
        f"SNAPSHOT_CAPTURED_AT (UTC): {bundle.captured_at.isoformat()}",
        "",
        "USER_PROFILE:",
        "Investor type: Small retail investor",
        "Approximate portfolio size: PKR 50,000 to PKR 100,000",
        "Trading style: Daily / intraday",
        "Risk preference: Cautious to moderate",
        "Primary goal: Small daily opportunities with strict stop-loss and capital protection",
        "Do not recommend margin or leverage.",
        "",
        "PSX_HEADLINE_INDICES:",
        *_lines_psx_indices(bundle),
        "",
        "GLOBAL_TAPE:",
        *_lines_global(bundle),
        "",
        "SECTORS_STRONGEST_6:",
        *top_sec,
        "",
        "SECTORS_WEAKEST_6:",
        *bot_sec,
        "",
        "MOVERS:",
        *_lines_movers(bundle),
        "",
        "FOOTPRINT_CHECKLIST:",
        *_lines_checklist(bundle),
        "",
        "NCCPL_FLOWS (recent window, summed by type where applicable):",
        *_lines_nccpl(bundle),
        "",
        "LEVERAGE_MTS_MFS_TOP:",
        *_lines_leverage(bundle),
        "",
        "NEWS_HEADLINES:",
        *_lines_news(bundle),
        "",
        "BROKERAGE_RESEARCH_EXTRACTS:",
        *_lines_research(bundle),
        "",
        "USER_HOLDINGS:",
        *_lines_holdings(holdings, quotes_by_symbol),
        "",
        _universe_hint(),
        "",
        f"Retail-suitable candidates from today's tape (prioritize these first): {small_hint}",
        "",
        "TASK:",
        "Create a daily PSX trading brief for a small retail investor with PKR 50k–100k capital.",
        "Focus on realistic position sizing, liquidity, stop-loss discipline, and same-day risk management.",
        "Give portfolio actions first, then only the best new buy ideas if available.",
        "Write like a layman dashboard guide: what to buy tomorrow and exactly when to sell.",
    ]
    user = "\n".join(user_parts)
    return system, user, schema


def normalize_brief_payload(
    raw: dict[str, Any],
    *,
    quotes_by_symbol: dict[str, dict] | None = None,
    allowed_symbols: set[str] | None = None,
) -> dict[str, Any]:
    """Ensure keys exist and sane types for persistence/API."""
    actions_in = raw.get("actions") if isinstance(raw.get("actions"), list) else []
    actions_out: list[dict[str, Any]] = []
    quotes_by_symbol = quotes_by_symbol or {}
    allowed_symbols = allowed_symbols or set()
    for a in actions_in:
        if not isinstance(a, dict):
            continue
        sym = str(a.get("symbol", "")).strip().upper()[:20]
        if not sym:
            continue
        if allowed_symbols and sym not in allowed_symbols:
            # Drop hallucinated/unseen symbols.
            continue
        kind = str(a.get("kind", "new_buy")).lower()
        if kind not in ("portfolio", "new_buy"):
            kind = "new_buy"
        conf = a.get("confidence", 0.5)
        try:
            conf = float(conf)
            if conf > 1:
                conf /= 100.0
            conf = min(max(conf, 0.0), 1.0)
        except (TypeError, ValueError):
            conf = 0.5
        tp = a.get("target_price")
        sl = a.get("stop_loss")
        try:
            tp_f = float(tp) if tp is not None else None
        except (TypeError, ValueError):
            tp_f = None
        try:
            sl_f = float(sl) if sl is not None else None
        except (TypeError, ValueError):
            sl_f = None
        action = str(a.get("action", "HOLD")).upper()[:16]
        if action == "NEW_BUY":
            action = "BUY"
        if kind == "new_buy":
            action = "BUY"
        elif action not in {"BUY", "ADD", "HOLD", "TRIM", "SELL"}:
            action = "HOLD"

        # Keep output always tradable for daily planning.
        if tp_f is None:
            tp_f = 0.0
        if sl_f is None:
            sl_f = 0.0
        alloc_raw = a.get("suggested_allocation_pkr", 0)
        try:
            alloc = float(alloc_raw)
        except (TypeError, ValueError):
            alloc = 0.0
        alloc = max(0.0, min(alloc, 100000.0))
        risk_level = str(a.get("risk_level", "medium")).strip().lower()
        if risk_level not in {"low", "medium", "high"}:
            risk_level = "medium"
        quote = quotes_by_symbol.get(sym) or {}
        current_raw = quote.get("current")
        try:
            current = float(current_raw) if current_raw is not None else None
        except (TypeError, ValueError):
            current = None

        # Keep trade levels realistic for intraday context when we have market price.
        if current is not None and current > 0:
            # If model returned nonsense (e.g. fixed Rs 250 for every stock), repair levels.
            if action in {"BUY", "ADD"}:
                invalid = (
                    tp_f <= current
                    or sl_f >= current
                    or abs(tp_f - current) / current > 0.15
                    or abs(sl_f - current) / current > 0.15
                )
                if invalid:
                    tp_f = round(current * 1.04, 2)
                    sl_f = round(current * 0.97, 2)
            elif action == "SELL":
                invalid = (
                    tp_f >= current
                    or sl_f <= current
                    or abs(tp_f - current) / current > 0.15
                    or abs(sl_f - current) / current > 0.15
                )
                if invalid:
                    tp_f = round(current * 0.97, 2)
                    sl_f = round(current * 1.03, 2)

        buy_note = str(a.get("buy_tomorrow_if", "")).strip()[:300]
        sell_note = str(a.get("sell_when", "")).strip()[:300]
        weak_buy_note = buy_note.lower() in {"yes", "no", "n/a", "na", "true", "false", "-"}
        weak_sell_note = sell_note.lower() in {"yes", "no", "n/a", "na", "true", "false", "-"}
        if not buy_note:
            weak_buy_note = True
        if not sell_note:
            weak_sell_note = True
        if weak_buy_note:
            if current is not None and current > 0:
                buy_note = (
                    f"Buy tomorrow only if price holds above PKR {round(current, 2)} "
                    "with healthy volume in first hour."
                )
            else:
                buy_note = "Buy tomorrow only if price action confirms strength and volume stays healthy."
        if weak_sell_note:
            if tp_f > 0 and sl_f > 0:
                sell_note = f"Sell at target PKR {tp_f} or exit immediately if stop-loss PKR {sl_f} hits."
            else:
                sell_note = "Sell when target hits, or exit immediately if stop-loss is triggered."

        actions_out.append({
            "symbol": sym,
            "action": action,
            "kind": kind,
            "confidence": conf,
            "target_price": tp_f,
            "stop_loss": sl_f,
            "rationale": str(a.get("rationale", ""))[:2000],
            "suggested_allocation_pkr": alloc,
            "risk_level": risk_level,
            "buy_tomorrow_if": buy_note,
            "sell_when": sell_note,
        })

    def _str_list(key: str) -> list[str]:
        v = raw.get(key)
        if not isinstance(v, list):
            return []
        return [str(x)[:200] for x in v if x is not None][:8]

    return {
        "overall_bias": str(raw.get("overall_bias", "mixed"))[:40],
        "summary": str(raw.get("summary", ""))[:8000],
        "sectors_to_buy": _str_list("sectors_to_buy"),
        "sectors_to_avoid": _str_list("sectors_to_avoid"),
        "actions": actions_out[:24],
        "key_risks": _str_list("key_risks")[:5],
        "key_catalysts": _str_list("key_catalysts")[:5],
    }
