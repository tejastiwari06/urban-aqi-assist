# AIRGUARD API Documentation

## Base URL

```
Development: http://localhost:8000
Production:  https://airguard-api.onrender.com
```

## Authentication

All protected endpoints require a Bearer token obtained from `/api/v1/auth/login`.

```http
Authorization: Bearer <access_token>
```

Tokens are JWT-signed, expire after 24 hours, and are validated against the server-side session store.

---

## Health Check

### `GET /health`

Returns API health status.

**Response 200:**
```json
{
  "status": "ok",
  "version": "1.0.0",
  "environment": "production"
}
```

---

## Authentication Endpoints

### `POST /api/v1/auth/register`

Register a new user account. Sends OTP to both email and phone.

**Request:**
```json
{
  "full_name": "Tejas Sharma",
  "email": "tejas@example.com",
  "phone_number": "+919876543210",
  "password": "SecurePassword123!",
  "password_confirm": "SecurePassword123!",
  "consent_account_comms": true,
  "consent_alert_comms": true
}
```

**Response 201:**
```json
{
  "id": "uuid",
  "email": "tejas@example.com",
  "status": "pending_verification"
}
```

**Notes:**
- Phone number must be in E.164 format (`+<country-code><number>`)
- Both consent fields are required
- OTP is sent to email AND phone simultaneously
- Returns 201 even for duplicate emails (anti-enumeration)

---

### `POST /api/v1/auth/verify-email`

Verify email address with OTP.

**Request:**
```json
{
  "email": "tejas@example.com",
  "otp": "123456"
}
```

**Response 200:**
```json
{ "message": "Email verified successfully" }
```

**Errors:** 400 (wrong OTP / expired / too many attempts / already used)

---

### `POST /api/v1/auth/verify-phone`

Verify phone number with OTP.

**Request:**
```json
{
  "phone_number": "+919876543210",
  "otp": "654321"
}
```

**Response 200:**
```json
{ "message": "Phone verified successfully" }
```

---

### `POST /api/v1/auth/resend-otp`

Resend OTP for email or phone verification.

**Request:**
```json
{
  "email": "tejas@example.com",
  "channel": "email"
}
```

`channel`: `"email"` or `"phone"`

**Rate limit:** Cooldown period between resends (configurable, default 60s).

---

### `POST /api/v1/auth/login`

Login with email and password. Both verifications must be complete.

**Request:**
```json
{
  "email": "tejas@example.com",
  "password": "SecurePassword123!"
}
```

**Response 200:**
```json
{
  "access_token": "eyJ...",
  "token_type": "bearer",
  "user": {
    "id": "uuid",
    "full_name": "Tejas Sharma",
    "email": "tejas@example.com",
    "phone_number": "+919876543210"
  }
}
```

---

### `POST /api/v1/auth/logout`

Revoke current session token. Requires authentication.

**Response 200:**
```json
{ "message": "Logged out successfully" }
```

---

### `GET /api/v1/auth/me`

Get current user profile. Requires authentication.

**Response 200:**
```json
{
  "id": "uuid",
  "full_name": "Tejas Sharma",
  "email": "tejas@example.com",
  "email_verified": true,
  "phone_number": "+919876543210",
  "phone_verified": true,
  "created_at": "2024-01-01T00:00:00Z"
}
```

---

### `POST /api/v1/auth/forgot-password`

Request password reset email. Always returns 200 (anti-enumeration).

**Request:**
```json
{ "email": "tejas@example.com" }
```

---

### `POST /api/v1/auth/reset-password`

Reset password using token from email link.

**Request:**
```json
{
  "token": "reset-token-from-email",
  "new_password": "NewPassword123!",
  "new_password_confirm": "NewPassword123!"
}
```

---

## Air Quality Endpoints

### `GET /api/v1/air-quality/current`

Get current air quality for coordinates. Requires authentication.

**Query Parameters:**
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `latitude` | float | Yes | -90 to 90 |
| `longitude` | float | Yes | -180 to 180 |

**Response 200:**
```json
{
  "aqi_value": 142,
  "aqi_index": "US_AQI",
  "aqi_category": "Unhealthy for Sensitive Groups",
  "dominant_pollutant": "pm2_5",
  "provider": "open_meteo",
  "is_model_based": true,
  "is_cached": false,
  "data_age_seconds": 0,
  "pollutants": [
    {
      "code": "pm2_5",
      "display_name": "PM₂.₅",
      "value": 45.2,
      "unit": "µg/m³"
    },
    {
      "code": "pm10",
      "display_name": "PM₁₀",
      "value": 72.1,
      "unit": "µg/m³"
    }
  ],
  "health_recommendations": [
    "Sensitive groups should reduce prolonged outdoor exertion.",
    "Consider wearing an N95 mask outdoors."
  ],
  "fetched_at": "2024-01-01T12:00:00Z"
}
```

