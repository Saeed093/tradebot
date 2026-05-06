"""PSX Data Portal scraper — https://dps.psx.com.pk/

The DPS portal is the official PSX data portal and provides richer index
metadata than the legacy market-summary page: 1-year change, YTD change,
day high/low, 52-week range, and per-board market state (Open / Closed /
trades / volume / value).

The portal renders most of its data into HTML on initial load (with a
small JS overlay), so a regular HTTP fetch + BeautifulSoup parse is
enough.  This scraper degrades gracefully — if the page structure
changes, an empty result is returned and the caller falls back to the
existing PSX market-summary scraper.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime

from bs4 import BeautifulSoup

from .http import fetch_text, make_client

logger = logging.getLogger(__name__)

DPS_INDICES_URL = "https://dps.psx.com.pk/"
DPS_REFERENCE_URL = "https://dps.psx.com.pk/"


@dataclass
class DpsIndex:
    symbol: str
    last: float | None = None
    change_abs: float | None = None
    change_pct: float | None = None
    high: float | None = None
    low: float | None = None
    volume: float | None = None
    previous_close: float | None = None
    one_year_change_pct: float | None = None
    ytd_change_pct: float | None = None
    day_range_low: float | None = None
    day_range_high: float | None = None
    week52_low: float | None = None
    week52_high: float | None = None


@dataclass
class DpsBoardState:
    board: str
    state: str
    trades: int | None = None
    volume: int | None = None
    value: float | None = None


@dataclass
class DpsSnapshot:
    captured_at: datetime
    indices: list[DpsIndex] = field(default_factory=list)
    board_state: list[DpsBoardState] = field(default_factory=list)
    raw_html_size: int = 0


# ---------- Helpers --------------------------------------------------------


_NUM_RE = re.compile(r"-?[\d,]+\.?\d*")


def _to_float(text: str | None) -> float | None:
    if text is None:
        return None
    s = str(text).strip().replace(",", "").replace("\xa0", " ")
    s = s.replace("\u2212", "-").rstrip("%").strip()
    if not s or s in {"-", "--", "—"}:
        return None
    try:
        return float(s)
    except ValueError:
        m = _NUM_RE.search(s)
        if m:
            try:
                return float(m.group(0).replace(",", ""))
            except ValueError:
                return None
    return None


def _to_int(text: str | None) -> int | None:
    f = _to_float(text)
    return int(f) if f is not None else None


_KNOWN_INDEX_SYMBOLS = {
    "KSE100", "KSE100PR", "ALLSHR", "KSE30", "KMI30", "BKTI", "OGTI",
    "KMIALLSHR", "PSXDIV20", "UPP9", "NITPGI", "NBPPGI", "MZNPI",
    "JSMFI", "ACI", "JSGBKTI", "HBLTTI", "MII30",
}


def _parse_indices_from_text(text: str) -> list[DpsIndex]:
    """Fallback parser that walks the visible text (post-rendering) of
    the DPS landing page.

    The DPS markdown export has a repeating pattern:

        SYMBOL
        <last>
        <change_abs>
        (<change_pct>%)

    We collect each known index symbol followed by its 3 numeric tokens.
    """
    out: list[DpsIndex] = []
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    seen: set[str] = set()
    for i, ln in enumerate(lines):
        if ln in _KNOWN_INDEX_SYMBOLS and ln not in seen and i + 3 < len(lines):
            last = _to_float(lines[i + 1])
            ch = _to_float(lines[i + 2])
            pct_match = re.search(r"-?[\d.]+", lines[i + 3])
            pct = _to_float(pct_match.group(0)) if pct_match else None
            if last is not None:
                out.append(DpsIndex(symbol=ln, last=last, change_abs=ch, change_pct=pct))
                seen.add(ln)
    return out


# ---------- Public API ----------------------------------------------------


async def fetch_dps_snapshot() -> DpsSnapshot:
    """Fetch and parse the DPS data portal landing page.

    Best-effort — returns an empty snapshot if the page can't be fetched
    or its structure has changed.
    """
    try:
        async with make_client() as client:
            html = await fetch_text(client, DPS_INDICES_URL)
    except Exception as exc:  # noqa: BLE001
        logger.warning("DPS portal fetch failed: %s", exc)
        return DpsSnapshot(captured_at=datetime.utcnow())

    snap = DpsSnapshot(captured_at=datetime.utcnow(), raw_html_size=len(html))
    if not html:
        return snap

    soup = BeautifulSoup(html, "lxml")
    visible_text = soup.get_text("\n", strip=True)

    # Indices — text-based parser is robust against re-styling
    snap.indices = _parse_indices_from_text(visible_text)

    # Board state — look for "Trades 404,344 Volume 696,704,307 Value 34,913,433,073.16"
    for m in re.finditer(
        r"(Regular|Bills & Bonds|DELIVERABLE FUTURES|Cash Settled Futures|Odd Lot|Square Up|Stock Index Futures|Negotiable Deal|Margin Trading System)"
        r"State(\w+)Trades([\d,]+)Volume([\d,]+)Value([\d,.]+)",
        visible_text,
        re.IGNORECASE,
    ):
        snap.board_state.append(DpsBoardState(
            board=m.group(1),
            state=m.group(2),
            trades=_to_int(m.group(3)),
            volume=_to_int(m.group(4)),
            value=_to_float(m.group(5)),
        ))

    return snap


def index_to_market_snapshot_dict(ix: DpsIndex) -> dict:
    """Convert a `DpsIndex` to a dict ready to be stored as a `MarketSnapshot`."""
    return {
        "symbol": ix.symbol,
        "last": ix.last,
        "change_abs": ix.change_abs,
        "change_pct": ix.change_pct,
        "extra": {
            "high": ix.high,
            "low": ix.low,
            "volume": ix.volume,
            "previous_close": ix.previous_close,
            "one_year_change_pct": ix.one_year_change_pct,
            "ytd_change_pct": ix.ytd_change_pct,
            "day_range_low": ix.day_range_low,
            "day_range_high": ix.day_range_high,
            "week52_low": ix.week52_low,
            "week52_high": ix.week52_high,
        },
    }
