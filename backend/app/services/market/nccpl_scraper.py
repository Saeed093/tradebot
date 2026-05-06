"""NCCPL market information scraper.

Source: https://www.nccpl.com.pk/market-information

The NCCPL site exposes daily FIPI (Foreign Investor Portfolio Investment) and
LIPI (Local Investor Portfolio Investment) summaries. Layout is HTML tables.
We parse the latest available date and return investor-type rows.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable

from bs4 import BeautifulSoup, Tag

from .http import fetch_text, make_client

logger = logging.getLogger(__name__)

NCCPL_MARKET_INFO_URL = "https://www.nccpl.com.pk/market-information"
NCCPL_FIPI_URL = "https://www.nccpl.com.pk/en/market-information/fipi-lipi/fipi"
NCCPL_LIPI_URL = "https://www.nccpl.com.pk/en/market-information/fipi-lipi/lipi"


@dataclass
class NccplRow:
    flow_date: datetime
    investor_type: str
    gross_buy: float | None
    gross_sell: float | None
    net: float | None
    raw: dict


_NUM_RE = re.compile(r"[-+]?[\d,]*\.?\d+")
_DATE_RE = re.compile(
    r"(\d{1,2})[-/\s](Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[-/\s,]*(\d{2,4})",
    re.IGNORECASE,
)
_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}


def _parse_number(text: str | None) -> float | None:
    if not text:
        return None
    cleaned = text.replace(",", "").replace("\xa0", " ").strip()
    cleaned = cleaned.replace("\u2212", "-").replace("(", "-").replace(")", "")
    if not cleaned or cleaned in {"-", "--"}:
        return None
    m = _NUM_RE.search(cleaned)
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def _parse_date(text: str) -> datetime | None:
    m = _DATE_RE.search(text)
    if not m:
        return None
    day, mon, year = m.group(1), m.group(2).lower()[:3], m.group(3)
    try:
        y = int(year)
        if y < 100:
            y += 2000
        return datetime(y, _MONTHS[mon], int(day))
    except (KeyError, ValueError):
        return None


_INVESTOR_TYPES = {
    "FOREIGN CORPORATES": "FIPI - Corporates",
    "FOREIGN INDIVIDUALS": "FIPI - Individuals",
    "OVERSEAS PAKISTANIS": "FIPI - Overseas Pak",
    "FIPI": "FIPI - Total",
    "INDIVIDUALS": "LIPI - Individuals",
    "COMPANIES": "LIPI - Companies",
    "BANKS / DFI": "LIPI - Banks/DFI",
    "BANKS/DFI": "LIPI - Banks/DFI",
    "MUTUAL FUNDS": "LIPI - Mutual Funds",
    "NBFC": "LIPI - NBFC",
    "BROKER PROPRIETARY TRADING": "LIPI - Brokers",
    "BROKERS": "LIPI - Brokers",
    "INSURANCE COMPANIES": "LIPI - Insurance",
    "INSURANCE": "LIPI - Insurance",
    "OTHER ORGANIZATION": "LIPI - Other",
    "OTHER ORGANIZATIONS": "LIPI - Other",
    "OTHERS": "LIPI - Other",
}


def _normalise_label(label: str) -> str | None:
    upper = re.sub(r"\s+", " ", label.upper().strip())
    upper = upper.replace(" /", "/").replace("/ ", "/")
    return _INVESTOR_TYPES.get(upper)


def _parse_table(table: Tag, default_date: datetime | None) -> list[NccplRow]:
    rows: list[NccplRow] = []
    body = table.find("tbody") or table
    for tr in body.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
        if len(cells) < 3:
            continue
        # Heuristic: first cell is investor type, then buy / sell / net OR client_type, gross_buy, gross_sell, net
        label = cells[0]
        normalised = _normalise_label(label)
        if not normalised:
            continue
        # Some tables include a date column; detect by scanning for a date in the row
        row_date = default_date
        for c in cells:
            d = _parse_date(c)
            if d:
                row_date = d
                break
        if row_date is None:
            row_date = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

        # Pick last 3 numeric cells as buy / sell / net (NCCPL convention: Buy, Sell, Net)
        nums = [_parse_number(c) for c in cells[1:]]
        nums = [n for n in nums if n is not None]
        gross_buy = nums[0] if len(nums) >= 1 else None
        gross_sell = nums[1] if len(nums) >= 2 else None
        net = nums[2] if len(nums) >= 3 else (
            (gross_buy or 0) - (gross_sell or 0) if (gross_buy and gross_sell) else None
        )

        rows.append(NccplRow(
            flow_date=row_date,
            investor_type=normalised,
            gross_buy=gross_buy,
            gross_sell=gross_sell,
            net=net,
            raw={"cells": cells},
        ))
    return rows


def parse_market_information(html: str) -> list[NccplRow]:
    soup = BeautifulSoup(html, "lxml")

    # Find a date hint near "FIPI" / "LIPI" headings (usually a "(Mn)" caption with date in adjacent text)
    page_date: datetime | None = None
    for node in soup.find_all(["h1", "h2", "h3", "h4", "h5", "p", "span"]):
        d = _parse_date(node.get_text(" ", strip=True))
        if d:
            page_date = d
            break

    rows: list[NccplRow] = []
    for table in soup.find_all("table"):
        rows.extend(_parse_table(table, page_date))
    return rows


async def fetch_nccpl_flows(url: str = NCCPL_MARKET_INFO_URL) -> list[NccplRow]:
    async with make_client() as client:
        html = await fetch_text(client, url)
    rows = parse_market_information(html)
    logger.info("NCCPL scrape ok: %d rows", len(rows))
    return rows


async def fetch_all_nccpl() -> list[NccplRow]:
    """Best-effort: also try the dedicated FIPI / LIPI pages, dedupe by (date, type)."""
    seen: dict[tuple[datetime, str], NccplRow] = {}
    for url in (NCCPL_MARKET_INFO_URL, NCCPL_FIPI_URL, NCCPL_LIPI_URL):
        try:
            for row in await fetch_nccpl_flows(url):
                key = (row.flow_date, row.investor_type)
                if key not in seen:
                    seen[key] = row
        except Exception as exc:  # noqa: BLE001
            logger.warning("NCCPL fetch failed for %s: %s", url, exc)
    return list(seen.values())


def latest_date(rows: Iterable[NccplRow]) -> datetime | None:
    dates = sorted({r.flow_date for r in rows})
    return dates[-1] if dates else None
