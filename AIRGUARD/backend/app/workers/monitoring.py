"""
Server-side monitoring engine.
Runs as a background worker. Evaluates AQI thresholds and dispatches alerts.
Idempotent — safe to run multiple times without duplicate alerts.
"""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone, timedelta
from typing import List, Optional
import structlog

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.database.session import async_session_factory
from app.models import (
    User, MonitoringPreference, MonitoringState, SavedLocation,
    AlertEvent, NotificationJob, NotificationDelivery,
)
from app.providers.air_quality import classify_in_aqi, classify_us_aqi, aqi_category_color
from app.services.air_quality_service import AirQualityService
from app.notifications.service import NotificationService

logger = structlog.get_logger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


AQI_SEVERITY = {
    "Good": 1,
    "Satisfactory": 2,
    "Moderate": 2,
    "Moderately Polluted": 3,
    "Unhealthy for Sensitive Groups": 3,
    "Poor": 4,
    "Unhealthy": 4,
    "Very Poor": 5,
    "Very Unhealthy": 5,
    "Severe": 6,
    "Hazardous": 6,
}


def _is_in_quiet_hours(
    now: datetime,
    quiet_start: Optional[str],
    quiet_end: Optional[str],
) -> bool:
    """Check if current time is within configured quiet hours."""
    if not quiet_start or not quiet_end:
        return False
    try:
        start_h, start_m = map(int, quiet_start.split(":"))
        end_h, end_m = map(int, quiet_end.split(":"))
        now_minutes = now.hour * 60 + now.minute
        start_minutes = start_h * 60 + start_m
        end_minutes = end_h * 60 + end_m

        if start_minutes <= end_minutes:
            return start_minutes <= now_minutes <= end_minutes
        else:  # Spans midnight
            return now_minutes >= start_minutes or now_minutes <= end_minutes
    except (ValueError, AttributeError):
        return False


def _make_idempotency_key(
    user_id: str,
    location_lat: float,
    location_lon: float,
    aqi: int,
    hour: str,
    event_type: str,
) -> str:
    """Generate a unique idempotency key for an alert event."""
    raw = f"{user_id}:{location_lat:.2f}:{location_lon:.2f}:{aqi}:{hour}:{event_type}"
    return hashlib.sha256(raw.encode()).hexdigest()


