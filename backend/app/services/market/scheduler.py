"""APScheduler glue — schedules the market ingestion cycles.

Schedule (Asia/Karachi):
  * Every 10 min during PSX trading hours (Mon-Fri 09:30-15:45) — PSX-only refresh
  * 16:30 daily — full ingest (PSX EOD + optional NCCPL/Global + News per MARKET_* settings)
  * 08:00 daily — pre-market refresh (same full ingest hook)

News uses MARKET_NEWS_MODE (rss vs html). NCCPL / Yahoo+CoinGecko runs can be skipped via env flags.
"""
from __future__ import annotations

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from .orchestrator import run_full_ingest, run_psx_only

logger = logging.getLogger(__name__)

_TZ = "Asia/Karachi"
_scheduler: AsyncIOScheduler | None = None


def start_scheduler() -> AsyncIOScheduler:
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        return _scheduler

    sched = AsyncIOScheduler(timezone=_TZ)

    sched.add_job(
        run_psx_only,
        CronTrigger(day_of_week="mon-fri", hour="9-15", minute="*/10", timezone=_TZ),
        id="psx_intraday",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    sched.add_job(
        run_full_ingest,
        CronTrigger(hour=16, minute=30, timezone=_TZ),
        id="full_eod",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    sched.add_job(
        run_full_ingest,
        CronTrigger(hour=8, minute=0, timezone=_TZ),
        id="pre_market",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    sched.start()
    _scheduler = sched
    logger.info("Market scheduler started (intra-day + 08:00 + 16:30 PKT)")
    return sched


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Market scheduler stopped")
        _scheduler = None
