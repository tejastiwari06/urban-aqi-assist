"""
Air Quality provider abstraction layer.
Supports Google Air Quality API and Open-Meteo (free, no key required).
Never returns fake/hardcoded AQI values.
"""
from __future__ import annotations

import hashlib
import json
from abc import ABC, abstractmethod
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any, Tuple
import structlog
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.core.config import settings
from app.schemas.air_quality import (
    AirQualityData, PollutantData, ForecastHour, ForecastResponse,
    HistoricalPoint, HistoryResponse,
)

logger = structlog.get_logger(__name__)

PROVIDER_TIMEOUT = settings.PROVIDER_REQUEST_TIMEOUT

# ------------------------------------------------------------------ #
# Indian AQI classification (CPCB framework)
# ------------------------------------------------------------------ #
IN_AQI_CATEGORIES = [
    (0, 50, "Good"),
    (51, 100, "Satisfactory"),
    (101, 200, "Moderately Polluted"),
    (201, 300, "Poor"),
    (301, 400, "Very Poor"),
    (401, 500, "Severe"),
]

US_AQI_CATEGORIES = [
    (0, 50, "Good"),
    (51, 100, "Moderate"),
    (101, 150, "Unhealthy for Sensitive Groups"),
    (151, 200, "Unhealthy"),
    (201, 300, "Very Unhealthy"),
    (301, 500, "Hazardous"),
]


def classify_in_aqi(aqi: int) -> str:
    """Classify AQI using Indian CPCB framework."""
    for lo, hi, cat in IN_AQI_CATEGORIES:
        if lo <= aqi <= hi:
            return cat
    return "Severe" if aqi > 500 else "Unknown"


def classify_us_aqi(aqi: int) -> str:
    """Classify AQI using US EPA framework."""
    for lo, hi, cat in US_AQI_CATEGORIES:
        if lo <= aqi <= hi:
            return cat
    return "Hazardous" if aqi > 500 else "Unknown"


# Function aliases for backward compatibility and testing
classify_aqi_in_cpcb = classify_in_aqi
classify_aqi_us_epa = classify_us_aqi


def aqi_category_color(category: str) -> str:
    """Return CSS color for AQI category."""
    colors = {
        "Good": "#00e400",
        "Satisfactory": "#a8e05f",
        "Moderate": "#ffff00",
        "Moderately Polluted": "#ffff00",
        "Unhealthy for Sensitive Groups": "#ff7e00",
        "Poor": "#ff7e00",
        "Unhealthy": "#ff0000",
        "Very Unhealthy": "#8f3f97",
        "Very Poor": "#8f3f97",
        "Hazardous": "#7e0023",
        "Severe": "#7e0023",
    }
    return colors.get(category, "#888888")


# ------------------------------------------------------------------ #
# Base Provider
# ------------------------------------------------------------------ #

class AirQualityProvider(ABC):
    """Abstract base class for air quality data providers."""

    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    def is_configured(self) -> bool:
        return True

    @abstractmethod
    async def get_current(
        self, lat: float, lon: float
    ) -> Optional[AirQualityData]: ...

    @abstractmethod
    async def get_forecast(
        self, lat: float, lon: float, hours: int = 48
    ) -> Optional[ForecastResponse]: ...

    async def get_history(
        self, lat: float, lon: float,
        start: datetime, end: datetime,
    ) -> Optional[HistoryResponse]:
        """History is optional — not all providers support it."""
        return None


# ------------------------------------------------------------------ #
# Open-Meteo Provider (Free, no API key required for basic usage)
# ------------------------------------------------------------------ #

