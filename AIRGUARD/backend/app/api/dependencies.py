"""FastAPI dependency injection."""
from __future__ import annotations

import hashlib
from typing import Optional
from fastapi import Depends, Request, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db_session
from app.models import User
from app.services.auth_service import AuthService
from app.core.exceptions import UnauthorizedError, AccountNotVerifiedError

bearer_scheme = HTTPBearer(auto_error=False)


async def get_auth_service(
    db: AsyncSession = Depends(get_db_session),
) -> AuthService:
    return AuthService(db)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db_session),
) -> User:
    """Extract and validate the Bearer token, return the authenticated user."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    auth_svc = AuthService(db)
    try:
        user = await auth_svc.get_current_user(credentials.credentials)
    except UnauthorizedError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=exc.detail,
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def get_verified_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Require verified account (email verified is sufficient)."""
    if not (current_user.is_email_verified or current_user.is_fully_verified):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account verification required. Please verify your email.",
            headers={"X-Verification-Required": "email"},
        )
    return current_user


def get_client_ip(request: Request) -> Optional[str]:
    """Extract client IP from request headers or connection."""
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else None
