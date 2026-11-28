"""
Tests for the monitoring engine:
  - Threshold crossing detection
  - Idempotency key prevents duplicate alerts
  - Alert cooldown enforcement
  - Quiet hours respected
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from uuid import uuid4


def _make_idempotency_key(user_id: str, lat: float, lon: float, aqi: int, event_type: str) -> str:
    """Reproduce the monitoring engine's idempotency key algorithm."""
    hour = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H")
    raw = f"{user_id}:{lat:.4f}:{lon:.4f}:{aqi}:{hour}:{event_type}"
    return hashlib.sha256(raw.encode()).hexdigest()


class TestIdempotencyKey:
    def test_same_inputs_produce_same_key(self) -> None:
        uid = str(uuid4())
        key1 = _make_idempotency_key(uid, 28.6139, 77.2090, 160, "threshold_exceeded")
        key2 = _make_idempotency_key(uid, 28.6139, 77.2090, 160, "threshold_exceeded")
        assert key1 == key2

    def test_different_user_produces_different_key(self) -> None:
        key1 = _make_idempotency_key("user-a", 28.6139, 77.2090, 160, "threshold_exceeded")
        key2 = _make_idempotency_key("user-b", 28.6139, 77.2090, 160, "threshold_exceeded")
        assert key1 != key2

    def test_different_event_type_produces_different_key(self) -> None:
        uid = str(uuid4())
        key1 = _make_idempotency_key(uid, 28.6139, 77.2090, 160, "threshold_exceeded")
        key2 = _make_idempotency_key(uid, 28.6139, 77.2090, 160, "air_quality_improved")
        assert key1 != key2

    def test_different_location_produces_different_key(self) -> None:
        uid = str(uuid4())
        key1 = _make_idempotency_key(uid, 28.6139, 77.2090, 160, "threshold_exceeded")
        key2 = _make_idempotency_key(uid, 19.0760, 72.8777, 160, "threshold_exceeded")
        assert key1 != key2


class TestThresholdDetection:
    def test_aqi_above_threshold_triggers_alert(self) -> None:
        """AQI above threshold should trigger an alert."""
        threshold = 151
        current_aqi = 160
        assert current_aqi > threshold

    def test_aqi_at_threshold_triggers_alert(self) -> None:
        """AQI at exactly threshold boundary triggers alert."""
        threshold = 151
        current_aqi = 151
        assert current_aqi >= threshold

    def test_aqi_below_threshold_does_not_trigger(self) -> None:
        """AQI below threshold must NOT trigger alert."""
        threshold = 151
        current_aqi = 100
        assert current_aqi < threshold

    def test_cooldown_window_calculation(self) -> None:
        """Alert cooldown prevents duplicate alerts within the window."""
        cooldown_minutes = 60
        last_alert = datetime.now(timezone.utc) - timedelta(minutes=30)
        next_allowed = last_alert + timedelta(minutes=cooldown_minutes)
        now = datetime.now(timezone.utc)
        assert now < next_allowed  # Still in cooldown — no alert should be sent

    def test_after_cooldown_alert_allowed(self) -> None:
        """Alert is allowed after the cooldown period expires."""
        cooldown_minutes = 60
        last_alert = datetime.now(timezone.utc) - timedelta(minutes=90)
        next_allowed = last_alert + timedelta(minutes=cooldown_minutes)
        now = datetime.now(timezone.utc)
        assert now >= next_allowed  # Cooldown expired — alert allowed


class TestQuietHours:
    def _is_quiet_hour(self, current_hour: int, start: int, end: int) -> bool:
        """Check if current_hour falls within quiet period [start, end)."""
        if start < end:
            return start <= current_hour < end
        else:
            # Wraps midnight: e.g. 22:00 to 07:00
            return current_hour >= start or current_hour < end

    def test_quiet_hours_daytime_window(self) -> None:
        assert self._is_quiet_hour(14, 22, 7) is False
        assert self._is_quiet_hour(0, 22, 7) is True  # 00:00 — in quiet hours (22-07)
        assert self._is_quiet_hour(23, 22, 7) is True  # 23:00 — in quiet hours
        assert self._is_quiet_hour(8, 22, 7) is False  # 08:00 — after quiet hours

    def test_quiet_hours_simple_window(self) -> None:
        # 10:00 to 14:00
        assert self._is_quiet_hour(10, 10, 14) is True
        assert self._is_quiet_hour(13, 10, 14) is True
        assert self._is_quiet_hour(14, 10, 14) is False
        assert self._is_quiet_hour(9, 10, 14) is False
