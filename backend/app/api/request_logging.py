"""Correlate HTTP requests with application logs and safe error responses."""

from time import perf_counter
from uuid import uuid4

from starlette.middleware.base import RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.api.errors import error_response
from app.core.logging import logger
from app.core.metrics import request_metrics
from app.quotas import admit

CORRELATION_HEADER = "X-Correlation-ID"


async def log_request(request: Request, call_next: RequestResponseEndpoint) -> Response:
    """Log the route template without recording user URLs, headers or payloads."""
    correlation_id = str(uuid4())
    request.state.correlation_id = correlation_id
    started = perf_counter()
    metrics = request.app.state.metrics
    token = request_metrics.set(metrics)
    try:
        response = await admit(request, call_next)
    except Exception as exc:
        logger.error(
            "request.failed",
            extra={"correlation_id": correlation_id, "exception_type": type(exc).__name__},
        )
        response = error_response(500, "INTERNAL_ERROR", "An unexpected error occurred.")
    finally:
        request_metrics.reset(token)

    metrics.http(
        request.url.path.startswith("/api/v1/"), response.status_code, perf_counter() - started
    )
    response.headers[CORRELATION_HEADER] = correlation_id
    if request.app.state.browser_security.settings.environment == "production":
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
            "form-action 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"
        )
    if request.url.path.startswith("/api/v1/"):
        response.headers["Cache-Control"] = "no-store"
    route = request.scope.get("route")
    logger.info(
        "request.completed",
        extra={
            "correlation_id": correlation_id,
            "method": request.method,
            "route": getattr(route, "path", None),
            "status_code": response.status_code,
            "duration_ms": round((perf_counter() - started) * 1000, 3),
        },
    )
    return response
