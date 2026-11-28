# Render.com Deployment Guide — AIRGUARD

This guide walks through deploying AIRGUARD to Render.com using the included `render.yaml` Blueprint.

## Prerequisites

- A Render.com account (free tier works for initial deployment)
- Your AIRGUARD repository pushed to GitHub or GitLab
- API credentials for at least one notification provider (email and/or SMS)

---

## Step 1: Connect Repository to Render

1. Log in to [render.com](https://render.com)
2. Click **New** → **Blueprint**
3. Connect your GitHub/GitLab account if not already connected
4. Select your AIRGUARD repository
5. Click **Connect**

Render will detect `render.yaml` and show a preview of the services it will create.

---

## Step 2: Configure Environment Variables

Before deploying, set these environment variables in the Render dashboard:

### Required (set manually in Render dashboard)

| Service | Variable | Description |
|---------|----------|-------------|
| `airguard-api` | `ALLOWED_ORIGINS` | Your frontend URL: `https://airguard-frontend.onrender.com` |
| `airguard-api` | `FRONTEND_URL` | Same as above |
| `airguard-api` | `BACKEND_PUBLIC_URL` | Your API URL: `https://airguard-api.onrender.com` |

### Email (choose one provider)

**Resend (recommended):**
| Variable | Value |
|----------|-------|
| `RESEND_API_KEY` | Your Resend API key |
| `EMAIL_FROM` | `noreply@yourdomain.com` (must be verified) |

**SMTP alternative:**
| Variable | Value |
|----------|-------|
| `EMAIL_PROVIDER` | `smtp` |
| `SMTP_HOST` | Your SMTP server |
| `SMTP_PORT` | `587` |
| `SMTP_USER` | Your SMTP username |
| `SMTP_PASSWORD` | Your SMTP password |

### SMS (choose one provider)

**MSG91 (India):**
| Variable | Value |
|----------|-------|
| `MSG91_API_KEY` | Your MSG91 API key |
| `MSG91_ENTITY_ID` | Your DLT entity ID |
| `MSG91_SENDER_ID` | Approved sender ID (6 chars) |
| `MSG91_TEMPLATE_ID_OTP` | DLT template ID for OTP |
| `MSG91_TEMPLATE_ID_ALERT` | DLT template ID for alerts |

**Twilio (alternative):**
| Variable | Value |
|----------|-------|
| `SMS_PROVIDER` | `twilio` |
| `TWILIO_ACCOUNT_SID` | Your Account SID |
| `TWILIO_AUTH_TOKEN` | Your Auth Token |
| `TWILIO_FROM_NUMBER` | Your Twilio phone number |

### Air Quality (optional but recommended)

| Variable | Value |
|----------|-------|
| `GOOGLE_AIR_QUALITY_API_KEY` | Google Cloud API key with Air Quality API enabled |

> Without this key, AIRGUARD uses Open-Meteo (free, model-based, US EPA AQI only).

---

## Step 3: Deploy

1. Click **Apply** in the Render Blueprint preview
2. Render will:
   - Provision the PostgreSQL database
   - Build the Python backend
   - Run `alembic upgrade head` (database migrations)
   - Start the API server
   - Start the background worker
   - Build and deploy the React frontend
3. Wait for all services to show **Live** status (typically 5–10 minutes)

---

## Step 4: Verify Deployment

1. **Health check:**
   ```
   curl https://airguard-api.onrender.com/health
   # Expected: {"status":"ok","version":"1.0.0"}
   ```

2. **Frontend:**
   - Open `https://airguard-frontend.onrender.com`
   - Attempt registration — you should receive verification emails/SMS

3. **Background worker:**
   - In Render dashboard → `airguard-worker` → Logs
   - Should see: `MonitoringEngine started`, `NotificationDispatcher started`

---

## Step 5: Post-Deployment Configuration

1. **Set up custom domain** (optional):
   - Render dashboard → Frontend service → Custom Domains
   - Update `ALLOWED_ORIGINS` and `FRONTEND_URL` on the API service

2. **Configure monitoring alerts:**
   - Register an account in the app
   - Go to Settings → enable monitoring
   - Set your AQI threshold

3. **Review logs:**
   - API logs: Render dashboard → `airguard-api` → Logs
   - Worker logs: Render dashboard → `airguard-worker` → Logs
   - Structured JSON in production — parseable by Datadog, Grafana, etc.

---

## Render Free Tier Limitations

- **Spin-down:** Free web services spin down after 15 minutes of inactivity (cold starts take ~30 seconds)
- **Background worker:** Free worker services have similar spin-down behavior
- **PostgreSQL:** Free tier has 90-day expiry limit — upgrade to paid for production use
- **Recommendation:** Use Starter plan (\$7/mo per service) for persistent monitoring

---

## Troubleshooting

### Migrations fail on deploy
- Check `DATABASE_URL` is set correctly
- Verify PostgreSQL service is in the same region as the API service
- Check Render logs for migration errors

### Email not being sent
- Verify `RESEND_API_KEY` and `EMAIL_FROM` are set
- Ensure the sender domain is verified in Resend
- Check the notification job logs in the worker service

### SMS not being sent (India)
- MSG91 requires DLT-registered templates — without them, SMS will be rejected by telecom operators
- Check `MSG91_TEMPLATE_ID_OTP` and `MSG91_TEMPLATE_ID_ALERT` are correct
- Review MSG91 delivery reports in their dashboard

### AQI showing "Unavailable" or "Open-Meteo only"
- `GOOGLE_AIR_QUALITY_API_KEY` is not set or is invalid
- Open-Meteo is the automatic fallback — data will appear but labeled as model-based US EPA AQI

### Worker not running
- Render background workers don't have a web URL to health-check
- Verify via Render dashboard → `airguard-worker` → Logs
- Worker connects to the same `DATABASE_URL` as the API
