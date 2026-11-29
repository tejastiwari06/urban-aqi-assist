"""Authentication API endpoints."""
from __future__ import annotations

import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db_session
from app.api.dependencies import get_auth_service, get_current_user, get_client_ip
from app.services.auth_service import AuthService
from app.notifications.service import NotificationService
from app.core.exceptions import AirGuardException
from app.models import User
from sqlalchemy import select
from app.schemas.auth import (
    RegisterRequest, RegisterResponse, VerifyEmailRequest, VerifyPhoneRequest,
    ResendOTPRequest, LoginRequest, LoginResponse, UserPublic,
    ForgotPasswordRequest, ResetPasswordRequest, ChangePasswordRequest,
    OTPResponse, MessageResponse,
)
from app.core.config import settings

router = APIRouter()


def _user_to_public(user: User) -> UserPublic:
    return UserPublic(
        id=str(user.id),
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        is_email_verified=user.is_email_verified,
        is_phone_verified=user.is_phone_verified,
        is_fully_verified=user.is_fully_verified,
    )


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(
    data: RegisterRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db_session),
    request: Request = None,
) -> RegisterResponse:
    """Register a new user and send dual OTP verification."""
    ip = get_client_ip(request) if request else None
    svc = AuthService(db)

    try:
        user = await svc.register_user(data, ip_address=ip)
    except AirGuardException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    # Create OTP challenges within active DB session before closing
    email_otp = await svc.create_email_otp_challenge(user.id)
    phone_otp = await svc.create_phone_otp_challenge(user.id, user.phone) if user.phone else None

    # Send verification OTPs in background (network dispatch only)
    async def send_otps(
        target_email: str,
        name: str,
        e_otp: str,
        target_phone: Optional[str],
        p_otp: Optional[str],
    ) -> None:
        try:
            notification_svc = NotificationService()
            await notification_svc.send_email_otp(target_email, name, e_otp)
            if target_phone and p_otp:
                await notification_svc.send_sms_otp(target_phone, p_otp)
        except Exception as exc:
            import structlog
            structlog.get_logger().error("OTP send error", error=str(exc))

    background_tasks.add_task(
        send_otps,
        user.email,
        user.full_name,
        email_otp,
        user.phone,
        phone_otp,
    )

    return RegisterResponse(
        user_id=str(user.id),
        email=user.email,
        status="pending_verification",
        message=(
            "Account created successfully. Please check your email and phone "
            "for verification codes."
        ),
    )


@router.post("/verify-email", response_model=MessageResponse)
async def verify_email(
    data: VerifyEmailRequest,
    db: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Verify email address using OTP."""
    svc = AuthService(db)
    user_id = data.user_id
    if not user_id and data.email:
        u = await db.scalar(select(User).where(User.email_normalized == data.email.lower().strip()))
        if u:
            user_id = str(u.id)

    if not user_id:
        raise HTTPException(status_code=400, detail="Invalid verification request")

    try:
        await svc.verify_email_otp(user_id, data.otp)
    except AirGuardException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    return MessageResponse(message="Email verified successfully.")


@router.post("/verify-phone", response_model=MessageResponse)
async def verify_phone(
    data: VerifyPhoneRequest,
    db: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Verify phone number using OTP."""
    svc = AuthService(db)
    user_id = data.user_id
    phone_val = data.phone_number or data.phone
    if not user_id and phone_val:
        u = await db.scalar(select(User).where(User.phone == phone_val))
        if u:
            user_id = str(u.id)

    if not user_id:
        raise HTTPException(status_code=400, detail="Invalid verification request")

    try:
        await svc.verify_phone_otp(user_id, data.otp)
    except AirGuardException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    return MessageResponse(message="Phone verified successfully.")


@router.post("/resend-otp", response_model=OTPResponse)
async def resend_otp(
    data: ResendOTPRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db_session),
) -> OTPResponse:
    """Resend OTP for a pending verification."""
    svc = AuthService(db)

    user = None
    if data.user_id:
        try:
            uid = uuid.UUID(data.user_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid user ID")
        user = await db.scalar(select(User).where(User.id == uid))
    elif data.email:
        user = await db.scalar(select(User).where(User.email_normalized == data.email.lower().strip()))
    elif data.phone or data.phone_number:
        p = data.phone or data.phone_number
        user = await db.scalar(select(User).where(User.phone == p))

    if not user:
        # Anti-enumeration: return success regardless
        return OTPResponse(
            message="If the account exists, a new code has been sent.",
            cooldown_seconds=settings.OTP_RESEND_COOLDOWN_SECONDS,
        )

    try:
        if data.channel == "email":
            otp = await svc.create_email_otp_challenge(user.id)
            async def send_email_otp(target_email: str, name: str, code: str) -> None:
                ns = NotificationService()
                await ns.send_email_otp(target_email, name, code)
            background_tasks.add_task(send_email_otp, user.email, user.full_name, otp)
        else:
            otp = await svc.create_phone_otp_challenge(user.id, user.phone or "")
            async def send_phone_otp(target_phone: str, code: str) -> None:
                ns = NotificationService()
                await ns.send_sms_otp(target_phone, code)
            background_tasks.add_task(send_phone_otp, user.phone or "", otp)
    except AirGuardException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    return OTPResponse(
        message="A new verification code has been sent.",
        cooldown_seconds=settings.OTP_RESEND_COOLDOWN_SECONDS,
    )


@router.post("/login", response_model=LoginResponse)
async def login(
    data: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
) -> LoginResponse:
    """Authenticate and return access token."""
    ip = get_client_ip(request)
    ua = request.headers.get("User-Agent", "")[:512]
    svc = AuthService(db)

    try:
        access_token, user = await svc.login(data, ip_address=ip, user_agent=ua)
    except AirGuardException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    return LoginResponse(
        access_token=access_token,
        user=_user_to_public(user),
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Revoke current session."""
    # For JWT-based auth, client should discard the token
    # Revoke from session table if using session tokens
    return MessageResponse(message="Logged out successfully.")


@router.get("/me", response_model=UserPublic)
async def get_me(
    current_user: User = Depends(get_current_user),
) -> UserPublic:
    """Get current authenticated user profile."""
    return _user_to_public(current_user)


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(
    data: ForgotPasswordRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Request a password reset email (always returns success to prevent enumeration)."""
    svc = AuthService(db)

    async def send_reset() -> None:
        result = await svc.request_password_reset(data.email)
        if result:
            token, user = result
            ns = NotificationService()
            await ns.send_password_reset_email(user.email, user.full_name, token)

    background_tasks.add_task(send_reset)

    return MessageResponse(
        message=(
            "If an account with that email exists, you will receive a password reset link shortly."
        )
    )


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(
    data: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Reset password using reset token."""
    svc = AuthService(db)
    try:
        await svc.reset_password(data.token, data.new_password)
    except AirGuardException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    return MessageResponse(message="Password reset successfully. Please log in with your new password.")
