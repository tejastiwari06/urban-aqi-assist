"""
Notification providers: Email (Resend/SMTP) and SMS (MSG91/Twilio/2Factor).
Real integrations with accurate delivery status tracking.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional
import structlog
import httpx

from app.core.config import settings

logger = structlog.get_logger(__name__)


@dataclass
class DeliveryResult:
    success: bool
    provider_message_id: Optional[str] = None
    status: str = "failed"  # accepted | failed
    error: Optional[str] = None


# ------------------------------------------------------------------ #
# Email Providers
# ------------------------------------------------------------------ #

class BaseEmailProvider(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    def is_configured(self) -> bool:
        return True

    @abstractmethod
    async def send(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        text_body: Optional[str] = None,
    ) -> DeliveryResult: ...


class ResendEmailProvider(BaseEmailProvider):
    """Resend email API provider. https://resend.com/docs"""
    API_URL = "https://api.resend.com/emails"

    @property
    def name(self) -> str:
        return "resend"

    @property
    def is_configured(self) -> bool:
        return bool(settings.EMAIL_API_KEY or settings.RESEND_API_KEY)

    async def send(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        text_body: Optional[str] = None,
    ) -> DeliveryResult:
        if not self.is_configured:
            return DeliveryResult(
                success=False,
                status="failed",
                error="Resend API key not configured",
            )

        api_key = settings.EMAIL_API_KEY or settings.RESEND_API_KEY
        payload = {
            "from": f"{settings.EMAIL_FROM_NAME} <{settings.EMAIL_FROM}>",
            "to": [to_email],
            "subject": subject,
            "html": html_body,
        }
        if text_body:
            payload["text"] = text_body

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(
                    self.API_URL,
                    json=payload,
                    headers={"Authorization": f"Bearer {api_key}"},
                )
                data = resp.json()

                if resp.status_code in (200, 201):
                    return DeliveryResult(
                        success=True,
                        provider_message_id=data.get("id"),
                        status="accepted",
                    )
                else:
                    error_msg = data.get("message", f"HTTP {resp.status_code}")
                    logger.warning("Resend send failed", error=error_msg, to=to_email)
                    return DeliveryResult(success=False, status="failed", error=error_msg)

        except httpx.TimeoutException:
            return DeliveryResult(success=False, status="failed", error="Email provider timeout")
        except Exception as e:
            logger.error("Resend unexpected error", error=str(e))
            return DeliveryResult(success=False, status="failed", error=str(e))


class SMTPEmailProvider(BaseEmailProvider):
    """SMTP email provider using aiosmtplib."""

    @property
    def name(self) -> str:
        return "smtp"

    @property
    def is_configured(self) -> bool:
        return all([settings.SMTP_HOST, settings.SMTP_USER, settings.SMTP_PASSWORD])

    async def send(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        text_body: Optional[str] = None,
    ) -> DeliveryResult:
        if not self.is_configured:
            return DeliveryResult(
                success=False,
                status="failed",
                error="SMTP not configured",
            )
        try:
            import aiosmtplib
            from email.mime.multipart import MIMEMultipart
            from email.mime.text import MIMEText

            sender_email = settings.SMTP_USER if settings.SMTP_USER else settings.EMAIL_FROM

            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = f"{settings.EMAIL_FROM_NAME} <{sender_email}>"
            msg["To"] = to_email

            if text_body:
                msg.attach(MIMEText(text_body, "plain"))
            msg.attach(MIMEText(html_body, "html"))

            use_tls = settings.SMTP_PORT == 465
            start_tls = settings.SMTP_PORT == 587 or (not use_tls and settings.SMTP_USE_TLS)

            await aiosmtplib.send(
                msg,
                hostname=settings.SMTP_HOST,
                port=settings.SMTP_PORT,
                username=settings.SMTP_USER,
                password=settings.SMTP_PASSWORD,
                use_tls=use_tls,
                start_tls=start_tls,
            )
            return DeliveryResult(success=True, status="accepted")
        except Exception as e:
            logger.error("SMTP send error", error=str(e))
            return DeliveryResult(success=False, status="failed", error=str(e))


def get_email_provider() -> BaseEmailProvider:
    if settings.EMAIL_PROVIDER == "smtp" or (settings.SMTP_HOST and settings.SMTP_USER):
        return SMTPEmailProvider()
    return ResendEmailProvider()


# ------------------------------------------------------------------ #
# SMS Providers
# ------------------------------------------------------------------ #

