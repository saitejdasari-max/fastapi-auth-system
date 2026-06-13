"""
Rate limiting middleware using Redis sliding-window counters.
"""
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import settings
from app.core.logging import get_logger
from app.database.redis import check_rate_limit

logger = get_logger(__name__)

# Auth endpoints get a stricter limit
AUTH_PATHS = {"/api/v1/auth/login", "/api/v1/auth/signup", "/api/v1/auth/forgot-password"}


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        # Identify request by IP (use X-Forwarded-For if behind a proxy)
        forwarded_for = request.headers.get("X-Forwarded-For")
        client_ip = (
            forwarded_for.split(",")[0].strip() if forwarded_for
            else (request.client.host if request.client else "unknown")
        )

        path = request.url.path

        # Choose limits based on path
        if path in AUTH_PATHS:
            max_requests = settings.AUTH_RATE_LIMIT_REQUESTS
            window = settings.AUTH_RATE_LIMIT_WINDOW_SECONDS
            identifier = f"auth:{client_ip}"
        else:
            max_requests = settings.RATE_LIMIT_REQUESTS
            window = settings.RATE_LIMIT_WINDOW_SECONDS
            identifier = f"global:{client_ip}"

        try:
            allowed, count, remaining = await check_rate_limit(identifier, max_requests, window)
        except Exception as exc:
            # Redis unavailable — fail open (don't block requests)
            logger.warning("rate_limit_redis_error", error=str(exc))
            return await call_next(request)

        if not allowed:
            logger.warning(
                "rate_limit_exceeded",
                ip=client_ip,
                path=path,
                count=count,
            )
            return JSONResponse(
                status_code=429,
                content={
                    "error_code": "RATE_LIMIT_EXCEEDED",
                    "message": "Too many requests. Please try again later.",
                },
                headers={
                    "X-RateLimit-Limit": str(max_requests),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Window": str(window),
                    "Retry-After": str(window),
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(max_requests)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Window"] = str(window)
        return response
