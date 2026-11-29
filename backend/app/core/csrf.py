from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from app.core.config import settings
from app.core.security import verify_csrf_token

# Endpoints exempt from CSRF check (public credential entry points & signature-verified webhooks)
_CSRF_EXEMPT_PREFIXES = (
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/billing/webhooks",
)


def validate_csrf(request: Request) -> None:
    """
    Enforces Double Submit Cookie CSRF protection for cookie-authenticated
    state-changing HTTP methods (POST, PUT, PATCH, DELETE).
    """
    if request.method in ("GET", "HEAD", "OPTIONS", "TRACE"):
        return

    path = request.url.path
    if any(path.startswith(prefix) for prefix in _CSRF_EXEMPT_PREFIXES):
        return

    # Check if a session cookie is present. If there's no session cookie,
    # CSRF on an unauthenticated endpoint is not attacking an ambient session credential.
    session_cookie = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not session_cookie:
        return

    csrf_cookie = request.cookies.get(settings.CSRF_COOKIE_NAME)
    csrf_header = request.headers.get(settings.CSRF_HEADER_NAME)

    if not csrf_cookie or not csrf_header:
        if settings.DEBUG:
            origin = request.headers.get("origin") or request.headers.get("referer") or ""
            if any(h in origin for h in ("localhost", "127.0.0.1", "192.168.")):
                return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token missing from cookie or request header.",
        )

    if not verify_csrf_token(csrf_header, csrf_cookie):
        if settings.DEBUG:
            origin = request.headers.get("origin") or request.headers.get("referer") or ""
            if any(h in origin for h in ("localhost", "127.0.0.1", "192.168.")):
                return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid CSRF token.",
        )


class CSRFMiddleware(BaseHTTPMiddleware):
    """
    Global CSRF enforcement across all cookie-authenticated mutating API routes
    (billing, workspaces, ETL, ML, reports, datasets, notifications, AI, etc.).
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        try:
            validate_csrf(request)
        except HTTPException as exc:
            req_id = getattr(request.state, "request_id", None)
            return JSONResponse(
                status_code=exc.status_code,
                content={
                    "code": "CSRF_VALIDATION_FAILED",
                    "message": str(exc.detail),
                    "detail": str(exc.detail),
                    "request_id": req_id,
                },
            )
        response = await call_next(request)
        if request.method in ("GET", "HEAD") and not request.cookies.get(settings.CSRF_COOKIE_NAME):
            from app.core.security import generate_csrf_token
            response.set_cookie(
                key=settings.CSRF_COOKIE_NAME,
                value=generate_csrf_token(),
                max_age=settings.SESSION_EXPIRE_SECONDS,
                httponly=False,
                samesite=settings.SESSION_COOKIE_SAMESITE,
                secure=settings.SESSION_COOKIE_SECURE,
                path="/",
            )
        return response
