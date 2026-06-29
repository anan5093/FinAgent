"""Structured JSON logging middleware using structlog."""

import time
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
import structlog

logger = structlog.get_logger("app.middleware.logging")


class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware to log request/response lifecycle with timing and metadata."""

    async def dispatch(self, request: Request, call_next) -> Response:
        start_time = time.perf_counter()
        
        # Get client IP
        ip_address = request.client.host if request.client else "unknown"
        
        # Bind context variables for log statements executing during this request
        # AGENT ASSUMPTION: structlog contextvars allows thread/async-safe context binding
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            path=request.url.path,
            method=request.method,
            ip_address=ip_address,
        )

        try:
            response = await call_next(request)
            duration_ms = (time.perf_counter() - start_time) * 1000
            
            logger.info(
                "http_request",
                status_code=response.status_code,
                duration_ms=round(duration_ms, 2),
            )
            return response
        except Exception as exc:
            duration_ms = (time.perf_counter() - start_time) * 1000
            logger.error(
                "http_request_failed",
                error=str(exc),
                duration_ms=round(duration_ms, 2),
            )
            raise
