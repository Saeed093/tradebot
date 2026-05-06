"""Portfolio analyzer — applies the 50-year-veteran rules to live holdings.

Inputs:
  - holdings: list of dicts with {symbol, quantity, avg_cost?}
  - quotes_by_symbol: dict of latest PsxQuote-as-dict keyed by symbol
  - checklist: ChecklistResult (drives bias)
Output:
  - list of recommendation dicts:
      {symbol, action, confidence, target_price, stop_loss, rationale, checklist}
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Iterable

logger = logging.getLogger(__name__)


# Sector classification (canonical -> our internal bucket)
_SECTOR_BUCKETS = {
    "OIL & GAS EXPLORATION COMPANIES": "energy_ep",
    "OIL & GAS MARKETING COMPANIES": "energy_omc",
    "REFINERY": "energy_refinery",
    "FERTILIZER": "fertilizer",
    "COMMERCIAL BANKS": "bank",
    "POWER GENERATION & DISTRIBUTION": "power",
    "TECHNOLOGY & COMMUNICATION": "tech",
    "CEMENT": "cement",
    "AUTOMOBILE ASSEMBLER": "auto",
    "AUTOMOBILE PARTS & ACCESSORIES": "auto",
    "MISCELLANEOUS": "misc",
    "FOOD & PERSONAL CARE PRODUCTS": "consumer",
}

# Quality / strategic ranking inside each bucket
_QUALITY_TIERS = {
    "energy_ep": {"OGDC": "A", "PPL": "A", "MARI": "A", "POL": "B"},
    "energy_omc": {"PSO": "B", "APL": "B", "ATTOCKPETROLEUM": "B"},
    "energy_refinery": {"ATRL": "B", "NRL": "C", "PRL": "C"},
    "fertilizer": {"FFC": "A", "EFERT": "B", "ENGRO": "A", "FATIMA": "B", "FFBL": "C"},
    "bank": {"MCB": "A", "MEBL": "A", "UBL": "A", "HBL": "B", "BAFL": "B", "BAHL": "B",
             "AKBL": "C", "AKRI": "C", "NBP": "C", "BOP": "D"},
    "power": {"HUBC": "A", "KAPCO": "B", "KEL": "C"},
    "tech": {"SYS": "A", "AVN": "B", "TRG": "C", "AIRLINK": "B"},
    "cement": {"LUCK": "A", "DGKC": "B", "MLCF": "C", "PIOC": "C"},
    "auto": {"INDU": "A", "MTL": "A", "SAZEW": "B", "GHNI": "C", "HCAR": "C"},
}


@dataclass
class Recommendation:
    symbol: str
    action: str   # BUY, ADD, HOLD, TRIM, SELL
    confidence: float
    target_price: float | None
    stop_loss: float | None
    rationale: str
    checklist: dict


def _sector_bucket(sector: str | None) -> str:
    if not sector:
        return "misc"
    upper = sector.upper().strip()
    return _SECTOR_BUCKETS.get(upper, "misc")


def _tier(symbol: str, bucket: str) -> str:
    return _QUALITY_TIERS.get(bucket, {}).get(symbol.upper(), "C")


def _stop_loss(price: float, action: str) -> float:
    if action in ("BUY", "ADD"):
        return round(price * 0.92, 2)
    if action == "HOLD":
        return round(price * 0.90, 2)
    return round(price * 0.95, 2)


def _target(price: float, tier: str, bias: str) -> float:
    multiplier = {"A": 1.20, "B": 1.15, "C": 1.10, "D": 1.05}.get(tier, 1.10)
    if bias == "risk_off":
        multiplier -= 0.05
    elif bias == "risk_on":
        multiplier += 0.05
    return round(price * multiplier, 2)


def _evaluate_position(
    sym: str,
    qty: float,
    quote: dict | None,
    bias: str,
) -> Recommendation:
    if not quote or not quote.get("current"):
        return Recommendation(
            symbol=sym, action="HOLD", confidence=0.3,
            target_price=None, stop_loss=None,
            rationale="No live quote available — confirm before any action.",
            checklist={"reason": "missing_quote"},
        )
    price = quote["current"]
    bucket = _sector_bucket(quote.get("sector"))
    tier = _tier(sym, bucket)
    value = qty * price

    notes: list[str] = []
    action = "HOLD"
    confidence = 0.6

    # Rule 1 — toy / dust positions
    if value < 600:
        notes.append("Position too small (≤Rs 600) — CDC charges destroy returns.")
        action = "SELL"
        confidence = 0.9

    # Rule 2 — bias-driven sector tilt
    if action == "HOLD":
        if bias == "risk_on":
            if bucket in {"energy_ep", "tech", "fertilizer"} and tier in {"A", "B"}:
                action = "ADD"
                confidence = 0.8
                notes.append(f"{bucket.replace('_', ' ').title()} {tier}-tier in risk-on regime — accumulate.")
            elif bucket == "bank" and tier == "A":
                action = "HOLD"
                notes.append("Quality bank — hold for dividend; rate-hike M2M is the watchpoint.")
            elif bucket == "bank" and tier in {"C", "D"}:
                action = "SELL"
                confidence = 0.75
                notes.append("Tier C/D bank — no edge in this regime, redeploy.")
            elif bucket == "auto":
                action = "TRIM"
                confidence = 0.7
                notes.append("Petrol prices high — auto demand weak. Trim.")
            elif bucket == "power":
                action = "HOLD"
                notes.append("Defensive utility — keep dividend leg.")
        elif bias == "risk_off":
            if bucket in {"energy_ep", "tech"} and tier in {"A", "B"}:
                action = "HOLD"
                notes.append("USD-revenue hedge — keep, don't add in risk-off.")
            elif bucket == "fertilizer" and tier == "A":
                action = "HOLD"
                notes.append("Cash-cow dividend yielder — defensive hold.")
            elif tier in {"C", "D"}:
                action = "SELL"
                confidence = 0.85
                notes.append("Risk-off + low-quality — exit, raise cash.")
            elif bucket in {"cement", "auto", "consumer"}:
                action = "TRIM"
                confidence = 0.7
                notes.append("Cyclical — reduce in risk-off regime.")
        else:  # mixed
            if tier == "A":
                action = "HOLD"
                notes.append(f"A-tier in {bucket.replace('_', ' ')} — hold core.")
            elif tier == "D":
                action = "SELL"
                confidence = 0.8
                notes.append("D-tier name — replace with quality.")
            elif tier == "C":
                action = "TRIM"
                confidence = 0.65
                notes.append("C-tier — trim, redeploy to leaders.")

    # Rule 3 — stocks deep below cost (heuristic — needs avg_cost in real use)
    target = _target(price, tier, bias)
    stop = _stop_loss(price, action)

    return Recommendation(
        symbol=sym,
        action=action,
        confidence=round(confidence, 2),
        target_price=target,
        stop_loss=stop,
        rationale=" ".join(notes) or "Quality position — hold and let it work.",
        checklist={
            "bucket": bucket,
            "tier": tier,
            "value_pkr": round(value, 2),
            "bias": bias,
            "current_px": price,
        },
    )


def analyze_portfolio(
    holdings: Iterable[dict],
    quotes_by_symbol: dict[str, dict],
    bias: str,
) -> list[Recommendation]:
    recs: list[Recommendation] = []
    for h in holdings:
        sym = (h.get("symbol") or "").upper()
        qty = float(h.get("quantity") or 0)
        if not sym or qty <= 0:
            continue
        # Try several keys: exact symbol, name lowercase, common aliases
        quote = (
            quotes_by_symbol.get(sym)
            or quotes_by_symbol.get(sym.replace(" ", ""))
        )
        recs.append(_evaluate_position(sym, qty, quote, bias))
    return recs


# --- Suggested new buys (universe = top quality names not in portfolio) ---

DEFAULT_BUY_UNIVERSE = [
    ("OGDC", "energy_ep", "A"),
    ("PPL", "energy_ep", "A"),
    ("MARI", "energy_ep", "A"),
    ("FFC", "fertilizer", "A"),
    ("ENGRO", "fertilizer", "A"),
    ("MCB", "bank", "A"),
    ("MEBL", "bank", "A"),
    ("UBL", "bank", "A"),
    ("HUBC", "power", "A"),
    ("SYS", "tech", "A"),
    ("LUCK", "cement", "A"),
    ("INDU", "auto", "A"),
]


def suggest_buys(
    held_symbols: Iterable[str],
    quotes_by_symbol: dict[str, dict],
    bias: str,
    limit: int = 5,
) -> list[Recommendation]:
    held = {s.upper() for s in held_symbols}
    candidates: list[Recommendation] = []
    for sym, bucket, tier in DEFAULT_BUY_UNIVERSE:
        if sym in held:
            continue
        quote = quotes_by_symbol.get(sym)
        if not quote or not quote.get("current"):
            continue
        # In risk-off, only suggest defensive USD/dividend names
        if bias == "risk_off" and bucket not in {"energy_ep", "tech", "fertilizer", "power"}:
            continue
        # In risk-on, lean energy + tech
        confidence = 0.85 if bucket in {"energy_ep", "tech"} else 0.7
        candidates.append(Recommendation(
            symbol=sym,
            action="BUY",
            confidence=confidence,
            target_price=_target(quote["current"], tier, bias),
            stop_loss=_stop_loss(quote["current"], "BUY"),
            rationale=(
                f"{bucket.replace('_', ' ').title()} {tier}-tier name; "
                f"fits {bias.replace('_', ' ')} regime."
            ),
            checklist={"bucket": bucket, "tier": tier, "current_px": quote["current"], "bias": bias},
        ))
    candidates.sort(key=lambda r: r.confidence, reverse=True)
    return candidates[:limit]
