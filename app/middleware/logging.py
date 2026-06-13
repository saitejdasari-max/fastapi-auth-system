"""
Request/response logging middleware with request ID injection.
"""
import time
import uuid

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging import get_logger
import structlog

logger = get_logger(__name__)

# Paths that should not be logged (e.g., health checks in prod)
SILENT_PATHS = {"/health", "/metrics", "/favicon.ico"}


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id

        # Bind request_id to all log records for this request
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        start = time.perf_counter()
        path = request.url.path

        if path not in SILENT_PATHS:
            logger.info(
                "request_started",
                method=request.method,
                path=path,
                query=str(request.url.query) or None,
                client_ip=request.client.host if request.client else None,
            )

        try:
            response: Response = await call_next(request)
        except Exception as exc:
            elapsed = (time.perf_counter() - start) * 1000
            logger.error(
                "request_error",
                method=request.method,
                path=path,
                duration_ms=round(elapsed, 2),
                error=str(exc),
            )
            raise

        elapsed = (time.perf_counter() - start) * 1000

        if path not in SILENT_PATHS:
            logger.info(
                "request_completed",
                method=request.method,
                path=path,
                status_code=response.status_code,
                duration_ms=round(elapsed, 2),
            )

        response.headers["X-Request-ID"] = request_id
        return response
