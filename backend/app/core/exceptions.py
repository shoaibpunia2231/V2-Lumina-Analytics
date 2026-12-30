"""
Phase 12: Centralized Exception & Error Envelope Architecture.

Ensures consistent, machine-readable JSON error responses across all endpoints
while preventing leakage of stack traces, SQL queries, paths, or credentials.
Preserves `detail` field alongside `code`, `message`, and `request_id` for full
backward compatibility with existing clients and tests.
"""
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.core.logging import logger
from app.core.metrics import metrics_registry

_STATUS_TO_CODE = {
    400: "BAD_REQUEST",
    401: "AUTHENTICATION_REQUIRED",
    402: "QUOTA_EXCEEDED",
    403: "FORBIDDEN",
    404: "RESOURCE_NOT_FOUND",
    409: "CONFLICT",
    413: "PAYLOAD_TOO_LARGE",
    415: "UNSUPPORTED_MEDIA_TYPE",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMIT_EXCEEDED",
    500: "INTERNAL_SERVER_ERROR",
    502: "UPSTREAM_PROVIDER_ERROR",
    503: "SERVICE_UNAVAILABLE",
}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        req_id = getattr(request.state, "request_id", None)
        code = _STATUS_TO_CODE.get(exc.status_code, f"HTTP_{exc.status_code}")
        detail_msg = exc.detail if isinstance(exc.detail, str) else "Request could not be processed."
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": code,
                "message": detail_msg,
                "detail": exc.detail,
                "request_id": req_id,
            },
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        req_id = getattr(request.state, "request_id", None)
        logger.warning(
            "Request validation failed for %s %s",
            request.method,
            request.url.path,
            extra={"route": request.url.path, "method": request.method, "error_code": "VALIDATION_ERROR"},
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "code": "VALIDATION_ERROR",
                "message": "Validation error in request payload.",
                "detail": "Validation error in request payload",
                # Never echo `input`/`ctx`: they contain submitted values such as passwords.
                "errors": [
                    {"loc": [str(part) for part in err.get("loc", ())], "msg": err.get("msg"), "type": err.get("type")}
                    for err in exc.errors()
                ],
                "request_id": req_id,
            },
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
        req_id = getattr(request.state, "request_id", None)
        metrics_registry.inc("database_errors_total")
        logger.error(
            "Database operation failed on %s %s: %s",
            request.method,
            request.url.path,
            type(exc).__name__,
            extra={"route": request.url.path, "method": request.method, "error_code": "DATABASE_ERROR"},
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "code": "DATABASE_ERROR",
                "message": "A database error occurred while processing your request. Please retry.",
                "detail": "A database error occurred while processing your request.",
                "request_id": req_id,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        req_id = getattr(request.state, "request_id", None)
        logger.exception(
            "Unhandled server exception on %s %s",
            request.method,
            request.url.path,
            extra={"route": request.url.path, "method": request.method, "error_code": "INTERNAL_SERVER_ERROR"},
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected internal server error occurred.",
                "detail": "An internal server error occurred.",
                "request_id": req_id,
            },
        )

