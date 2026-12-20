"""Map request failures to the public API error envelope."""

from collections.abc import Mapping
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from app.core.logging import logger

_ERROR_CODES = {
    400: "BAD_REQUEST",
    401: "AUTHENTICATION_REQUIRED",
    403: "ACCESS_DENIED",
    404: "RESOURCE_NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMIT_EXCEEDED",
    500: "INTERNAL_ERROR",
    503: "SERVICE_UNAVAILABLE",
}


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, str | int] = Field(default_factory=dict)


class ErrorEnvelope(BaseModel):
    error: ErrorDetail


class APIError(HTTPException):
    """Allow an explicit caller-safe code while preserving standard error formatting."""

    def __init__(
        self, status_code: int, code: str, *, details: dict[str, str | int] | None = None
    ) -> None:
        super().__init__(status_code)
        self.code = code
        self.public_details = details


def error_response(
    status_code: int,
    code: str,
    message: str,
    *,
    details: dict[str, str | int] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    """Return JSON containing only caller-safe error information."""
    payload = ErrorEnvelope(error=ErrorDetail(code=code, message=message, details=details or {}))
    return JSONResponse(status_code=status_code, content=payload.model_dump(), headers=headers)


def register_error_handlers(app: FastAPI) -> None:
    """Preserve HTTP statuses and avoid echoing raw input or exception details."""

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
        try:
            message = HTTPStatus(exc.status_code).phrase
        except ValueError:
            message = "Request failed"
        code = (
            exc.code
            if isinstance(exc, APIError)
            else _ERROR_CODES.get(exc.status_code, "HTTP_ERROR")
        )
        if request.url.path.startswith("/api/v1/") and exc.status_code in {401, 403, 404, 429}:
            logger.warning(
                "security.request_denied",
                extra={
                    "correlation_id": getattr(request.state, "correlation_id", None),
                    "status_code": exc.status_code,
                    "error_code": code,
                },
            )
        return error_response(
            exc.status_code,
            code,
            message,
            details=exc.public_details if isinstance(exc, APIError) else None,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return error_response(
            422,
            "VALIDATION_ERROR",
            "Request validation failed.",
            details={"error_count": len(exc.errors())},
        )
