"""Main API v1 router."""
from fastapi import APIRouter

from app.api.v1 import auth, air_quality, locations, monitoring, alerts, settings as settings_router

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(air_quality.router, prefix="/air-quality", tags=["Air Quality"])
api_router.include_router(locations.router, prefix="/locations", tags=["Locations"])
api_router.include_router(monitoring.router, prefix="/monitoring", tags=["Monitoring"])
api_router.include_router(alerts.router, prefix="/alerts", tags=["Alerts"])
api_router.include_router(settings_router.router, prefix="/settings", tags=["Settings"])
