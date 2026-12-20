"""Correlate HTTP requests with application logs and safe error responses."""

from time import perf_counter
from uuid import uuid4

from starlette.middleware.base import RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.api.errors import error_response
from app.core.logging import logger

CORRELATION_HEADER = "X-Correlation-ID"


async def log_request(request: Request, call_next: RequestResponseEndpoint) -> Response:
    """Log the route template without recording user URLs, headers or payloads."""
    correlation_id = str(uuid4())
    request.state.correlation_id = correlation_id
    started = perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:
        logger.error(
            "request.failed",
            extra={"correlation_id": correlation_id, "exception_type": type(exc).__name__},
        )
        response = error_response(500, "INTERNAL_ERROR", "An unexpected error occurred.")

    response.headers[CORRELATION_HEADER] = correlation_id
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
