"""Settings API endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_verified_user
from app.database.session import get_db_session
from app.models import User, MonitoringPreference, UserNotificationConsent
from app.schemas.air_quality import SettingsResponse, ProfileUpdate
from app.core.config import settings

router = APIRouter()


@router.get("", response_model=SettingsResponse)
async def get_settings(
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> SettingsResponse:
    from app.api.v1.monitoring import get_monitoring_status
    monitoring = await get_monitoring_status(current_user, db)

    consents = await db.scalars(
        select(UserNotificationConsent).where(UserNotificationConsent.user_id == current_user.id)
    )
    consent_dict = {}
    for c in consents:
        consent_dict[f"{c.channel}_{c.purpose}"] = c.is_consented

    return SettingsResponse(
        profile={
            "id": str(current_user.id),
            "full_name": current_user.full_name,
            "email": current_user.email,
            "phone": current_user.phone,
            "is_email_verified": current_user.is_email_verified,
            "is_phone_verified": current_user.is_phone_verified,
            "created_at": current_user.created_at.isoformat(),
        },
        monitoring=monitoring,
        notification_consents=consent_dict,
        email_configured=settings.is_email_configured,
        sms_configured=settings.is_sms_configured,
        google_air_quality_configured=settings.is_google_air_quality_configured,
    )


@router.patch("/profile")
async def update_profile(
    data: ProfileUpdate,
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    if data.full_name is not None:
        current_user.full_name = data.full_name.strip()
    await db.commit()
    return {"message": "Profile updated successfully"}


@router.delete("/account")
async def delete_account(
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Soft-delete user account and anonymize personal data."""
    from datetime import datetime, timezone
    from sqlalchemy import update
    from app.models import UserSession

    # Revoke all sessions
    await db.execute(
        update(UserSession)
        .where(UserSession.user_id == current_user.id, UserSession.is_active.is_(True))
        .values(is_active=False)
    )

    # Soft delete — anonymize personal data
    current_user.deleted_at = datetime.now(timezone.utc)
    current_user.is_active = False
    current_user.full_name = "Deleted User"
    current_user.email = f"deleted_{current_user.id}@deleted.invalid"
    current_user.email_normalized = f"deleted_{current_user.id}@deleted.invalid"
    current_user.phone = None
    current_user.password_hash = "DELETED"

    await db.commit()
    return {"message": "Account deleted. All personal data has been removed."}
