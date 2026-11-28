"""
Background worker using APScheduler.
Runs monitoring and notification dispatch jobs on a schedule.
"""
from __future__ import annotations

import asyncio
import signal
import sys
import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.core.config import settings
from app.core.logging import configure_logging
from app.workers.monitoring import monitoring_engine, notification_dispatcher

configure_logging()
logger = structlog.get_logger(__name__)


async def run_monitoring_cycle() -> None:
    logger.info("Starting monitoring cycle")
    try:
        stats = await monitoring_engine.run_cycle()
        logger.info("Monitoring cycle complete", **stats)
    except Exception as exc:
        logger.error("Monitoring cycle failed", error=str(exc))


async def run_notification_dispatch() -> None:
    logger.info("Starting notification dispatch")
    try:
        stats = await notification_dispatcher.dispatch_pending()
        logger.info("Notification dispatch complete", **stats)
    except Exception as exc:
        logger.error("Notification dispatch failed", error=str(exc))


async def main() -> None:
    scheduler = AsyncIOScheduler()

    # Monitoring: check subscriptions every minute
    scheduler.add_job(
        run_monitoring_cycle,
        trigger=IntervalTrigger(seconds=settings.MONITORING_WORKER_POLL_INTERVAL),
        id="monitoring_cycle",
        name="Monitoring Engine",
        max_instances=1,
        coalesce=True,
    )

    # Notification dispatch: every 30 seconds
    scheduler.add_job(
        run_notification_dispatch,
        trigger=IntervalTrigger(seconds=30),
        id="notification_dispatch",
        name="Notification Dispatcher",
        max_instances=1,
        coalesce=True,
    )

    scheduler.start()
    logger.info(
        "Background worker started",
        monitoring_interval=settings.MONITORING_WORKER_POLL_INTERVAL,
    )

    # Graceful shutdown
    loop = asyncio.get_event_loop()

    def _shutdown(sig: signal.Signals) -> None:
        logger.info("Shutdown signal received", signal=sig.name)
        scheduler.shutdown(wait=False)
        loop.stop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _shutdown, sig)

    try:
        await asyncio.Event().wait()  # Run until signal
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        scheduler.shutdown(wait=True)
        logger.info("Worker stopped")


if __name__ == "__main__":
    asyncio.run(main())
