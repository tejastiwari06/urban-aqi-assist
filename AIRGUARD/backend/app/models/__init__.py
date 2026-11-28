"""
SQLAlchemy ORM models for AIRGUARD.
All timestamps stored as UTC. No raw OTPs, passwords or secrets.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional, List

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    JSON,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB as PG_JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

# Portable types compatible with both PostgreSQL and SQLite (in-memory test runner)
PORTABLE_UUID = Uuid(as_uuid=True).with_variant(PG_UUID(as_uuid=True), "postgresql")
PORTABLE_JSON = JSON().with_variant(PG_JSONB, "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ------------------------------------------------------------------ #
# Users
# ------------------------------------------------------------------ #

class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        PORTABLE_UUID, primary_key=True, default=uuid.uuid4
    )
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    email_normalized: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    phone: Mapped[Optional[str]] = mapped_column(String(20))  # E.164 format
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    is_email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_phone_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_fully_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    # Relationships
    sessions: Mapped[List["UserSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    email_challenges: Mapped[List["EmailVerificationChallenge"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    phone_challenges: Mapped[List["PhoneVerificationChallenge"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    saved_locations: Mapped[List["SavedLocation"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    monitoring_preference: Mapped[Optional["MonitoringPreference"]] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    alert_events: Mapped[List["AlertEvent"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    notification_consents: Mapped[List["UserNotificationConsent"]] = relationship(back_populates="user", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_users_email_normalized", "email_normalized"),
        Index("ix_users_phone", "phone"),
    )


class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[uuid.UUID] = mapped_column(PORTABLE_UUID, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(256), nullable=False, unique=True, index=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45))
    user_agent: Mapped[Optional[str]] = mapped_column(String(512))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    user: Mapped["User"] = relationship(back_populates="sessions")


# ------------------------------------------------------------------ #
# OTP Verification Challenges
# ------------------------------------------------------------------ #

class EmailVerificationChallenge(Base):
    __tablename__ = "email_verification_challenges"

    id: Mapped[uuid.UUID] = mapped_column(PORTABLE_UUID, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    otp_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    otp_salt: Mapped[str] = mapped_column(String(64), nullable=False)
    is_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_resend_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    resend_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    user: Mapped["User"] = relationship(back_populates="email_challenges")


class PhoneVerificationChallenge(Base):
    __tablename__ = "phone_verification_challenges"

    id: Mapped[uuid.UUID] = mapped_column(PORTABLE_UUID, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    otp_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    otp_salt: Mapped[str] = mapped_column(String(64), nullable=False)
    is_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_resend_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    resend_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    user: Mapped["User"] = relationship(back_populates="phone_challenges")


# ------------------------------------------------------------------ #
# Locations
# ------------------------------------------------------------------ #

class SavedLocation(Base):
    __tablename__ = "saved_locations"

    id: Mapped[uuid.UUID] = mapped_column(PORTABLE_UUID, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[Optional[str]] = mapped_column(String(512))
    latitude: Mapped[float] = mapped_column(Numeric(precision=10, scale=7), nullable=False)
    longitude: Mapped[float] = mapped_column(Numeric(precision=10, scale=7), nullable=False)
    city: Mapped[Optional[str]] = mapped_column(String(255))
    state: Mapped[Optional[str]] = mapped_column(String(255))
    country: Mapped[Optional[str]] = mapped_column(String(100))
    country_code: Mapped[Optional[str]] = mapped_column(String(10))
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_current_location: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="saved_locations")


# ------------------------------------------------------------------ #
# Monitoring
# ------------------------------------------------------------------ #

class MonitoringPreference(Base):
    __tablename__ = "monitoring_preferences"

    id: Mapped[uuid.UUID] = mapped_column(PORTABLE_UUID, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    monitoring_location_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("saved_locations.id", ondelete="SET NULL"))
    interval_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    aqi_threshold: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    notify_email: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_sms: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    quiet_hours_start: Mapped[Optional[str]] = mapped_column(String(5))   # "22:00"
    quiet_hours_end: Mapped[Optional[str]] = mapped_column(String(5))     # "07:00"
    cooldown_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    last_check_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    next_check_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="monitoring_preference")
    monitoring_location: Mapped[Optional["SavedLocation"]] = relationship()


class MonitoringState(Base):
    """Tracks the last known AQI state for threshold crossing detection."""
    __tablename__ = "monitoring_states"

    id: Mapped[uuid.UUID] = mapped_column(PORTABLE_UUID, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    last_aqi: Mapped[Optional[int]] = mapped_column(Integer)
    last_aqi_category: Mapped[Optional[str]] = mapped_column(String(50))
    last_reading_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_alert_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_report_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[Optional[str]] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user: Mapped["User"] = relationship()


# ------------------------------------------------------------------ #
# Air Quality Data
# ------------------------------------------------------------------ #

class AirQualityReading(Base):
    __tablename__ = "air_quality_readings"

    id: Mapped[uuid.UUID] = mapped_column(PORTABLE_UUID, primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)  # google | open_meteo
    provider_measurement_type: Mapped[str] = mapped_column(String(50), nullable=False)  # observed | modelled | forecast
    latitude: Mapped[float] = mapped_column(Numeric(precision=10, scale=7), nullable=False)
    longitude: Mapped[float] = mapped_column(Numeric(precision=10, scale=7), nullable=False)
    location_name: Mapped[Optional[str]] = mapped_column(String(512))
    aqi_value: Mapped[Optional[int]] = mapped_column(Integer)
    aqi_index_system: Mapped[Optional[str]] = mapped_column(String(50))  # US_EPA | IN_CPCB | UAQI
    aqi_category: Mapped[Optional[str]] = mapped_column(String(100))
    measurement_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    is_forecast: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    raw_provider_data: Mapped[Optional[dict]] = mapped_column(PORTABLE_JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    pollutants: Mapped[List["PollutantMeasurement"]] = relationship(back_populates="reading", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_readings_provider_location_time", "provider", "latitude", "longitude", "measurement_time"),
        Index("ix_readings_measurement_time", "measurement_time"),
    )


class PollutantMeasurement(Base):
    __tablename__ = "pollutant_measurements"

    id: Mapped[uuid.UUID] = mapped_column(PORTABLE_UUID, primary_key=True, default=uuid.uuid4)
    reading_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("air_quality_readings.id", ondelete="CASCADE"), nullable=False, index=True)
    pollutant: Mapped[str] = mapped_column(String(50), nullable=False)  # pm25 | pm10 | no2 | so2 | o3 | co
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[float] = mapped_column(Numeric(precision=12, scale=4), nullable=False)
    unit: Mapped[str] = mapped_column(String(30), nullable=False)  # μg/m³ | ppb | ppm
    sub_index: Mapped[Optional[int]] = mapped_column(Integer)

    reading: Mapped["AirQualityReading"] = relationship(back_populates="pollutants")


# ------------------------------------------------------------------ #
# Alerts
# ------------------------------------------------------------------ #

class AlertEvent(Base):
    __tablename__ = "alert_events"

    id: Mapped[uuid.UUID] = mapped_column(PORTABLE_UUID, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    reading_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("air_quality_readings.id", ondelete="SET NULL"))
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)  # threshold_crossed | escalation | improvement | test
    aqi_value: Mapped[Optional[int]] = mapped_column(Integer)
    aqi_category: Mapped[Optional[str]] = mapped_column(String(100))
    aqi_index_system: Mapped[Optional[str]] = mapped_column(String(50))
    location_name: Mapped[Optional[str]] = mapped_column(String(512))
    latitude: Mapped[Optional[float]] = mapped_column(Numeric(precision=10, scale=7))
    longitude: Mapped[Optional[float]] = mapped_column(Numeric(precision=10, scale=7))
    idempotency_key: Mapped[str] = mapped_column(String(256), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="alert_events")
    notification_jobs: Mapped[List["NotificationJob"]] = relationship(back_populates="alert_event", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_alert_events_user_id_created_at", "user_id", "created_at"),
        UniqueConstraint("idempotency_key", name="uq_alert_events_idempotency_key"),
    )


class NotificationJob(Base):
    __tablename__ = "notification_jobs"

    id: Mapped[uuid.UUID] = mapped_column(PORTABLE_UUID, primary_key=True, default=uuid.uuid4)
    alert_event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("alert_events.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)  # email | sms
    recipient: Mapped[str] = mapped_column(String(255), nullable=False)  # email address or phone number
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    provider: Mapped[Optional[str]] = mapped_column(String(50))
    provider_message_id: Mapped[Optional[str]] = mapped_column(String(255))
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    last_error: Mapped[Optional[str]] = mapped_column(Text)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    next_retry_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    alert_event: Mapped["AlertEvent"] = relationship(back_populates="notification_jobs")
    deliveries: Mapped[List["NotificationDelivery"]] = relationship(back_populates="job", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_notification_jobs_status", "status"),
        Index("ix_notification_jobs_next_retry_at", "next_retry_at"),
    )


class NotificationDelivery(Base):
    __tablename__ = "notification_deliveries"

    id: Mapped[uuid.UUID] = mapped_column(PORTABLE_UUID, primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notification_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)  # accepted | failed | delivered | bounced
    provider_response: Mapped[Optional[dict]] = mapped_column(PORTABLE_JSON)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    job: Mapped["NotificationJob"] = relationship(back_populates="deliveries")


class UserNotificationConsent(Base):
    __tablename__ = "user_notification_consents"

    id: Mapped[uuid.UUID] = mapped_column(PORTABLE_UUID, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)  # email | sms
    purpose: Mapped[str] = mapped_column(String(50), nullable=False)  # account | alerts
    is_consented: Mapped[bool] = mapped_column(Boolean, nullable=False)
    consented_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    ip_address: Mapped[Optional[str]] = mapped_column(String(45))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="notification_consents")

    __table_args__ = (
        UniqueConstraint("user_id", "channel", "purpose", name="uq_consents_user_channel_purpose"),
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(PORTABLE_UUID, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[Optional[str]] = mapped_column(String(50))
    resource_id: Mapped[Optional[str]] = mapped_column(String(255))
    ip_address: Mapped[Optional[str]] = mapped_column(String(45))
    details: Mapped[Optional[dict]] = mapped_column(PORTABLE_JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        Index("ix_audit_logs_user_id_created_at", "user_id", "created_at"),
        Index("ix_audit_logs_action", "action"),
    )
