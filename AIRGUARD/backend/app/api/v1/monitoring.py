"""Monitoring preferences API."""
from __future__ import annotations

import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_verified_user
from app.database.session import get_db_session
from app.models import User, MonitoringPreference, MonitoringState, SavedLocation
from app.schemas.air_quality import MonitoringPreferencesUpdate, MonitoringStatusResponse, LocationResponse

router = APIRouter()


@router.get("/status", response_model=MonitoringStatusResponse)
async def get_monitoring_status(
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> MonitoringStatusResponse:
    pref = await db.scalar(
        select(MonitoringPreference).where(MonitoringPreference.user_id == current_user.id)
    )
    if not pref:
        raise HTTPException(status_code=404, detail="Monitoring preferences not found")

    state = await db.scalar(
        select(MonitoringState).where(MonitoringState.user_id == current_user.id)
    )

    loc_response = None
    if pref.monitoring_location_id:
        loc = await db.get(SavedLocation, pref.monitoring_location_id)
        if loc:
            loc_response = LocationResponse(
                id=str(loc.id),
                name=loc.name,
                display_name=loc.display_name,
                latitude=float(loc.latitude),
                longitude=float(loc.longitude),
                city=loc.city,
                state=loc.state,
                country=loc.country,
                country_code=loc.country_code,
                is_primary=loc.is_primary,
                is_current_location=loc.is_current_location,
                created_at=loc.created_at,
            )

    return MonitoringStatusResponse(
        is_enabled=pref.is_enabled,
        monitoring_location=loc_response,
        interval_minutes=pref.interval_minutes,
        aqi_threshold=pref.aqi_threshold,
        notify_email=pref.notify_email,
        notify_sms=pref.notify_sms,
        quiet_hours_start=pref.quiet_hours_start,
        quiet_hours_end=pref.quiet_hours_end,
        cooldown_minutes=pref.cooldown_minutes,
        last_check_at=pref.last_check_at,
        next_check_at=pref.next_check_at,
        last_known_aqi=state.last_aqi if state else None,
        last_known_category=state.last_aqi_category if state else None,
    )


@router.patch("/preferences", response_model=MonitoringStatusResponse)
async def update_monitoring_preferences(
    data: MonitoringPreferencesUpdate,
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> MonitoringStatusResponse:
    pref = await db.scalar(
        select(MonitoringPreference).where(MonitoringPreference.user_id == current_user.id)
    )
    if not pref:
        raise HTTPException(status_code=404, detail="Monitoring preferences not found")

    if data.is_enabled is not None:
        pref.is_enabled = data.is_enabled
    if data.monitoring_location_id is not None:
        try:
            lid = uuid.UUID(data.monitoring_location_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid location ID")
        loc = await db.get(SavedLocation, lid)
        if not loc or loc.user_id != current_user.id:
            raise HTTPException(status_code=404, detail="Location not found")
        pref.monitoring_location_id = lid
    if data.interval_minutes is not None:
        pref.interval_minutes = data.interval_minutes
    if data.aqi_threshold is not None:
        pref.aqi_threshold = data.aqi_threshold
    if data.notify_email is not None:
        pref.notify_email = data.notify_email
    if data.notify_sms is not None:
        pref.notify_sms = data.notify_sms
    if data.quiet_hours_start is not None:
        pref.quiet_hours_start = data.quiet_hours_start
    if data.quiet_hours_end is not None:
        pref.quiet_hours_end = data.quiet_hours_end
    if data.cooldown_minutes is not None:
        pref.cooldown_minutes = data.cooldown_minutes

    await db.commit()

    # Return updated status
    from app.api.v1.monitoring import get_monitoring_status
    return await get_monitoring_status(current_user, db)


@router.post("/enable")
async def enable_monitoring(
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    pref = await db.scalar(
        select(MonitoringPreference).where(MonitoringPreference.user_id == current_user.id)
    )
    if not pref:
        raise HTTPException(status_code=404, detail="Monitoring preferences not found")
    if not pref.monitoring_location_id:
        raise HTTPException(
            status_code=400,
            detail="Please configure a monitoring location before enabling monitoring",
        )
    pref.is_enabled = True
    await db.commit()
    return {"message": "Monitoring enabled", "is_enabled": True}


@router.post("/disable")
async def disable_monitoring(
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    pref = await db.scalar(
        select(MonitoringPreference).where(MonitoringPreference.user_id == current_user.id)
    )
    if not pref:
        raise HTTPException(status_code=404, detail="Monitoring preferences not found")
    pref.is_enabled = False
    await db.commit()
    return {"message": "Monitoring disabled", "is_enabled": False}
