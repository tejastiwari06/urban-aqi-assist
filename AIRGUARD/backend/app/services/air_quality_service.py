"""
Air Quality Service: handles caching, DB persistence, and provider orchestration.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone, timedelta
from typing import Optional, Tuple
import structlog

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import AirQualityReading, PollutantMeasurement
from app.providers.air_quality import provider_registry
from app.schemas.air_quality import (
    AirQualityData, CurrentAQIResponse, ForecastResponse, HistoryResponse,
)

logger = structlog.get_logger(__name__)

STALE_THRESHOLD_SECONDS = settings.AIR_QUALITY_CACHE_TTL


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AirQualityService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_current(
        self, lat: float, lon: float, location_name: Optional[str] = None,
        force_refresh: bool = False,
    ) -> CurrentAQIResponse:
        """
        Get current air quality. Uses DB cache when fresh.
        Always labels source, staleness, and provider.
        Never returns fabricated values.
        """
        # Round to 2 decimal places for cache key (≈1km precision)
        lat_r = round(lat, 2)
        lon_r = round(lon, 2)

        if not force_refresh:
            cached = await self._get_cached_reading(lat_r, lon_r)
            if cached:
                data = self._reading_to_schema(cached, location_name)
                age = int((_utcnow() - cached.retrieved_at.replace(tzinfo=timezone.utc)).total_seconds())
                data.data_age_seconds = age
                data.is_cached = True
                data.is_stale = age > STALE_THRESHOLD_SECONDS
                return CurrentAQIResponse(
                    data=data,
                    status="stale" if data.is_stale else "ok",
                    is_stale=data.is_stale,
                )

        # Fetch from provider
        raw_data, fallback_used, fallback_provider = await provider_registry.get_current(lat, lon)

        if raw_data is None:
            # Return last known cached data with stale warning
            cached = await self._get_latest_reading(lat_r, lon_r)
            if cached:
                data = self._reading_to_schema(cached, location_name)
                data.is_cached = True
                data.is_stale = True
                age = int((_utcnow() - cached.retrieved_at.replace(tzinfo=timezone.utc)).total_seconds())
                data.data_age_seconds = age
                return CurrentAQIResponse(
                    data=data,
                    status="stale",
                    message="Live data unavailable. Showing last cached reading.",
                    fallback_used=True,
                )
            return CurrentAQIResponse(
                data=None,
                status="unavailable",
                message="Air quality data is currently unavailable. Please check your API configuration.",
            )

        if location_name:
            raw_data.location_name = location_name

        # Persist to DB
        await self._save_reading(raw_data, lat_r, lon_r)

        raw_data.data_age_seconds = 0
        raw_data.is_cached = False
        raw_data.is_stale = False

        return CurrentAQIResponse(
            data=raw_data,
            status="ok",
            fallback_used=fallback_used,
            fallback_provider=fallback_provider,
        )

    async def get_forecast(
        self, lat: float, lon: float, hours: int = 48
    ) -> Optional[ForecastResponse]:
        return await provider_registry.get_forecast(lat, lon, hours)

    async def get_history(
        self,
        lat: float,
        lon: float,
        start: datetime,
        end: datetime,
        from_db: bool = True,
    ) -> Optional[HistoryResponse]:
        if from_db:
            # Try DB first
            db_history = await self._get_history_from_db(lat, lon, start, end)
            if db_history and len(db_history.data) > 0:
                return db_history

        # Fallback to provider
        return await provider_registry.get_history(lat, lon, start, end)

    async def _get_cached_reading(
        self, lat: float, lon: float
    ) -> Optional[AirQualityReading]:
        """Get reading within cache TTL window."""
        cutoff = _utcnow() - timedelta(seconds=STALE_THRESHOLD_SECONDS)
        return await self.db.scalar(
            select(AirQualityReading)
            .where(
                and_(
                    AirQualityReading.latitude.between(lat - 0.01, lat + 0.01),
                    AirQualityReading.longitude.between(lon - 0.01, lon + 0.01),
                    AirQualityReading.retrieved_at >= cutoff,
                    AirQualityReading.is_forecast.is_(False),
                )
            )
            .order_by(AirQualityReading.retrieved_at.desc())
            .limit(1)
        )

    async def _get_latest_reading(
        self, lat: float, lon: float
    ) -> Optional[AirQualityReading]:
        """Get most recent reading regardless of age."""
        return await self.db.scalar(
            select(AirQualityReading)
            .where(
                and_(
                    AirQualityReading.latitude.between(lat - 0.01, lat + 0.01),
                    AirQualityReading.longitude.between(lon - 0.01, lon + 0.01),
                    AirQualityReading.is_forecast.is_(False),
                )
            )
            .order_by(AirQualityReading.retrieved_at.desc())
            .limit(1)
        )

    async def _save_reading(
        self, data: AirQualityData, lat: float, lon: float
    ) -> AirQualityReading:
        reading = AirQualityReading(
            provider=data.provider,
            provider_measurement_type=data.provider_measurement_type,
            latitude=lat,
            longitude=lon,
            location_name=data.location_name,
            aqi_value=data.aqi_value,
            aqi_index_system=data.aqi_index_system,
            aqi_category=data.aqi_category,
            measurement_time=data.measurement_time,
            retrieved_at=data.retrieved_at,
            is_forecast=data.is_forecast,
        )
        self.db.add(reading)
        await self.db.flush()

        for p in data.pollutants:
            pm = PollutantMeasurement(
                reading_id=reading.id,
                pollutant=p.pollutant,
                display_name=p.display_name,
                value=p.value,
                unit=p.unit,
                sub_index=p.sub_index,
            )
            self.db.add(pm)

        await self.db.commit()
        return reading

    def _reading_to_schema(
        self, reading: AirQualityReading, location_name: Optional[str] = None
    ) -> AirQualityData:
        from app.schemas.air_quality import PollutantData
        return AirQualityData(
            provider=reading.provider,
            provider_measurement_type=reading.provider_measurement_type,
            latitude=float(reading.latitude),
            longitude=float(reading.longitude),
            location_name=location_name or reading.location_name,
            aqi_value=reading.aqi_value,
            aqi_index_system=reading.aqi_index_system,
            aqi_category=reading.aqi_category,
            measurement_time=reading.measurement_time.replace(tzinfo=timezone.utc),
            retrieved_at=reading.retrieved_at.replace(tzinfo=timezone.utc),
            is_forecast=reading.is_forecast,
        )

    async def _get_history_from_db(
        self, lat: float, lon: float, start: datetime, end: datetime
    ) -> Optional[HistoryResponse]:
        from app.schemas.air_quality import HistoricalPoint, HistoryResponse
        readings = await self.db.scalars(
            select(AirQualityReading)
            .where(
                and_(
                    AirQualityReading.latitude.between(lat - 0.05, lat + 0.05),
                    AirQualityReading.longitude.between(lon - 0.05, lon + 0.05),
                    AirQualityReading.measurement_time >= start,
                    AirQualityReading.measurement_time <= end,
                    AirQualityReading.is_forecast.is_(False),
                )
            )
            .order_by(AirQualityReading.measurement_time.asc())
        )
        readings_list = list(readings)
        if not readings_list:
            return None

        points = []
        for r in readings_list:
            points.append(HistoricalPoint(
                time=r.measurement_time.replace(tzinfo=timezone.utc),
                aqi_value=r.aqi_value,
                aqi_category=r.aqi_category,
            ))

        return HistoryResponse(
            provider="database_cache",
            data=points,
            from_time=start,
            to_time=end,
            total_records=len(points),
        )
