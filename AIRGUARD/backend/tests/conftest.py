"""
Pytest fixtures and configuration for the AirGuard backend test suite.

Uses an in-memory SQLite database for speed and isolation.
Mocks all external providers (email, SMS, air quality APIs).
"""
from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Generator
from datetime import datetime, timezone
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.database.session import Base, get_db_session
from app.main import create_app

# ---------------------------------------------------------------------------
# Test database (SQLite in-memory with function-scoped async engine)
# ---------------------------------------------------------------------------
import app.models  # Ensure all models are registered on Base

@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create in-memory SQLite tables on current test loop, yield session, dispose."""
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_maker = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with session_maker() as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


# ---------------------------------------------------------------------------
# FastAPI test client
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Test HTTP client wired to the FastAPI app with an overridden DB session."""

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app: FastAPI = create_app()
    app.router.lifespan_context = None
    app.dependency_overrides[get_db_session] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as ac:
        yield ac


# ---------------------------------------------------------------------------
# Mock providers (prevent real API calls during tests)
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def mock_notification_providers() -> Generator[None, None, None]:
    """Auto-mock all notification providers and startup hooks so tests never hit real APIs or remote DBs."""
    with (
        patch("app.notifications.providers.ResendEmailProvider.send", new_callable=AsyncMock) as mock_resend,
        patch("app.notifications.providers.SMTPEmailProvider.send", new_callable=AsyncMock) as mock_smtp,
        patch("app.notifications.providers.MSG91SMSProvider.send", new_callable=AsyncMock) as mock_msg91,
        patch("app.notifications.providers.TwilioSMSProvider.send", new_callable=AsyncMock) as mock_twilio,
        patch("app.main.create_db_tables", new_callable=AsyncMock),
        patch("app.main.start_scheduler"),
    ):
        from app.notifications.providers import DeliveryResult

        mock_resend.return_value = DeliveryResult(success=True, provider_message_id="test-email-id")
        mock_smtp.return_value = DeliveryResult(success=True, provider_message_id="test-smtp-id")
        mock_msg91.return_value = DeliveryResult(success=True, provider_message_id="test-sms-id")
        mock_twilio.return_value = DeliveryResult(success=True, provider_message_id="test-twilio-id")
        yield


@pytest.fixture
def mock_open_meteo() -> Generator[MagicMock, None, None]:
    """Mock Open-Meteo API responses."""
    mock_response = {
        "latitude": 28.6139,
        "longitude": 77.2090,
        "hourly": {
            "time": ["2024-01-01T00:00", "2024-01-01T01:00"],
            "us_aqi": [75, 80],
            "pm2_5": [25.0, 28.0],
            "pm10": [45.0, 48.0],
            "carbon_monoxide": [200.0, 210.0],
            "nitrogen_dioxide": [15.0, 18.0],
            "sulphur_dioxide": [5.0, 6.0],
            "ozone": [60.0, 65.0],
        },
    }

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = mock_response
        mock_resp.raise_for_status = MagicMock()
        mock_get.return_value = mock_resp
        yield mock_get


# ---------------------------------------------------------------------------
# Shared test data
# ---------------------------------------------------------------------------

VALID_REGISTRATION_PAYLOAD: dict[str, Any] = {
    "full_name": "Test User",
    "email": "testuser@example.com",
    "phone_number": "+919876543210",
    "password": "SecurePassword123!",
    "password_confirm": "SecurePassword123!",
    "consent_account_comms": True,
    "consent_alert_comms": True,
}

NOW = datetime.now(timezone.utc)
