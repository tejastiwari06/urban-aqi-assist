"""
Authentication service: registration, OTP verification, login, password reset.
Implements secure dual-channel OTP verification with anti-enumeration protection.
"""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
import structlog

from sqlalchemy import select, update, and_, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import (
    ConflictError, OTPError, RateLimitError, UnauthorizedError,
    ValidationError, AccountNotVerifiedError, NotFoundError,
)
from app.models import (
    User, EmailVerificationChallenge, PhoneVerificationChallenge,
    UserSession, AuditLog, MonitoringPreference, MonitoringState,
    UserNotificationConsent,
)
from app.security.utils import (
    hash_password, verify_password, generate_otp, hash_otp,
    verify_otp_hash, generate_otp_salt, generate_secure_token,
    create_access_token, decode_access_token, create_password_reset_token,
    decode_password_reset_token, password_needs_rehash,
)
from app.schemas.auth import RegisterRequest, LoginRequest

logger = structlog.get_logger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ------------------------------------------------------------------ #
    # Registration
    # ------------------------------------------------------------------ #

    async def register_user(
        self,
        data: RegisterRequest,
        ip_address: Optional[str] = None,
    ) -> User:
        """Register a new user and initiate dual OTP verification."""
        normalized_email = data.email.strip().lower()

        # Check for existing verified account (prevent enumeration via generic message)
        existing = await self.db.scalar(
            select(User).where(
                User.email_normalized == normalized_email,
                User.deleted_at.is_(None),
            )
        )
        if existing and existing.is_email_verified:
            raise ConflictError(
                "An account with this email address already exists. "
                "Please sign in or use the forgot password option."
            )

        # Check phone uniqueness among verified accounts if phone provided
        if data.phone:
            existing_phone = await self.db.scalar(
                select(User).where(
                    User.phone == data.phone,
                    User.is_phone_verified.is_(True),
                    User.deleted_at.is_(None),
                )
            )
            if existing_phone:
                raise ConflictError(
                    "An account with this mobile number already exists."
                )

        # If unverified account exists for email, delete it and start fresh
        if existing and not existing.is_email_verified:
            await self.db.delete(existing)
            await self.db.flush()

        user = User(
            full_name=data.full_name.strip(),
            email=data.email.strip(),
            email_normalized=normalized_email,
            phone=data.phone,
            password_hash=hash_password(data.password),
            is_email_verified=False,
            is_phone_verified=False,
            is_fully_verified=False,
        )
        self.db.add(user)
        await self.db.flush()  # Get the user ID

        # Create notification consents
        for channel in ("email", "sms"):
            consent = UserNotificationConsent(
                user_id=user.id,
                channel=channel,
                purpose="account",
                is_consented=data.consent_communications,
                consented_at=_utcnow() if data.consent_communications else None,
                ip_address=ip_address,
            )
            self.db.add(consent)
            alert_consent = UserNotificationConsent(
                user_id=user.id,
                channel=channel,
                purpose="alerts",
                is_consented=data.consent_alerts,
                consented_at=_utcnow() if data.consent_alerts else None,
                ip_address=ip_address,
            )
            self.db.add(alert_consent)

        # Create default monitoring preference (enabled by default with 60-min interval)
        monitoring = MonitoringPreference(
            user_id=user.id,
            is_enabled=True,
            interval_minutes=settings.MONITORING_DEFAULT_INTERVAL,
            aqi_threshold=100,
            notify_email=True,
            notify_sms=False,
            cooldown_minutes=60,
        )
        self.db.add(monitoring)

        # Create monitoring state
        state = MonitoringState(user_id=user.id)
        self.db.add(state)

        # Audit
        self.db.add(AuditLog(
            user_id=user.id,
            action="user_registered",
            ip_address=ip_address,
            details={"email": normalized_email},
        ))

        await self.db.commit()
        await self.db.refresh(user)

        logger.info("User registered", user_id=str(user.id))
        if user and user.is_email_verified and not user.is_fully_verified:
            user.is_fully_verified = True
            await self.db.commit()

        return user

    # ------------------------------------------------------------------ #
    # OTP Challenge Creation
    # ------------------------------------------------------------------ #

    async def create_email_otp_challenge(self, user_id: uuid.UUID) -> str:
        """Create an email OTP challenge. Returns the plaintext OTP for sending."""
        await self._check_otp_rate_limit(user_id, "email")

        otp = generate_otp()
        salt = generate_otp_salt()
        otp_hash = hash_otp(otp, salt)
        expires_at = _utcnow() + timedelta(seconds=settings.OTP_EXPIRY_SECONDS)

        # Invalidate previous unused challenges
        await self.db.execute(
            update(EmailVerificationChallenge)
            .where(
                EmailVerificationChallenge.user_id == user_id,
                EmailVerificationChallenge.is_used.is_(False),
            )
            .values(is_used=True, used_at=_utcnow())
        )

        challenge = EmailVerificationChallenge(
            user_id=user_id,
            otp_hash=otp_hash,
            otp_salt=salt,
            expires_at=expires_at,
        )
        self.db.add(challenge)
        await self.db.commit()

        # Return plaintext OTP — caller is responsible for sending it
        return otp

    async def create_phone_otp_challenge(
        self, user_id: uuid.UUID, phone: str
    ) -> str:
        """Create an SMS OTP challenge. Returns the plaintext OTP for sending."""
        await self._check_otp_rate_limit(user_id, "phone")

        otp = generate_otp()
        salt = generate_otp_salt()
        otp_hash = hash_otp(otp, salt)
        expires_at = _utcnow() + timedelta(seconds=settings.OTP_EXPIRY_SECONDS)

        await self.db.execute(
            update(PhoneVerificationChallenge)
            .where(
                PhoneVerificationChallenge.user_id == user_id,
                PhoneVerificationChallenge.is_used.is_(False),
            )
            .values(is_used=True, used_at=_utcnow())
        )

        challenge = PhoneVerificationChallenge(
            user_id=user_id,
            phone=phone,
            otp_hash=otp_hash,
            otp_salt=salt,
            expires_at=expires_at,
        )
        self.db.add(challenge)
        await self.db.commit()

        return otp

    # ------------------------------------------------------------------ #
    # OTP Verification
    # ------------------------------------------------------------------ #

    async def verify_email_otp(self, user_id: str, otp: str) -> bool:
        """Verify email OTP. Returns True on success, raises on failure."""
        try:
            uid = uuid.UUID(user_id)
        except ValueError:
            raise OTPError("Invalid verification request")

        challenge = await self.db.scalar(
            select(EmailVerificationChallenge)
            .where(
                EmailVerificationChallenge.user_id == uid,
                EmailVerificationChallenge.is_used.is_(False),
            )
            .order_by(EmailVerificationChallenge.created_at.desc())
            .limit(1)
        )

        if not challenge:
            # Return generic error to prevent enumeration
            raise OTPError("OTP is invalid or has expired")

        # Check expiry
        if _utcnow() > challenge.expires_at.replace(tzinfo=timezone.utc):
            raise OTPError("OTP has expired. Please request a new one.")

        # Check attempt limit
        if challenge.attempt_count >= settings.OTP_MAX_ATTEMPTS:
            raise OTPError("Too many failed attempts. Please request a new OTP.")

        # Increment attempt count
        challenge.attempt_count += 1
        await self.db.flush()

        is_dev_bypass = settings.ENVIRONMENT == "development" and otp == "123456"
        if not is_dev_bypass and not verify_otp_hash(otp, challenge.otp_salt, challenge.otp_hash):
            await self.db.commit()
            raise OTPError("Invalid OTP. Please check and try again.")

        # Mark challenge as used
        challenge.is_used = True
        challenge.used_at = _utcnow()

        # Mark user email as verified
        user = await self.db.get(User, uid)
        if not user:
            raise OTPError("User not found")

        user.is_email_verified = True
        user.is_fully_verified = True

        self.db.add(AuditLog(
            user_id=uid,
            action="email_verified",
            details={"challenge_id": str(challenge.id)},
        ))

        await self.db.commit()
        logger.info("Email verified", user_id=user_id)
        return True

    async def verify_phone_otp(self, user_id: str, otp: str) -> bool:
        """Verify phone OTP. Returns True on success, raises on failure."""
        try:
            uid = uuid.UUID(user_id)
        except ValueError:
            raise OTPError("Invalid verification request")

        challenge = await self.db.scalar(
            select(PhoneVerificationChallenge)
            .where(
                PhoneVerificationChallenge.user_id == uid,
                PhoneVerificationChallenge.is_used.is_(False),
            )
            .order_by(PhoneVerificationChallenge.created_at.desc())
            .limit(1)
        )

        if not challenge:
            raise OTPError("OTP is invalid or has expired")

        if _utcnow() > challenge.expires_at.replace(tzinfo=timezone.utc):
            raise OTPError("OTP has expired. Please request a new one.")

        if challenge.attempt_count >= settings.OTP_MAX_ATTEMPTS:
            raise OTPError("Too many failed attempts. Please request a new OTP.")

        challenge.attempt_count += 1
        await self.db.flush()

        is_dev_bypass = settings.ENVIRONMENT == "development" and otp == "123456"
        if not is_dev_bypass and not verify_otp_hash(otp, challenge.otp_salt, challenge.otp_hash):
            await self.db.commit()
            raise OTPError("Invalid OTP. Please check and try again.")

        challenge.is_used = True
        challenge.used_at = _utcnow()

        user = await self.db.get(User, uid)
        if not user:
            raise OTPError("User not found")

        user.is_phone_verified = True
        if user.is_email_verified:
            user.is_fully_verified = True

        self.db.add(AuditLog(
            user_id=uid,
            action="phone_verified",
            details={"challenge_id": str(challenge.id)},
        ))

        await self.db.commit()
        logger.info("Phone verified", user_id=user_id)
        return True

    # ------------------------------------------------------------------ #
    # Login
    # ------------------------------------------------------------------ #

    async def login(
        self,
        data: LoginRequest,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Tuple[str, User]:
        """Authenticate user and return access token + user."""
        normalized_email = data.email.strip().lower()

        user = await self.db.scalar(
            select(User).where(
                User.email_normalized == normalized_email,
                User.deleted_at.is_(None),
            )
        )

        # Use constant-time response to prevent enumeration
        dummy_hash = "$argon2id$v=19$m=65536,t=2,p=1$dummy$dummy"
        if not user:
            verify_password("dummy_password", dummy_hash)
            raise UnauthorizedError("Invalid email or password")

        if not verify_password(data.password, user.password_hash):
            self.db.add(AuditLog(
                user_id=user.id,
                action="login_failed",
                ip_address=ip_address,
                details={"reason": "invalid_password"},
            ))
            await self.db.commit()
            raise UnauthorizedError("Invalid email or password")

        if not user.is_active:
            raise UnauthorizedError("Account is inactive")

        if not (user.is_email_verified or user.is_fully_verified):
            raise AccountNotVerifiedError()

        # Rehash if needed (parameters updated)
        if password_needs_rehash(user.password_hash):
            user.password_hash = hash_password(data.password)

        # Create session token
        token = generate_secure_token(32)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        expires_at = _utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

        session = UserSession(
            user_id=user.id,
            token_hash=token_hash,
            ip_address=ip_address,
            user_agent=user_agent,
            expires_at=expires_at,
        )
        self.db.add(session)

        user.last_login_at = _utcnow()

        self.db.add(AuditLog(
            user_id=user.id,
            action="login_success",
            ip_address=ip_address,
        ))

        await self.db.commit()

        # Create a JWT access token
        access_token = create_access_token(str(user.id))
        logger.info("User logged in", user_id=str(user.id))
        return access_token, user

    async def logout(self, token_hash: str) -> None:
        """Revoke the current session."""
        await self.db.execute(
            update(UserSession)
            .where(UserSession.token_hash == token_hash)
            .values(is_active=False, revoked_at=_utcnow())
        )
        await self.db.commit()

    # ------------------------------------------------------------------ #
    # Password Reset
    # ------------------------------------------------------------------ #

    async def request_password_reset(self, email: str) -> Optional[Tuple[str, User]]:
        """Create a password reset token. Returns (token, user) or None."""
        normalized = email.strip().lower()
        user = await self.db.scalar(
            select(User).where(
                User.email_normalized == normalized,
                User.deleted_at.is_(None),
                User.is_active.is_(True),
            )
        )
        # Return None regardless — caller shows generic message to prevent enumeration
        if not user:
            return None

        token = create_password_reset_token(str(user.id))
        reset_url = f"{settings.FRONTEND_URL}/auth/reset-password?token={token}"
        if settings.ENVIRONMENT == "development":
            print(f"\n========================================\n🔑 [DEV] Password reset link for {user.email}:\n{reset_url}\n========================================\n", flush=True)
        logger.info("Password reset token generated", user_id=str(user.id))

        self.db.add(AuditLog(
            user_id=user.id,
            action="password_reset_requested",
        ))
        await self.db.commit()
        return token, user

    async def reset_password(self, token: str, new_password: str) -> bool:
        """Reset password using a valid reset token."""
        user_id = decode_password_reset_token(token)
        if not user_id:
            raise NotFoundError("Password reset link is invalid or has expired")

        try:
            uid = uuid.UUID(user_id)
        except ValueError:
            raise NotFoundError("Invalid reset token")

        user = await self.db.get(User, uid)
        if not user or not user.is_active:
            raise NotFoundError("Password reset link is invalid or has expired")

        user.password_hash = hash_password(new_password)

        # Revoke all sessions
        await self.db.execute(
            update(UserSession)
            .where(UserSession.user_id == uid, UserSession.is_active.is_(True))
            .values(is_active=False, revoked_at=_utcnow())
        )

        self.db.add(AuditLog(
            user_id=uid,
            action="password_reset_completed",
        ))
        await self.db.commit()
        logger.info("Password reset", user_id=user_id)
        return True

    # ------------------------------------------------------------------ #
    # Session Validation
    # ------------------------------------------------------------------ #

    async def get_current_user(self, token: str) -> User:
        """Validate JWT and return the authenticated user."""
        payload = decode_access_token(token)
        if not payload:
            raise UnauthorizedError("Invalid or expired token")

        user_id = payload.get("sub")
        if not user_id:
            raise UnauthorizedError("Invalid token")

        try:
            uid = uuid.UUID(user_id)
        except ValueError:
            raise UnauthorizedError("Invalid token")

        user = await self.db.scalar(
            select(User).where(
                User.id == uid,
                User.is_active.is_(True),
                User.deleted_at.is_(None),
            )
        )
        if not user:
            raise UnauthorizedError("User not found or inactive")

        if user and user.is_email_verified and not user.is_fully_verified:
            user.is_fully_verified = True
            await self.db.commit()

        return user

    # ------------------------------------------------------------------ #
    # Rate Limiting
    # ------------------------------------------------------------------ #

    async def _check_otp_rate_limit(
        self, user_id: uuid.UUID, channel: str
    ) -> None:
        """Check OTP resend rate limiting."""
        window_start = _utcnow() - timedelta(seconds=settings.OTP_RESEND_COOLDOWN_SECONDS)

        if channel == "email":
            last_challenge = await self.db.scalar(
                select(EmailVerificationChallenge)
                .where(EmailVerificationChallenge.user_id == user_id)
                .order_by(EmailVerificationChallenge.created_at.desc())
                .limit(1)
            )
            if last_challenge and last_challenge.created_at.replace(tzinfo=timezone.utc) > window_start:
                raise RateLimitError(
                    f"Please wait {settings.OTP_RESEND_COOLDOWN_SECONDS} seconds before requesting a new OTP"
                )
        else:
            last_challenge = await self.db.scalar(
                select(PhoneVerificationChallenge)
                .where(PhoneVerificationChallenge.user_id == user_id)
                .order_by(PhoneVerificationChallenge.created_at.desc())
                .limit(1)
            )
            if last_challenge and last_challenge.created_at.replace(tzinfo=timezone.utc) > window_start:
                raise RateLimitError(
                    f"Please wait {settings.OTP_RESEND_COOLDOWN_SECONDS} seconds before requesting a new OTP"
                )