class MonitoringEngine:
    """
    Evaluates active monitoring subscriptions and dispatches alerts.
    Designed to run on a schedule (every minute), not on every web request.
    """

    async def run_cycle(self) -> dict:
        """Execute one full monitoring cycle."""
        stats = {
            "subscriptions_evaluated": 0,
            "data_fetches": 0,
            "alerts_created": 0,
            "notifications_queued": 0,
            "errors": 0,
        }

        async with async_session_factory() as db:
            try:
                subscriptions = await self._get_due_subscriptions(db)
                logger.info("Monitoring cycle started", subscriptions=len(subscriptions))

                for pref in subscriptions:
                    stats["subscriptions_evaluated"] += 1
                    try:
                        result = await self._evaluate_subscription(db, pref)
                        stats["data_fetches"] += 1
                        if result.get("alert_created"):
                            stats["alerts_created"] += 1
                            stats["notifications_queued"] += result.get("notifications_queued", 0)
                    except Exception as exc:
                        stats["errors"] += 1
                        logger.error(
                            "Subscription evaluation error",
                            user_id=str(pref.user_id),
                            error=str(exc),
                        )

            except Exception as exc:
                logger.error("Monitoring cycle error", error=str(exc))
                stats["errors"] += 1

        logger.info("Monitoring cycle complete", **stats)
        return stats

    async def _get_due_subscriptions(
        self, db: AsyncSession
    ) -> List[MonitoringPreference]:
        """Get monitoring subscriptions that are due for a check."""
        now = _utcnow()
        result = await db.execute(
            select(MonitoringPreference)
            .where(
                and_(
                    MonitoringPreference.is_enabled.is_(True),
                    MonitoringPreference.monitoring_location_id.isnot(None),
                )
            )
            .join(User, User.id == MonitoringPreference.user_id)
            .where(
                and_(
                    User.is_active.is_(True),
                    User.deleted_at.is_(None),
                    User.is_fully_verified.is_(True),
                )
            )
        )
        all_prefs = list(result.scalars())

        due = []
        for pref in all_prefs:
            if pref.next_check_at is None:
                due.append(pref)
            elif pref.next_check_at.replace(tzinfo=timezone.utc) <= now:
                due.append(pref)

        return due

    async def _evaluate_subscription(
        self, db: AsyncSession, pref: MonitoringPreference
    ) -> dict:
        """Evaluate a single monitoring subscription."""
        now = _utcnow()

        # Get the monitoring location
        location = await db.get(SavedLocation, pref.monitoring_location_id)
        if not location:
            logger.warning("Monitoring location not found", pref_id=str(pref.id))
            return {}

        lat = float(location.latitude)
        lon = float(location.longitude)

        # Fetch air quality data
        aq_service = AirQualityService(db)
        response = await aq_service.get_current(
            lat, lon, location_name=location.display_name or location.name
        )

        # Update last/next check times
        pref.last_check_at = now
        pref.next_check_at = now + timedelta(minutes=pref.interval_minutes)
        await db.flush()

        if not response.data or response.data.aqi_value is None:
            logger.warning(
                "No AQI data for monitoring",
                user_id=str(pref.user_id),
                location=location.name,
            )
            await db.commit()
            return {}

        current_aqi = response.data.aqi_value
        current_category = response.data.aqi_category or "Unknown"

        # Get/update monitoring state
        state = await db.scalar(
            select(MonitoringState).where(MonitoringState.user_id == pref.user_id)
        )
        if not state:
            state = MonitoringState(user_id=pref.user_id)
            db.add(state)

        previous_aqi = state.last_aqi
        previous_category = state.last_aqi_category

        state.last_aqi = current_aqi
        state.last_aqi_category = current_category
        state.last_reading_at = now

        # Determine if alert should fire
        should_alert = False
        event_type = "threshold_crossed"

        if current_aqi >= pref.aqi_threshold:
            if previous_aqi is None or previous_aqi < pref.aqi_threshold:
                # Fresh threshold crossing
                should_alert = True
                event_type = "threshold_crossed"
            elif (
                previous_category and current_category and
                AQI_SEVERITY.get(current_category, 0) > AQI_SEVERITY.get(previous_category, 0)
            ):
                # Escalation within alert zone
                should_alert = True
                event_type = "escalation"

        # Check cooldown
        if should_alert and state.last_alert_at:
            cooldown_end = state.last_alert_at.replace(tzinfo=timezone.utc) + timedelta(minutes=pref.cooldown_minutes)
            if now < cooldown_end:
                should_alert = False
                logger.debug(
                    "Alert suppressed by cooldown",
                    user_id=str(pref.user_id),
                    cooldown_end=cooldown_end.isoformat(),
                )

        # Check quiet hours
        if should_alert and _is_in_quiet_hours(now, pref.quiet_hours_start, pref.quiet_hours_end):
            should_alert = False
            logger.debug("Alert suppressed by quiet hours", user_id=str(pref.user_id))

        result = {}

        if should_alert:
            notifications_queued = await self._create_alert(
                db, pref, state, location, response.data, current_aqi,
                current_category, event_type, now,
            )
            state.last_alert_at = now
            result = {"alert_created": True, "notifications_queued": notifications_queued}

        await db.commit()
        return result

    async def _create_alert(
        self, db: AsyncSession, pref, state, location, aq_data, aqi: int,
        category: str, event_type: str, now: datetime,
    ) -> int:
        """Create an alert event and queue notification jobs."""
        hour_key = now.strftime("%Y%m%d%H")
        idempotency_key = _make_idempotency_key(
            str(pref.user_id), float(location.latitude),
            float(location.longitude), aqi, hour_key, event_type,
        )

        # Check for existing alert with same key (idempotency)
        existing = await db.scalar(
            select(AlertEvent).where(AlertEvent.idempotency_key == idempotency_key)
        )
        if existing:
            logger.debug("Alert already exists (idempotent)", idempotency_key=idempotency_key)
            return 0

        alert = AlertEvent(
            user_id=pref.user_id,
            event_type=event_type,
            aqi_value=aqi,
            aqi_category=category,
            aqi_index_system=aq_data.aqi_index_system,
            location_name=location.display_name or location.name,
            latitude=float(location.latitude),
            longitude=float(location.longitude),
            idempotency_key=idempotency_key,
        )
        db.add(alert)
        await db.flush()

        # Get user for recipient info
        user = await db.get(User, pref.user_id)
        notifications_queued = 0

        if pref.notify_email and user and user.is_email_verified:
            job = NotificationJob(
                alert_event_id=alert.id,
                user_id=pref.user_id,
                channel="email",
                recipient=user.email,
                status="pending",
                max_attempts=3,
            )
            db.add(job)
            notifications_queued += 1

        if pref.notify_sms and user and user.is_phone_verified and user.phone:
            job = NotificationJob(
                alert_event_id=alert.id,
                user_id=pref.user_id,
                channel="sms",
                recipient=user.phone,
                status="pending",
                max_attempts=3,
            )
            db.add(job)
            notifications_queued += 1

        logger.info(
            "Alert created",
            user_id=str(pref.user_id),
            aqi=aqi,
            category=category,
            event_type=event_type,
            notifications=notifications_queued,
        )
        return notifications_queued


