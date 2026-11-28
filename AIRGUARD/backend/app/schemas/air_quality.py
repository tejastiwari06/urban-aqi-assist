"""Air quality, location, monitoring, and alert schemas."""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator
import uuid


# ------------------------------------------------------------------ #
# Air Quality
# ------------------------------------------------------------------ #

class PollutantData(BaseModel):
    pollutant: str
    display_name: str
    value: float
    unit: str
    sub_index: Optional[int] = None

    @property
    def code(self) -> str:
        return self.pollutant


class AirQualityData(BaseModel):
    provider: str
    provider_measurement_type: str  # observed | modelled | forecast
    latitude: float
    longitude: float
    location_name: Optional[str] = None
    aqi_value: Optional[int] = None
    aqi_index_system: Optional[str] = None  # US_EPA | IN_CPCB | UAQI
    aqi_category: Optional[str] = None
    measurement_time: datetime
    retrieved_at: datetime
    is_forecast: bool = False
    pollutants: List[PollutantData] = []
    data_age_seconds: Optional[int] = None
    is_stale: bool = False
    is_cached: bool = False

    @property
    def is_model_based(self) -> bool:
        return self.provider_measurement_type == "modelled"


class CurrentAQIResponse(BaseModel):
    data: Optional[AirQualityData] = None
    status: str  # ok | stale | unavailable | unconfigured
    message: Optional[str] = None
    fallback_used: bool = False
    fallback_provider: Optional[str] = None
    is_stale: bool = False


class ForecastHour(BaseModel):
    time: datetime
    aqi_value: Optional[int] = None
    aqi_category: Optional[str] = None
    pollutants: List[PollutantData] = []


class ForecastResponse(BaseModel):
    provider: str
    location_name: Optional[str] = None
    hourly: List[ForecastHour] = []
    generated_at: datetime
    is_model_based: bool = True
    model_note: str = "Forecast values are model-based estimates, not direct station measurements"


class HistoricalPoint(BaseModel):
    time: datetime
    aqi_value: Optional[int] = None
    aqi_category: Optional[str] = None
    pm25: Optional[float] = None
    pm10: Optional[float] = None
    no2: Optional[float] = None


class HistoryResponse(BaseModel):
    provider: str
    location_name: Optional[str] = None
    data: List[HistoricalPoint] = []
    from_time: datetime
    to_time: datetime
    total_records: int
    note: Optional[str] = None


# ------------------------------------------------------------------ #
# Location
# ------------------------------------------------------------------ #

class LocationCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    display_name: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    country_code: Optional[str] = None
    is_primary: bool = False
    is_current_location: bool = False


class LocationUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    is_primary: Optional[bool] = None


class LocationResponse(BaseModel):
    id: str
    name: str
    display_name: Optional[str]
    latitude: float
    longitude: float
    city: Optional[str]
    state: Optional[str]
    country: Optional[str]
    country_code: Optional[str]
    is_primary: bool
    is_current_location: bool
    created_at: datetime

    class Config:
        from_attributes = True


class ReverseGeocodeResponse(BaseModel):
    display_name: str
    city: Optional[str]
    state: Optional[str]
    country: Optional[str]
    country_code: Optional[str]


# ------------------------------------------------------------------ #
# Monitoring
# ------------------------------------------------------------------ #

class MonitoringPreferencesUpdate(BaseModel):
    is_enabled: Optional[bool] = None
    monitoring_location_id: Optional[str] = None
    interval_minutes: Optional[int] = Field(None, ge=5, le=1440)
    aqi_threshold: Optional[int] = Field(None, ge=0, le=500)
    notify_email: Optional[bool] = None
    notify_sms: Optional[bool] = None
    quiet_hours_start: Optional[str] = None  # HH:MM
    quiet_hours_end: Optional[str] = None    # HH:MM
    cooldown_minutes: Optional[int] = Field(None, ge=15, le=1440)

    @field_validator("quiet_hours_start", "quiet_hours_end")
    @classmethod
    def validate_time_format(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        import re
        if not re.match(r"^([01]\d|2[0-3]):([0-5]\d)$", v):
            raise ValueError("Time must be in HH:MM format (e.g. 22:00)")
        return v


class MonitoringStatusResponse(BaseModel):
    is_enabled: bool
    monitoring_location: Optional[LocationResponse] = None
    interval_minutes: int
    aqi_threshold: int
    notify_email: bool
    notify_sms: bool
    quiet_hours_start: Optional[str]
    quiet_hours_end: Optional[str]
    cooldown_minutes: int
    last_check_at: Optional[datetime]
    next_check_at: Optional[datetime]
    last_known_aqi: Optional[int] = None
    last_known_category: Optional[str] = None


# ------------------------------------------------------------------ #
# Alerts
# ------------------------------------------------------------------ #

class AlertEventResponse(BaseModel):
    id: str
    event_type: str
    aqi_value: Optional[int]
    aqi_category: Optional[str]
    aqi_index_system: Optional[str]
    location_name: Optional[str]
    created_at: datetime
    channels_notified: List[str] = []
    delivery_summary: Optional[str] = None

    class Config:
        from_attributes = True


class NotificationDeliveryResponse(BaseModel):
    id: str
    channel: str
    recipient: str
    status: str
    provider: Optional[str]
    attempt_count: int
    last_error: Optional[str]
    created_at: datetime
    updated_at: datetime


class AlertDetailResponse(BaseModel):
    alert: AlertEventResponse
    deliveries: List[NotificationDeliveryResponse]


class AlertsListResponse(BaseModel):
    items: List[AlertEventResponse]
    total: int
    page: int
    page_size: int


# ------------------------------------------------------------------ #
# Settings
# ------------------------------------------------------------------ #

class SettingsResponse(BaseModel):
    profile: dict
    monitoring: Optional[MonitoringStatusResponse]
    notification_consents: dict
    email_configured: bool
    sms_configured: bool
    google_air_quality_configured: bool


class ProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=255)


class TestAlertRequest(BaseModel):
    channel: str = Field(..., pattern=r"^(email|sms|both)$")
