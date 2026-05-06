"""Footprint engine — runs the 8-point pre-trade checklist over current data.

Inputs: dictionaries / lists of recent snapshots from PSX, global feeds,
NCCPL, plus optional leverage positioning (from KTrade Leverage Report).
Output: ChecklistResult with per-item status (green/amber/red), readings,
and an overall bias score.

Reference data sources used by this checklist:
  * PSX market summary — https://www.psx.com.pk/market-summary/
  * PSX Data Portal     — https://dps.psx.com.pk/
  * NCCPL flows         — https://www.nccpl.com.pk/market-information
  * Yahoo Finance / CoinGecko (global benchmarks)
  * KTrade Leverage Report (PDF) — uploaded via /api/market/research/upload
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from typing import Iterable

logger = logging.getLogger(__name__)


# Public manifest of reference data portals — exposed by the API so the
# frontend can render them as clickable footnotes on the checklist card.
# Grouped by category for the UI.
REFERENCE_LINKS = [
    # --- Pakistan equities & flows ---
    {"label": "PSX Market Summary", "url": "https://www.psx.com.pk/market-summary/", "category": "psx"},
    {"label": "PSX Data Portal", "url": "https://dps.psx.com.pk/", "category": "psx"},
    {"label": "NCCPL Market Information", "url": "https://www.nccpl.com.pk/market-information", "category": "psx"},

    # --- Pakistan business news ---
    {"label": "Business Recorder", "url": "https://www.brecorder.com/", "category": "news"},
    {"label": "The News (Business)", "url": "https://www.thenews.pk/update/business", "category": "news"},
    {"label": "Dawn Business", "url": "https://www.dawn.com/business", "category": "news"},
    {"label": "Tribune", "url": "https://tribune.com.pk/", "category": "news"},
    {"label": "ProPakistani Business", "url": "https://propakistani.pk/category/business/", "category": "news"},

    # --- Global market data ---
    {"label": "Yahoo Finance", "url": "https://finance.yahoo.com/", "category": "global"},
    {"label": "CoinMarketCap", "url": "https://coinmarketcap.com/", "category": "global"},

    # --- Gold-specific data sources ---
    {"label": "TradingEconomics — Gold", "url": "https://tradingeconomics.com/commodity/gold", "category": "gold"},
    {"label": "GoldPrice.org (Live)", "url": "https://goldprice.org/", "category": "gold"},
    {"label": "Investing.com — Gold Historical", "url": "https://www.investing.com/commodities/gold-historical-data", "category": "gold"},
    {"label": "World Gold Council — Goldhub Data", "url": "https://www.gold.org/goldhub/data", "category": "gold"},
    {"label": "Bloomberg — XAU/USD Spot", "url": "https://www.bloomberg.com/quote/XAU:CUR", "category": "gold"},
    {"label": "FXStreet — Gold", "url": "https://www.fxstreet.com/markets/commodities/metals/gold", "category": "gold"},
    {"label": "BullionVault — Live Spot Chart", "url": "https://www.bullionvault.com/gold-price-chart.do", "category": "gold"},
    {"label": "USGS — Gold Statistics", "url": "https://www.usgs.gov/centers/national-minerals-information-center/gold-statistics-and-information", "category": "gold"},
    {"label": "Macrotrends — Gold 100Y", "url": "https://www.macrotrends.net/1333/historical-gold-prices-100-year-chart", "category": "gold"},
]


@dataclass
class ChecklistItem:
    key: str
    question: str
    status: str   # "green" | "amber" | "red"
    reading: str
    implication: str

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class ChecklistResult:
    score: int             # number of greens (0..7)
    overall_bias: str      # "risk_on" | "risk_off" | "mixed"
    items: list[ChecklistItem] = field(default_factory=list)
    summary: str = ""


# --- Helpers ---------------------------------------------------------------

def _safe(d: dict | None, *keys, default=None):
    cur = d
    for k in keys:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(k)
    return cur if cur is not None else default


def _sign(x: float | None) -> int:
    if x is None:
        return 0
    if x > 0:
        return 1
    if x < 0:
        return -1
    return 0


# --- The 7 checks ----------------------------------------------------------

def _check_dollar(global_by_symbol: dict[str, dict]) -> ChecklistItem:
    dxy = global_by_symbol.get("DXY") or {}
    pkr = global_by_symbol.get("USDPKR") or {}
    dxy_pct = dxy.get("change_pct")
    pkr_last = pkr.get("last")

    parts = []
    if dxy.get("last") is not None:
        parts.append(f"DXY {dxy['last']:.2f} ({dxy_pct or 0:+.2f}%)")
    if pkr_last is not None:
        parts.append(f"USD/PKR {pkr_last:.2f}")

    reading = "; ".join(parts) or "no data"

    if pkr_last and pkr_last > 290:
        return ChecklistItem(
            key="dollar", question="Where is the dollar?",
            status="red", reading=reading,
            implication="PKR cracking — favour USD-revenue stocks (SYS, OGDC, MARI). Avoid heavy importers.",
        )
    if dxy_pct is not None and dxy_pct > 0.5:
        return ChecklistItem(
            key="dollar", question="Where is the dollar?",
            status="amber", reading=reading,
            implication="Strong DXY day — gold/EM stocks face headwind.",
        )
    return ChecklistItem(
        key="dollar", question="Where is the dollar?",
        status="green", reading=reading,
        implication="Dollar stable — risk assets can breathe.",
    )


def _check_oil(global_by_symbol: dict[str, dict]) -> ChecklistItem:
    brent = global_by_symbol.get("BRENT") or {}
    wti = global_by_symbol.get("WTI") or {}
    last_brent = brent.get("last")
    spread = (last_brent - wti.get("last")) if (last_brent and wti.get("last")) else None

    parts = []
    if last_brent is not None:
        parts.append(f"Brent ${last_brent:.2f} ({brent.get('change_pct', 0) or 0:+.2f}%)")
    if wti.get("last") is not None:
        parts.append(f"WTI ${wti['last']:.2f}")
    if spread is not None:
        parts.append(f"B-W spread ${spread:.2f}")
    reading = "; ".join(parts) or "no data"

    if last_brent is None:
        return ChecklistItem(
            key="oil", question="What is the oil tape saying?",
            status="amber", reading=reading,
            implication="No live oil data — verify before energy trades.",
        )
    if last_brent >= 100:
        return ChecklistItem(
            key="oil", question="What is the oil tape saying?",
            status="green", reading=reading,
            implication="Brent above $100 — bullish for E&P (OGDC/PPL/MARI). Tax on PKR macro.",
        )
    if last_brent < 70:
        return ChecklistItem(
            key="oil", question="What is the oil tape saying?",
            status="red", reading=reading,
            implication="Brent under $70 — E&P earnings hit; macro relief but stock pressure.",
        )
    return ChecklistItem(
        key="oil", question="What is the oil tape saying?",
        status="amber", reading=reading,
        implication="Oil in mid-range — neutral for E&P; watch the trend.",
    )


def _check_gold(global_by_symbol: dict[str, dict]) -> ChecklistItem:
    g = global_by_symbol.get("GOLD") or {}
    last = g.get("last")
    pct = g.get("change_pct")
    reading = (
        f"Gold ${last:,.2f}/oz ({pct or 0:+.2f}% today)"
        if last is not None else "no data"
    )
    if last is None:
        return ChecklistItem(
            key="gold", question="Are central banks still bidding gold?",
            status="amber", reading=reading,
            implication="Verify via Shanghai premium and CB purchase data.",
        )
    if last >= 3000:
        return ChecklistItem(
            key="gold", question="Are central banks still bidding gold?",
            status="green", reading=reading,
            implication="Structural bull intact — gold ETF leg justified.",
        )
    if last >= 2200:
        return ChecklistItem(
            key="gold", question="Are central banks still bidding gold?",
            status="green", reading=reading,
            implication="Above breakout shelf — keep some safe-haven exposure.",
        )
    return ChecklistItem(
        key="gold", question="Are central banks still bidding gold?",
        status="amber", reading=reading,
        implication="Below structural support — wait for confirmation.",
    )


def _check_btc(global_by_symbol: dict[str, dict]) -> ChecklistItem:
    btc = global_by_symbol.get("BTC") or {}
    last = btc.get("last")
    pct = btc.get("change_pct")
    reading = (
        f"BTC ${last:,.0f} ({pct or 0:+.2f}% 24h)"
        if last is not None else "no data"
    )
    if last is None:
        return ChecklistItem(
            key="btc", question="Bitcoin / liquidity pulse?",
            status="amber", reading=reading,
            implication="Verify ETF flows and stablecoin supply.",
        )
    if last >= 80000:
        return ChecklistItem(
            key="btc", question="Bitcoin / liquidity pulse?",
            status="green", reading=reading,
            implication="Liquidity OK — risk assets supported.",
        )
    if last < 60000:
        return ChecklistItem(
            key="btc", question="Bitcoin / liquidity pulse?",
            status="red", reading=reading,
            implication="BTC weak — global liquidity stress; avoid cyclical adds.",
        )
    return ChecklistItem(
        key="btc", question="Bitcoin / liquidity pulse?",
        status="amber", reading=reading,
        implication="BTC chop — neutral signal.",
    )


def _check_kse_trend(psx_indices: dict[str, dict]) -> ChecklistItem:
    kse = psx_indices.get("KSE100") or {}
    last = kse.get("last")
    pct = kse.get("change_pct")
    reading = (
        f"KSE-100 {last:,.2f} ({pct or 0:+.2f}%)" if last is not None else "no data"
    )
    if last is None:
        return ChecklistItem(
            key="kse_trend", question="Is the KSE-100 trend intact?",
            status="amber", reading=reading,
            implication="Need historical close to confirm 50/200-DMA position.",
        )
    if pct is None:
        status = "amber"
    elif pct >= 0.5:
        status = "green"
    elif pct > -0.5:
        status = "amber"
    else:
        status = "red"
    impl = {
        "green": "Index trending — buy quality dips, don't fight.",
        "amber": "Range — pick stocks not the index.",
        "red": "Distribution — reduce risk, raise cash.",
    }[status]
    return ChecklistItem(
        key="kse_trend", question="Is the KSE-100 trend intact?",
        status=status, reading=reading, implication=impl,
    )


def _check_breadth(top_gainers: int, top_losers: int) -> ChecklistItem:
    total = top_gainers + top_losers
    if total == 0:
        return ChecklistItem(
            key="breadth", question="Is breadth confirming the move?",
            status="amber", reading="no advancers/decliners data",
            implication="Verify on PSX market summary.",
        )
    ratio = top_gainers / total
    reading = f"{top_gainers} adv vs {top_losers} dec ({ratio:.0%} bullish)"
    if ratio >= 0.6:
        return ChecklistItem(
            key="breadth", question="Is breadth confirming the move?",
            status="green", reading=reading,
            implication="Healthy participation — trend supported.",
        )
    if ratio <= 0.4:
        return ChecklistItem(
            key="breadth", question="Is breadth confirming the move?",
            status="red", reading=reading,
            implication="Weak breadth — beware of fake bounces.",
        )
    return ChecklistItem(
        key="breadth", question="Is breadth confirming the move?",
        status="amber", reading=reading,
        implication="Mixed breadth — stock-pickers' tape.",
    )


def _check_foreign_flow(nccpl_rows: list[dict]) -> ChecklistItem:
    fipi_rows = [r for r in nccpl_rows if "FIPI" in (r.get("investor_type") or "")]
    if not fipi_rows:
        return ChecklistItem(
            key="foreign_flow", question="What's foreign flow doing?",
            status="amber", reading="no NCCPL data",
            implication="Pull NCCPL FIPI before adding risk.",
        )
    # Use the most-recent date's totals
    latest_date = max((r["flow_date"] for r in fipi_rows if r.get("flow_date")), default=None)
    if latest_date is None:
        net = sum((r.get("net") or 0) for r in fipi_rows)
    else:
        net = sum((r.get("net") or 0) for r in fipi_rows if r.get("flow_date") == latest_date)
    reading = f"FIPI net {net:+,.1f}M PKR" + (f" on {latest_date.date()}" if latest_date else "")
    if net > 200:
        return ChecklistItem(
            key="foreign_flow", question="What's foreign flow doing?",
            status="green", reading=reading,
            implication="Foreigners are buyers — leg up confirmed.",
        )
    if net < -200:
        return ChecklistItem(
            key="foreign_flow", question="What's foreign flow doing?",
            status="red", reading=reading,
            implication="Foreigners selling — get defensive, raise cash.",
        )
    return ChecklistItem(
        key="foreign_flow", question="What's foreign flow doing?",
        status="amber", reading=reading,
        implication="Foreign flow flat — domestic-driven tape.",
    )


def _check_leverage(leverage_summary: dict | None) -> ChecklistItem:
    """8th check — system-wide leverage / positioning.

    Inputs come from the KTrade Leverage Report PDF (uploaded by the user).
    Heuristics:
      * Total system leverage <= 60 bn  → green (room for institutions to lean in)
      * 60–100 bn                        → amber (normal)
      * 100–130 bn                       → amber-warning (froth building)
      * >= 130 bn                        → red (margin-call risk; squeeze imminent)
      * If top-by-value names are dominated by penny / low-quality stocks
        (KEL, BOP, NBP, CNERGY, WTL, TPLRF1, PAEL, TPLP) → amber regardless.
    """
    if not leverage_summary:
        return ChecklistItem(
            key="leverage", question="What's the leverage / positioning footprint?",
            status="amber", reading="no leverage report ingested",
            implication="Upload the latest KTrade Leverage Report (/api/market/research/upload) for an honest read.",
        )

    total_bn = leverage_summary.get("total_leverage_pkr_bn")
    cytd_high = leverage_summary.get("cytd_high_pkr_bn")
    cytd_low = leverage_summary.get("cytd_low_pkr_bn")
    top_value = leverage_summary.get("top_by_value_total") or []

    risky_names = {"KEL", "BOP", "NBP", "CNERGY", "WTL", "TPLRF1", "TPLP", "PAEL", "PACE", "FLYNG"}
    risky_top = sum(1 for r in top_value[:5] if r.get("symbol") in risky_names)

    parts = []
    if total_bn is not None:
        parts.append(f"Total leverage Rs {total_bn:.1f} bn")
    if cytd_high:
        parts.append(f"CYTD high Rs {cytd_high:.1f} bn")
    if cytd_low:
        parts.append(f"CYTD low Rs {cytd_low:.1f} bn")
    if top_value:
        parts.append("Top by value: " + ", ".join(r.get("symbol", "?") for r in top_value[:5]))
    reading = "; ".join(parts) or "leverage report ingested but empty"

    if total_bn is None:
        return ChecklistItem(
            key="leverage", question="What's the leverage / positioning footprint?",
            status="amber", reading=reading,
            implication="Leverage report parsed but Total bucket empty — re-upload to verify.",
        )

    if total_bn >= 130:
        return ChecklistItem(
            key="leverage", question="What's the leverage / positioning footprint?",
            status="red", reading=reading,
            implication="System leverage near CYTD highs — margin shake-out risk in NBP/BOP/PSO. Trim leveraged names.",
        )
    if total_bn >= 100:
        if risky_top >= 3:
            return ChecklistItem(
                key="leverage", question="What's the leverage / positioning footprint?",
                status="amber", reading=reading,
                implication="Heavy leverage on low-quality names — froth signal. Avoid retail-driven stocks.",
            )
        return ChecklistItem(
            key="leverage", question="What's the leverage / positioning footprint?",
            status="amber", reading=reading,
            implication="Leverage elevated — keep position sizes small and stops tight.",
        )
    if total_bn <= 60:
        return ChecklistItem(
            key="leverage", question="What's the leverage / positioning footprint?",
            status="green", reading=reading,
            implication="Light positioning — room for an institutional bid. Quality names can be added on dips.",
        )
    return ChecklistItem(
        key="leverage", question="What's the leverage / positioning footprint?",
        status="amber" if risky_top >= 3 else "green",
        reading=reading,
        implication=("Leverage in mid-zone but concentrated on penny names — be selective."
                     if risky_top >= 3
                     else "Healthy leverage — institutions are positioning constructively."),
    )


# --- Public entrypoint -----------------------------------------------------

def evaluate(
    global_by_symbol: dict[str, dict],
    psx_indices: dict[str, dict],
    advancers: int,
    decliners: int,
    nccpl_rows: list[dict],
    leverage_summary: dict | None = None,
) -> ChecklistResult:
    items = [
        _check_dollar(global_by_symbol),
        _check_oil(global_by_symbol),
        _check_gold(global_by_symbol),
        _check_btc(global_by_symbol),
        _check_kse_trend(psx_indices),
        _check_breadth(advancers, decliners),
        _check_foreign_flow(nccpl_rows),
        _check_leverage(leverage_summary),
    ]
    score = sum(1 for it in items if it.status == "green")
    reds = sum(1 for it in items if it.status == "red")
    if score >= 5:
        bias = "risk_on"
    elif reds >= 3:
        bias = "risk_off"
    else:
        bias = "mixed"

    summary_lines = [
        f"Score: {score}/8 green, {reds}/8 red — bias **{bias.replace('_', ' ').upper()}**.",
    ]
    if bias == "risk_on":
        summary_lines.append("Trend tradeable. Stay invested in quality. Tight stops, no leverage.")
    elif bias == "risk_off":
        summary_lines.append("Defensive posture. Raise cash, hold gold + USD-revenue names. No fresh longs.")
    else:
        summary_lines.append("Stock-pickers' tape. Trim weak names, hold strongest sector leaders.")

    return ChecklistResult(
        score=score,
        overall_bias=bias,
        items=items,
        summary=" ".join(summary_lines),
    )
