# 🛡️ AIRGUARD — Urban Air Quality Intelligence Platform

> **Monitor. Get Alerted. Stay Safe.**

AIRGUARD is a full-stack, production-ready web application that helps urban residents understand the air quality around them and protects them through proactive email and SMS notifications.

---

## Table of Contents

1. [Product Overview](#product-overview)
2. [Architecture](#architecture)
3. [Features](#features)
4. [Technology Stack](#technology-stack)
5. [Project Structure](#project-structure)
6. [Prerequisites](#prerequisites)
7. [Local Development Setup](#local-development-setup)
8. [Environment Variables](#environment-variables)
9. [Database Migrations](#database-migrations)
10. [Running the Application](#running-the-application)
11. [Testing](#testing)
12. [API Providers Setup](#api-providers-setup)
13. [Deployment (Render)](#deployment-render)
14. [Security Notes](#security-notes)
15. [AQI Index Reference](#aqi-index-reference)
16. [Contributing](#contributing)
17. [License](#license)

---

## Product Overview

AIRGUARD solves a critical urban health problem: **people often discover dangerous air conditions too late.**

### Core Features

| Feature | Description |
|---------|-------------|
| 📍 **Location Intelligence** | GPS-based location, manual search, saved locations |
| 🌍 **Real AQI Data** | Google Air Quality API (primary) + Open-Meteo (free fallback) |
| 📊 **Dashboard** | Live AQI gauge, pollutant levels, 24h forecast chart, health advice |
| 🗺️ **Pollution Map** | Interactive Leaflet map with real AQI markers at saved locations |
| 🔔 **Smart Alerts** | Server-side monitoring engine — works even when browser is closed |
| 📧 **Email Notifications** | Resend or SMTP — real delivery, honest status tracking |
| 📱 **SMS Notifications** | MSG91 (India/DLT) or Twilio — real delivery tracking |
| 📈 **Analytics** | Historical AQI trends, pollutant charts, time range selector |
| 💊 **Health Advisor** | Evidence-based advice for 5 health domains based on current AQI |
| ⚙️ **Settings** | Profile, alert thresholds, monitoring schedule, notification channels |
| 📴 **PWA / Offline** | Service worker caches last-known data; offline state clearly labeled |
| 🔒 **Security** | Argon2id passwords, dual OTP verification, JWT in-memory, CSRF protection |

### Non-Goals

AIRGUARD is explicitly **not**:
- A prototype with fake/hardcoded data
- A landing page
- A static dashboard

Every displayed value comes from a real backend response, a clearly labeled cached reading, or an explicit "unavailable" state.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Browser                              │
│   React + TypeScript + Vite + Tailwind CSS (PWA)           │
│   TanStack Query · React Router · Recharts · Leaflet       │
└─────────────────────┬───────────────────────────────────────┘
                      │ HTTPS + JWT Bearer
┌─────────────────────▼───────────────────────────────────────┐
│                   FastAPI (Python 3.11+)                    │
│   Auth · AQI · Locations · Monitoring · Alerts · Settings  │
│   Pydantic v2 · SQLAlchemy 2 · Async (asyncpg)            │
└──────────┬──────────────────────┬───────────────────────────┘
           │                      │
┌──────────▼──────┐  ┌────────────▼─────────────────────────┐
│  PostgreSQL 15  │  │        Background Worker              │
│  (Persistent    │  │  APScheduler · MonitoringEngine       │
│   application   │  │  NotificationDispatcher               │
│   storage)      │  │  (runs as separate process)           │
└─────────────────┘  └──────────┬───────────────────────────┘
                                │
                    ┌───────────▼──────────────┐
                    │   External Providers      │
                    │  • Google Air Quality API │
                    │  • Open-Meteo (free)      │
                    │  • Resend / SMTP (email)  │
                    │  • MSG91 / Twilio (SMS)   │
                    │  • Nominatim (geocoding)  │
                    └──────────────────────────┘
```

---

## Technology Stack

### Frontend
| Technology | Purpose |
|-----------|---------|
| React 18 | UI framework |
| TypeScript (strict) | Type safety |
| Vite | Build tool + HMR |
| Tailwind CSS | Utility-first styling |
| TanStack Query v5 | Server state management |
| React Router v6 | Client-side routing |
| React Hook Form + Zod | Form validation |
| Recharts | Real data charts |
| React Leaflet + OpenStreetMap | Interactive pollution maps |
| vite-plugin-pwa | PWA + Service Worker |
| Lucide React | Icon system |

### Backend
| Technology | Purpose |
|-----------|---------|
| Python 3.11+ | Language |
| FastAPI | Async web framework |
| Pydantic v2 | Data validation |
| SQLAlchemy 2 (async) | ORM |
| Alembic | Database migrations |
| PostgreSQL 15 | Persistent storage |
| asyncpg | Async PostgreSQL driver |
| httpx | Async HTTP client |
| APScheduler | Background job scheduler |
| argon2-cffi | Password hashing (Argon2id) |
| structlog | Structured JSON logging |

---

## Project Structure

```
AIRGUARD/
├── frontend/                   # React + TypeScript + Vite
│   ├── src/
│   │   ├── app/               # Auth context, global state
│   │   ├── components/        # Reusable UI components
│   │   │   ├── layout/       # App shell, navigation
│   │   │   └── ui/           # AQIGauge, AQIBadge, Skeleton, LocationSearch
│   │   ├── features/          # Feature-based pages
│   │   │   ├── landing/      # Landing page
│   │   │   ├── auth/         # Login, Register, OTP, Password Reset
│   │   │   ├── dashboard/    # Main AQI dashboard
│   │   │   ├── maps/         # Pollution map (Leaflet)
│   │   │   ├── alerts/       # Alert center + delivery logs
│   │   │   ├── analytics/    # Historical charts
│   │   │   ├── health-advisor/ # Health recommendations
│   │   │   └── settings/     # User preferences
│   │   ├── hooks/            # useGeolocation, custom hooks
│   │   ├── services/         # api.ts — all Axios API calls
│   │   ├── types/            # TypeScript interfaces + AQI classifiers
│   │   └── styles/           # Global CSS + Tailwind layers
│   ├── e2e/                   # Playwright E2E tests
│   ├── public/               # Static assets, favicons
│   └── src/__tests__/        # Vitest unit tests
│
├── backend/                   # Python FastAPI
│   ├── app/
│   │   ├── api/v1/           # REST endpoints (auth, aqi, locations, etc.)
│   │   ├── core/             # Config, exceptions, logging
│   │   ├── database/         # SQLAlchemy async session
│   │   ├── models/           # ORM models (all tables)
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   ├── services/         # Business logic
│   │   ├── providers/        # Air quality provider abstraction
│   │   ├── notifications/    # Email + SMS templates and delivery
│   │   ├── workers/          # Monitoring engine + notification dispatcher
│   │   └── security/         # Argon2id, OTP, JWT utilities
│   ├── alembic/              # Database migrations
│   │   └── versions/         # Migration files
│   └── tests/                # Pytest tests
│
├── deployment/               # Deployment guides
├── docs/                     # API documentation
├── .env.example              # All environment variables documented
├── render.yaml               # Render.com Blueprint
├── .gitignore
└── README.md
```

---

## Prerequisites

- **Python 3.11+** (`python --version`)
- **Node.js 18+** and **pnpm** (`node --version`, `pnpm --version`)
- **PostgreSQL 15** running locally or on a managed service
- **Git**

Optional (for full functionality):
- Google Cloud account with Air Quality API enabled
- Resend or SMTP email account
- MSG91 (India) or Twilio account for SMS

---

## Local Development Setup

### 1. Clone and configure environment

```bash
git clone https://github.com/your-org/airguard.git
cd airguard

# Copy and edit environment variables
cp .env.example .env
# Edit .env with your values (see Environment Variables section)
```

### 2. Backend setup

```bash
cd backend

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run database migrations
alembic upgrade head

# Start the API server (development)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Background worker (separate terminal)

```bash
cd backend
source .venv/bin/activate
python -m app.workers.scheduler
```

### 4. Frontend setup

```bash
cd frontend

# Install dependencies
pnpm install

# Start development server
pnpm dev
```

The app will be available at `http://localhost:5173`.

---

## Environment Variables

All required and optional variables are documented in [`.env.example`](.env.example).

**Key required variables:**

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | PostgreSQL async connection string |
| `SECRET_KEY` | 64+ char random hex — rotates all sessions |
| `ENVIRONMENT` | `development` or `production` |
| `ALLOWED_ORIGINS` | Frontend URL(s) for CORS |

**Optional but needed for full functionality:**

| Variable | Description |
|----------|-------------|
| `GOOGLE_AIR_QUALITY_API_KEY` | Google Cloud API key |
| `RESEND_API_KEY` or SMTP vars | Email delivery |
| `MSG91_API_KEY` or Twilio vars | SMS delivery |

---

## Database Migrations

```bash
cd backend

# Apply all migrations
alembic upgrade head

# Check current revision
alembic current

# Create a new migration (after model changes)
alembic revision --autogenerate -m "describe your change"

# Roll back one migration
alembic downgrade -1
```

---

## Running the Application

### Development

```bash
# Terminal 1: API server
cd backend && uvicorn app.main:app --reload --port 8000

# Terminal 2: Background worker
cd backend && python -m app.workers.scheduler

# Terminal 3: Frontend
cd frontend && pnpm dev
```

### Production (via Render)

Deploy using `render.yaml` — see [Deployment (Render)](#deployment-render).

### Health check

```
GET /health → 200 {"status": "ok", "version": "1.0.0"}
```

---

## Testing

### Backend tests (pytest)

```bash
cd backend
pip install -r requirements.txt
pytest tests/ -v

# With coverage
pytest tests/ --cov=app --cov-report=html
```

### Frontend unit tests (vitest)

```bash
cd frontend
pnpm test           # Watch mode
pnpm test:run       # Single run
pnpm test:coverage  # With coverage report
```

### Frontend E2E tests (Playwright)

```bash
cd frontend

# Install browsers
pnpm exec playwright install

# Run against local dev server
pnpm exec playwright test

# UI mode
pnpm exec playwright test --ui
```

---

## API Providers Setup

### Google Air Quality API

1. Create a Google Cloud project: https://console.cloud.google.com/
2. Enable the **Air Quality API**
3. Create an **API key** restricted to the Air Quality API
4. Set `GOOGLE_AIR_QUALITY_API_KEY=<your-key>` in `.env`

**Cost note:** Google Air Quality API charges per request. Review pricing at:
https://developers.google.com/maps/billing-and-pricing/pricing

**Without a Google key:** AIRGUARD falls back automatically to **Open-Meteo** (free, no key required, model-based data).

### Open-Meteo (default fallback)

No configuration required. Free for non-commercial use.
- Data is **model-based** (not direct monitoring station observations)
- Provides US EPA AQI values
- Coverage: global

### Email — Resend

1. Create account at https://resend.com/
2. Verify your sender domain
3. Generate an API key
4. Set `RESEND_API_KEY=re_...` and `EMAIL_FROM=noreply@yourdomain.com`

### SMS — MSG91 (India)

> ⚠️ **DLT Registration is mandatory** for all commercial SMS in India under TRAI regulations.

1. Register at https://msg91.com/
2. Complete DLT entity registration at https://www.trai.gov.in/
3. Register message templates with telecom operators
4. Obtain your Entity ID and Template IDs
5. Set all `MSG91_*` variables in `.env`

### SMS — Twilio (alternative)

1. Create account at https://www.twilio.com/
2. For India: complete India-specific registration requirements
3. Set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`

---

## Deployment (Render)

AIRGUARD includes a `render.yaml` Blueprint for one-click deployment.

### Steps

1. Push your code to GitHub
2. Create a new **Blueprint** on Render, pointing to your repository
3. Render will automatically create:
   - `airguard-api` — FastAPI web service
   - `airguard-worker` — Background monitoring worker
   - `airguard-frontend` — React static site
   - `airguard-db` — PostgreSQL 15 database
4. In the Render dashboard, set these environment variables manually:
   - `ALLOWED_ORIGINS` → your frontend URL
   - `FRONTEND_URL` → your frontend URL
   - `BACKEND_PUBLIC_URL` → your API URL
   - `GOOGLE_AIR_QUALITY_API_KEY` (optional)
   - `RESEND_API_KEY` + `EMAIL_FROM`
   - `MSG91_*` or `TWILIO_*` variables
5. Render runs `alembic upgrade head` automatically via the build command
6. Access the frontend at `https://airguard-frontend.onrender.com`

> See [`deployment/RENDER_DEPLOY.md`](deployment/RENDER_DEPLOY.md) for detailed step-by-step instructions.

---

## Security Notes

| Concern | Implementation |
|---------|---------------|
| Password storage | Argon2id via argon2-cffi (never stored in plaintext) |
| OTP storage | HMAC-SHA256 hash only — raw OTP never persisted |
| JWT tokens | Stored in JS memory only (never `localStorage` or cookies) |
| Session management | Server-side session records with expiry + revocation |
| CSRF | Stateless Bearer token auth — no cookie-based CSRF vector |
| Account enumeration | Anti-enumeration on register, login, and forgot-password |
| OTP brute force | Attempt limits + lockout + rate limiting |
| OTP reuse | Challenge marked `is_used=True` after first successful use |
| Secrets | Never in frontend code, never in git — environment variables only |
| API keys | Backend-only; never exposed to browser |
| Soft delete | Accounts anonymized on deletion; no hard delete of PII |

---

## AQI Index Reference

AIRGUARD correctly identifies and labels AQI values by their source index.

### Indian CPCB AQI (reported when Google Air Quality API is configured)

| Range | Category |
|-------|----------|
| 0–50 | 🟢 Good |
| 51–100 | 🟡 Satisfactory |
| 101–200 | 🟠 Moderately Polluted |
| 201–300 | 🔴 Poor |
| 301–400 | 🟣 Very Poor |
| 401–500 | ⚫ Severe |

### US EPA AQI (reported by Open-Meteo fallback)

| Range | Category |
|-------|----------|
| 0–50 | 🟢 Good |
| 51–100 | 🟡 Moderate |
| 101–150 | 🟠 Unhealthy for Sensitive Groups |
| 151–200 | 🔴 Unhealthy |
| 201–300 | 🟣 Very Unhealthy |
| 301+ | ⚫ Hazardous |

> **Important:** Indian CPCB categories are **never** applied to US EPA AQI values. Each reading is labeled with its source index system.

---

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature`
3. Follow the existing code structure — no fake data, no hardcoded values
4. Add tests for new functionality
5. Ensure `pytest` and `pnpm test:run` pass
6. Submit a pull request

---

## License

MIT License — see [LICENSE](LICENSE) for details.

---

*Built with ❤️ for cleaner, healthier cities.*