class OpenMeteoProvider(AirQualityProvider):
    """
    Open-Meteo Air Quality API.
    Model-based forecast and historical data. NOT direct station observations.
    Free tier — no API key required for standard usage.
    """
    BASE_URL = settings.OPEN_METEO_BASE_URL

    @property
    def name(self) -> str:
        return "open_meteo"

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=1, max=4),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.NetworkError)),
    )
    async def get_current(
        self, lat: float, lon: float
    ) -> Optional[AirQualityData]:
        """Fetch current air quality from Open-Meteo (model-based)."""
        params = {
            "latitude": round(lat, 4),
            "longitude": round(lon, 4),
            "current": [
                "pm10", "pm2_5", "carbon_monoxide", "nitrogen_dioxide",
                "sulphur_dioxide", "ozone", "european_aqi", "us_aqi",
            ],
            "timezone": "UTC",
        }
        try:
            async with httpx.AsyncClient(timeout=PROVIDER_TIMEOUT) as client:
                resp = await client.get(f"{self.BASE_URL}/air-quality", params=params)
                resp.raise_for_status()
                raw = resp.json()
        except httpx.TimeoutException:
            logger.warning("Open-Meteo timeout")
            raise
        except httpx.HTTPStatusError as e:
            logger.warning("Open-Meteo HTTP error", status=e.response.status_code)
            return None
        except Exception as e:
            logger.error("Open-Meteo unexpected error", error=str(e))
            return None

        current = raw.get("current", {})
        if not current:
            hourly = raw.get("hourly", {})
            if hourly and hourly.get("time"):
                current = {
                    k: v[0] if isinstance(v, list) and len(v) > 0 else v
                    for k, v in hourly.items()
                }
            else:
                return None

        # US AQI is more universally available from Open-Meteo
        us_aqi = current.get("us_aqi")
        aqi_value = int(us_aqi) if us_aqi is not None else None
        aqi_category = classify_us_aqi(aqi_value) if aqi_value is not None else None

        pollutants = []
        mapping = [
            ("pm2_5", "PM2.5", "μg/m³"),
            ("pm10", "PM10", "μg/m³"),
            ("nitrogen_dioxide", "NO₂", "μg/m³"),
            ("sulphur_dioxide", "SO₂", "μg/m³"),
            ("ozone", "O₃", "μg/m³"),
            ("carbon_monoxide", "CO", "μg/m³"),
        ]
        for key, display, unit in mapping:
            val = current.get(key)
            if val is not None:
                pollutants.append(PollutantData(
                    pollutant=key,
                    display_name=display,
                    value=round(float(val), 2),
                    unit=unit,
                ))

        time_str = current.get("time", "")
        try:
            measurement_time = datetime.fromisoformat(time_str).replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            measurement_time = datetime.now(timezone.utc)

        return AirQualityData(
            provider=self.name,
            provider_measurement_type="modelled",
            latitude=lat,
            longitude=lon,
            aqi_value=aqi_value,
            aqi_index_system="US_EPA",
            aqi_category=aqi_category,
            measurement_time=measurement_time,
            retrieved_at=datetime.now(timezone.utc),
            is_forecast=False,
            pollutants=pollutants,
        )

    async def fetch_current(self, latitude: float, longitude: float) -> Optional[AirQualityData]:
        """Alias for get_current matching alternate naming conventions."""
        return await self.get_current(lat=latitude, lon=longitude)

    async def get_forecast(
        self, lat: float, lon: float, hours: int = 48
    ) -> Optional[ForecastResponse]:
        """Fetch hourly air quality forecast from Open-Meteo."""
        params = {
            "latitude": round(lat, 4),
            "longitude": round(lon, 4),
            "hourly": [
                "pm10", "pm2_5", "carbon_monoxide", "nitrogen_dioxide",
                "sulphur_dioxide", "ozone", "us_aqi",
            ],
            "forecast_days": min(5, (hours // 24) + 1),
            "timezone": "UTC",
        }
        try:
            async with httpx.AsyncClient(timeout=PROVIDER_TIMEOUT) as client:
                resp = await client.get(f"{self.BASE_URL}/air-quality", params=params)
                resp.raise_for_status()
                raw = resp.json()
        except Exception as e:
            logger.error("Open-Meteo forecast error", error=str(e))
            return None

        hourly = raw.get("hourly", {})
        times = hourly.get("time", [])
        us_aqis = hourly.get("us_aqi", [])
        pm25_vals = hourly.get("pm2_5", [])
        pm10_vals = hourly.get("pm10", [])
        no2_vals = hourly.get("nitrogen_dioxide", [])

        forecast_hours = []
        for i, t in enumerate(times[:hours]):
            try:
                ts = datetime.fromisoformat(t).replace(tzinfo=timezone.utc)
            except (ValueError, TypeError):
                continue

            aqi = us_aqis[i] if i < len(us_aqis) else None
            aqi_val = int(aqi) if aqi is not None else None

            pollutants = []
            for vals, key, disp, unit in [
                (pm25_vals, "pm2_5", "PM2.5", "μg/m³"),
                (pm10_vals, "pm10", "PM10", "μg/m³"),
                (no2_vals, "nitrogen_dioxide", "NO₂", "μg/m³"),
            ]:
                v = vals[i] if i < len(vals) else None
                if v is not None:
                    pollutants.append(PollutantData(
                        pollutant=key,
                        display_name=disp,
                        value=round(float(v), 2),
                        unit=unit,
                    ))

            forecast_hours.append(ForecastHour(
                time=ts,
                aqi_value=aqi_val,
                aqi_category=classify_us_aqi(aqi_val) if aqi_val is not None else None,
                pollutants=pollutants,
            ))

        return ForecastResponse(
            provider=self.name,
            hourly=forecast_hours,
            generated_at=datetime.now(timezone.utc),
            is_model_based=True,
        )

    async def get_history(
        self,
        lat: float,
        lon: float,
        start: datetime,
        end: datetime,
    ) -> Optional[HistoryResponse]:
        """Fetch historical air quality from Open-Meteo historical endpoint."""
        params = {
            "latitude": round(lat, 4),
            "longitude": round(lon, 4),
            "hourly": ["pm10", "pm2_5", "nitrogen_dioxide", "us_aqi"],
            "start_date": start.strftime("%Y-%m-%d"),
            "end_date": end.strftime("%Y-%m-%d"),
            "timezone": "UTC",
        }
        try:
            async with httpx.AsyncClient(timeout=PROVIDER_TIMEOUT) as client:
                resp = await client.get(
                    "https://historical-forecast-api.open-meteo.com/v1/forecast",
                    params=params,
                )
                resp.raise_for_status()
                raw = resp.json()
        except Exception as e:
            logger.error("Open-Meteo history error", error=str(e))
            return None

        hourly = raw.get("hourly", {})
        times = hourly.get("time", [])
        us_aqis = hourly.get("us_aqi", [])
        pm25s = hourly.get("pm2_5", [])
        pm10s = hourly.get("pm10", [])
        no2s = hourly.get("nitrogen_dioxide", [])

        points = []
        for i, t in enumerate(times):
            try:
                ts = datetime.fromisoformat(t).replace(tzinfo=timezone.utc)
            except (ValueError, TypeError):
                continue

            aqi = us_aqis[i] if i < len(us_aqis) else None
            aqi_val = int(aqi) if aqi is not None else None

            points.append(HistoricalPoint(
                time=ts,
                aqi_value=aqi_val,
                aqi_category=classify_us_aqi(aqi_val) if aqi_val is not None else None,
                pm25=round(float(pm25s[i]), 2) if i < len(pm25s) and pm25s[i] is not None else None,
                pm10=round(float(pm10s[i]), 2) if i < len(pm10s) and pm10s[i] is not None else None,
                no2=round(float(no2s[i]), 2) if i < len(no2s) and no2s[i] is not None else None,
            ))

        return HistoryResponse(
            provider=self.name,
            data=points,
            from_time=start,
            to_time=end,
            total_records=len(points),
            note="Historical data from Open-Meteo model-based reanalysis. Not direct station observations.",
        )


# ------------------------------------------------------------------ #
# Google Air Quality Provider
# ------------------------------------------------------------------ #

class GoogleAirQualityProvider(AirQualityProvider):
    """
    Google Air Quality API provider.
    Requires GOOGLE_AIR_QUALITY_API_KEY to be configured.
    """
    BASE_URL = "https://airquality.googleapis.com/v1"

    @property
    def name(self) -> str:
        return "google"

    @property
    def is_configured(self) -> bool:
        return settings.is_google_air_quality_configured

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=1, max=4),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.NetworkError)),
    )
    async def get_current(
        self, lat: float, lon: float
    ) -> Optional[AirQualityData]:
        if not self.is_configured:
            return None

        payload = {
            "location": {"latitude": lat, "longitude": lon},
            "extraComputations": [
                "HEALTH_RECOMMENDATIONS",
                "DOMINANT_POLLUTANT_CONCENTRATION",
                "POLLUTANT_ADDITIONAL_INFO",
                "LOCAL_AQI",
                "POLLUTANT_CONCENTRATION",
            ],
            "languageCode": "en",
        }
        url = f"{self.BASE_URL}/currentConditions:lookup"
        params = {"key": settings.GOOGLE_AIR_QUALITY_API_KEY}

        try:
            async with httpx.AsyncClient(timeout=PROVIDER_TIMEOUT) as client:
                resp = await client.post(url, json=payload, params=params)
                resp.raise_for_status()
                raw = resp.json()
        except httpx.TimeoutException:
            logger.warning("Google AQI timeout")
            raise
        except httpx.HTTPStatusError as e:
            logger.warning("Google AQI HTTP error", status=e.response.status_code)
            return None
        except Exception as e:
            logger.error("Google AQI unexpected error", error=str(e))
            return None

        # Parse response
        indexes = raw.get("indexes", [])
        aqi_value = None
        aqi_index_system = None
        aqi_category = None

        for idx in indexes:
            code = idx.get("code", "")
            if code == "ind_cpcb":
                # Prefer Indian AQI when available
                aqi_value = idx.get("aqi")
                aqi_index_system = "IN_CPCB"
                aqi_category = idx.get("category") or (
                    classify_in_aqi(aqi_value) if aqi_value is not None else None
                )
                break

        if aqi_value is None:
            for idx in indexes:
                code = idx.get("code", "")
                if code == "uaqi":
                    aqi_value = idx.get("aqi")
                    aqi_index_system = "UAQI"
                    aqi_category = idx.get("category")
                    break
                elif code == "usa_epa":
                    aqi_value = idx.get("aqi")
                    aqi_index_system = "US_EPA"
                    aqi_category = idx.get("category") or (
                        classify_us_aqi(aqi_value) if aqi_value is not None else None
                    )

        # Parse pollutants
        pollutants = []
        for p in raw.get("pollutants", []):
            concentration = p.get("concentration", {})
            val = concentration.get("value")
            if val is not None:
                pollutants.append(PollutantData(
                    pollutant=p.get("code", ""),
                    display_name=p.get("displayName", ""),
                    value=round(float(val), 4),
                    unit=concentration.get("units", "μg/m³"),
                ))

        # Parse time
        time_str = raw.get("dateTime", "")
        try:
            measurement_time = datetime.fromisoformat(time_str.replace("Z", "+00:00"))
        except (ValueError, TypeError):
            measurement_time = datetime.now(timezone.utc)

        return AirQualityData(
            provider=self.name,
            provider_measurement_type="observed",
            latitude=lat,
            longitude=lon,
            aqi_value=aqi_value,
            aqi_index_system=aqi_index_system,
            aqi_category=aqi_category,
            measurement_time=measurement_time,
            retrieved_at=datetime.now(timezone.utc),
            is_forecast=False,
            pollutants=pollutants,
        )

    async def get_forecast(
        self, lat: float, lon: float, hours: int = 48
    ) -> Optional[ForecastResponse]:
        if not self.is_configured:
            return None

        payload = {
            "location": {"latitude": lat, "longitude": lon},
            "period": {
                "startTime": datetime.now(timezone.utc).isoformat(),
                "endTime": (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat(),
            },
            "pageSize": min(hours, 120),
            "languageCode": "en",
        }
        url = f"{self.BASE_URL}/forecast:lookup"
        params = {"key": settings.GOOGLE_AIR_QUALITY_API_KEY}

        try:
            async with httpx.AsyncClient(timeout=PROVIDER_TIMEOUT) as client:
                resp = await client.post(url, json=payload, params=params)
                resp.raise_for_status()
                raw = resp.json()
        except Exception as e:
            logger.error("Google AQI forecast error", error=str(e))
            return None

        hourly_forecasts = raw.get("hourlyForecasts", [])
        hours_out = []

        for hf in hourly_forecasts:
            indexes = hf.get("indexes", [])
            aqi_value = None
            aqi_category = None

            for idx in indexes:
                if idx.get("code") in ("uaqi", "usa_epa"):
                    aqi_value = idx.get("aqi")
                    aqi_category = idx.get("category")
                    break

            time_str = hf.get("dateTime", "")
            try:
                ts = datetime.fromisoformat(time_str.replace("Z", "+00:00"))
            except (ValueError, TypeError):
                continue

            hours_out.append(ForecastHour(
                time=ts,
                aqi_value=aqi_value,
                aqi_category=aqi_category,
            ))

        return ForecastResponse(
            provider=self.name,
            hourly=hours_out,
            generated_at=datetime.now(timezone.utc),
            is_model_based=False,
        )


# ------------------------------------------------------------------ #
# Provider Registry & Fallback Orchestration
# ------------------------------------------------------------------ #

class AirQualityProviderRegistry:
    """
    Manages multiple providers with fallback logic.
    Provider priority: Google (if configured) → Open-Meteo
    """

    def __init__(self) -> None:
        self._google = GoogleAirQualityProvider()
        self._open_meteo = OpenMeteoProvider()

    @property
    def primary_provider(self) -> AirQualityProvider:
        return self._google if self._google.is_configured else self._open_meteo

    @property
    def fallback_provider(self) -> Optional[AirQualityProvider]:
        return self._open_meteo if self._google.is_configured else None

    async def get_current(
        self, lat: float, lon: float
    ) -> Tuple[Optional[AirQualityData], bool, Optional[str]]:
        """
        Returns (data, fallback_used, fallback_provider_name).
        Never returns fake data. Returns (None, False, None) if all providers fail.
        """
        primary = self.primary_provider
        data = await primary.get_current(lat, lon)

        if data:
            return data, False, None

        fallback = self.fallback_provider
        if fallback:
            logger.warning("Primary provider failed, trying fallback", fallback=fallback.name)
            data = await fallback.get_current(lat, lon)
            if data:
                return data, True, fallback.name

        return None, False, None

    async def get_forecast(
        self, lat: float, lon: float, hours: int = 48
    ) -> Optional[ForecastResponse]:
        primary = self.primary_provider
        result = await primary.get_forecast(lat, lon, hours)
        if result:
            return result

        fallback = self.fallback_provider
        if fallback:
            return await fallback.get_forecast(lat, lon, hours)
        return None

    async def get_history(
        self, lat: float, lon: float, start: datetime, end: datetime
    ) -> Optional[HistoryResponse]:
        # Open-Meteo provides history
        return await self._open_meteo.get_history(lat, lon, start, end)


# Singleton registry
provider_registry = AirQualityProviderRegistry()
