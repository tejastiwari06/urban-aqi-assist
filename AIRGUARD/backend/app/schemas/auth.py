"""Pydantic v2 schemas for auth endpoints."""
from __future__ import annotations

import re
from typing import Optional, Any
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
import phonenumbers


def normalize_email(email: str) -> str:
    """Lowercase and strip email for normalized storage."""
    return email.strip().lower()


def validate_e164(phone: str) -> str:
    """Parse and validate phone in E.164 format."""
    try:
        parsed = phonenumbers.parse(phone, None)
        if not phonenumbers.is_valid_number(parsed):
            raise ValueError("Invalid phone number")
        return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except phonenumbers.NumberParseException:
        raise ValueError("Phone number must be in E.164 format (e.g. +919876543210)")


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=255)
    email: EmailStr
    phone: Optional[str] = Field(None, description="Optional phone number")
    password: str = Field(..., min_length=8, max_length=128)
    password_confirm: str
    consent_communications: bool = Field(True, description="Consent to account communications")
    consent_alerts: bool = Field(True, description="Consent to environmental email alerts")

    @model_validator(mode="before")
    @classmethod
    def map_aliases(cls, data: Any) -> Any:
        if isinstance(data, dict):
            data = data.copy()
            if "phone_number" in data and "phone" not in data:
                data["phone"] = data["phone_number"]
            if "consent_account_comms" in data and "consent_communications" not in data:
                data["consent_communications"] = data["consent_account_comms"]
            if "consent_alert_comms" in data and "consent_alerts" not in data:
                data["consent_alerts"] = data["consent_alert_comms"]
        return data

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        v = v.strip()
        if not re.match(r"^[a-zA-Z\s\-'\.]{2,255}$", v):
            raise ValueError("Full name contains invalid characters")
        return v

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: Optional[str]) -> Optional[str]:
        if not v or not v.strip():
            return None
        return validate_e164(v.strip())

    @model_validator(mode="after")
    def passwords_match(self) -> "RegisterRequest":
        if self.password != self.password_confirm:
            raise ValueError("Passwords do not match")
        if not self.consent_communications:
            raise ValueError("You must consent to account communications")
        return self


class RegisterResponse(BaseModel):
    user_id: str
    message: str
    email_verification_required: bool = True
    phone_verification_required: bool = True
    email: Optional[str] = None
    status: str = "pending_verification"


class VerifyEmailRequest(BaseModel):
    user_id: Optional[str] = None
    email: Optional[EmailStr] = None
    otp: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


class VerifyPhoneRequest(BaseModel):
    user_id: Optional[str] = None
    phone_number: Optional[str] = None
    phone: Optional[str] = None
    otp: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


class ResendOTPRequest(BaseModel):
    user_id: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    phone_number: Optional[str] = None
    channel: str = Field(..., pattern=r"^(email|phone)$")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserPublic"


class UserPublic(BaseModel):
    id: str
    full_name: str
    email: str
    phone: Optional[str]
    is_email_verified: bool
    is_phone_verified: bool
    is_fully_verified: bool


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8, max_length=128)
    new_password_confirm: str

    @model_validator(mode="after")
    def passwords_match(self) -> "ResetPasswordRequest":
        if self.new_password != self.new_password_confirm:
            raise ValueError("Passwords do not match")
        return self


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8, max_length=128)
    new_password_confirm: str

    @model_validator(mode="after")
    def passwords_match(self) -> "ChangePasswordRequest":
        if self.new_password != self.new_password_confirm:
            raise ValueError("Passwords do not match")
        return self


class OTPResponse(BaseModel):
    message: str
    cooldown_seconds: int


class MessageResponse(BaseModel):
    message: str
