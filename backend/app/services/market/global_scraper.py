"""Global asset feeds — oil, gold, BTC, FX, US indices.

Yahoo: tries the public v7 quote JSON API first; on failure or empty prices,
falls back to **yfinance** (handles Yahoo cookies/crumbs more reliably).

Crypto: CoinGecko simple price API.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime

from .http import fetch_json, make_client

logger = logging.getLogger(__name__)

YAHOO_QUOTE_URL = "https://query1.finance.yahoo.com/v7/finance/quote"

# What we want on the dashboard. Yahoo symbol mapping:
YAHOO_SYMBOLS: dict[str, dict] = {
    "BRENT": {"yahoo": "BZ=F", "name": "Brent Crude (USD/bbl)", "asset_class": "commodity"},
    "WTI": {"yahoo": "CL=F", "name": "WTI Crude (USD/bbl)", "asset_class": "commodity"},
    "GOLD": {"yahoo": "GC=F", "name": "Gold (USD/oz)", "asset_class": "commodity"},
    "SILVER": {"yahoo": "SI=F", "name": "Silver (USD/oz)", "asset_class": "commodity"},
    "DXY": {"yahoo": "DX-Y.NYB", "name": "US Dollar Index", "asset_class": "fx"},
    "USDPKR": {"yahoo": "PKR=X", "name": "USD/PKR", "asset_class": "fx"},
    "SPX": {"yahoo": "^GSPC", "name": "S&P 500", "asset_class": "global_index"},
    "NDX": {"yahoo": "^IXIC", "name": "Nasdaq Composite", "asset_class": "global_index"},
    "VIX": {"yahoo": "^VIX", "name": "CBOE Volatility Idx", "asset_class": "global_index"},
    "US10Y": {"yahoo": "^TNX", "name": "US 10Y Yield", "asset_class": "rate"},
}


COINGECKO_URL = "https://api.coingecko.com/api/v3/simple/price"
CRYPTO_SYMBOLS: dict[str, dict] = {
    "BTC": {"cg_id": "bitcoin", "name": "Bitcoin"},
    "ETH": {"cg_id": "ethereum", "name": "Ethereum"},
    "SOL": {"cg_id": "solana", "name": "Solana"},
    "BNB": {"cg_id": "binancecoin", "name": "BNB"},
}


@dataclass
class GlobalQuote:
    symbol: str
    name: str
    asset_class: str
    last: float | None
    change_abs: float | None
    change_pct: float | None
    volume: float | None
    extra: dict
    source: str
    captured_at: datetime


def _yahoo_via_yfinance_sync() -> list[GlobalQuote]:
    """Fallback when query1 v7 returns 401 — yfinance negotiates cookies/crumbs differently."""
    import math

    import yfinance as yf

    captured_at = datetime.utcnow()
    out: list[GlobalQuote] = []
    for our_symbol, meta in YAHOO_SYMBOLS.items():
        ysym = meta["yahoo"]
        try:
            t = yf.Ticker(ysym)
            hist = t.history(period="15d", auto_adjust=False)
            if hist.empty or "Close" not in hist.columns:
                raise ValueError("empty or invalid history")
            last = float(hist["Close"].iloc[-1])
            prev_close = float(hist["Close"].iloc[-2]) if len(hist) >= 2 else None
            high = float(hist["High"].iloc[-1]) if "High" in hist.columns else None
            low = float(hist["Low"].iloc[-1]) if "Low" in hist.columns else None
            open_px = float(hist["Open"].iloc[-1]) if "Open" in hist.columns else None
            vol = None
            if "Volume" in hist.columns:
                try:
                    v = float(hist["Volume"].iloc[-1])
                    if not math.isnan(v):
                        vol = v
                except (TypeError, ValueError):
                    pass
            change_abs = (last - prev_close) if prev_close is not None else None
            change_pct = (
                ((last - prev_close) / prev_close * 100.0)
                if prev_close not in (None, 0)
                else None
            )
            out.append(GlobalQuote(
                symbol=our_symbol,
                name=meta["name"],
                asset_class=meta["asset_class"],
                last=last,
                change_abs=change_abs,
                change_pct=change_pct,
                volume=vol,
                extra={
                    "high": high,
                    "low": low,
                    "open": open_px,
                    "previous_close": prev_close,
                    "yahoo_symbol": ysym,
                    "provider": "yfinance",
                },
                source="yahoo",
                captured_at=captured_at,
            ))
        except Exception as exc:  # noqa: BLE001
            logger.debug("yfinance failed for %s (%s): %s", our_symbol, ysym, exc)
            out.append(GlobalQuote(
                symbol=our_symbol,
                name=meta["name"],
                asset_class=meta["asset_class"],
                last=None,
                change_abs=None,
                change_pct=None,
                volume=None,
                extra={"yahoo_symbol": ysym, "provider": "yfinance", "error": str(exc)},
                source="yahoo",
                captured_at=captured_at,
            ))
    return out


async def fetch_yahoo() -> list[GlobalQuote]:
    quotes: list[GlobalQuote] = []
    symbols = ",".join(v["yahoo"] for v in YAHOO_SYMBOLS.values())
    try:
        async with make_client(headers={"Accept": "application/json"}) as client:
            data = await fetch_json(client, YAHOO_QUOTE_URL, params={"symbols": symbols})
        results = (data.get("quoteResponse", {}) or {}).get("result", []) or []
        by_yahoo = {r.get("symbol"): r for r in results}
        for our_symbol, meta in YAHOO_SYMBOLS.items():
            row = by_yahoo.get(meta["yahoo"]) or {}
            quotes.append(GlobalQuote(
                symbol=our_symbol,
                name=meta["name"],
                asset_class=meta["asset_class"],
                last=row.get("regularMarketPrice"),
                change_abs=row.get("regularMarketChange"),
                change_pct=row.get("regularMarketChangePercent"),
                volume=row.get("regularMarketVolume"),
                extra={
                    "high": row.get("regularMarketDayHigh"),
                    "low": row.get("regularMarketDayLow"),
                    "open": row.get("regularMarketOpen"),
                    "previous_close": row.get("regularMarketPreviousClose"),
                    "yahoo_symbol": meta["yahoo"],
                },
                source="yahoo",
                captured_at=datetime.utcnow(),
            ))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Yahoo v7 quote API failed: %s", exc)

    usable = any(q.last is not None for q in quotes)
    if not usable:
        try:
            yf_quotes = await asyncio.to_thread(_yahoo_via_yfinance_sync)
            if any(q.last is not None for q in yf_quotes):
                n = sum(1 for q in yf_quotes if q.last is not None)
                logger.info("Yahoo: filled %d/%d symbols via yfinance fallback", n, len(YAHOO_SYMBOLS))
                return yf_quotes
            logger.warning("Yahoo yfinance fallback returned no prices")
        except Exception as exc2:  # noqa: BLE001
            logger.warning("Yahoo yfinance fallback failed: %s", exc2)
    return quotes


async def fetch_crypto() -> list[GlobalQuote]:
    quotes: list[GlobalQuote] = []
    ids = ",".join(v["cg_id"] for v in CRYPTO_SYMBOLS.values())
    try:
        async with make_client(headers={"Accept": "application/json"}) as client:
            data = await fetch_json(
                client,
                COINGECKO_URL,
                params={
                    "ids": ids,
                    "vs_currencies": "usd",
                    "include_24hr_change": "true",
                    "include_24hr_vol": "true",
                },
            )
        for our_symbol, meta in CRYPTO_SYMBOLS.items():
            row = data.get(meta["cg_id"]) or {}
            last = row.get("usd")
            change_pct = row.get("usd_24h_change")
            change_abs = (
                last * change_pct / 100.0 if (last is not None and change_pct is not None) else None
            )
            quotes.append(GlobalQuote(
                symbol=our_symbol,
                name=meta["name"],
                asset_class="crypto",
                last=last,
                change_abs=change_abs,
                change_pct=change_pct,
                volume=row.get("usd_24h_vol"),
                extra={"cg_id": meta["cg_id"]},
                source="coingecko",
                captured_at=datetime.utcnow(),
            ))
    except Exception as exc:  # noqa: BLE001
        logger.warning("CoinGecko fetch failed: %s", exc)
    return quotes


async def fetch_global_assets() -> list[GlobalQuote]:
    out: list[GlobalQuote] = []
    out.extend(await fetch_yahoo())
    out.extend(await fetch_crypto())
    logger.info("Global feed ok: %d quotes", len(out))
    return out