class BaseSMSProvider(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    def is_configured(self) -> bool:
        return True

    @abstractmethod
    async def send_otp(self, phone: str, otp: str) -> DeliveryResult: ...

    @abstractmethod
    async def send_alert(self, phone: str, message: str) -> DeliveryResult: ...

    async def send(self, phone: str, message: str) -> DeliveryResult:
        """Generic send method delegating to send_alert."""
        return await self.send_alert(phone, message)


class MSG91SMSProvider(BaseSMSProvider):
    """MSG91 SMS provider for India. Requires DLT registration."""
    API_URL = "https://control.msg91.com/api/v5/flow/"

    @property
    def name(self) -> str:
        return "msg91"

    @property
    def is_configured(self) -> bool:
        return bool(settings.SMS_API_KEY and settings.SMS_SENDER_ID)

    async def send_otp(self, phone: str, otp: str) -> DeliveryResult:
        if not self.is_configured:
            return DeliveryResult(
                success=False,
                status="failed",
                error="MSG91 not configured. Set SMS_API_KEY and SMS_SENDER_ID.",
            )

        # E.164 format → remove leading +
        mobile = phone.lstrip("+")

        payload = {
            "template_id": settings.SMS_TEMPLATE_ID_OTP,
            "short_url": "0",
            "recipients": [
                {
                    "mobiles": mobile,
                    "otp": otp,
                    "var1": otp,
                }
            ],
        }

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(
                    self.API_URL,
                    json=payload,
                    headers={
                        "authkey": settings.SMS_API_KEY,
                        "Content-Type": "application/json",
                    },
                )
                data = resp.json()
                if resp.status_code == 200 and data.get("type") != "error":
                    return DeliveryResult(
                        success=True,
                        provider_message_id=data.get("request_id"),
                        status="accepted",
                    )
                error_msg = data.get("message", f"HTTP {resp.status_code}")
                return DeliveryResult(success=False, status="failed", error=error_msg)
        except Exception as e:
            logger.error("MSG91 send error", error=str(e))
            return DeliveryResult(success=False, status="failed", error=str(e))

    async def send_alert(self, phone: str, message: str) -> DeliveryResult:
        """Send AQI alert SMS via MSG91 flow."""
        if not self.is_configured:
            return DeliveryResult(
                success=False,
                status="failed",
                error="MSG91 not configured",
            )

        mobile = phone.lstrip("+")
        payload = {
            "template_id": settings.SMS_TEMPLATE_ID_ALERT or settings.SMS_TEMPLATE_ID_OTP,
            "short_url": "0",
            "recipients": [{"mobiles": mobile, "message": message[:160]}],
        }

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(
                    self.API_URL,
                    json=payload,
                    headers={
                        "authkey": settings.SMS_API_KEY,
                        "Content-Type": "application/json",
                    },
                )
                data = resp.json()
                if resp.status_code == 200 and data.get("type") != "error":
                    return DeliveryResult(
                        success=True,
                        provider_message_id=data.get("request_id"),
                        status="accepted",
                    )
                return DeliveryResult(success=False, status="failed", error=str(data))
        except Exception as e:
            return DeliveryResult(success=False, status="failed", error=str(e))


class TwilioSMSProvider(BaseSMSProvider):
    """Twilio SMS provider. See https://www.twilio.com/en-us/guidelines/in/sms for India."""

    @property
    def name(self) -> str:
        return "twilio"

    @property
    def is_configured(self) -> bool:
        return all([
            settings.TWILIO_ACCOUNT_SID,
            settings.TWILIO_AUTH_TOKEN,
            settings.TWILIO_FROM_NUMBER,
        ])

    async def send_otp(self, phone: str, otp: str) -> DeliveryResult:
        return await self._send(phone, f"Your AIRGUARD verification code is: {otp}. Valid for {settings.OTP_EXPIRY_SECONDS // 60} minutes.")

    async def send_alert(self, phone: str, message: str) -> DeliveryResult:
        return await self._send(phone, message[:160])

    async def _send(self, phone: str, body: str) -> DeliveryResult:
        if not self.is_configured:
            return DeliveryResult(success=False, status="failed", error="Twilio not configured")

        url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(
                    url,
                    data={
                        "From": settings.TWILIO_FROM_NUMBER,
                        "To": phone,
                        "Body": body,
                    },
                    auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                )
                data = resp.json()
                if resp.status_code in (200, 201):
                    return DeliveryResult(
                        success=True,
                        provider_message_id=data.get("sid"),
                        status="accepted",
                    )
                error_msg = data.get("message", f"HTTP {resp.status_code}")
                return DeliveryResult(success=False, status="failed", error=error_msg)
        except Exception as e:
            return DeliveryResult(success=False, status="failed", error=str(e))


def get_sms_provider() -> BaseSMSProvider:
    if settings.SMS_PROVIDER == "twilio":
        return TwilioSMSProvider()
    return MSG91SMSProvider()
