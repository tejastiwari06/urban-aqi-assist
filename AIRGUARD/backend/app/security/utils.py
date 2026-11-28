"""Security utilities: password hashing, token generation, OTP."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import string
from datetime import datetime, timedelta, timezone
from typing import Optional

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError
import structlog

from app.core.config import settings

logger = structlog.get_logger(__name__)

# Configure Argon2id hasher with OWASP-recommended parameters
_ph = PasswordHasher(
    time_cost=2,        # iterations
    memory_cost=65536,  # 64 MB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def hash_password(password: str) -> str:
    """Hash a password using Argon2id."""
    return _ph.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its Argon2id hash."""
    try:
        return _ph.verify(hashed_password, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(hashed_password: str) -> bool:
    """Check if password hash needs rehashing (after parameter updates)."""
    return _ph.check_needs_rehash(hashed_password)


def generate_otp(length: int = None) -> str:
    """Generate a cryptographically secure numeric OTP."""
    length = length or settings.OTP_LENGTH
    # Use secrets.choice for cryptographic randomness
    digits = string.digits
    return "".join(secrets.choice(digits) for _ in range(length))


def hash_otp(otp: str, salt: str) -> str:
    """Hash an OTP using HMAC-SHA256 with the application secret."""
    key = settings.SECRET_KEY.encode()
    msg = f"{salt}:{otp}".encode()
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def verify_otp_hash(otp: str, salt: str, stored_hash: str) -> bool:
    """Constant-time comparison of OTP hash."""
    computed = hash_otp(otp, salt)
    return hmac.compare_digest(computed, stored_hash)


def generate_secure_token(nbytes: int = 32) -> str:
    """Generate a cryptographically secure URL-safe token."""
    return secrets.token_urlsafe(nbytes)


def generate_otp_salt() -> str:
    """Generate a unique salt for OTP hashing."""
    return secrets.token_hex(16)


def create_access_token(
    subject: str,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a signed JWT access token."""
    from jose import jwt

    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    now = datetime.now(timezone.utc)
    expire = now + expires_delta

    payload = {
        "sub": subject,
        "iat": now,
        "exp": expire,
        "type": "access",
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    """Decode and validate a JWT access token. Returns None if invalid."""
    from jose import jwt, JWTError

    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        if payload.get("type") != "access":
            return None
        return payload
    except JWTError:
        return None


def create_password_reset_token(user_id: str) -> str:
    """Create a time-limited password reset token."""
    from jose import jwt

    now = datetime.now(timezone.utc)
    expire = now + timedelta(hours=1)
    payload = {
        "sub": user_id,
        "exp": expire,
        "iat": now,
        "type": "password_reset",
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_password_reset_token(token: str) -> Optional[str]:
    """Decode and validate a password reset token. Returns user_id or None."""
    from jose import jwt, JWTError

    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        if payload.get("type") != "password_reset":
            return None
        return payload.get("sub")
    except JWTError:
        return None
