"""
Notification service: dispatches email notifications.
Tracks delivery status accurately with database audit logging.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, List, Optional
import structlog

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import NotificationJob, NotificationDelivery, AlertEvent
from app.notifications.providers import get_email_provider, DeliveryResult
from app.notifications.templates import (
    otp_email_html, otp_email_text, alert_email_html, hourly_report_email_html, password_reset_email_html,
)
from app.providers.air_quality import aqi_category_color

logger = structlog.get_logger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class NotificationService:
    def __init__(self, db: Optional[AsyncSession] = None) -> None:
        self.db = db
        self._email = get_email_provider()

    async def send_email_otp(self, email: str, full_name: str, otp: str) -> bool:
        """Send email OTP for verification."""
        html = otp_email_html(otp, full_name)
        text = otp_email_text(otp, full_name)

        result = await self._email.send(
            to_email=email,
            subject="Your AIRGUARD Verification Code",
            html_body=html,
            text_body=text,
        )

        if not result.success:
            logger.warning(
                "Email OTP send failed",
                email=email[:3] + "***",
                error=result.error,
            )
            if settings.ENVIRONMENT == "development":
                print(f"\n========================================\n🔑 [DEV MODE] EMAIL OTP for {email}: {otp}\n========================================\n", flush=True)
                logger.info("DEV MODE OTP", channel="email", target=email, dev_otp=otp)
        else:
            logger.info("Email OTP sent", email=email[:3] + "***")

        return result.success

    async def send_password_reset_email(
        self, email: str, full_name: str, reset_token: str
    ) -> bool:
        """Send password reset email."""
        reset_url = f"{settings.FRONTEND_URL}/auth/reset-password?token={reset_token}"
        html = password_reset_email_html(reset_url, full_name)

        result = await self._email.send(
            to_email=email,
            subject="Reset Your AIRGUARD Password",
            html_body=html,
        )
        if not result.success and settings.ENVIRONMENT == "development":
            print(f"\n========================================\n🔑 [DEV] Password reset link for {email}: {reset_url}\n========================================\n", flush=True)
            logger.info("DEV password reset link", email=email, reset_url=reset_url)
        return result.success

    async def send_alert_notification(
        self,
        job: NotificationJob,
        alert: AlertEvent,
        user_full_name: str,
        location_name: str,
        pollutants: Optional[Any] = None,
    ) -> DeliveryResult:
        """
        Send an urgent AQI alert via email.
        Records delivery status accurately.
        """
        aqi = alert.aqi_value or 0
        category = alert.aqi_category or "Unknown"
        aqi_system = alert.aqi_index_system or "US_EPA"
        color = aqi_category_color(category)
        precautions = self._get_precautions(category)

        measurement_time_str = (
            alert.created_at.strftime("%Y-%m-%d %H:%M UTC")
            if alert.created_at
            else _utcnow().strftime("%Y-%m-%d %H:%M UTC")
        )

        html = alert_email_html(
            full_name=user_full_name,
            location=location_name,
            aqi=aqi,
            category=category,
            aqi_system=aqi_system,
            provider="AIRGUARD Live Intelligence",
            measurement_time=measurement_time_str,
            pollutants=pollutants or [],
            precautions=precautions,
            color=color,
        )

        result = await self._email.send(
            to_email=job.recipient,
            subject=f"⚠️ AIRGUARD Alert: {category} Air Quality (AQI {aqi}) at {location_name}",
            html_body=html,
        )

        # Update job record in database if session available
        if self.db:
            job.attempt_count += 1
            job.processed_at = _utcnow()
            job.provider = self._email.name
            job.provider_message_id = result.provider_message_id
            job.status = "accepted" if result.success else "failed"
            job.last_error = result.error

            delivery = NotificationDelivery(
                job_id=job.id,
                attempt_number=job.attempt_count,
                status="accepted" if result.success else "failed",
                error_message=result.error,
                attempted_at=_utcnow(),
            )
            self.db.add(delivery)
            await self.db.commit()

        return result

    async def send_hourly_report_notification(
        self,
        recipient_email: str,
        user_full_name: str,
        location_name: str,
        aqi: int,
        category: str,
        aqi_system: str,
        pollutants: Optional[Any] = None,
    ) -> DeliveryResult:
        """
        Send a scheduled 60-minute periodic AQI report via email.
        """
        color = aqi_category_color(category)
        precautions = self._get_precautions(category)
        measurement_time_str = _utcnow().strftime("%Y-%m-%d %H:%M UTC")

        html = hourly_report_email_html(
            full_name=user_full_name,
            location=location_name,
            aqi=aqi,
            category=category,
            aqi_system=aqi_system,
            provider="AIRGUARD Live Intelligence",
            measurement_time=measurement_time_str,
            pollutants=pollutants or [],
            precautions=precautions,
            color=color,
        )

        result = await self._email.send(
            to_email=recipient_email,
            subject=f"🌿 AIRGUARD Hourly Report: {category} (AQI {aqi}) at {location_name}",
            html_body=html,
        )
        return result

    def _get_precautions(self, category: str) -> list[str]:
        precautions = {
            "Good": [
                "Air quality is satisfactory for all outdoor activities.",
                "Ideal conditions for outdoor exercise and ventilation.",
            ],
            "Satisfactory": [
                "Air quality is acceptable for the general public.",
                "Unusually sensitive individuals should monitor any minor respiratory symptoms.",
            ],
            "Moderate": [
                "Sensitive individuals (asthma, children, elderly) should consider reducing prolonged outdoor exertion.",
                "Keep windows closed during peak traffic hours.",
            ],
            "Moderately Polluted": [
                "Consider wearing an N95/FFP2 mask for extended outdoor activities.",
                "Sensitive groups should limit intense outdoor workouts.",
                "Keep windows closed during early morning and late evening.",
            ],
            "Poor": [
                "Everyone should limit prolonged or strenuous outdoor exertion.",
                "Wear an N95 mask outdoors.",
                "Sensitive individuals should remain indoors in clean-air spaces.",
                "Keep windows and doors closed.",
            ],
            "Unhealthy for Sensitive Groups": [
                "Members of sensitive groups should avoid prolonged outdoor exertion.",
                "General public should limit extended outdoor activities.",
                "Keep windows closed and operate indoor air purifiers.",
            ],
            "Unhealthy": [
                "Everyone should avoid prolonged or heavy outdoor exertion.",
                "Wear a certified N95/FFP2 mask when going outdoors is necessary.",
                "Keep windows and doors closed; use HEPA air purifiers indoors.",
            ],
            "Very Poor": [
                "Avoid all outdoor activities.",
                "Wear an N95 mask if outdoors is unavoidable.",
                "Keep all windows and doors sealed.",
                "Run air purifiers continuously on medium/high setting.",
                "Seek medical advice if experiencing persistent cough or shortness of breath.",
            ],
            "Very Unhealthy": [
                "Health alert: serious risk of health effects for everyone.",
                "Avoid all physical outdoor activity; stay indoors.",
                "Keep windows and doors tightly sealed.",
                "Use HEPA filtration to maintain indoor air quality.",
                "Vulnerable individuals should avoid all exposure.",
            ],
            "Severe": [
                "Emergency conditions: stay completely indoors.",
                "Seal all gaps around doors and windows.",
                "Run indoor HEPA air purifiers at maximum speed.",
                "Avoid cooking activities that produce indoor smoke.",
                "Seek emergency medical care if experiencing respiratory distress.",
            ],
            "Hazardous": [
                "Life-threatening health emergency. Entire population is likely to be affected.",
                "Do not step outside under any circumstances without full PPE.",
                "Remain inside an air-filtered environment.",
                "Seek immediate medical attention if experiencing breathing difficulty.",
            ],
        }
        return precautions.get(category, [
            "Monitor local air quality reports.",
            "Limit outdoor activities if you experience throat irritation or breathing difficulty.",
        ])
