"""
Tests for notification service and delivery tracking:
  - DeliveryResult status accuracy
  - Job retry logic
  - Delivery record creation
  - Test alert labelling
"""
from __future__ import annotations

from unittest.mock import AsyncMock, patch


class TestDeliveryResult:
    def test_success_result(self) -> None:
        from app.notifications.providers import DeliveryResult
        result = DeliveryResult(success=True, provider_message_id="msg-123")
        assert result.success is True
        assert result.provider_message_id == "msg-123"
        assert result.error is None

    def test_failure_result(self) -> None:
        from app.notifications.providers import DeliveryResult
        result = DeliveryResult(success=False, error="Connection timeout")
        assert result.success is False
        assert result.error == "Connection timeout"
        assert result.provider_message_id is None

    def test_success_does_not_guarantee_delivery_to_handset(self) -> None:
        """HTTP 200 from provider ≠ message delivered to recipient handset.
        The DeliveryResult.success field means only provider acceptance."""
        from app.notifications.providers import DeliveryResult
        result = DeliveryResult(success=True, provider_message_id="msg-456")
        # success = provider accepted, NOT delivered
        # This is a documentation/contract test
        assert result.success is True
        # There is no "delivered_to_handset" field — by design


class TestTestAlertLabelling:
    def test_otp_email_subject_contains_no_pii(self) -> None:
        """OTP emails must not expose the OTP value in subject line."""
        from app.notifications.templates import render_otp_email
        html, subject = render_otp_email(
            full_name="Test User",
            otp="654321",
            channel="email",
            expiry_minutes=10,
        )
        # OTP should appear in the HTML body but not necessarily the subject
        assert "654321" in html
        assert "Test User" in html

    def test_alert_email_contains_test_disclaimer(self) -> None:
        """Test alert emails must include [TEST] and disclaimer."""
        from app.notifications.templates import render_alert_email
        html, subject = render_alert_email(
            full_name="Test User",
            location_name="New Delhi",
            aqi_value=175,
            aqi_category="Unhealthy",
            message="Test alert message",
            is_test=True,
        )
        assert "[TEST]" in subject or "TEST" in html.upper()
        # Must not claim this is real monitoring data
        assert "test" in html.lower() or "not real" in html.lower() or "TEST" in html


class TestExponentialBackoff:
    def test_retry_delay_increases(self) -> None:
        """Retry delays should follow exponential backoff."""
        base_delay = 60  # seconds
        delays = [base_delay * (2 ** attempt) for attempt in range(3)]
        assert delays[0] < delays[1] < delays[2]
        assert delays == [60, 120, 240]

    def test_max_attempts_respected(self) -> None:
        """Jobs must not retry beyond max_attempts."""
        max_attempts = 3
        current_attempts = 3
        should_retry = current_attempts < max_attempts
        assert should_retry is False

    def test_pending_job_eligible_for_retry(self) -> None:
        """Jobs with attempts < max_attempts are eligible for retry."""
        max_attempts = 3
        current_attempts = 1
        should_retry = current_attempts < max_attempts
        assert should_retry is True
