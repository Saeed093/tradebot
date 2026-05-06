"""Shared HTTP client with retries + sane headers for scrapers.

When MARKET_USE_CLOUDSCRAPER=true, HTML/XML GETs try cloudscraper first (helps some
Cloudflare pages). On 401/403/503, the same URL is retried with httpx (RSS / APIs
that reject the scraper fingerprint).

JSON quote APIs (e.g. Yahoo, CoinGecko) always use httpx — cloudscraper often
gets 401 Unauthorized on those endpoints.
"""
from __future__ import annotations

import asyncio
import logging

import cloudscraper
import httpx
import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.config import settings

logger = logging.getLogger(__name__)

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

DEFAULT_TIMEOUT = httpx.Timeout(20.0, connect=10.0)

_RETRY_EXCEPTIONS = (
    httpx.TimeoutException,
    httpx.NetworkError,
    httpx.HTTPStatusError,
    requests.exceptions.Timeout,
    requests.exceptions.ConnectionError,
    requests.exceptions.HTTPError,
)


def make_client(headers: dict | None = None, timeout: httpx.Timeout | None = None) -> httpx.AsyncClient:
    merged = {**DEFAULT_HEADERS, **(headers or {})}
    return httpx.AsyncClient(headers=merged, timeout=timeout or DEFAULT_TIMEOUT, follow_redirects=True)


def _cloudscraper_session():
    return cloudscraper.create_scraper(
        browser={"browser": "chrome", "platform": "windows", "mobile": False},
    )


def _cloudscraper_get_text_sync(url: str) -> str:
    scraper = _cloudscraper_session()
    r = scraper.get(url, timeout=20)
    r.raise_for_status()
    return r.text


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    retry=retry_if_exception_type(_RETRY_EXCEPTIONS),
    reraise=True,
)
async def fetch_text(client: httpx.AsyncClient, url: str) -> str:
    if settings.market_use_cloudscraper:
        try:
            return await asyncio.to_thread(_cloudscraper_get_text_sync, url)
        except requests.exceptions.HTTPError as exc:
            code = getattr(exc.response, "status_code", None)
            if code in {401, 403, 503}:
                logger.debug(
                    "cloudscraper HTTP %s for %s; retrying with httpx",
                    code,
                    url,
                )
                r = await client.get(url)
                r.raise_for_status()
                return r.text
            raise
    r = await client.get(url)
    r.raise_for_status()
    return r.text


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    retry=retry_if_exception_type(_RETRY_EXCEPTIONS),
    reraise=True,
)
async def fetch_json(client: httpx.AsyncClient, url: str, params: dict | None = None) -> dict | list:
    """Always httpx — Yahoo/CoinGecko JSON endpoints reject cloudscraper sessions (401)."""
    r = await client.get(url, params=params)
    r.raise_for_status()
    return r.json()