class NotificationDispatcher:
    """Processes pending notification jobs."""

    async def dispatch_pending(self) -> dict:
        """Process pending notification jobs with retry logic."""
        stats = {"processed": 0, "succeeded": 0, "failed": 0}

        async with async_session_factory() as db:
            pending_jobs = await db.scalars(
                select(NotificationJob)
                .where(
                    and_(
                        NotificationJob.status.in_(["pending", "retry"]),
                        NotificationJob.attempt_count < NotificationJob.max_attempts,
                    )
                )
                .limit(50)
            )

            notification_svc = NotificationService(db)

            for job in pending_jobs:
                stats["processed"] += 1
                try:
                    alert = await db.get(AlertEvent, job.alert_event_id)
                    if not alert:
                        job.status = "failed"
                        job.last_error = "Alert event not found"
                        await db.commit()
                        continue

                    user = await db.get(User, job.user_id)
                    if not user:
                        job.status = "failed"
                        job.last_error = "User not found"
                        await db.commit()
                        continue

                    job.status = "processing"
                    job.attempt_count += 1
                    job.processed_at = _utcnow()
                    await db.flush()

                    result = await notification_svc.send_alert_notification(
                        job=job,
                        alert=alert,
                        user_full_name=user.full_name,
                        location_name=alert.location_name or "your location",
                    )

                    delivery = NotificationDelivery(
                        job_id=job.id,
                        attempt_number=job.attempt_count,
                        status=result.status,
                        error_message=result.error,
                    )
                    db.add(delivery)

                    if result.success:
                        job.status = "accepted"
                        job.provider_message_id = result.provider_message_id
                        stats["succeeded"] += 1
                    else:
                        from datetime import timedelta
                        backoff = min(300, 30 * (2 ** (job.attempt_count - 1)))
                        job.next_retry_at = _utcnow() + timedelta(seconds=backoff)
                        job.status = "retry" if job.attempt_count < job.max_attempts else "failed"
                        job.last_error = result.error
                        stats["failed"] += 1

                    await db.commit()

                except Exception as exc:
                    logger.error(
                        "Job dispatch error",
                        job_id=str(job.id),
                        error=str(exc),
                    )
                    job.status = "failed"
                    job.last_error = str(exc)
                    await db.commit()
                    stats["failed"] += 1

        return stats


monitoring_engine = MonitoringEngine()
notification_dispatcher = NotificationDispatcher()
