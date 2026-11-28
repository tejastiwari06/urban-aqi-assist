"""Location API endpoints."""
from __future__ import annotations

import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
import httpx
import structlog

from app.api.dependencies import get_verified_user
from app.database.session import get_db_session
from app.models import User, SavedLocation, MonitoringPreference
from app.schemas.air_quality import LocationCreate, LocationUpdate, LocationResponse, ReverseGeocodeResponse
from app.core.exceptions import NotFoundError, ForbiddenError

logger = structlog.get_logger(__name__)
router = APIRouter()


class SearchLocationResult(BaseModel):
    display_name: str
    name: str
    latitude: float
    longitude: float
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    country_code: Optional[str] = None


def _to_response(loc: SavedLocation) -> LocationResponse:
    return LocationResponse(
        id=str(loc.id),
        name=loc.name,
        display_name=loc.display_name,
        latitude=float(loc.latitude),
        longitude=float(loc.longitude),
        city=loc.city,
        state=loc.state,
        country=loc.country,
        country_code=loc.country_code,
        is_primary=loc.is_primary,
        is_current_location=loc.is_current_location,
        created_at=loc.created_at,
    )


@router.get("", response_model=List[LocationResponse])
async def list_locations(
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> List[LocationResponse]:
    locs = await db.scalars(
        select(SavedLocation)
        .where(SavedLocation.user_id == current_user.id)
        .order_by(SavedLocation.is_primary.desc(), SavedLocation.created_at.desc())
    )
    return [_to_response(l) for l in locs]


@router.post("", response_model=LocationResponse, status_code=status.HTTP_201_CREATED)
async def create_location(
    data: LocationCreate,
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> LocationResponse:
    # If this is current GPS location, check if one already exists for this user
    if data.is_current_location:
        existing_current = await db.scalar(
            select(SavedLocation).where(
                SavedLocation.user_id == current_user.id,
                SavedLocation.is_current_location.is_(True),
            )
        )
        if existing_current:
            if data.is_primary:
                await db.execute(
                    update(SavedLocation)
                    .where(SavedLocation.user_id == current_user.id)
                    .values(is_primary=False)
                )
            existing_current.name = data.name or existing_current.name
            existing_current.display_name = data.display_name or existing_current.display_name
            existing_current.latitude = data.latitude
            existing_current.longitude = data.longitude
            existing_current.city = data.city or existing_current.city
            existing_current.state = data.state or existing_current.state
            existing_current.country = data.country or existing_current.country
            existing_current.country_code = data.country_code or existing_current.country_code
            existing_current.is_primary = data.is_primary

            pref = await db.scalar(select(MonitoringPreference).where(MonitoringPreference.user_id == current_user.id))
            if pref and not pref.monitoring_location_id:
                pref.monitoring_location_id = existing_current.id

            await db.commit()
            await db.refresh(existing_current)
            return _to_response(existing_current)

    # Limit per user
    count_result = await db.scalars(
        select(SavedLocation).where(SavedLocation.user_id == current_user.id)
    )
    existing = list(count_result)
    if len(existing) >= 10:
        raise HTTPException(status_code=400, detail="Maximum 10 saved locations allowed")

    # If setting as primary, unset others
    if data.is_primary:
        await db.execute(
            update(SavedLocation)
            .where(SavedLocation.user_id == current_user.id)
            .values(is_primary=False)
        )

    loc = SavedLocation(
        user_id=current_user.id,
        name=data.name,
        display_name=data.display_name,
        latitude=data.latitude,
        longitude=data.longitude,
        city=data.city,
        state=data.state,
        country=data.country,
        country_code=data.country_code,
        is_primary=data.is_primary,
        is_current_location=data.is_current_location,
    )
    db.add(loc)
    await db.flush()

    pref = await db.scalar(select(MonitoringPreference).where(MonitoringPreference.user_id == current_user.id))
    if pref and not pref.monitoring_location_id:
        pref.monitoring_location_id = loc.id

    await db.commit()
    await db.refresh(loc)
    return _to_response(loc)


@router.patch("/{location_id}", response_model=LocationResponse)
async def update_location(
    location_id: str,
    data: LocationUpdate,
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> LocationResponse:
    try:
        lid = uuid.UUID(location_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid location ID")

    loc = await db.get(SavedLocation, lid)
    if not loc:
        raise HTTPException(status_code=404, detail="Location not found")
    if loc.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    if data.name is not None:
        loc.name = data.name
    if data.is_primary is not None:
        if data.is_primary:
            await db.execute(
                update(SavedLocation)
                .where(SavedLocation.user_id == current_user.id)
                .values(is_primary=False)
            )
        loc.is_primary = data.is_primary

    await db.commit()
    await db.refresh(loc)
    return _to_response(loc)


@router.delete("/{location_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def delete_location(
    location_id: str,
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    try:
        lid = uuid.UUID(location_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid location ID")

    loc = await db.get(SavedLocation, lid)
    if not loc:
        raise HTTPException(status_code=404, detail="Location not found")
    if loc.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    await db.delete(loc)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/reverse-geocode", response_model=ReverseGeocodeResponse)
async def reverse_geocode(
    lat: float,
    lon: float,
    current_user: User = Depends(get_verified_user),
) -> ReverseGeocodeResponse:
    """Reverse geocode coordinates using Nominatim (OpenStreetMap)."""
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.get(
                "https://nominatim.openstreetmap.org/reverse",
                params={
                    "lat": round(lat, 6),
                    "lon": round(lon, 6),
                    "format": "json",
                    "addressdetails": 1,
                },
                headers={"User-Agent": "AIRGUARD/1.0 (airguard.app)"},
            )
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        raise HTTPException(status_code=503, detail="Geocoding service temporarily unavailable")

    address = data.get("address", {})
    display_name = data.get("display_name", f"{round(lat, 4)}, {round(lon, 4)}")

    return ReverseGeocodeResponse(
        display_name=display_name,
        city=address.get("city") or address.get("town") or address.get("village"),
        state=address.get("state"),
        country=address.get("country"),
        country_code=address.get("country_code", "").upper() or None,
    )


@router.get("/search", response_model=List[SearchLocationResult])
async def search_locations(
    q: str = Query(..., min_length=2, max_length=200, description="City, locality or address query"),
    current_user: User = Depends(get_verified_user),
) -> List[SearchLocationResult]:
    """Search locations using Nominatim with rate limiting and timeout."""
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            resp = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params={
                    "q": q.strip(),
                    "format": "json",
                    "addressdetails": 1,
                    "limit": 5,
                },
                headers={"User-Agent": "AIRGUARD/1.0 (airguard.app)"},
            )
            resp.raise_for_status()
            results = resp.json()
    except Exception as e:
        logger.warning("Geocoding search error", error=str(e), query=q)
        return []

    items = []
    for r in results:
        addr = r.get("address", {})
        city = addr.get("city") or addr.get("town") or addr.get("village") or addr.get("county")
        state = addr.get("state")
        country = addr.get("country")
        name = addr.get("suburb") or addr.get("neighbourhood") or city or r.get("name") or q
        try:
            items.append(
                SearchLocationResult(
                    display_name=r.get("display_name", q),
                    name=str(name),
                    latitude=float(r["lat"]),
                    longitude=float(r["lon"]),
                    city=city,
                    state=state,
                    country=country,
                    country_code=addr.get("country_code", "").upper() or None,
                )
            )
        except (KeyError, ValueError):
            continue
    return items
