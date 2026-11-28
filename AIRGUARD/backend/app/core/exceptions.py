"""Custom exceptions for AIRGUARD."""
from __future__ import annotations
from fastapi import status


class AirGuardException(Exception):
    """Base application exception."""
    def __init__(
        self,
        detail: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        code: str = "ERROR",
    ) -> None:
        self.detail = detail
        self.status_code = status_code
        self.code = code
        super().__init__(detail)


class NotFoundError(AirGuardException):
    def __init__(self, detail: str = "Resource not found") -> None:
        super().__init__(detail, status.HTTP_404_NOT_FOUND, "NOT_FOUND")


class UnauthorizedError(AirGuardException):
    def __init__(self, detail: str = "Authentication required") -> None:
        super().__init__(detail, status.HTTP_401_UNAUTHORIZED, "UNAUTHORIZED")


class ForbiddenError(AirGuardException):
    def __init__(self, detail: str = "Access denied") -> None:
        super().__init__(detail, status.HTTP_403_FORBIDDEN, "FORBIDDEN")


class ConflictError(AirGuardException):
    def __init__(self, detail: str = "Resource conflict") -> None:
        super().__init__(detail, status.HTTP_409_CONFLICT, "CONFLICT")


class ValidationError(AirGuardException):
    def __init__(self, detail: str = "Validation failed") -> None:
        super().__init__(detail, status.HTTP_422_UNPROCESSABLE_ENTITY, "VALIDATION_ERROR")


class RateLimitError(AirGuardException):
    def __init__(self, detail: str = "Too many requests") -> None:
        super().__init__(detail, status.HTTP_429_TOO_MANY_REQUESTS, "RATE_LIMIT_EXCEEDED")


class ProviderError(AirGuardException):
    def __init__(self, detail: str = "External provider error") -> None:
        super().__init__(detail, status.HTTP_503_SERVICE_UNAVAILABLE, "PROVIDER_ERROR")


class OTPError(AirGuardException):
    def __init__(self, detail: str = "OTP verification failed") -> None:
        super().__init__(detail, status.HTTP_400_BAD_REQUEST, "OTP_ERROR")


class AccountNotVerifiedError(AirGuardException):
    def __init__(self) -> None:
        super().__init__(
            "Account verification required",
            status.HTTP_403_FORBIDDEN,
            "ACCOUNT_NOT_VERIFIED",
        )