**Notes:**
- `is_model_based: true` → Open-Meteo forecast data, not monitoring station readings
- `is_cached: true` → Served from database cache (see `data_age_seconds`)
- Always check `aqi_index` before interpreting category labels

---

### `GET /api/v1/air-quality/forecast`

Get 24-hour AQI forecast. Requires authentication.

**Query Parameters:** Same as `/current`

**Response 200:**
```json
{
  "provider": "open_meteo",
  "aqi_index": "US_AQI",
  "is_model_based": true,
  "hourly": [
    {
      "time": "2024-01-01T13:00:00Z",
      "aqi_value": 148,
      "aqi_category": "Unhealthy for Sensitive Groups",
      "pm2_5": 47.1,
      "pm10": 75.3
    }
  ]
}
```

---

### `GET /api/v1/air-quality/history`

Get historical AQI readings. Requires authentication.

**Query Parameters:**
| Parameter | Type | Required | Default |
|-----------|------|----------|---------|
| `latitude` | float | Yes | — |
| `longitude` | float | Yes | — |
| `hours` | int | No | 24 |

**Response 200:**
```json
{
  "provider": "open_meteo",
  "aqi_index": "US_AQI",
  "is_model_based": true,
  "readings": [...]
}
```

---

## Location Endpoints

### `GET /api/v1/locations`

List user's saved locations. Requires authentication.

**Response 200:**
```json
[
  {
    "id": "uuid",
    "name": "Home",
    "latitude": 28.6139,
    "longitude": 77.2090,
    "display_address": "New Delhi, Delhi, India",
    "is_primary": true
  }
]
```

---

### `POST /api/v1/locations`

Save a new location.

**Request:**
```json
{
  "name": "Office",
  "latitude": 28.6315,
  "longitude": 77.2167,
  "display_address": "Connaught Place, New Delhi"
}
```

---

### `DELETE /api/v1/locations/{location_id}`

Delete a saved location.

---

### `GET /api/v1/locations/reverse-geocode`

Reverse geocode coordinates to a human-readable address (via Nominatim).

**Query Parameters:** `latitude`, `longitude`

**Response 200:**
```json
{
  "display_name": "India Gate, New Delhi, Delhi, India",
  "short_name": "New Delhi"
}
```

---

## Monitoring Endpoints

### `GET /api/v1/monitoring/status`

Get current monitoring status. Requires authentication.

**Response 200:**
```json
{
  "is_enabled": true,
  "aqi_threshold": 151,
  "check_interval_minutes": 60,
  "email_alerts_enabled": true,
  "sms_alerts_enabled": true,
  "last_checked_at": "2024-01-01T11:00:00Z",
  "last_aqi": 142,
  "next_check_at": "2024-01-01T12:00:00Z"
}
```

---

### `POST /api/v1/monitoring/enable`

Enable server-side monitoring. Requires a primary saved location.

---

### `POST /api/v1/monitoring/disable`

Disable server-side monitoring.

---

### `PATCH /api/v1/monitoring/preferences`

Update monitoring preferences.

**Request:**
```json
{
  "aqi_threshold": 101,
  "check_interval_minutes": 30,
  "email_alerts_enabled": true,
  "sms_alerts_enabled": false,
  "quiet_hours_enabled": true,
  "quiet_hours_start": "22:00",
  "quiet_hours_end": "07:00"
}
```

---

## Alerts Endpoints

### `GET /api/v1/alerts`

List alert events (paginated). Requires authentication.

**Query Parameters:** `page` (default 1), `page_size` (default 20), `channel` (all|email|sms)

**Response 200:**
```json
{
  "total": 5,
  "page": 1,
  "page_size": 20,
  "alerts": [
    {
      "id": "uuid",
      "event_type": "threshold_exceeded",
      "aqi_value": 412,
      "aqi_category": "Severe",
      "location_name": "New Delhi",
      "message": "AQI reached 412. Air quality is Severe. Stay indoors.",
      "is_test": false,
      "created_at": "2024-01-01T17:42:00Z",
      "delivery_status": {
        "email": "accepted",
        "sms": "accepted"
      }
    }
  ]
}
```

---

### `POST /api/v1/alerts/test`

Send a test alert (clearly labeled "[TEST]"). Requires authentication.

**Request:**
```json
{
  "channel": "both"
}
```

`channel`: `"email"`, `"sms"`, or `"both"`

---

## Settings Endpoints

### `GET /api/v1/settings`

Get user settings including notification provider status.

### `PATCH /api/v1/settings/profile`

Update profile information (name, phone).

### `DELETE /api/v1/settings/account`

Soft-delete account. Anonymizes all PII. Requires password confirmation.
