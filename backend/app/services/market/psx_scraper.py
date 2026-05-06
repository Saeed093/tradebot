"""Pakistan Stock Exchange market summary scraper.

Source: https://www.psx.com.pk/market-summary/

Returns:
  - dict of named indices (KSE100, KSE30, ALLSHR, KMI30, BKTI, OGTI, ...) with
    last / change / change_pct
  - list of per-symbol quotes grouped by sector
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Iterable

from bs4 import BeautifulSoup, Tag

from .http import fetch_text, make_client

logger = logging.getLogger(__name__)

PSX_MARKET_SUMMARY_URL = "https://www.psx.com.pk/market-summary/"


@dataclass
class PsxIndex:
    symbol: str
    last: float | None
    change_abs: float | None
    change_pct: float | None


@dataclass
class PsxQuote:
    symbol: str
    name: str
    sector: str
    ldcp: float | None = None
    open_px: float | None = None
    high: float | None = None
    low: float | None = None
    current: float | None = None
    change_abs: float | None = None
    volume: float | None = None


@dataclass
class PsxMarketSummary:
    captured_at: datetime
    indices: list[PsxIndex] = field(default_factory=list)
    quotes: list[PsxQuote] = field(default_factory=list)

    def index_map(self) -> dict[str, PsxIndex]:
        return {ix.symbol: ix for ix in self.indices}


# --- Parsing helpers -------------------------------------------------------

_NUM_RE = re.compile(r"[-+]?[\d,]*\.?\d+")


def _parse_number(text: str | None) -> float | None:
    if not text:
        return None
    cleaned = text.replace(",", "").replace("\xa0", " ").strip()
    cleaned = cleaned.replace("\u2212", "-")  # unicode minus
    if not cleaned or cleaned in {"-", "--"}:
        return None
    m = _NUM_RE.search(cleaned)
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


def _percent(text: str | None) -> float | None:
    if text is None:
        return None
    return _parse_number(text.replace("%", "").replace("(", "").replace(")", ""))


def _normalise_text(value: str | None) -> str:
    return (value or "").strip()


# --- Indices ---------------------------------------------------------------

# The market-summary page renders each index as a stack of <h4>/<h5>/<h6>:
#   <h3 class="...">KSE100</h3>
#   <h4>163948.94</h4>
#   <h5>954.77</h5>
#   <h6>(0.58%)</h6>

INDEX_NAMES = {
    "KSE100", "ALLSHR", "KSE30", "KMI30", "BKTI", "OGTI", "KMIALLSHR",
    "PSXDIV20", "UPP9", "NITPGI", "NBPPGI", "MZNPI", "JSMFI", "ACI",
    "JSGBKTI", "MII30", "KSE100PR",
}


def _parse_indices(soup: BeautifulSoup) -> list[PsxIndex]:
    """The indices block renders each card as:
        <h3>KSE100</h3> <h4>163948.94</h4> <h5>954.77</h5> <h6>(0.58%)</h6>
    The numeric tags live in different div children, so we walk the document
    forward (not just siblings) and stop at the next `<h3>` symbol header.
    """
    out: list[PsxIndex] = []
    seen: set[str] = set()
    for h3 in soup.find_all("h3"):
        symbol = _normalise_text(h3.get_text()).upper()
        if symbol not in INDEX_NAMES or symbol in seen:
            continue
        seen.add(symbol)

        last = change_abs = change_pct = None
        node: Tag | None = h3
        for _ in range(40):
            node = node.find_next() if node else None
            if node is None:
                break
            # Stop if we run into the next index header
            if node.name == "h3":
                t = _normalise_text(node.get_text()).upper()
                if t in INDEX_NAMES and t != symbol:
                    break
            if node.name not in ("h4", "h5", "h6"):
                continue
            text = _normalise_text(node.get_text())
            if not text:
                continue
            if "%" in text:
                if change_pct is None:
                    change_pct = _percent(text)
            else:
                num = _parse_number(text)
                if num is None:
                    continue
                if last is None:
                    last = num
                elif change_abs is None:
                    change_abs = num
            if last is not None and change_abs is not None and change_pct is not None:
                break

        out.append(PsxIndex(symbol=symbol, last=last, change_abs=change_abs, change_pct=change_pct))
    return out


# --- Sector tables ---------------------------------------------------------

_SECTOR_HEADER_PATTERN = re.compile(r"^[A-Z][A-Z0-9 .,&/\-()]+$")
_SKIP_SECTORS = {"FUTURE CONTRACTS", "CSF CONTRACTS", "EXCHANGE TRADED FUNDS"}


# Map PSX market-summary "company name" -> standard PSX ticker symbol.
# We match by normalising both sides (uppercase, alnum only).
_NAME_TO_SYMBOL: dict[str, str] = {
    # Energy
    "OILGASDEV": "OGDC", "PAKPETROLEUM": "PPL", "MARIENERGIESLTD": "MARI", "MARIENERGIES": "MARI",
    "PAKOILFIELDS": "POL", "ATTOCKPETROLEUM": "APL", "PSO": "PSO", "ATTOCKREFINERY": "ATRL",
    "NATIONALREFINERY": "NRL", "PAKREFINERY": "PRL", "HASCOLPETROL": "HASCOL", "WAFIENERGYPAK": "WAFI",
    "WAFIENERGYPAKXD": "WAFI", "SUINORTHGAS": "SNGP", "SUISOUTHGAS": "SSGC", "HITECHLUB": "HTL",
    "BURSHANELPG": "BPL", "OILBOYENERGY": "OBE", "CNERGYICOPK": "CNERGY",
    # Fertilizer
    "FAUJIFERT": "FFC", "ENGROFERTERT": "EFERT", "ENGROFERTERTXD": "EFERT",
    "FATIMAFERT": "FATIMA", "AGRITECHLIMITED": "AGL", "ARIFHABIBCORP": "AHCL",
    # Banks
    "MCBBANKLTD": "MCB", "MEEZANBANKLTD": "MEBL", "UNITEDBANK": "UBL", "HABIBBANK": "HBL",
    "HABIBBANKXD": "HBL", "ALLIEDBANKLTD": "ABL", "ALLIEDBANKLTDXD": "ABL",
    "NATIONALBANK": "NBP", "BANKALFALAH": "BAFL", "BANKALHABIB": "BAHL", "BANKALHABIBXD": "BAHL",
    "FAYSALBANK": "FABL", "FAYSALBANKXD": "FABL", "ASKARIBANK": "AKBL", "BOPUNJAB": "BOP",
    "BANKOFKHYBER": "BOK", "BANKMAKRAMAH": "BML", "HABIBMETROPOLITAN": "HMB",
    "BANKISLAMIPAK": "BIPL", "JSBANKLTD": "JSBL", "SAMBABANK": "SBL", "SONERIBANKLTD": "SNBL",
    "STCHARTBANK": "SCBPL",
    # Power
    "HUBPOWERCO": "HUBC", "KOTADDUPOWER": "KAPCO", "KELECTRICLTD": "KEL",
    "ALTERNENERGY": "ALTN", "ENGROPOWERGEN": "EPCL", "NISHATCHUNPOWER": "NCPL",
    "NISHATPOWER": "NPL", "KOHINOORENERGY": "KOHE", "KOHINOORPOWER": "KOHP",
    "PAKGENPOWER": "PKGP", "LALPIRPOWER": "LPL", "SAIFPOWERLTD": "SPWL", "SGPOWER": "SGP",
    # Cement
    "LUCKYCEMENT": "LUCK", "DGKCEMENT": "DGKC", "MAPLELEAF": "MLCF",
    "FAUJICEMENT": "FCCL", "CHERATCEMENT": "CHCC", "PIONEERCEMENT": "PIOC",
    "BESTWAYCEMENT": "BWCL", "BESTWAYCEMENTXD": "BWCL", "ATTOCKCEMENT": "ACPL",
    "KOHATCEMENT": "KOHC", "GHARIBWALCEMENT": "GWLC", "POWERCEMENT": "POWER",
    "FECTOCEMENT": "FECTC", "FLYINGCEMENT": "FLYNG", "THATTACEMENT": "THCCL",
    # Tech
    "SYSTEMSLIMITED": "SYS", "SYSTEMSLIMITEDXD": "SYS", "AIRLINKCOMMUN": "AIRLINK",
    "AVANCEONLTD": "AVN", "TRGPAKLTD": "TRG", "NETSOLTECH": "NETSOL",
    "OCTOPUSDIGITAL": "OCTOPUS", "PTCL": "PTC", "PAKDATACOM": "PDC",
    "SUPERNETTECHNOLOGIE": "SPNET", "SYMMETRYGROUPLTD": "SYM",
    # Auto
    "INDUSMOTORCO": "INDU", "MILLATTRACTORS": "MTL", "ALGHAZITRACTORS": "AGTL",
    "ATLASHONDALTD": "ATLH", "HONDAATLASCARS": "HCAR", "GHANDHARAIND": "GHNI",
    "GHANDHARAAUTOMOBILE": "GHNL", "HINOPAKMOTOR": "HINO", "SAZGARENGINEERING": "SAZEW",
    "SAZGARENGINEERINGXD": "SAZEW", "DEWANMOTORS": "DMC",
    # Misc
    "ENGROHOLDINGS": "ENGRO", "PIAHOLDINGCOMPANY": "PIA", "PNSC": "PNSC",
    "SHIFAINTHOSPITAL": "SHFA", "PACEPAKLTD": "PACE", "JAVEDANCORP": "JVDC",
    "TPLPROPERTIES": "TPLP", "TPLINSURANCE": "TPLI",
    # Insurance
    "ADAMJEEINS": "AICL", "ADAMJEEINSXD": "AICL", "EFUGENERAL": "EFUG", "EFUGENERALXD": "EFUG",
    "EFULIFEASSURANCE": "EFUL", "IGIHOLDINGS": "IGIHL", "IGIHOLDINGSXD": "IGIHL",
    "JUBILELIFEINS": "JLICL", "JUBILEEGENINS": "JGICL",
    # Pharma
    "ABBOTTLAB": "ABOT", "ABBOTTLABXD": "ABOT", "AGPLIMITED": "AGP",
    "GLAXOSMITHKLINE": "GLAXO", "GLAXOSMITHKLINEXD": "GLAXO", "FEROZSONS": "FEROZ",
    "HALEONPAKISTAN": "HALEON", "HIGHNOON": "HINOON", "HIGHNOONXD": "HINOON",
    "SEARLECOMPANY": "SEARL", "BFBIOSCIENCES": "BFBIO", "CITIPHARMALTD": "CPHL",
    "IBLHEALTHCARE": "IBLHL",
    # Food
    "NESTLEPAKISTAN": "NESTLE", "UNILEVERFOODS": "UPFL", "UNILEVERFOODSXD": "UPFL",
    "COLGATEPALM": "COLG", "NATIONALFOODS": "NATF", "MURREEBREWERY": "MUREB",
    "FRIESLANDCAMPINA": "FCEPL", "FRIESLANDCAMPINAXD": "FCEPL", "TREETCORP": "TREET",
    "ISMAILIND": "ISIL", "UNITYFOODSLTD": "UNITY", "FAUJIFOODSLTD": "FFL",
    "ATTAHURLTD": "PREMA", "BIGBIRDFOODSLTD": "BBFL",
    # Chemical
    "LUCKYCOREIND": "LCI", "ENGROPOLY": "EPCL", "ENGROPOLYMER": "EPCL",
    "SITARACHEMICAL": "SITC", "ARCHRMOAPAK": "ARPAK", "ICIPAKISTAN": "ICI",
    # Refinery already covered
    # Investment
    "ENGROHOLDINGS": "ENGRO", "ARIFHABIBLTD": "AHL",
}


def _normalise_symbol_token(text: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def _alias_symbol(name: str) -> str:
    token = _normalise_symbol_token(name)
    return _NAME_TO_SYMBOL.get(token, token[:20] or name[:20])


_QUOTE_HEADER = ["SCRIP", "LDCP", "OPEN", "HIGH", "LOW", "CURRENT", "CHANGE", "VOLUME"]


def _row_cells(row: Tag) -> list[str]:
    return [_normalise_text(c.get_text(" ", strip=True)) for c in row.find_all(["th", "td"])]


def _identify_sector_table(table: Tag) -> str | None:
    """The PSX market summary renders each sector as:
        <table>
          <tr><td colspan='8'>AUTOMOBILE ASSEMBLER</td></tr>
          <tr><th>SCRIP</th><th>LDCP</th>...</tr>
          <tr><td>AL-Ghazi Tractors</td>...</tr>
        </table>
    Return the sector name if the table matches.
    """
    rows = table.find_all("tr")
    if len(rows) < 2:
        return None
    first_cells = _row_cells(rows[0])
    if len(first_cells) != 1:
        return None
    sector_name = first_cells[0].upper().strip()
    if not _SECTOR_HEADER_PATTERN.match(sector_name):
        return None
    second_cells = [c.upper() for c in _row_cells(rows[1])]
    if not second_cells or second_cells[0] != "SCRIP":
        return None
    return sector_name


def _quote_from_row(cells: list[str], sector: str) -> PsxQuote | None:
    if len(cells) < 7:
        return None
    name = cells[0]
    if not name or name.upper() == "SCRIP":
        return None
    ldcp = _parse_number(cells[1])
    open_px = _parse_number(cells[2])
    high = _parse_number(cells[3])
    low = _parse_number(cells[4])
    current = _parse_number(cells[5])
    change_abs = _parse_number(cells[6])
    volume = _parse_number(cells[7]) if len(cells) >= 8 else None
    symbol = _alias_symbol(name)
    return PsxQuote(
        symbol=symbol,
        name=name,
        sector=sector,
        ldcp=ldcp,
        open_px=open_px,
        high=high,
        low=low,
        current=current,
        change_abs=change_abs,
        volume=volume,
    )


def _parse_quotes(soup: BeautifulSoup) -> list[PsxQuote]:
    quotes: list[PsxQuote] = []
    for table in soup.find_all("table"):
        sector = _identify_sector_table(table)
        if not sector or sector in _SKIP_SECTORS:
            continue
        rows = table.find_all("tr")
        # rows[0] = sector caption, rows[1] = column headers, rows[2:] = data
        for row in rows[2:]:
            cells = _row_cells(row)
            q = _quote_from_row(cells, sector)
            if q is not None:
                quotes.append(q)
    return quotes


# --- Public API ------------------------------------------------------------

def parse_market_summary(html: str) -> PsxMarketSummary:
    soup = BeautifulSoup(html, "lxml")
    return PsxMarketSummary(
        captured_at=datetime.utcnow(),
        indices=_parse_indices(soup),
        quotes=_parse_quotes(soup),
    )


async def fetch_market_summary(url: str = PSX_MARKET_SUMMARY_URL) -> PsxMarketSummary:
    async with make_client() as client:
        html = await fetch_text(client, url)
    summary = parse_market_summary(html)
    logger.info(
        "PSX scrape ok: %d indices / %d quotes",
        len(summary.indices),
        len(summary.quotes),
    )
    return summary


def top_n_by(quotes: Iterable[PsxQuote], key: str, n: int = 10, descending: bool = True) -> list[PsxQuote]:
    def _k(q: PsxQuote) -> float:
        v = getattr(q, key)
        return v if isinstance(v, (int, float)) else float("-inf") if descending else float("inf")
    return sorted(quotes, key=_k, reverse=descending)[:n]


def filter_change_pct(quotes: Iterable[PsxQuote]) -> list[tuple[PsxQuote, float]]:
    """Return (quote, pct_change) for quotes where ldcp is set so we can rank gainers/losers."""
    out: list[tuple[PsxQuote, float]] = []
    for q in quotes:
        if q.ldcp and q.current and q.ldcp != 0:
            pct = (q.current - q.ldcp) / q.ldcp * 100.0
            out.append((q, pct))
    return out
