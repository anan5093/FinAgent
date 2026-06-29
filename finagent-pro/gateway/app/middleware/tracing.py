"""OpenTelemetry tracing middleware and helper functions."""

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from opentelemetry import trace

class TracingMiddleware(BaseHTTPMiddleware):
    """Middleware to inject trace_id into response headers and logger context."""

    async def dispatch(self, request: Request, call_next):
        current_span = trace.get_current_span()
        span_context = current_span.get_span_context() if current_span else None
        
        trace_id = format(span_context.trace_id, "032x") if span_context and span_context.trace_id else "0"
        
        response = await call_next(request)
        if trace_id != "0":
            response.headers["X-Trace-ID"] = trace_id
            
        return response
