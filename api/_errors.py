"""One error envelope; tracebacks stay in the logs."""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from tribunal.core.validation import ValidationError
from tribunal.observability.logging import get_logger
from tribunal.services.check_service import QuotaExceeded

log = get_logger("api")


def envelope(request: Request, status: int, code: str, message: str, headers: dict | None = None) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message,
                                   "request_id": getattr(request.state, "request_id", "")}},
                        status_code=status, headers=headers)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        self.status, self.code, self.message = status, code, message


def register(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def api_error(request: Request, exc: ApiError):
        return envelope(request, exc.status, exc.code, exc.message)

    @app.exception_handler(ValidationError)
    async def domain_error(request: Request, exc: ValidationError):
        return envelope(request, 422, "VALIDATION_FAILED", str(exc))

    @app.exception_handler(RequestValidationError)
    async def schema_error(request: Request, exc: RequestValidationError):
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"] if p != "body")
        return envelope(request, 422, "VALIDATION_FAILED", f"{where}: {first['msg']}")

    @app.exception_handler(QuotaExceeded)
    async def quota(request: Request, exc: QuotaExceeded):
        return envelope(request, 429, "RATE_LIMITED", str(exc), {"Retry-After": str(exc.retry_after)})

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return envelope(request, exc.status_code, "HTTP_ERROR", str(exc.detail))
