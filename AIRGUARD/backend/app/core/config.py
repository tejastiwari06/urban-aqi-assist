"""
Application configuration loaded from environment variables.
Never prints secret values in logs or error messages.
"""
from __future__ import annotations

import secrets
from typing import List, Optional, Union, Any
from pydantic import AnyHttpUrl, EmailStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # ------------------------------------------------------------------ #
    # Application
    # ------------------------------------------------------------------ #
    ENVIRONMENT: str = "development"
    SECRET_KEY: str = secrets.token_urlsafe(64)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # ------------------------------------------------------------------ #
    # URLs
    # ------------------------------------------------------------------ #
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_PUBLIC_URL: str = "http://localhost:8000"
    ALLOWED_ORIGINS: Union[str, List[str]] = [
        "http://localhost:5173",
        "http://localhost:3000",
    ]

    @field_validator("ALLOWED_ORIGINS", mode="after")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                import json
                try:
                    return json.loads(v)
                except Exception:
                    pass
            return [i.strip() for i in v.split(",") if i.strip()]
        return list(v)

    # ------------------------------------------------------------------ #
    # Database
    # ------------------------------------------------------------------ #
    DATABASE_URL: str = "postgresql+asyncpg://airguard:airguard@localhost:5432/airguard"

    @field_validator("DATABASE_URL")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
        v = v.strip()
        if v.startswith("postgresql://"):
            v = v.replace("postgresql://", "postgresql+asyncpg://", 1)
        elif v.startswith("postgres://"):
            v = v.replace("postgres://", "postgresql+asyncpg://", 1)

        parsed = urlparse(v)
        query_params = parse_qs(parsed.query)
        query_params.pop("channel_binding", None)
        if "sslmode" in query_params:
            val = query_params.pop("sslmode")[0]
            query_params["ssl"] = [val]

        new_query = urlencode([(k, val[0]) for k, val in query_params.items()])
        return urlunparse((
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            parsed.params,
            new_query,
            parsed.fragment,
        ))

    # ------------------------------------------------------------------ #
    # Redis
    # ------------------------------------------------------------------ #
    REDIS_URL: str = "redis://localhost:6379/0"

    # ------------------------------------------------------------------ #
    # Air Quality Providers
    # ------------------------------------------------------------------ #
    # Google Air Quality API
    GOOGLE_AIR_QUALITY_API_KEY: Optional[str] = None
    GOOGLE_MAPS_API_KEY: Optional[str] = None

    # Open-Meteo (free, no key required for basic usage)
    OPEN_METEO_BASE_URL: str = "https://air-quality-api.open-meteo.com/v1"

    # Cache
    AIR_QUALITY_CACHE_TTL: int = 900  # 15 minutes in seconds
    PROVIDER_REQUEST_TIMEOUT: int = 10

    # ------------------------------------------------------------------ #
    # Email Provider
    # ------------------------------------------------------------------ #
    EMAIL_PROVIDER: str = "resend"  # resend | smtp
    EMAIL_API_KEY: Optional[str] = None
    RESEND_API_KEY: Optional[str] = None
    EMAIL_FROM: str = "noreply@airguard.app"
    EMAIL_FROM_NAME: str = "AIRGUARD"
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_USE_TLS: bool = True

    # ------------------------------------------------------------------ #
    # SMS Provider
    # ------------------------------------------------------------------ #
    SMS_PROVIDER: str = "msg91"  # msg91 | twilio | 2factor
    SMS_API_KEY: Optional[str] = None
    SMS_SENDER_ID: Optional[str] = None
    SMS_TEMPLATE_ID_OTP: Optional[str] = None
    SMS_TEMPLATE_ID_ALERT: Optional[str] = None
    SMS_ENTITY_ID: Optional[str] = None  # DLT entity ID for India
    TWILIO_ACCOUNT_SID: Optional[str] = None
    TWILIO_AUTH_TOKEN: Optional[str] = None
    TWILIO_FROM_NUMBER: Optional[str] = None

    # ------------------------------------------------------------------ #
    # OTP Settings
    # ------------------------------------------------------------------ #
    OTP_EXPIRY_SECONDS: int = 600       # 10 minutes
    OTP_RESEND_COOLDOWN_SECONDS: int = 60
    OTP_MAX_ATTEMPTS: int = 5
    OTP_LENGTH: int = 6

    # ------------------------------------------------------------------ #
    # Monitoring Engine
    # ------------------------------------------------------------------ #
    MONITORING_DEFAULT_INTERVAL: int = 60   # minutes (60 min default)
    MONITORING_WORKER_POLL_INTERVAL: int = 60  # seconds

    # ------------------------------------------------------------------ #
    # Logging
    # ------------------------------------------------------------------ #
    LOG_LEVEL: str = "INFO"

    # ------------------------------------------------------------------ #
    # Rate Limiting
    # ------------------------------------------------------------------ #
    RATE_LIMIT_LOGIN_ATTEMPTS: int = 10
    RATE_LIMIT_OTP_ATTEMPTS: int = 5
    RATE_LIMIT_WINDOW_SECONDS: int = 900

    # ------------------------------------------------------------------ #
    # Validation
    # ------------------------------------------------------------------ #
    @field_validator("ENVIRONMENT")
    @classmethod
    def validate_environment(cls, v: str) -> str:
        allowed = {"development", "staging", "production", "test"}
        if v not in allowed:
            raise ValueError(f"ENVIRONMENT must be one of {allowed}")
        return v

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if self.ENVIRONMENT == "production":
            if not self.EMAIL_API_KEY and not self.SMTP_HOST:
                import warnings
                warnings.warn(
                    "EMAIL_API_KEY or SMTP_HOST not configured. "
                    "Email notifications will be unavailable.",
                    stacklevel=2,
                )
            if not self.SMS_API_KEY:
                import warnings
                warnings.warn(
                    "SMS_API_KEY not configured. "
                    "SMS notifications will be unavailable.",
                    stacklevel=2,
                )
        return self

    @property
    def is_email_configured(self) -> bool:
        if self.EMAIL_PROVIDER == "resend":
            return bool(self.EMAIL_API_KEY)
        if self.EMAIL_PROVIDER == "smtp":
            return all([self.SMTP_HOST, self.SMTP_USER, self.SMTP_PASSWORD])
        return False

    @property
    def is_sms_configured(self) -> bool:
        if self.SMS_PROVIDER == "twilio":
            return all([
                self.TWILIO_ACCOUNT_SID,
                self.TWILIO_AUTH_TOKEN,
                self.TWILIO_FROM_NUMBER,
            ])
        return bool(self.SMS_API_KEY and self.SMS_SENDER_ID)

    @property
    def is_google_air_quality_configured(self) -> bool:
        return bool(self.GOOGLE_AIR_QUALITY_API_KEY)


settings = Settings()
