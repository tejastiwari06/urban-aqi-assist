"""Air quality API endpoints."""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
import structlog

from app.api.dependencies import get_verified_user
from app.database.session import get_db_session, async_session_factory
from app.models import User, AlertEvent, NotificationJob, MonitoringState
from app.services.air_quality_service import AirQualityService
from app.schemas.air_quality import (
    CurrentAQIResponse, ForecastResponse, HistoryResponse,
)
from app.notifications.service import NotificationService
from app.notifications.providers import get_email_provider
from app.providers.air_quality import aqi_category_color
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

logger = structlog.get_logger(__name__)
_LAST_ALERT_SENT: dict[str, datetime] = {}

router = APIRouter()


async def trigger_aqi_alert(
    user_id: str,
    user_email: str,
    user_name: str,
    aqi: int,
    category: str,
    aqi_system: str,
    location: str,
    pollutants: list,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
) -> None:
    """
    Send automatic email alert when AQI is Unhealthy/Poor/Severe/Hazardous.
    Records AlertEvent, NotificationJob, and NotificationDelivery in PostgreSQL.
    """
    if aqi < 101:
        return

    now = datetime.now(timezone.utc)
    key = f"{user_id}:{category}"
    last_sent = _LAST_ALERT_SENT.get(key)

    # 15 minute cooldown per category to prevent email flooding while keeping testing responsive
    if last_sent and (now - last_sent).total_seconds() < 900:
        logger.info("Alert cooldown active (15 min)", user=user_email, category=category)
        return

    _LAST_ALERT_SENT[key] = now

    async with async_session_factory() as db:
        try:
            uid = uuid.UUID(user_id)
            hour_bucket = now.strftime("%Y-%m-%d-%H")
            idempotency_key = f"{user_id}:{category}:{hour_bucket}"

            alert = await db.scalar(
                select(AlertEvent).where(AlertEvent.idempotency_key == idempotency_key)
            )
            if not alert:
                alert = AlertEvent(
                    user_id=uid,
                    event_type="threshold_crossed",
                    aqi_value=aqi,
                    aqi_category=category,
                    aqi_index_system=aqi_system,
                    location_name=location,
                    latitude=lat,
                    longitude=lon,
                    idempotency_key=idempotency_key,
                    created_at=now,
                )
                db.add(alert)
                await db.flush()

            job = NotificationJob(
                alert_event_id=alert.id,
                user_id=uid,
                channel="email",
                recipient=user_email,
                status="pending",
                scheduled_at=now,
            )
            db.add(job)
            await db.flush()

            svc = NotificationService(db)
            delivery_res = await svc.send_alert_notification(
                job=job,
                alert=alert,
                user_full_name=user_name,
                location_name=location,
                pollutants=pollutants,
            )

            # Update monitoring state
            state = await db.scalar(
                select(MonitoringState).where(MonitoringState.user_id == uid)
            )
            if not state:
                state = MonitoringState(user_id=uid)
                db.add(state)
            state.last_aqi = aqi
            state.last_aqi_category = category
            state.last_alert_at = now
            state.last_reading_at = now

            await db.commit()

            if delivery_res.success:
                logger.info("AQI alert email successfully delivered to recipient!", to=user_email, aqi=aqi, category=category)
            else:
                logger.warning("AQI alert email dispatch failed", error=delivery_res.error, to=user_email)

        except Exception as e:
            await db.rollback()
            logger.error("Error saving alert to DB", error=str(e), exc_info=True)


@router.get("/current", response_model=CurrentAQIResponse)
async def get_current_air_quality(
    lat: float = Query(..., ge=-90, le=90, description="Latitude"),
    lon: float = Query(..., ge=-180, le=180, description="Longitude"),
    location_name: Optional[str] = Query(None, max_length=255),
    force_refresh: bool = Query(False),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> CurrentAQIResponse:
    """Get current air quality for a location. Returns real provider data only."""
    svc = AirQualityService(db)
    result = await svc.get_current(lat, lon, location_name=location_name, force_refresh=force_refresh)

    # Automatically trigger email alert if AQI is Unhealthy (>= 101)
    if result.data and result.data.aqi_value and result.data.aqi_value >= 101:
        resolved_name = location_name or result.data.location_name or f"Lat: {lat:.2f}, Lon: {lon:.2f}"
        background_tasks.add_task(
            trigger_aqi_alert,
            user_id=str(current_user.id),
            user_email=current_user.email,
            user_name=current_user.full_name,
            aqi=result.data.aqi_value,
            category=result.data.aqi_category or "Unhealthy",
            aqi_system=result.data.aqi_index_system or "US_EPA",
            location=resolved_name,
            pollutants=result.data.pollutants or [],
            lat=lat,
            lon=lon,
        )

    return result


@router.get("/forecast", response_model=ForecastResponse)
async def get_forecast(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    hours: int = Query(48, ge=1, le=120),
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> ForecastResponse:
    """Get air quality forecast. Clearly labeled as model-based estimates."""
    svc = AirQualityService(db)
    result = await svc.get_forecast(lat, lon, hours=hours)
    if not result:
        raise HTTPException(
            status_code=503,
            detail="Forecast data is currently unavailable. Please try again later.",
        )
    return result


@router.get("/history", response_model=HistoryResponse)
async def get_history(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    days: int = Query(7, ge=1, le=30, description="Number of days of history"),
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> HistoryResponse:
    """Get air quality history."""
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=days)

    svc = AirQualityService(db)
    result = await svc.get_history(lat, lon, start, end)

    if not result:
        raise HTTPException(
            status_code=503,
            detail="Historical data is currently unavailable.",
        )
    return result
