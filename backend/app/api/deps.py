from dataclasses import dataclass
from typing import Callable, Optional
import uuid
from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import WorkspaceCapability, has_workspace_permission
from app.core.security import generate_csrf_token
from app.db.models.membership import Membership
from app.db.models.user import User
from app.db.models.workspace import Workspace
from app.db.session import get_db
from app.services.auth_service import get_user_from_session_token
from app.services.workspace_service import get_workspace_and_membership_for_user


@dataclass
class RequestMetadata:
    correlation_id: str
    ip_address: Optional[str]
    user_agent: Optional[str]


@dataclass
class WorkspaceContext:
    workspace: Workspace
    membership: Membership
    user: User


def get_request_metadata(request: Request) -> RequestMetadata:
    """Extracts or generates correlation ID and request origin telemetry."""
    correlation_id = (
        request.headers.get("X-Correlation-ID")
        or request.headers.get("X-Request-ID")
        or str(uuid.uuid4())
    )
    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    return RequestMetadata(
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent,
    )


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    """
    Extracts the session token from the HttpOnly cookie, validates against database,
    and returns the active User model.
    """
    session_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not session_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. No session cookie provided.",
        )

    user = get_user_from_session_token(db=db, raw_token=session_token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has expired or is invalid.",
        )

    return user


def get_optional_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> Optional[User]:
    """
    Optional user resolution. Returns None if session cookie is missing or invalid.
    """
    session_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not session_token:
        return None

    return get_user_from_session_token(db=db, raw_token=session_token)


def get_workspace_context(
    workspace_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkspaceContext:
    """
    Core Tenant Isolation Dependency:
    Verifies that the authenticated user has an active membership in the requested workspace.
    Returns 404 if the workspace does not exist OR if the user is not a member,
    preventing ID-probing and cross-tenant enumeration attacks.
    """
    res = get_workspace_and_membership_for_user(
        db=db,
        workspace_id=workspace_id,
        user_id=user.id,
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found or access denied.",
        )

    workspace, membership = res
    return WorkspaceContext(
        workspace=workspace,
        membership=membership,
        user=user,
    )


def require_capability(capability: WorkspaceCapability) -> Callable:
    """
    Dependency factory to enforce role-based access control against the centralized policy.
    Raises 403 Forbidden if the member's role lacks the required capability.
    """
    def dependency(ctx: WorkspaceContext = Depends(get_workspace_context)) -> WorkspaceContext:
        if not has_workspace_permission(ctx.membership.role, capability):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Action forbidden: Role '{ctx.membership.role}' lacks capability '{capability.value}'.",
            )
        return ctx

    return dependency


def set_auth_cookies(
    response: Response,
    session_token: str,
    csrf_token: Optional[str] = None,
    persistent: bool = True,
) -> str:
    """
    Attaches the HttpOnly session cookie and the client-readable CSRF cookie
    with configured security flags (HttpOnly, SameSite, Secure, Max-Age).
    With persistent=False both are browser-session cookies (no Max-Age).
    Returns the CSRF token.
    """
    max_age = settings.SESSION_EXPIRE_SECONDS if persistent else None
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=session_token,
        max_age=max_age,
        httponly=settings.SESSION_COOKIE_HTTPONLY,
        samesite=settings.SESSION_COOKIE_SAMESITE,
        secure=settings.SESSION_COOKIE_SECURE,
        path="/",
    )

    csrf_val = csrf_token or generate_csrf_token()
    response.set_cookie(
        key=settings.CSRF_COOKIE_NAME,
        value=csrf_val,
        max_age=max_age,
        httponly=False,
        samesite=settings.SESSION_COOKIE_SAMESITE,
        secure=settings.SESSION_COOKIE_SECURE,
        path="/",
    )

    return csrf_val


def clear_auth_cookies(response: Response) -> None:
    """Clears both cookies using the same attributes they were set with."""
    for key, httponly in ((settings.SESSION_COOKIE_NAME, True), (settings.CSRF_COOKIE_NAME, False)):
        response.delete_cookie(
            key=key,
            path="/",
            samesite=settings.SESSION_COOKIE_SAMESITE,
            secure=settings.SESSION_COOKIE_SECURE,
            httponly=httponly,
        )
