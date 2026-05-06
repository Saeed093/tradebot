"""PDF brokerage report parsers (Morning Shout + Leverage Report).

Uses PyMuPDF (fitz) for text extraction because some research reports use
rotated headers / vertical text that pdfplumber gets wrong.

The two report families currently supported:

  * Morning Shout (KASB Securities) — daily research note: KSE-100 metrics,
    sector winners/laggards, top stock movers, news headlines, international
    markets, commodities, FX, and interest rates.

  * Leverage Report (KTrade) — daily total system leverage trend plus
    top-leveraged stocks across MTS / MFS / DFC products (volume + value).

PDFs without a recognised fingerprint return a generic ParsedReport with
just the raw text so the caller can still archive them.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from io import BytesIO
from pathlib import Path

import fitz  # PyMuPDF

logger = logging.getLogger(__name__)


# ---------- Dataclasses ---------------------------------------------------


@dataclass
class StockRow:
    symbol: str
    value: float | None = None
    label: str = ""

    def as_dict(self) -> dict:
        return {"symbol": self.symbol, "value": self.value, "label": self.label}


@dataclass
class SectorMove:
    sector: str
    last_pct: float | None = None
    mtd_pct: float | None = None
    cytd_pct: float | None = None
    index_level: float | None = None

    def as_dict(self) -> dict:
        return {
            "sector": self.sector,
            "last_pct": self.last_pct,
            "mtd_pct": self.mtd_pct,
            "cytd_pct": self.cytd_pct,
            "index_level": self.index_level,
        }


@dataclass
class CompanyMove:
    name: str
    symbol: str | None = None
    last_close: float | None = None
    change_pct: float | None = None
    volume_mn: float | None = None
    value_pkr_mn: float | None = None

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "symbol": self.symbol,
            "last_close": self.last_close,
            "change_pct": self.change_pct,
            "volume_mn": self.volume_mn,
            "value_pkr_mn": self.value_pkr_mn,
        }


@dataclass
class CommodityRow:
    name: str
    last: float | None = None
    last_pct: float | None = None
    mtd_pct: float | None = None
    cytd_pct: float | None = None

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "last": self.last,
            "last_pct": self.last_pct,
            "mtd_pct": self.mtd_pct,
            "cytd_pct": self.cytd_pct,
        }


@dataclass
class MorningShoutData:
    report_date: datetime | None = None
    kse100: dict = field(default_factory=dict)
    top_sectors: list[SectorMove] = field(default_factory=list)
    bottom_sectors: list[SectorMove] = field(default_factory=list)
    top_gainers: list[CompanyMove] = field(default_factory=list)
    top_losers: list[CompanyMove] = field(default_factory=list)
    volume_leaders: list[CompanyMove] = field(default_factory=list)
    value_leaders: list[CompanyMove] = field(default_factory=list)
    intl_markets: list[CommodityRow] = field(default_factory=list)
    regional_markets: list[CommodityRow] = field(default_factory=list)
    commodities: list[CommodityRow] = field(default_factory=list)
    currencies: list[CommodityRow] = field(default_factory=list)
    interest_rates: list[CommodityRow] = field(default_factory=list)
    news_items: list[dict] = field(default_factory=list)
    market_view: str = ""

    def as_dict(self) -> dict:
        return {
            "report_date": self.report_date.isoformat() if self.report_date else None,
            "kse100": self.kse100,
            "top_sectors": [s.as_dict() for s in self.top_sectors],
            "bottom_sectors": [s.as_dict() for s in self.bottom_sectors],
            "top_gainers": [c.as_dict() for c in self.top_gainers],
            "top_losers": [c.as_dict() for c in self.top_losers],
            "volume_leaders": [c.as_dict() for c in self.volume_leaders],
            "value_leaders": [c.as_dict() for c in self.value_leaders],
            "intl_markets": [c.as_dict() for c in self.intl_markets],
            "regional_markets": [c.as_dict() for c in self.regional_markets],
            "commodities": [c.as_dict() for c in self.commodities],
            "currencies": [c.as_dict() for c in self.currencies],
            "interest_rates": [c.as_dict() for c in self.interest_rates],
            "news_items": self.news_items,
            "market_view": self.market_view,
        }


@dataclass
class LeverageBucket:
    bucket: str  # "TOTAL" | "MTS" | "MFS" | "DFC"
    by_volume: list[StockRow] = field(default_factory=list)
    by_value: list[StockRow] = field(default_factory=list)
    total_volume_mn: float | None = None
    total_value_mn: float | None = None

    def as_dict(self) -> dict:
        return {
            "bucket": self.bucket,
            "by_volume": [s.as_dict() for s in self.by_volume],
            "by_value": [s.as_dict() for s in self.by_value],
            "total_volume_mn": self.total_volume_mn,
            "total_value_mn": self.total_value_mn,
        }


@dataclass
class LeverageReportData:
    report_date: datetime | None = None
    total_leverage_pkr_bn: float | None = None
    cytd_high_pkr_bn: float | None = None
    cytd_low_pkr_bn: float | None = None
    buckets: list[LeverageBucket] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "report_date": self.report_date.isoformat() if self.report_date else None,
            "total_leverage_pkr_bn": self.total_leverage_pkr_bn,
            "cytd_high_pkr_bn": self.cytd_high_pkr_bn,
            "cytd_low_pkr_bn": self.cytd_low_pkr_bn,
            "buckets": [b.as_dict() for b in self.buckets],
        }


@dataclass
class IndexClose:
    """One row of the Market Wrap PSX-indices table."""

    name: str
    close: float | None = None
    change_abs: float | None = None
    change_pct: float | None = None
    high: float | None = None
    low: float | None = None
    volume_mn: float | None = None
    value_pkr_mn: float | None = None

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "close": self.close,
            "change_abs": self.change_abs,
            "change_pct": self.change_pct,
            "high": self.high,
            "low": self.low,
            "volume_mn": self.volume_mn,
            "value_pkr_mn": self.value_pkr_mn,
        }


@dataclass
class IndexPointMover:
    """A stock that moved the index by N points (Market Wrap Tables 2 / 3)."""

    name: str
    price: float | None = None
    index_points: float | None = None
    change_abs: float | None = None
    change_pct: float | None = None

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "price": self.price,
            "index_points": self.index_points,
            "change_abs": self.change_abs,
            "change_pct": self.change_pct,
        }


@dataclass
class TopTradedRow:
    """Top traded stocks (Market Wrap Table 4)."""

    name: str
    price: float | None = None
    volume_mn: float | None = None
    change_abs: float | None = None
    change_pct: float | None = None

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "price": self.price,
            "volume_mn": self.volume_mn,
            "change_abs": self.change_abs,
            "change_pct": self.change_pct,
        }


@dataclass
class MarketWrapData:
    """Daily post-close summary from the KTrade Market Wrap PDF."""

    report_date: datetime | None = None
    bullets: list[str] = field(default_factory=list)
    indices: list[IndexClose] = field(default_factory=list)
    top_index_gainers: list[IndexPointMover] = field(default_factory=list)
    top_index_losers: list[IndexPointMover] = field(default_factory=list)
    top_traded: list[TopTradedRow] = field(default_factory=list)
    sector_index_points: list[dict] = field(default_factory=list)  # [{sector, points}]
    sector_traded_volume: list[dict] = field(default_factory=list)  # [{sector, volume_mn}]

    def as_dict(self) -> dict:
        return {
            "report_date": self.report_date.isoformat() if self.report_date else None,
            "bullets": self.bullets,
            "indices": [i.as_dict() for i in self.indices],
            "top_index_gainers": [m.as_dict() for m in self.top_index_gainers],
            "top_index_losers": [m.as_dict() for m in self.top_index_losers],
            "top_traded": [t.as_dict() for t in self.top_traded],
            "sector_index_points": self.sector_index_points,
            "sector_traded_volume": self.sector_traded_volume,
        }


@dataclass
class CorporateBriefingData:
    """Single-stock corporate briefing / earnings note (e.g. MEBL 1QCY26)."""

    report_date: datetime | None = None
    symbol: str | None = None
    company_name: str | None = None
    period: str | None = None  # e.g. "1QCY26"
    rating: str | None = None  # BUY / NEUTRAL / SELL / OUTPERFORM / etc.
    rating_target: str | None = None  # e.g. "P/B 3.2x"
    headline: str = ""
    summary: str = ""
    bullets: list[str] = field(default_factory=list)
    key_metrics: dict = field(default_factory=dict)  # eps, earnings_pkr_mn, dividend, etc.
    analyst: str | None = None

    def as_dict(self) -> dict:
        return {
            "report_date": self.report_date.isoformat() if self.report_date else None,
            "symbol": self.symbol,
            "company_name": self.company_name,
            "period": self.period,
            "rating": self.rating,
            "rating_target": self.rating_target,
            "headline": self.headline,
            "summary": self.summary,
            "bullets": self.bullets,
            "key_metrics": self.key_metrics,
            "analyst": self.analyst,
        }


@dataclass
class ParsedReport:
    report_type: str
    title: str
    report_date: datetime | None
    raw_text: str
    morning_shout: MorningShoutData | None = None
    leverage_report: LeverageReportData | None = None
    market_wrap: MarketWrapData | None = None
    corporate_briefing: CorporateBriefingData | None = None

    def to_payload(self) -> dict:
        return {
            "report_type": self.report_type,
            "title": self.title,
            "report_date": self.report_date.isoformat() if self.report_date else None,
            "morning_shout": self.morning_shout.as_dict() if self.morning_shout else None,
            "leverage_report": self.leverage_report.as_dict() if self.leverage_report else None,
            "market_wrap": self.market_wrap.as_dict() if self.market_wrap else None,
            "corporate_briefing": self.corporate_briefing.as_dict() if self.corporate_briefing else None,
        }


# ---------- Number / date helpers -----------------------------------------


_NUM = re.compile(r"-?\d[\d,]*\.?\d*")
_PCT = re.compile(r"(-?\d+(?:\.\d+)?)\s*%")


def _to_float(text: str | None) -> float | None:
    if text is None:
        return None
    s = str(text).strip().replace(",", "").replace("\xa0", " ")
    s = s.replace("\u2212", "-").rstrip("%")
    if not s or s in {"-", "--", "—"}:
        return None
    try:
        return float(s)
    except ValueError:
        m = _NUM.search(s)
        if m:
            try:
                return float(m.group(0).replace(",", ""))
            except ValueError:
                return None
    return None


def _to_pct(text: str | None) -> float | None:
    if text is None:
        return None
    m = _PCT.search(str(text))
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            return None
    return _to_float(text)


_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "june": 6, "july": 7,
    "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}


def _parse_date(text: str) -> datetime | None:
    text = text.strip()
    patterns = [
        re.compile(r"(\d{1,2})[-\s]([A-Za-z]+)[-\s,]?\s*(\d{2,4})"),
        re.compile(r"([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})"),
    ]
    for pat in patterns:
        m = pat.search(text)
        if not m:
            continue
        groups = m.groups()
        try:
            if groups[0].isdigit():
                day, month_name, year = groups
            else:
                month_name, day, year = groups
            month = _MONTHS.get(month_name.lower())
            if not month:
                continue
            year_int = int(year)
            if year_int < 100:
                year_int += 2000
            return datetime(year_int, month, int(day))
        except (ValueError, KeyError):
            continue
    return None


# ---------- Fingerprint ----------------------------------------------------


def detect_report_type(first_pages_text: str) -> str:
    text = (first_pages_text or "").lower()
    # Order matters — check most specific patterns first.
    if "corporate briefing" in text or re.search(r"\b\d{1}qcy\d{2}\b", text):
        return "corporate_briefing"
    if "market wrap" in text or "wrapping up" in text:
        return "market_wrap"
    if "morning shout" in text or "kse100 performance" in text:
        return "morning_shout"
    if "leverage report" in text:
        return "leverage_report"
    if "leverage" in text and ("mts" in text or "mfs" in text or "dfc" in text):
        return "leverage_report"
    return "unknown"


# ---------- pymupdf text extraction ---------------------------------------


def _extract_text_per_page(source: str | bytes | Path) -> list[str]:
    if isinstance(source, bytes):
        doc = fitz.open(stream=source, filetype="pdf")
    else:
        doc = fitz.open(str(source))
    pages: list[str] = []
    try:
        for page in doc:
            pages.append(page.get_text() or "")
    finally:
        doc.close()
    return pages


def _clean_lines(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


# ---------- Morning Shout parsing ------------------------------------------


_KSE_LABELS = {
    "Index Level": ("index_level", "index_last_pct", "index_mtd_pct", "index_cytd_pct"),
    "Volume (mn)": ("volume_mn", "volume_last_pct", "volume_mtd_pct", "volume_cytd_pct"),
    "Value (PKR bn)": ("value_pkr_bn", "value_last_pct", "value_mtd_pct", "value_cytd_pct"),
    "Market Cap (PKR tn)": ("market_cap_pkr_tn", "market_cap_last_pct", "market_cap_mtd_pct", "market_cap_cytd_pct"),
}


_HEADER_KEYWORDS = {
    "last close", "%∆", "mtd %∆", "cytd %∆", "index", "vol (mn)",
    "val (pkr mn)", "interest rates (%)", "currency (per usd)",
}


def _is_header_line(s: str) -> bool:
    low = s.lower().strip()
    return low in _HEADER_KEYWORDS or low in {"index", "%∆", "mtd %∆", "cytd %∆"}


# Known instrument labels for the multi-column second page of Morning Shout.
# We can't rely on positional anchors there because pymupdf interleaves left
# and right column rows; instead we look up by exact name.
_INTL_NAMES = {
    "MSCI (World)", "MSCI (EM)", "Malasiya (FTSE KLCI)", "Malaysia (FTSE KLCI)",
    "US (S&P500)", "UK (FTSE 100)", "EURO (STOXX 600)", "Germany (DAX)",
    "Japan (NIKKEI 225)", "China (SHCOMP)", "Hang Seng",
}
_REGIONAL_NAMES = {
    "Sri Lanka (CSEALL)", "Veitnam (VNINDEX)", "Vietnam (VNINDEX)", "Bangladesh (DSEX)",
    "Singapore (SGX)", "Turkey (XU100)", "Saudi (TASI)", "Thailand (SET)",
    "Indonesia (JCI)", "India (BSE)", "Pakistan (KSE100)",
}
_COMMODITY_NAMES = {
    "Arab Light (USD/bbl)", "Brent (USD/bbl)", "WTI (USD/bbl)",
    "Naphtha (USD/ton)", "Natural Gas (USD/mmbtu)", "Gold (USD/oz)",
    "Silver (USD/oz)", "Ethylene (USD/ton)", "Urea (USD/ton)",
    "Sugar (USD/ton)", "Wheat (USD/ton)", "Cotton (USD/lb)",
    "Aluminum (USD/ton)", "Copper (USD/ton)", "Coal (USD/ton)",
}
_FX_NAMES = {"PKR", "GBP", "EUR", "JPY", "INR", "AED", "CNY"}
_RATE_NAMES = {
    "KIBOR 3M", "KIBOR 6M", "KIBOR 12M",
    "PKRV 3Y", "PKRV 5Y", "PKRV 10Y", "PKRV 1Y",
}


def _read_table_block(
    lines: list[str],
    start_idx: int,
    n_cols: int,
    max_rows: int,
    stop_anchors: tuple[str, ...] = (),
) -> tuple[list[list[str]], int]:
    """Walk forward from `start_idx` and group cells in chunks of `n_cols`.

    Skips header-like lines (Index, %∆, MTD %∆, CYTD %∆, Last Close, …).
    Stops when it hits a `stop_anchor` line, or when it has read `max_rows`.
    Returns (rows, end_idx).
    """
    rows: list[list[str]] = []
    i = start_idx
    buf: list[str] = []
    while i < len(lines) and len(rows) < max_rows:
        ln = lines[i]
        low = ln.lower()
        if any(low.startswith(a.lower()) for a in stop_anchors):
            break
        if _is_header_line(ln):
            i += 1
            buf = []
            continue
        # Skip "Source: ..." captions
        if low.startswith("source:"):
            break
        buf.append(ln)
        if len(buf) >= n_cols:
            rows.append(buf[:n_cols])
            buf = []
        i += 1
    return rows, i


def _company_from_row(row: list[str]) -> CompanyMove | None:
    """A row of [name, last_close, change_pct, vol_mn, value_pkr_mn]."""
    if not row:
        return None
    name = row[0].strip()
    if not name:
        return None
    return CompanyMove(
        name=name,
        last_close=_to_float(row[1]) if len(row) > 1 else None,
        change_pct=_to_pct(row[2]) if len(row) > 2 else None,
        volume_mn=_to_float(row[3]) if len(row) > 3 else None,
        value_pkr_mn=_to_float(row[4]) if len(row) > 4 else None,
    )


def _sector_from_row(row: list[str]) -> SectorMove | None:
    if not row:
        return None
    name = row[0].strip()
    if not name:
        return None
    return SectorMove(
        sector=name,
        index_level=_to_float(row[1]) if len(row) > 1 else None,
        last_pct=_to_pct(row[2]) if len(row) > 2 else None,
        mtd_pct=_to_pct(row[3]) if len(row) > 3 else None,
        cytd_pct=_to_pct(row[4]) if len(row) > 4 else None,
    )


def _commodity_from_row(row: list[str]) -> CommodityRow | None:
    if not row:
        return None
    name = row[0].strip()
    if not name:
        return None
    return CommodityRow(
        name=name,
        last=_to_float(row[1]) if len(row) > 1 else None,
        last_pct=_to_pct(row[2]) if len(row) > 2 else None,
        mtd_pct=_to_pct(row[3]) if len(row) > 3 else None,
        cytd_pct=_to_pct(row[4]) if len(row) > 4 else None,
    )


_NEWS_SUFFIX_RE = re.compile(r"\(\s*(BR|TN|DAWN|TRIB|KSE|REUTERS|BBG|BLOOMBERG)\s*\)\s*$", re.IGNORECASE)


def _extract_known_rows(lines: list[str], known_names: set[str], n_cols: int = 5) -> list[list[str]]:
    """Return rows of length n_cols where the first cell exactly matches a known name."""
    rows: list[list[str]] = []
    for i, ln in enumerate(lines):
        if ln in known_names and i + n_cols - 1 < len(lines):
            block = lines[i: i + n_cols]
            # Validate that subsequent cells look numeric / pct
            valid = all(re.search(r"\d", c) for c in block[1:])
            if valid:
                rows.append(block)
    return rows


def _parse_morning_shout(pages_text: list[str]) -> MorningShoutData:
    data = MorningShoutData()
    full_text = "\n".join(pages_text)
    lines = _clean_lines(full_text)

    # Date — search all lines (Morning Shout puts it at the end of page 1)
    for ln in lines:
        d = _parse_date(ln)
        if d:
            data.report_date = d
            break

    # KSE100 metrics — pattern: "<label>\n<num>\n<pct>\n<pct>\n<pct>"
    for label, fields in _KSE_LABELS.items():
        for i, ln in enumerate(lines):
            if ln == label and i + 4 < len(lines):
                vals = lines[i + 1: i + 5]
                for f, v in zip(fields, vals):
                    parsed = _to_pct(v) if "_pct" in f else _to_float(v)
                    if parsed is not None:
                        data.kse100[f] = parsed
                break

    # Sectoral & company tables — anchor header → 5-col rows
    section_anchors = [
        "Top Gainers - Sectors",
        "Top Laggards - Sectors",
        "Top Gainers - Companies",
        "Top Laggards - Companies",
        "Volume Leaders - Companies",
        "Value Leaders - Companies",
        "Source: PSX",
        "Major News",
        "International Markets",
        "Regional Markets",
        "Commodity Price",
        "Currency (Per USD)",
        "Interest Rates (%)",
    ]

    def _next_anchor_after(start: int, exclude: str) -> tuple[str, ...]:
        return tuple(a for a in section_anchors if a != exclude)

    # Anchored single-column tables (page 1) — sectors and company movers.
    section_to_attr = [
        ("Top Gainers - Sectors", "top_sectors", _sector_from_row, 5),
        ("Top Laggards - Sectors", "bottom_sectors", _sector_from_row, 5),
        ("Top Gainers - Companies", "top_gainers", _company_from_row, 5),
        ("Top Laggards - Companies", "top_losers", _company_from_row, 5),
        ("Volume Leaders - Companies", "volume_leaders", _company_from_row, 5),
        ("Value Leaders - Companies", "value_leaders", _company_from_row, 5),
    ]

    for anchor, attr, builder, ncols in section_to_attr:
        try:
            idx = next(i for i, ln in enumerate(lines) if ln == anchor)
        except StopIteration:
            continue
        stops = _next_anchor_after(idx, anchor)
        rows, _ = _read_table_block(lines, idx + 1, ncols, max_rows=12, stop_anchors=stops)
        parsed_rows = [r for r in (builder(r) for r in rows) if r is not None]
        setattr(data, attr, parsed_rows)

    # Page-2 multi-column tables — use exact-name matching because pymupdf
    # interleaves left + right column rows.
    name_blocks = [
        (_INTL_NAMES, "intl_markets"),
        (_REGIONAL_NAMES, "regional_markets"),
        (_COMMODITY_NAMES, "commodities"),
        (_FX_NAMES, "currencies"),
        (_RATE_NAMES, "interest_rates"),
    ]
    for known, attr in name_blocks:
        rows = _extract_known_rows(lines, known, n_cols=5)
        parsed_rows = [r for r in (_commodity_from_row(r) for r in rows) if r is not None]
        setattr(data, attr, parsed_rows)

    # News items — between "Major News" and (typically) "On the news side" / Source
    news_items: list[dict] = []
    try:
        major_idx = next(i for i, ln in enumerate(lines) if ln == "Major News")
    except StopIteration:
        major_idx = -1
    if major_idx >= 0:
        # Reconstruct headlines: a headline can span multiple lines until a "(SOURCE)" marker.
        buf: list[str] = []
        for ln in lines[major_idx + 1: major_idx + 250]:
            if ln in {"International Markets", "Regional Markets", "Commodity Price"}:
                break
            if ln.lower().startswith(("on the news side", "we are expecting", "meanwhile,",
                                       "on the energy front", "on the market front")):
                break
            buf.append(ln)
            if _NEWS_SUFFIX_RE.search(ln):
                headline = " ".join(buf).strip()
                if 30 <= len(headline) <= 600:
                    news_items.append({"headline": headline})
                buf = []
            if len(news_items) >= 25:
                break
    data.news_items = news_items

    # Market view paragraph(s) — start with "On the news side" or similar
    view_starts = ("On the news side", "We are expecting", "Meanwhile",
                   "On the energy front", "On the market front")
    paragraphs: list[str] = []
    cur: list[str] = []
    capturing = False
    for ln in lines:
        if any(ln.startswith(s) for s in view_starts):
            capturing = True
        if not capturing:
            continue
        if ln in {"Major News", "International Markets", "Source: PSX and Bloomberg",
                  "Source: Bloomberg", "Morning Shout"}:
            if cur:
                paragraphs.append(" ".join(cur).strip())
                cur = []
            continue
        # Stop when we hit a known table header
        if ln in {"Top Gainers - Sectors", "Top Laggards - Sectors",
                  "Top Gainers - Companies", "Last Close"}:
            if cur:
                paragraphs.append(" ".join(cur).strip())
                cur = []
            continue
        cur.append(ln)
    if cur:
        paragraphs.append(" ".join(cur).strip())
    data.market_view = "\n\n".join(p for p in paragraphs if 50 <= len(p) <= 2000)[:4000]

    return data


# ---------- Leverage Report parsing ---------------------------------------


_LEV_TABLE_HEADERS = ("Table 1:", "Table 2:", "Table 3:", "Table 4:")
_LEV_BUCKET_BY_HEADER = {
    "Table 1": "TOTAL",
    "Table 2": "MTS",
    "Table 3": "MFS",
    "Table 4": "DFC",
}


def _parse_leverage_page(page_lines: list[str], page_buckets: list[str]) -> list[LeverageBucket]:
    """Parse one page of the leverage report.

    `page_buckets` is the list of bucket names found on this page in order
    (e.g. ["TOTAL", "MTS"] for page 3, ["MFS", "DFC"] for page 4). The data
    after the headers is laid out as 8-cell rows where the first 4 cells
    belong to bucket A and the last 4 to bucket B.
    """
    if not page_buckets:
        return []
    n_tables = len(page_buckets)
    cells_per_row = 4 * n_tables

    # Find data start: skip header / chrome lines until we find the first stock
    data_start = None
    for j, ln in enumerate(page_lines):
        low = ln.lower().strip()
        if low.startswith(("stock", "vol", "value", "(p", "table", "source:", "shares", "(mn", "pkr")):
            continue
        if low in {"mn", "shares)", "(p kr  mn)", "(p kr mn)"}:
            continue
        if low.startswith(("0", "1", "2", "3", "4", "5", "6", "7", "8", "9")):
            # numeric — could be a "page X of Y" or stray numeric. Skip.
            continue
        if re.match(r"^[A-Z][A-Z0-9]{1,9}\d?$", ln) or ln in {"Others", "Other", "Total"}:
            data_start = j
            break
    if data_start is None:
        return []

    # Per-bucket accumulators
    accs: dict[str, dict] = {b: {"vol": [], "val": [], "tot_vol": None, "tot_val": None} for b in page_buckets}

    # Walk the data in chunks of cells_per_row
    rows_data = [ln for ln in page_lines[data_start:]]
    i = 0
    saw_total = False
    while i + cells_per_row <= len(rows_data) and not saw_total:
        chunk = rows_data[i: i + cells_per_row]
        # Each bucket gets 4 cells [vol_sym, vol_qty, val_sym, val_qty]
        for b_idx, bucket_name in enumerate(page_buckets):
            cells = chunk[b_idx * 4: b_idx * 4 + 4]
            sym1, q1, sym2, q2 = cells
            if sym1 == "Total" and sym2 == "Total":
                accs[bucket_name]["tot_vol"] = _to_float(q1)
                accs[bucket_name]["tot_val"] = _to_float(q2)
                saw_total = True
                continue
            sym1_clean = "OTHERS" if sym1 in {"Others", "Other"} else sym1.upper()
            sym2_clean = "OTHERS" if sym2 in {"Others", "Other"} else sym2.upper()
            if sym1:
                accs[bucket_name]["vol"].append(StockRow(symbol=sym1_clean, value=_to_float(q1), label="volume_mn"))
            if sym2:
                accs[bucket_name]["val"].append(StockRow(symbol=sym2_clean, value=_to_float(q2), label="value_pkr_mn"))
        i += cells_per_row

    out: list[LeverageBucket] = []
    for bucket_name in page_buckets:
        a = accs[bucket_name]
        if not a["vol"] and not a["val"]:
            continue
        out.append(LeverageBucket(
            bucket=bucket_name,
            by_volume=a["vol"],
            by_value=a["val"],
            total_volume_mn=a["tot_vol"],
            total_value_mn=a["tot_val"],
        ))
    return out


def _parse_leverage_report(pages_text: list[str]) -> LeverageReportData:
    data = LeverageReportData()
    full_text = "\n".join(pages_text)
    full_lines = _clean_lines(full_text)

    # Date
    for ln in full_lines[:30]:
        d = _parse_date(ln)
        if d:
            data.report_date = d
            break

    # CYTD high / low
    for ln in full_lines:
        m_h = re.search(r"CYTD High\s*:?\s*PKR\s*([\d.]+)\s*bn", ln, re.IGNORECASE)
        if m_h:
            data.cytd_high_pkr_bn = _to_float(m_h.group(1))
        m_l = re.search(r"CYTD Low\s*:?\s*PKR\s*([\d.]+)\s*bn", ln, re.IGNORECASE)
        if m_l:
            data.cytd_low_pkr_bn = _to_float(m_l.group(1))

    # Process each page individually so we know which buckets are side-by-side
    all_buckets: list[LeverageBucket] = []
    for page_text in pages_text:
        plines = _clean_lines(page_text)
        page_buckets: list[str] = []
        for ln in plines:
            for h in _LEV_TABLE_HEADERS:
                if ln.startswith(h):
                    key = h.rstrip(":")
                    page_buckets.append(_LEV_BUCKET_BY_HEADER.get(key, key))
                    break
        if not page_buckets:
            # Fallback for "Total Leveraged Stocks" with no Table prefix
            if any("Total Leveraged Stocks" in ln for ln in plines):
                page_buckets = ["TOTAL"]
            else:
                continue
        page_results = _parse_leverage_page(plines, page_buckets)
        all_buckets.extend(page_results)

    data.buckets = all_buckets
    # Total leverage = the TOTAL bucket's value column total (in PKR mn → bn)
    total_bucket = next((b for b in all_buckets if b.bucket == "TOTAL"), None)
    if total_bucket and total_bucket.total_value_mn:
        data.total_leverage_pkr_bn = round(total_bucket.total_value_mn / 1000.0, 2)
    return data


# ---------- Market Wrap parsing -------------------------------------------


_KNOWN_INDICES = {"KSE-100", "KSE-30", "ALL-SHR", "KMI-30", "KMI-ALL"}


def _parse_market_wrap(pages_text: list[str]) -> MarketWrapData:
    data = MarketWrapData()
    full_text = "\n".join(pages_text)
    full_lines = _clean_lines(full_text)

    # Date
    for ln in full_lines[:30]:
        d = _parse_date(ln)
        if d:
            data.report_date = d
            break

    # Bullets — page 2 has 4 commentary bullets
    bullets: list[str] = []
    if len(pages_text) >= 2:
        page2 = pages_text[1]
        # The bullet character is "•" — group lines until next "•" or end
        # First normalise whitespace.
        chunks = page2.split("•")
        for chunk in chunks[1:]:  # first split is preamble
            text = " ".join(_clean_lines(chunk))
            text = re.sub(r"\s+", " ", text).strip()
            # Strip trailing page numbers like "02"
            text = re.sub(r"\s+\d{1,3}\s*$", "", text)
            if 30 <= len(text) <= 1200:
                bullets.append(text)
    data.bullets = bullets

    # Indices table (page 3) — walk in chunks of 8 starting from first KSE-100 line
    indices: list[IndexClose] = []
    try:
        idx = next(i for i, ln in enumerate(full_lines) if ln in _KNOWN_INDICES)
    except StopIteration:
        idx = None
    if idx is not None:
        i = idx
        while i + 8 <= len(full_lines):
            name = full_lines[i]
            if name not in _KNOWN_INDICES:
                break
            cells = full_lines[i + 1: i + 8]
            indices.append(IndexClose(
                name=name,
                close=_to_float(cells[0]),
                change_abs=_to_float(cells[1]),
                change_pct=_to_pct(cells[2]),
                high=_to_float(cells[3]),
                low=_to_float(cells[4]),
                volume_mn=_to_float(cells[5]),
                value_pkr_mn=_to_float(cells[6]),
            ))
            i += 8
    data.indices = indices

    # Top index point gainers / losers / most-traded — each is 5 rows x 5 cells
    # We can locate them by scanning forward from the indices block.
    # A row qualifies if cell0 looks like a ticker symbol and cells1..4 are numbers.
    def _scan_movers(start: int, max_rows: int = 5) -> tuple[list[list[str]], int]:
        rows: list[list[str]] = []
        i = start
        while i + 5 <= len(full_lines) and len(rows) < max_rows:
            sym = full_lines[i]
            if not re.match(r"^[A-Z][A-Z0-9]{1,9}$", sym):
                i += 1
                continue
            cells = full_lines[i: i + 5]
            # cells[1..4] should mostly contain numbers
            numeric_count = sum(1 for c in cells[1:] if re.search(r"-?[\d().,]+", c))
            if numeric_count >= 3:
                rows.append(cells)
                i += 5
            else:
                i += 1
        return rows, i

    def _mover_from_row(row: list[str]) -> IndexPointMover:
        return IndexPointMover(
            name=row[0],
            price=_to_float(row[1]),
            index_points=_to_float(row[2]),
            change_abs=_to_float(row[3]),
            change_pct=_to_pct(row[4]),
        )

    def _traded_from_row(row: list[str]) -> TopTradedRow:
        return TopTradedRow(
            name=row[0],
            price=_to_float(row[1]),
            volume_mn=_to_float(row[2]),
            change_abs=_to_float(row[3]),
            change_pct=_to_pct(row[4]),
        )

    # Search in order: gainers (page 3 after indices) → losers (page 4) → top traded (page 4)
    cursor = idx + len(indices) * 8 if idx is not None else 0
    gainers_rows, cursor = _scan_movers(cursor, max_rows=5)
    losers_rows, cursor = _scan_movers(cursor, max_rows=5)
    traded_rows, _ = _scan_movers(cursor, max_rows=5)

    data.top_index_gainers = [_mover_from_row(r) for r in gainers_rows]
    data.top_index_losers = [_mover_from_row(r) for r in losers_rows]
    data.top_traded = [_traded_from_row(r) for r in traded_rows]

    # Sector blocks (page 5) — pairs of (value, sector_name)
    if len(pages_text) >= 5:
        page5_lines = _clean_lines(pages_text[4])
        # Two blocks: each has 5 numeric values followed by 5 sector names.
        # Block 1: "X mn" values for KSE-ALL traded volume → headers labelled
        #   "Top Traded Sector (KSE-ALL)" appear AFTER the names.
        # Block 2: integer values for KSE-100 points → "Sector Wise Points
        #   Contributor (KSE-100)" appears between the blocks (per fitz output).
        # Strategy: collect 5 consecutive value lines, then 5 consecutive
        # sector-name lines, until we have ≤2 blocks.
        blocks: list[tuple[list[float], list[str]]] = []
        i = 0
        while i < len(page5_lines):
            # Try to grab 5 consecutive numeric lines
            vals: list[float] = []
            j = i
            while j < len(page5_lines) and len(vals) < 5:
                v = _to_float(page5_lines[j].replace("mn", "").strip())
                if v is None:
                    break
                vals.append(v)
                j += 1
            if len(vals) != 5:
                i += 1
                continue
            # Now skip header / label lines until we find 5 sector names.
            names: list[str] = []
            while j < len(page5_lines) and len(names) < 5:
                ln = page5_lines[j].strip()
                # Skip header captions
                if any(h in ln for h in ("Sector Wise", "Top Traded Sector", "Contributor")):
                    j += 1
                    continue
                if _to_float(ln) is not None:
                    break
                # Sector name candidate
                if re.match(r"^[A-Za-z][A-Za-z &\-/]{1,40}$", ln):
                    names.append(ln)
                j += 1
            if len(names) == 5:
                blocks.append((vals, names))
                i = j
            else:
                i += 1
        # Heuristic mapping based on the ordering produced by fitz:
        #   block 1 → "Top Traded Sector (KSE-ALL)" (volumes)
        #   block 2 → "Sector Wise Points Contributor (KSE-100)" (points)
        if len(blocks) >= 1:
            vals, names = blocks[0]
            data.sector_traded_volume = [
                {"sector": n, "volume_mn": v} for n, v in zip(names, vals)
            ]
        if len(blocks) >= 2:
            vals, names = blocks[1]
            data.sector_index_points = [
                {"sector": n, "points": v} for n, v in zip(names, vals)
            ]

    return data


# ---------- Corporate Briefing parsing ------------------------------------


_BRIEFING_HEADER_RE = re.compile(
    r"\b([A-Z]{2,8})\s*(?:\||-)?\s*Corporate Briefing(?:\s+Session)?\s*([0-9]?Q?CY?\d{2,4})?",
    re.IGNORECASE,
)
# e.g. "MEBL- 1QCY26 Corporate Briefing"
_FILENAME_PERIOD_RE = re.compile(r"\b(\d?Q?CY\d{2,4})\b")
# Accept ASCII + curly + back-tick quote variants around the rating word.
_RATING_RE = re.compile(
    r"[\'\"\u2018\u2019\u201C\u201D`]?"
    r"(BUY|SELL|HOLD|NEUTRAL|OUTPERFORM|UNDERPERFORM)"
    r"[\'\"\u2018\u2019\u201C\u201D`]?\s+rating",
    re.IGNORECASE,
)
_PB_RE = re.compile(r"P/B\s+of\s+([\d.]+)x", re.IGNORECASE)
_PE_RE = re.compile(r"P/E\s+of\s+([\d.]+)x", re.IGNORECASE)


def _extract_metric(pattern: str, text: str, group: int = 1) -> str | None:
    m = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
    if m:
        try:
            return m.group(group)
        except IndexError:
            return None
    return None


def _parse_corporate_briefing(pages_text: list[str]) -> CorporateBriefingData:
    data = CorporateBriefingData()
    full_text = "\n".join(pages_text)
    page1 = pages_text[0] if pages_text else ""
    page1_lines = _clean_lines(page1)

    # Date — search first 30 lines
    for ln in page1_lines[:30]:
        d = _parse_date(ln)
        if d:
            data.report_date = d
            break

    # Symbol / company / period — search header
    m = _BRIEFING_HEADER_RE.search(full_text)
    if m:
        data.symbol = (m.group(1) or "").upper() or None
        data.period = (m.group(2) or "").upper() or None
    if not data.period:
        m_p = _FILENAME_PERIOD_RE.search(full_text)
        if m_p:
            data.period = m_p.group(1).upper()

    # Headline = first line containing "held its analyst briefing" or first
    # paragraph in the body.
    headline = ""
    for i, ln in enumerate(page1_lines):
        if "analyst briefing" in ln.lower() or "corporate briefing" in ln.lower():
            chunk = " ".join(page1_lines[i: i + 6])
            chunk = re.sub(r"\s+", " ", chunk).strip()
            if 60 <= len(chunk) <= 1000:
                headline = chunk
                break
    data.headline = headline

    # Bullets — lines starting with the bullet glyph "•"
    bullets: list[str] = []
    chunks = full_text.split("•")
    # Lines that mark the start of chart x-axis or footer noise.
    _CHART_NOISE_RE = re.compile(
        r"^(?:-?\d+\s*%|Apr-\d{2}|May-\d{2}|Jun-\d{2}|Jul-\d{2}|Aug-\d{2}"
        r"|Sep-\d{2}|Oct-\d{2}|Nov-\d{2}|Dec-\d{2}|Jan-\d{2}|Feb-\d{2}|Mar-\d{2}"
        r"|KSE\d{2,3}|Source:)",
        re.IGNORECASE,
    )
    for chunk in chunks[1:]:
        lines = _clean_lines(chunk)
        if not lines:
            continue
        body: list[str] = []
        for ln in lines:
            low = ln.lower()
            if low.startswith(("disclaimer", "important disclosures", "rating definitions")):
                break
            if low.startswith(("outperform>", "neutral:", "underperform<")):
                break
            if _CHART_NOISE_RE.match(ln):
                break
            # Mid-bullet axis label after the rating sentence (e.g. " -10% 10% 30%")
            if re.search(r"\s-?\d+%\s+-?\d+%\s+-?\d+%", ln):
                # Trim everything from the first ` -10%` onwards.
                ln = re.sub(r"\s+-?\d+%.*$", "", ln).strip()
                if ln:
                    body.append(ln)
                break
            body.append(ln)
            if len(" ".join(body)) > 1200:
                break
        text = re.sub(r"\s+", " ", " ".join(body)).strip()
        if 40 <= len(text) <= 1200:
            bullets.append(text)
    data.bullets = bullets

    # Rating
    m_r = _RATING_RE.search(full_text)
    if m_r:
        data.rating = m_r.group(1).upper()
    pb = _PB_RE.search(full_text)
    pe = _PE_RE.search(full_text)
    if pb:
        data.rating_target = f"P/B {pb.group(1)}x"
    elif pe:
        data.rating_target = f"P/E {pe.group(1)}x"

    # Analyst — first email-bearing line on page 1
    for i, ln in enumerate(page1_lines):
        if "@" in ln and "." in ln and len(ln) < 60:
            # Previous line is usually the human name
            if i > 0:
                data.analyst = page1_lines[i - 1].strip()
            break

    # Key metrics — best-effort regex scrape (PKR figures, percentages, ratios)
    metrics: dict = {}
    if (eps := _extract_metric(r"EPS:\s*PkR\s*([\d.,]+)", full_text)):
        metrics["eps"] = _to_float(eps)
    if (earn := _extract_metric(r"earnings of\s*PkR\s*([\d.,]+)\s*mn", full_text)):
        metrics["earnings_pkr_mn"] = _to_float(earn)
    if (yoy := _extract_metric(r"up\s*([\d.]+)\s*%\s*YoY", full_text)):
        metrics["earnings_yoy_pct"] = _to_float(yoy)
    if (qoq := _extract_metric(r"and\s*([\d.]+)\s*%\s*QoQ", full_text)):
        metrics["earnings_qoq_pct"] = _to_float(qoq)
    if (div := _extract_metric(r"dividend\s+payout\s+to\s+PkR\s*([\d.,]+)\s*/\s*share",
                               full_text)):
        metrics["dividend_pkr"] = _to_float(div)
    if (car := _extract_metric(r"CAR\s+remains?\s+strong\s+at\s+([\d.]+)\s*%", full_text)):
        metrics["car_pct"] = _to_float(car)
    # Anchor cost-to-income on "at NN%" to avoid swallowing `1QCY26`.
    if (cti := _extract_metric(r"cost-to-income[^%]*?at\s+([\d.]+)\s*%", full_text)):
        metrics["cost_to_income_pct"] = _to_float(cti)
    if (casa := _extract_metric(r"CASA\s+ratio\s+to\s+([\d.]+)\s*%", full_text)):
        metrics["casa_pct"] = _to_float(casa)
    if (depo := _extract_metric(r"deposit\s+growth\s+of\s+~?\s*([\d.]+)\s*%\s*QoQ",
                                full_text)):
        metrics["deposit_growth_qoq_pct"] = _to_float(depo)
    if (br := _extract_metric(r"total\s+network\s+to\s+([\d,]+)\s+branches", full_text)):
        metrics["branches"] = int(_to_float(br) or 0) or None
    data.key_metrics = metrics

    # Summary — pick the headline sentence(s)
    data.summary = headline or (full_text[:500].strip() if full_text else "")

    return data


# ---------- Public entrypoint ---------------------------------------------


_RTYPE_TITLE_HINTS = {
    "morning_shout": "Morning Shout",
    "market_wrap": "Market Wrap",
    "leverage_report": "Leverage Report",
    "corporate_briefing": "Corporate Briefing",
}


def _guess_title(pages_text: list[str], rtype: str) -> str:
    """Best-effort document title."""
    if not pages_text:
        return ""
    page1_lines = _clean_lines(pages_text[0])
    # 1) Explicit marquee line, e.g. "MEBL | Corporate Briefing Session 1QCY26"
    for ln in page1_lines:
        if "Corporate Briefing" in ln and 8 <= len(ln) <= 120:
            return ln
        if "Morning Shout" in ln and 8 <= len(ln) <= 120:
            return ln
        if "Market Wrap" in ln and 8 <= len(ln) <= 120:
            return ln
        if "Leverage Report" in ln and 8 <= len(ln) <= 120:
            return ln
    # 2) Fuzzy match across joined lines (Market Wrap PDF splits "Market" / "Wrap"
    #    across lines with a page-number glyph in between, e.g. "Market 01 Wrap").
    #    Drop bare-numeric tokens before joining.
    joined = " ".join(t for t in page1_lines if not re.fullmatch(r"\d{1,3}", t))
    if rtype in _RTYPE_TITLE_HINTS:
        hint = _RTYPE_TITLE_HINTS[rtype]
        if hint.lower() in joined.lower():
            for ln in page1_lines:
                d = _parse_date(ln)
                if d:
                    return f"{hint} — {d.strftime('%d %b %Y')}"
            return hint
    for hint in _RTYPE_TITLE_HINTS.values():
        if hint.lower() in joined.lower():
            for ln in page1_lines:
                d = _parse_date(ln)
                if d:
                    return f"{hint} — {d.strftime('%d %b %Y')}"
            return hint
    # 3) Fallback — first reasonably-long line that isn't a bare number / glyph.
    for ln in page1_lines:
        if len(ln) >= 8 and not re.match(r"^[\d\s.\-/]+$", ln):
            return ln[:120]
    return _RTYPE_TITLE_HINTS.get(rtype, rtype.replace("_", " ").title())


def parse_pdf(source: str | bytes | Path) -> ParsedReport:
    """Parse a brokerage PDF and return a `ParsedReport`."""
    pages_text = _extract_text_per_page(source)
    full_text = "\n".join(pages_text)

    rtype = detect_report_type(full_text[:4000])
    title_guess = _guess_title(pages_text, rtype)

    parsed = ParsedReport(
        report_type=rtype,
        title=title_guess or rtype.replace("_", " ").title(),
        report_date=None,
        raw_text=full_text,
    )

    if rtype == "morning_shout":
        ms = _parse_morning_shout(pages_text)
        parsed.morning_shout = ms
        parsed.report_date = ms.report_date
    elif rtype == "leverage_report":
        lev = _parse_leverage_report(pages_text)
        parsed.leverage_report = lev
        parsed.report_date = lev.report_date
    elif rtype == "market_wrap":
        mw = _parse_market_wrap(pages_text)
        parsed.market_wrap = mw
        parsed.report_date = mw.report_date
    elif rtype == "corporate_briefing":
        cb = _parse_corporate_briefing(pages_text)
        parsed.corporate_briefing = cb
        parsed.report_date = cb.report_date
    else:
        for ln in (pages_text[0] if pages_text else "").splitlines()[:30]:
            d = _parse_date(ln)
            if d:
                parsed.report_date = d
                break

    return parsed
