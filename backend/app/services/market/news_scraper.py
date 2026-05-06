"""Business / market news for PSX-relevant outlets.

Two ingest modes (MARKET_NEWS_MODE):
  * rss — fetch XML feeds (RSS/RDF/Atom via feedparser); preferred when HTML pages return 403.
  * html — scrape listing pages with BeautifulSoup (legacy).

RSS feeds used when mode=rss: Dawn business, Tribune, ProPakistani, The News, Business Recorder.

HTML sources when mode=html match the RSS outlets but use their homepage/category URLs.
Titles (+ optional summary + URL + published_at) feed the dashboard; full articles are not fetched.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from time import mktime
from typing import Callable
from urllib.parse import urljoin

import feedparser
from bs4 import BeautifulSoup, Tag

from app.config import settings

from .http import fetch_text, make_client

logger = logging.getLogger(__name__)


@dataclass
class NewsItem:
    source: str
    url: str
    title: str
    summary: str | None = None
    published_at: datetime | None = None


# --- Generic helpers -------------------------------------------------------

_ABS_URL_RE = re.compile(r"^https?://", re.IGNORECASE)


def _abs_url(base: str, href: str) -> str:
    if _ABS_URL_RE.match(href):
        return href
    return urljoin(base, href)


def _clean_text(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def _is_article_link(href: str) -> bool:
    if not href or href.startswith("#"):
        return False
    if href.startswith(("javascript:", "mailto:", "tel:")):
        return False
    return True


def _parse_card(card: Tag, base: str, source: str, link_filter: Callable[[str], bool] | None = None) -> NewsItem | None:
    a = card.find("a", href=True)
    if not a:
        return None
    href = a["href"].strip()
    if not _is_article_link(href):
        return None
    if link_filter and not link_filter(href):
        return None
    title = _clean_text(a.get_text())
    if not title or len(title) < 8:
        # try other elements for the headline
        h = card.find(["h1", "h2", "h3", "h4"])
        title = _clean_text(h.get_text()) if h else title
    if not title:
        return None
    return NewsItem(source=source, url=_abs_url(base, href), title=title)


# --- Source-specific parsers ----------------------------------------------

def parse_brecorder(html: str) -> list[NewsItem]:
    base = "https://www.brecorder.com/"
    soup = BeautifulSoup(html, "lxml")
    out: list[NewsItem] = []
    seen: set[str] = set()
    for a in soup.select("a[href*='/news/'], a[href*='/markets/']"):
        href = a.get("href", "")
        title = _clean_text(a.get_text())
        if not _is_article_link(href) or len(title) < 12:
            continue
        url = _abs_url(base, href)
        if url in seen:
            continue
        seen.add(url)
        out.append(NewsItem(source="brecorder", url=url, title=title))
        if len(out) >= 30:
            break
    return out


def parse_thenews_business(html: str) -> list[NewsItem]:
    base = "https://www.thenews.pk/"
    soup = BeautifulSoup(html, "lxml")
    out: list[NewsItem] = []
    seen: set[str] = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "/print/" in href or "/today" in href:
            continue
        if "thenews.pk" in href and "/business" not in href and "/update/business" not in href:
            # only business stories
            if "/update/" not in href:
                continue
        title = _clean_text(a.get_text())
        if len(title) < 14:
            continue
        url = _abs_url(base, href)
        if url in seen:
            continue
        seen.add(url)
        out.append(NewsItem(source="thenews", url=url, title=title))
        if len(out) >= 30:
            break
    return out


def parse_dawn_business(html: str) -> list[NewsItem]:
    base = "https://www.dawn.com/"
    soup = BeautifulSoup(html, "lxml")
    out: list[NewsItem] = []
    seen: set[str] = set()
    for a in soup.select("a[href*='/news/']"):
        href = a.get("href", "")
        title = _clean_text(a.get_text())
        if len(title) < 14:
            continue
        url = _abs_url(base, href)
        if url in seen:
            continue
        seen.add(url)
        out.append(NewsItem(source="dawn", url=url, title=title))
        if len(out) >= 30:
            break
    return out


def parse_tribune(html: str) -> list[NewsItem]:
    base = "https://tribune.com.pk/"
    soup = BeautifulSoup(html, "lxml")
    out: list[NewsItem] = []
    seen: set[str] = set()
    for a in soup.select("a[href*='/story/']"):
        href = a.get("href", "")
        title = _clean_text(a.get_text())
        if len(title) < 14:
            continue
        url = _abs_url(base, href)
        if url in seen:
            continue
        seen.add(url)
        out.append(NewsItem(source="tribune", url=url, title=title))
        if len(out) >= 30:
            break
    return out


def parse_propakistani(html: str) -> list[NewsItem]:
    base = "https://propakistani.pk/"
    soup = BeautifulSoup(html, "lxml")
    out: list[NewsItem] = []
    seen: set[str] = set()
    for h in soup.find_all(["h2", "h3"]):
        a = h.find("a", href=True)
        if not a:
            continue
        href = a["href"]
        title = _clean_text(a.get_text())
        if len(title) < 14:
            continue
        url = _abs_url(base, href)
        if url in seen:
            continue
        seen.add(url)
        out.append(NewsItem(source="propakistani", url=url, title=title))
        if len(out) >= 30:
            break
    return out


SOURCES: dict[str, tuple[str, Callable[[str], list[NewsItem]]]] = {
    "brecorder": ("https://www.brecorder.com/", parse_brecorder),
    "thenews": ("https://www.thenews.pk/update/business", parse_thenews_business),
    "dawn": ("https://www.dawn.com/business", parse_dawn_business),
    "tribune": ("https://tribune.com.pk/", parse_tribune),
    "propakistani": ("https://propakistani.pk/category/business/", parse_propakistani),
}


# Official / common RSS endpoints (XML feeds — often accessible when homepages return 403).
RSS_FEEDS: dict[str, tuple[str, ...]] = {
    "dawn": ("https://www.dawn.com/feeds/business",),
    "tribune": (
        "https://tribune.com.pk/feed/",
        "https://www.tribune.com.pk/feed/",
        "https://tribune.com.pk/rss/",
    ),
    "propakistani": ("https://propakistani.pk/feed/",),
    "thenews": ("https://www.thenews.pk/rss/thenews_feed.xml",),
    "brecorder": ("https://www.brecorder.com/feed/",),
}


def _rss_published_at(entry: object) -> datetime | None:
    pub = entry.get("published")
    if pub:
        try:
            dt = parsedate_to_datetime(pub)
            if dt.tzinfo:
                dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
            return dt
        except (TypeError, ValueError, OverflowError):
            pass
    tup = entry.get("published_parsed") or entry.get("updated_parsed")
    if tup:
        try:
            return datetime.utcfromtimestamp(mktime(tup))
        except (TypeError, ValueError, OverflowError):
            pass
    return None


def _parse_rss_feed(xml: str, source_key: str) -> list[NewsItem]:
    parsed = feedparser.parse(xml)
    out: list[NewsItem] = []
    for entry in getattr(parsed, "entries", []) or []:
        title = _clean_text(entry.get("title"))
        link = (entry.get("link") or entry.get("id") or "").strip()
        if not link or not title or len(title) < 8:
            continue
        summary_html = entry.get("summary") or entry.get("description") or ""
        summary_plain = _clean_text(
            BeautifulSoup(summary_html, "lxml").get_text(" ", strip=True) if summary_html else "",
        )
        published_at = _rss_published_at(entry)
        out.append(
            NewsItem(
                source=source_key,
                url=link,
                title=title,
                summary=(summary_plain[:500] if summary_plain else None),
                published_at=published_at,
            ),
        )
        if len(out) >= 40:
            break
    return out


async def _fetch_news_rss() -> list[NewsItem]:
    items: list[NewsItem] = []
    seen: set[str] = set()
    rss_headers = {
        "Accept": (
            "application/rss+xml,application/atom+xml,application/xml,text/xml;q=0.9,*/*;q=0.8"
        ),
    }
    async with make_client(headers=rss_headers) as client:
        for name, urls in RSS_FEEDS.items():
            last_exc: Exception | None = None
            ok = False
            for url in urls:
                try:
                    xml = await fetch_text(client, url)
                    for it in _parse_rss_feed(xml, name):
                        if it.url in seen:
                            continue
                        seen.add(it.url)
                        items.append(it)
                    ok = True
                    break
                except Exception as exc:  # noqa: BLE001
                    last_exc = exc
            if not ok:
                logger.warning(
                    "RSS fetch failed for %s after %d URL(s): %s",
                    name,
                    len(urls),
                    last_exc,
                )
    logger.info("News RSS ok: %d items across %d feeds", len(items), len(RSS_FEEDS))
    return items


async def _fetch_news_html() -> list[NewsItem]:
    """Fetch news by scraping outlet HTML listing pages."""
    items: list[NewsItem] = []
    seen: set[str] = set()
    async with make_client() as client:
        for name, (url, parser) in SOURCES.items():
            try:
                html = await fetch_text(client, url)
                for it in parser(html):
                    if it.url in seen:
                        continue
                    seen.add(it.url)
                    items.append(it)
            except Exception as exc:  # noqa: BLE001
                logger.warning("News fetch failed for %s: %s", name, exc)
    logger.info("News scrape ok: %d total items across %d sources", len(items), len(SOURCES))
    return items


async def fetch_news() -> list[NewsItem]:
    """News ingest: RSS feeds or HTML listings (see MARKET_NEWS_MODE)."""
    mode = (settings.market_news_mode or "html").strip().lower()
    if mode == "rss":
        return await _fetch_news_rss()
    if mode != "html":
        logger.warning(
            "Unknown MARKET_NEWS_MODE=%r; falling back to html",
            settings.market_news_mode,
        )
    return await _fetch_news_html()


# --- Tagging / impact heuristics -------------------------------------------

_TAG_KEYWORDS = {
    "energy": [r"\boil\b", r"\bbrent\b", r"\bwti\b", r"\bcrude\b", r"\bpetrol\b", r"\bdiesel\b", r"\blng\b", r"\bgas\b"],
    "psx": [r"\bpsx\b", r"\bkse[- ]?100\b", r"\bbenchmark\b", r"\bequities?\b", r"\bbourse\b", r"\bstock\b"],
    "hormuz": [r"\bhormuz\b", r"\bgulf\b", r"\bmiddle east\b", r"\bisrael\b", r"\biran\b"],
    "rates": [r"\bsbp\b", r"\bpolicy rate\b", r"\bmonetary\b", r"\bt[- ]?bill\b", r"\bkibor\b", r"\binflation\b"],
    "fx": [r"\brupee\b", r"\bpkr\b", r"\bdollar\b", r"\busd\b", r"\bsbp reserves\b"],
    "fiscal": [r"\bimf\b", r"\bbudget\b", r"\btax\b", r"\bsubsidy\b", r"\bdeficit\b"],
    "fertilizer": [r"\bfertili[sz]er\b", r"\bdap\b", r"\burea\b", r"\bffc\b", r"\befert\b"],
    "auto": [r"\bauto\b", r"\bcar sales\b", r"\bsuzuki\b", r"\btoyota\b", r"\bhonda\b", r"\bindus motor\b"],
    "tech": [r"\bit exports\b", r"\bsoftware\b", r"\bsystems limited\b"],
    "crypto": [r"\bbitcoin\b", r"\bbtc\b", r"\bcrypto\b", r"\bethereum\b"],
    "gold": [r"\bgold\b", r"\bbullion\b"],
}

_BULLISH = [
    r"\bsurge\b", r"\brally\b", r"\bgain\b", r"\brebound\b", r"\bpeace\b", r"\bdeal\b", r"\beases?\b",
    r"\beasing\b", r"\bup\b", r"\bclimb\b", r"\brises?\b", r"\bjumps?\b", r"\bbull\b", r"\brecord\b",
    r"\beconomic recovery\b",
]
_BEARISH = [
    r"\bplunge\b", r"\bsink\b", r"\bdrops?\b", r"\bfalls?\b", r"\bcrash\b", r"\bslip\b", r"\bblockade\b",
    r"\battack\b", r"\bwar\b", r"\bcrisis\b", r"\bdefault\b", r"\bdownturn\b", r"\bbear\b", r"\bdecline\b",
    r"\bhike\b",
]

_SYMBOL_HINTS = {
    "OGDC": [r"\bogdc\b", r"oil & gas dev"],
    "PPL": [r"\bppl\b", r"pak petroleum"],
    "MARI": [r"\bmari\b"],
    "POL": [r"\bpak oilfields\b", r"\bpol\b"],
    "PSO": [r"\bpso\b", r"pakistan state oil"],
    "FFC": [r"\bffc\b", r"fauji fert"],
    "EFERT": [r"\befert\b", r"engro fert"],
    "ENGRO": [r"\bengro\b"],
    "MCB": [r"\bmcb\b", r"mcb bank"],
    "MEBL": [r"\bmebl\b", r"meezan"],
    "UBL": [r"\bubl\b", r"united bank"],
    "HBL": [r"\bhbl\b", r"habib bank"],
    "NBP": [r"\bnbp\b", r"national bank"],
    "HUBC": [r"\bhubc\b", r"hub power"],
    "SYS": [r"systems limited"],
    "LUCK": [r"\bluck\b", r"lucky cement"],
    "DGKC": [r"\bdgkc\b", r"d.?g.?k.?cement"],
    "PIA": [r"\bpia\b", r"pakistan international airlines"],
    "BTC": [r"\bbtc\b", r"bitcoin"],
    "GOLD": [r"\bgold\b", r"\bbullion\b"],
    "BRENT": [r"\bbrent\b"],
    "WTI": [r"\bwti\b"],
}


def tag_item(item: NewsItem) -> dict:
    """Returns dict(tags=[...], impact='bullish|bearish|neutral', related_symbols=[...])."""
    text = (item.title + " " + (item.summary or "")).lower()
    tags: list[str] = []
    for tag, kws in _TAG_KEYWORDS.items():
        if any(re.search(p, text) for p in kws):
            tags.append(tag)

    bull_hits = sum(1 for p in _BULLISH if re.search(p, text))
    bear_hits = sum(1 for p in _BEARISH if re.search(p, text))
    if bull_hits > bear_hits:
        impact = "bullish"
    elif bear_hits > bull_hits:
        impact = "bearish"
    else:
        impact = "neutral"

    syms: list[str] = []
    for sym, patterns in _SYMBOL_HINTS.items():
        if any(re.search(p, text) for p in patterns):
            syms.append(sym)

    return {"tags": tags, "impact": impact, "related_symbols": syms}
