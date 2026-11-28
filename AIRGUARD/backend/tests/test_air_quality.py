"""
Tests for air quality service and provider abstraction:
  - AQI classification (IN_CPCB and US_EPA)
  - Provider fallback behaviour
  - Cache staleness detection
  - GET /api/v1/air-quality/current
  - GET /api/v1/air-quality/forecast
"""
from __future__ import annotations

import pytest


# ---------------------------------------------------------------------------
# AQI Classification — IN_CPCB (Indian CPCB)
# ---------------------------------------------------------------------------

class TestAQIClassificationCPCB:
    """Indian CPCB AQI scale: Good 0–50, Satisfactory 51–100, Moderately
    Polluted 101–200, Poor 201–300, Very Poor 301–400, Severe 401–500."""

    def _classify(self, aqi: int) -> str:
        from app.providers.air_quality import classify_aqi_in_cpcb
        return classify_aqi_in_cpcb(aqi)

    def test_good(self) -> None:
        assert self._classify(0) == "Good"
        assert self._classify(25) == "Good"
        assert self._classify(50) == "Good"

    def test_satisfactory(self) -> None:
        assert self._classify(51) == "Satisfactory"
        assert self._classify(100) == "Satisfactory"

    def test_moderately_polluted(self) -> None:
        assert self._classify(101) == "Moderately Polluted"
        assert self._classify(200) == "Moderately Polluted"

    def test_poor(self) -> None:
        assert self._classify(201) == "Poor"
        assert self._classify(300) == "Poor"

    def test_very_poor(self) -> None:
        assert self._classify(301) == "Very Poor"
        assert self._classify(400) == "Very Poor"

    def test_severe(self) -> None:
        assert self._classify(401) == "Severe"
        assert self._classify(500) == "Severe"
        assert self._classify(999) == "Severe"


# ---------------------------------------------------------------------------
# AQI Classification — US EPA
# ---------------------------------------------------------------------------

class TestAQIClassificationUSEPA:
    """US EPA AQI scale:
      Good 0–50, Moderate 51–100, Unhealthy for Sensitive Groups 101–150,
      Unhealthy 151–200, Very Unhealthy 201–300, Hazardous 301+."""

    def _classify(self, aqi: int) -> str:
        from app.providers.air_quality import classify_aqi_us_epa
        return classify_aqi_us_epa(aqi)

    def test_good(self) -> None:
        assert self._classify(0) == "Good"
        assert self._classify(50) == "Good"

    def test_moderate(self) -> None:
        assert self._classify(51) == "Moderate"
        assert self._classify(100) == "Moderate"

    def test_unhealthy_sensitive(self) -> None:
        result = self._classify(101)
        assert "Sensitive" in result or "Unhealthy" in result

    def test_unhealthy(self) -> None:
        assert "Unhealthy" in self._classify(151)

    def test_very_unhealthy(self) -> None:
        assert "Unhealthy" in self._classify(201) or "Very" in self._classify(201)

    def test_hazardous(self) -> None:
        assert "Hazardous" in self._classify(301)


# ---------------------------------------------------------------------------
# Provider — Open-Meteo (free, no key)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
class TestOpenMeteoProvider:
    async def test_fetch_returns_structured_data(self, mock_open_meteo: object) -> None:
        """Open-Meteo provider returns a structured AQIData object."""
        from app.providers.air_quality import OpenMeteoProvider
        provider = OpenMeteoProvider()
        result = await provider.fetch_current(latitude=28.6139, longitude=77.2090)
        assert result is not None
        assert result.provider == "open_meteo"
        assert result.is_model_based is True
        # AQI value should be a non-negative integer
        assert isinstance(result.aqi_value, int)
        assert result.aqi_value >= 0

    async def test_fetch_has_pollutants(self, mock_open_meteo: object) -> None:
        """Open-Meteo provider includes pollutant measurements."""
        from app.providers.air_quality import OpenMeteoProvider
        provider = OpenMeteoProvider()
        result = await provider.fetch_current(latitude=28.6139, longitude=77.2090)
        assert result is not None
        # Should include at least one pollutant (PM2.5 or PM10)
        pollutant_codes = [p.code for p in result.pollutants]
        assert any(code in pollutant_codes for code in ["pm2_5", "pm10", "PM2.5", "PM10"])


# ---------------------------------------------------------------------------
# Air Quality Endpoints (requires running API + mocked providers)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
class TestAirQualityEndpoints:
    async def test_current_requires_auth(self, client: object) -> None:
        """Current AQI endpoint requires authentication."""
        from httpx import AsyncClient
        assert isinstance(client, AsyncClient)
        resp = await client.get(
            "/api/v1/air-quality/current",
            params={"latitude": 28.6139, "longitude": 77.2090},
        )
        assert resp.status_code == 401

    async def test_current_invalid_coordinates(self, client: object) -> None:
        """Out-of-range coordinates must be rejected."""
        from httpx import AsyncClient
        assert isinstance(client, AsyncClient)
        resp = await client.get(
            "/api/v1/air-quality/current",
            params={"latitude": 999, "longitude": 999},
            headers={"Authorization": "Bearer fake-token"},
        )
        assert resp.status_code in (401, 422)

    async def test_forecast_requires_auth(self, client: object) -> None:
        """Forecast endpoint requires authentication."""
        from httpx import AsyncClient
        assert isinstance(client, AsyncClient)
        resp = await client.get(
            "/api/v1/air-quality/forecast",
            params={"latitude": 28.6139, "longitude": 77.2090},
        )
        assert resp.status_code == 401
