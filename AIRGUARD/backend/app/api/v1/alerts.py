"""Alerts API endpoints."""
from __future__ import annotations

import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_verified_user
from app.database.session import get_db_session
from app.models import User, AlertEvent, NotificationJob, NotificationDelivery
from app.schemas.air_quality import (
    AlertEventResponse, AlertDetailResponse, AlertsListResponse,
    NotificationDeliveryResponse, TestAlertRequest,
)

router = APIRouter()


def _job_to_delivery_response(job: NotificationJob) -> NotificationDeliveryResponse:
    return NotificationDeliveryResponse(
        id=str(job.id),
        channel=job.channel,
        recipient=job.recipient[:3] + "***" if job.channel == "email" else job.recipient[:4] + "****",
        status=job.status,
        provider=job.provider,
        attempt_count=job.attempt_count,
        last_error=job.last_error,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


def _alert_to_response(alert: AlertEvent) -> AlertEventResponse:
    channels = list({job.channel for job in (alert.notification_jobs or [])})
    return AlertEventResponse(
        id=str(alert.id),
        event_type=alert.event_type,
        aqi_value=alert.aqi_value,
        aqi_category=alert.aqi_category,
        aqi_index_system=alert.aqi_index_system,
        location_name=alert.location_name,
        created_at=alert.created_at,
        channels_notified=channels,
    )


@router.get("", response_model=AlertsListResponse)
async def list_alerts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    channel: Optional[str] = Query(None, pattern=r"^(email|sms)$"),
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> AlertsListResponse:
    offset = (page - 1) * page_size

    total = await db.scalar(
        select(func.count(AlertEvent.id)).where(AlertEvent.user_id == current_user.id)
    )

    result = await db.execute(
        select(AlertEvent)
        .where(AlertEvent.user_id == current_user.id)
        .options(selectinload(AlertEvent.notification_jobs))
        .order_by(AlertEvent.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    alerts = list(result.scalars())

    return AlertsListResponse(
        items=[_alert_to_response(a) for a in alerts],
        total=total or 0,
        page=page,
        page_size=page_size,
    )


@router.get("/{alert_id}", response_model=AlertDetailResponse)
async def get_alert(
    alert_id: str,
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> AlertDetailResponse:
    try:
        aid = uuid.UUID(alert_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid alert ID")

    result = await db.execute(
        select(AlertEvent)
        .where(AlertEvent.id == aid, AlertEvent.user_id == current_user.id)
        .options(selectinload(AlertEvent.notification_jobs).selectinload(NotificationJob.deliveries))
    )
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    return AlertDetailResponse(
        alert=_alert_to_response(alert),
        deliveries=[_job_to_delivery_response(j) for j in (alert.notification_jobs or [])],
    )


@router.post("/test")
async def send_test_alert(
    data: TestAlertRequest,
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Send a test notification on explicit user request."""
    from app.notifications.service import NotificationService
    from app.core.config import settings

    ns = NotificationService(db)
    results = {}

    if data.channel in ("email", "both") and current_user.is_email_verified:
        if not settings.is_email_configured:
            results["email"] = "Email provider not configured"
        else:
            from app.notifications.templates import alert_email_html
            html = alert_email_html(
                full_name=current_user.full_name,
                location="Delhi (Test Location)",
                aqi=150,
                category="Moderately Polluted",
                aqi_system="US_EPA (TEST)",
                provider="AIRGUARD Diagnostic Test",
                measurement_time="Test Notification",
                pollutants=[
                    {"display_name": "PM2.5 (Simulated)", "value": 65.2, "unit": "μg/m³"},
                    {"display_name": "PM10 (Simulated)", "value": 110.0, "unit": "μg/m³"},
                ],
                precautions=["This is a diagnostic test alert. Your email notification pipeline is fully operational!"],
                color="#f59e0b",
            )
            from app.notifications.providers import get_email_provider
            ep = get_email_provider()
            result = await ep.send(
                to_email=current_user.email,
                subject="[TEST] AIRGUARD Alert Notification Test",
                html_body=html,
            )
            results["email"] = "sent" if result.success else f"failed: {result.error}"

    if data.channel in ("sms", "both") and current_user.is_phone_verified and current_user.phone:
        if not settings.is_sms_configured:
            results["sms"] = "SMS provider not configured"
        else:
            from app.notifications.providers import get_sms_provider
            sp = get_sms_provider()
            test_msg = (
                f"[TEST] AIRGUARD: This is a test alert. AQI would be shown here. "
                f"Your alerts are working. — AIRGUARD"
            )
            result = await sp.send_alert(current_user.phone, test_msg)
            results["sms"] = "sent" if result.success else f"failed: {result.error}"

    return {
        "message": "Test notification(s) processed",
        "results": results,
        "note": "This is a test notification. No real AQI data was used.",
    }
