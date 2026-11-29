"""
Background monitoring scheduler for AIRGUARD.
Runs background checks every 60 seconds to:
1. Dispatch 60-minute scheduled AQI reports.
2. Detect threshold breaches (AQI >= 101 or Unhealthy/Poor/Severe/Hazardous) and send urgent email alerts.
3. Record all AlertEvents and NotificationJobs in the database for accurate history tracking.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone, timedelta
from typing import Optional
import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.database.session import async_session_factory
from app.models import (
    User, MonitoringPreference, MonitoringState, SavedLocation,
    AlertEvent, NotificationJob,
)
from app.services.air_quality_service import AirQualityService
from app.notifications.service import NotificationService

logger = structlog.get_logger(__name__)

scheduler: Optional[AsyncIOScheduler] = None


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


UNHEALTHY_CATEGORIES = {
    "Unhealthy for Sensitive Groups",
    "Moderately Polluted",
    "Poor",
    "Unhealthy",
    "Very Poor",
    "Very Unhealthy",
    "Severe",
    "Hazardous",
}


async def check_active_monitors() -> None:
    """
    Periodic job that iterates over all active monitoring subscriptions.
    Evaluates current AQI, sends urgent alerts if unhealthy, and sends 60-minute reports.
    """
    logger.debug("Running background monitor check")
    async with async_session_factory() as db:
        try:
            # Query enabled preferences for active users
            query = (
                select(MonitoringPreference)
                .join(User, MonitoringPreference.user_id == User.id)
                .where(
                    MonitoringPreference.is_enabled.is_(True),
                    User.is_active.is_(True),
                )
                .options(
                    selectinload(MonitoringPreference.user),
                    selectinload(MonitoringPreference.monitoring_location),
                )
            )
            result = await db.execute(query)
            preferences = list(result.scalars())

            now = _utcnow()
            aq_service = AirQualityService(db)
            notification_svc = NotificationService(db)

            for pref in preferences:
                try:
                    user = pref.user
                    if not user or not user.email:
                        continue

                    # Determine monitored location
                    location: Optional[SavedLocation] = pref.monitoring_location
                    if not location:
                        # Fallback to primary saved location
                        loc_query = select(SavedLocation).where(
                            SavedLocation.user_id == user.id,
                            SavedLocation.is_primary.is_(True),
                        )
                        location = await db.scalar(loc_query)

                    if not location:
                        # Try any saved location
                        any_loc_query = select(SavedLocation).where(
                            SavedLocation.user_id == user.id
                        ).limit(1)
                        location = await db.scalar(any_loc_query)

                    if not location:
                        # User hasn't saved a location yet
                        continue

                    # Fetch or initialize MonitoringState
                    state = await db.scalar(
                        select(MonitoringState).where(MonitoringState.user_id == user.id)
                    )
                    if not state:
                        state = MonitoringState(user_id=user.id)
                        db.add(state)
                        await db.flush()

                    # Fetch fresh AQI for this location
                    lat = float(location.latitude)
                    lon = float(location.longitude)
                    loc_name = location.display_name or location.name or f"Lat: {lat:.2f}, Lon: {lon:.2f}"

                    try:
                        aq_data = await aq_service.get_current(lat, lon, location_name=loc_name)
                    except Exception as exc:
                        logger.warning("Failed to fetch AQI in scheduler", user_id=str(user.id), error=str(exc))
                        state.last_error = str(exc)
                        continue

                    if not aq_data or not aq_data.data or aq_data.data.aqi_value is None:
                        continue

                    current_aqi = aq_data.data.aqi_value
                    current_category = aq_data.data.aqi_category or "Unknown"
                    aqi_system = aq_data.data.aqi_index_system or "US_EPA"
                    pollutants = aq_data.data.pollutants or []

                    state.last_aqi = current_aqi
                    state.last_aqi_category = current_category
                    state.last_reading_at = now
                    state.last_error = None

                    # -------------------------------------------------------------
                    # 1. Urgent Threshold-Based Alerts (Unhealthy / Poor / Severe)
                    # -------------------------------------------------------------
                    is_unhealthy = (
                        current_aqi >= pref.aqi_threshold
                        or current_aqi >= 101
                        or current_category in UNHEALTHY_CATEGORIES
                    )

                    if is_unhealthy and pref.notify_email:
                        cooldown_secs = max(pref.cooldown_minutes, 15) * 60
                        time_since_last_alert = (
                            (now - state.last_alert_at).total_seconds()
                            if state.last_alert_at
                            else 999999
                        )

                        category_escalated = (
                            state.last_aqi_category is not None
                            and state.last_aqi_category != current_category
                            and current_aqi > (state.last_aqi or 0)
                        )

                        if time_since_last_alert >= cooldown_secs or category_escalated:
                            hour_bucket = now.strftime("%Y-%m-%d-%H")
                            idempotency_key = f"{user.id}:{lat:.3f}:{lon:.3f}:{current_aqi}:{current_category}:{hour_bucket}"

                            # Check if idempotency key already exists
                            existing_alert = await db.scalar(
                                select(AlertEvent).where(AlertEvent.idempotency_key == idempotency_key)
                            )
                            if not existing_alert:
                                alert = AlertEvent(
                                    user_id=user.id,
                                    event_type="threshold_crossed",
                                    aqi_value=current_aqi,
                                    aqi_category=current_category,
                                    aqi_index_system=aqi_system,
                                    location_name=loc_name,
                                    latitude=lat,
                                    longitude=lon,
                                    idempotency_key=idempotency_key,
                                    created_at=now,
                                )
                                db.add(alert)
                                await db.flush()

                                job = NotificationJob(
                                    alert_event_id=alert.id,
                                    user_id=user.id,
                                    channel="email",
                                    recipient=user.email,
                                    status="pending",
                                    scheduled_at=now,
                                )
                                db.add(job)
                                await db.flush()

                                logger.info(
                                    "Scheduler dispatching urgent AQI alert email",
                                    user=user.email,
                                    aqi=current_aqi,
                                    category=current_category,
                                    location=loc_name,
                                )
                                delivery_res = await notification_svc.send_alert_notification(
                                    job=job,
                                    alert=alert,
                                    user_full_name=user.full_name,
                                    location_name=loc_name,
                                    pollutants=pollutants,
                                )
                                if delivery_res.success:
                                    state.last_alert_at = now
                                    logger.info("Urgent AQI alert delivered successfully", to=user.email)
                                else:
                                    logger.warning("Urgent AQI alert email failed", error=delivery_res.error, to=user.email)

                    # -------------------------------------------------------------
                    # 2. Scheduled 60-minute Periodic Report
                    # -------------------------------------------------------------
                    interval_secs = max(pref.interval_minutes, 60) * 60
                    time_since_last_report = (
                        (now - state.last_report_sent_at).total_seconds()
                        if state.last_report_sent_at
                        else 999999
                    )

                    if time_since_last_report >= interval_secs and pref.notify_email:
                        logger.info(
                            "Scheduler dispatching 60-min report email",
                            user=user.email,
                            location=loc_name,
                            aqi=current_aqi,
                        )
                        report_res = await notification_svc.send_hourly_report_notification(
                            recipient_email=user.email,
                            user_full_name=user.full_name,
                            location_name=loc_name,
                            aqi=current_aqi,
                            category=current_category,
                            aqi_system=aqi_system,
                            pollutants=pollutants,
                        )
                        if report_res.success:
                            state.last_report_sent_at = now
                            pref.last_check_at = now
                            pref.next_check_at = now + timedelta(minutes=pref.interval_minutes)
                            logger.info("60-minute AQI report email delivered successfully", to=user.email)

                    await db.commit()
                except Exception as user_err:
                    await db.rollback()
                    logger.warning("Error processing monitoring for subscriber", user_id=str(pref.user_id), error=str(user_err))

        except Exception as e:
            await db.rollback()
            logger.error("Error in background monitoring job", error=str(e), exc_info=True)


def start_scheduler() -> AsyncIOScheduler:
    """Initialize and start the APScheduler background worker."""
    global scheduler
    if scheduler is not None and scheduler.running:
        return scheduler

    scheduler = AsyncIOScheduler(timezone="UTC")
    # Check every 60 seconds
    scheduler.add_job(
        check_active_monitors,
        "interval",
        seconds=60,
        id="airguard_monitor_job",
        replace_existing=True,
        max_instances=1,
    )
    scheduler.start()
    logger.info("AIRGUARD background monitoring scheduler started successfully (60s check interval)")
    return scheduler


def shutdown_scheduler() -> None:
    """Stop the scheduler gracefully."""
    global scheduler
    if scheduler and scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("AIRGUARD background monitoring scheduler stopped")
