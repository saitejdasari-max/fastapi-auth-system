"""
Application-level exception hierarchy.
All domain exceptions inherit from AppException so that
a single exception handler in main.py can catch them uniformly.
"""
from typing import Any, Optional


class AppException(Exception):
    """Base exception for all application errors."""
    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"
    message: str = "An unexpected error occurred"

    def __init__(
        self,
        message: Optional[str] = None,
        details: Optional[Any] = None,
    ) -> None:
        self.message = message or self.__class__.message
        self.details = details
        super().__init__(self.message)


# ─── 400 Bad Request ─────────────────────────────────────────────────────────
class ValidationException(AppException):
    status_code = 422
    error_code = "VALIDATION_ERROR"
    message = "Request validation failed"


class BadRequestException(AppException):
    status_code = 400
    error_code = "BAD_REQUEST"
    message = "Bad request"


# ─── 401 Unauthorized ────────────────────────────────────────────────────────
class UnauthorizedException(AppException):
    status_code = 401
    error_code = "UNAUTHORIZED"
    message = "Authentication required"


class InvalidCredentialsException(AppException):
    status_code = 401
    error_code = "INVALID_CREDENTIALS"
    message = "Invalid email or password"


class TokenExpiredException(AppException):
    status_code = 401
    error_code = "TOKEN_EXPIRED"
    message = "Token has expired"


class InvalidTokenException(AppException):
    status_code = 401
    error_code = "INVALID_TOKEN"
    message = "Token is invalid"


class TokenRevokedException(AppException):
    status_code = 401
    error_code = "TOKEN_REVOKED"
    message = "Token has been revoked"


# ─── 403 Forbidden ───────────────────────────────────────────────────────────
class ForbiddenException(AppException):
    status_code = 403
    error_code = "FORBIDDEN"
    message = "Insufficient permissions"


class EmailNotVerifiedException(AppException):
    status_code = 403
    error_code = "EMAIL_NOT_VERIFIED"
    message = "Email address has not been verified"


class AccountDisabledException(AppException):
    status_code = 403
    error_code = "ACCOUNT_DISABLED"
    message = "Account has been disabled"


# ─── 404 Not Found ───────────────────────────────────────────────────────────
class NotFoundException(AppException):
    status_code = 404
    error_code = "NOT_FOUND"
    message = "Resource not found"


class UserNotFoundException(NotFoundException):
    error_code = "USER_NOT_FOUND"
    message = "User not found"


# ─── 409 Conflict ────────────────────────────────────────────────────────────
class ConflictException(AppException):
    status_code = 409
    error_code = "CONFLICT"
    message = "Resource conflict"


class UserAlreadyExistsException(ConflictException):
    error_code = "USER_ALREADY_EXISTS"
    message = "A user with this email already exists"


# ─── 429 Too Many Requests ───────────────────────────────────────────────────
class RateLimitExceededException(AppException):
    status_code = 429
    error_code = "RATE_LIMIT_EXCEEDED"
    message = "Too many requests. Please try again later."
