"""
Phase 12: Request Correlation ID & Request Observability Middleware.

Assigns a safe correlation ID to every request, propagates it via ContextVar
to structured logs, tracks HTTP metrics, and returns X-Request-ID in headers.
"""
import re
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import logger, request_id_ctx, workspace_id_ctx
from app.core.metrics import metrics_registry

_SAFE_REQ_ID_PATTERN = re.compile(r"^[A-Za-z0-9\-_]{1,64}$")


def _extract_safe_request_id(request: Request) -> str:
    candidate = (
        request.headers.get("X-Request-ID")
        or request.headers.get("X-Correlation-ID")
        or ""
    ).strip()
    if candidate and _SAFE_REQ_ID_PATTERN.match(candidate):
        return candidate
    return str(uuid.uuid4())


class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        req_id = _extract_safe_request_id(request)
        token_req = request_id_ctx.set(req_id)
        token_ws = workspace_id_ctx.set(None)
        request.state.request_id = req_id

        start = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception:
            duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
            metrics_registry.record_http_request(request.method, 500, duration_ms)
            raise
        else:
            duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
            metrics_registry.record_http_request(request.method, status_code, duration_ms)
            response.headers["X-Request-ID"] = req_id
            response.headers["X-Process-Time-Ms"] = str(duration_ms)

            # Skip noisy health/metrics logging unless error
            path = request.url.path
            if status_code >= 400 or not path.startswith(("/health", "/api/v1/health", "/api/v1/metrics")):
                log_fn = logger.warning if status_code >= 400 else logger.info
                log_fn(
                    "HTTP %s %s -> %s (%.2fms)",
                    request.method,
                    path,
                    status_code,
                    duration_ms,
                    extra={
                        "route": path,
                        "method": request.method,
                        "status_code": status_code,
                        "duration_ms": duration_ms,
                    },
                )
            return response
        finally:
            request_id_ctx.reset(token_req)
            workspace_id_ctx.reset(token_ws)

