from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    get_db,
    get_current_user,
    set_auth_cookies,
    clear_auth_cookies,
)
from app.core.config import settings
from app.core.csrf import validate_csrf
from app.core.logging import logger
from app.core.middleware.rate_limit import brute_force_guard
from app.db.models.user import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    ResetPasswordRequest,
    UserRegisterRequest,
    UserLoginRequest,
    UserProfileResponse,
    UserResponse,
    WorkspaceResponse,
)
from app.schemas.common import MessageResponse
from app.services.auth_service import (
    register_new_user,
    authenticate_user,
    create_user_session,
    issue_password_reset,
    reset_password_with_token,
    revoke_session_token,
)
from app.services.workspace_service import get_user_workspaces

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserProfileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
def register(
    request: Request,
    response: Response,
    reg_data: UserRegisterRequest,
    db: Session = Depends(get_db),
):
    """
    Registers a new user, auto-provisions their initial workspace and owner membership,
    creates a secure session, and sets HttpOnly session and CSRF cookies.
    """
    user = register_new_user(db=db, reg_data=reg_data)

    # Establish session
    client_ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    raw_token, _ = create_user_session(
        db=db,
        user_id=user.id,
        ip_address=client_ip,
        user_agent=user_agent,
    )

    # Set cookies
    set_auth_cookies(response=response, session_token=raw_token)

    workspaces = get_user_workspaces(db=db, user_id=user.id)
    active_ws = workspaces[0] if workspaces else None

    try:
        from app.db.models.notification import NotificationSeverity
        from app.services.notification_service import NotificationService

        if active_ws:
            ws_id = active_ws["id"] if isinstance(active_ws, dict) else active_ws.id
            ws_name = active_ws["name"] if isinstance(active_ws, dict) else active_ws.name
            NotificationService.notify_user(
                db=db,
                workspace_id=uuid.UUID(str(ws_id)),
                user_id=user.id,
                notification_type="welcome",
                title="Welcome to Lumina Analytics",
                message=f"Your workspace '{ws_name}' is active and ready for data ingestion.",
                severity=NotificationSeverity.INFO,
                link_url="/dashboard",
                send_email=True,
                email_template="welcome",
                email_context={"full_name": user.full_name, "workspace_name": ws_name},
            )
    except Exception as exc:
        logger.warning("Welcome notification failed: %s", type(exc).__name__)

    return UserProfileResponse(
        user=UserResponse.model_validate(user),
        workspaces=[WorkspaceResponse.model_validate(ws) for ws in workspaces],
        active_workspace=WorkspaceResponse.model_validate(active_ws) if active_ws else None,
    )


@router.post(
    "/login",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate and establish session",
)
def login(
    request: Request,
    response: Response,
    login_data: UserLoginRequest,
    db: Session = Depends(get_db),
):
    """
    Authenticates email and password. On success, issues a rotated session token
    in an HttpOnly cookie along with a CSRF token cookie.
    """
    client_ip = request.client.host if request.client else None
    locked, retry_after = brute_force_guard.is_locked(login_data.email, client_ip)
    if locked:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Account sign-in temporarily locked.",
            headers={"Retry-After": str(retry_after)},
        )

    try:
        user = authenticate_user(
            db=db,
            email=login_data.email,
            password=login_data.password,
        )
    except HTTPException as auth_exc:
        if auth_exc.status_code == status.HTTP_401_UNAUTHORIZED:
            newly_locked, lockout_seconds = brute_force_guard.record_failure(login_data.email, client_ip)
            if newly_locked:
                try:
                    target_user = db.scalar(
                        select(User).where(User.email == login_data.email.strip().lower())
                    )
                    if target_user:
                        target_workspaces = get_user_workspaces(db=db, user_id=target_user.id)
                        if target_workspaces:
                            from app.db.models.notification import NotificationSeverity, NotificationType
                            from app.services.audit_service import log_audit_event
                            from app.services.notification_service import NotificationService

                            first_ws = target_workspaces[0]
                            ws_id = uuid.UUID(str(first_ws["id"] if isinstance(first_ws, dict) else first_ws.id))
                            log_audit_event(
                                db=db,
                                action="security:login_lockout",
                                resource_type="user",
                                workspace_id=ws_id,
                                actor_id=target_user.id,
                                resource_id=str(target_user.id),
                                ip_address=client_ip,
                                metadata={"lockout_seconds": lockout_seconds},
                            )
                            NotificationService.notify_user(
                                db=db,
                                workspace_id=ws_id,
                                user_id=target_user.id,
                                notification_type=NotificationType.SECURITY_EVENT,
                                title="Repeated Failed Sign-In Attempts Detected",
                                message=(
                                    "Sign-in was temporarily throttled after repeated invalid password attempts."
                                ),
                                severity=NotificationSeverity.WARNING,
                                link_url="/dashboard/settings",
                                send_email=True,
                                email_template="base",
                                email_context={"badge": "Security Alert"},
                            )
                except Exception:
                    pass
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many failed login attempts. Account sign-in temporarily locked.",
                    headers={"Retry-After": str(lockout_seconds)},
                )
        raise

    brute_force_guard.record_success(login_data.email, client_ip)

    # Invalidate old session if one existed on this client (session rotation)
    old_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if old_token:
        revoke_session_token(db=db, raw_token=old_token)

    # Issue fresh session
    client_ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    remember_me = bool(login_data.remember_me)
    raw_token, _ = create_user_session(
        db=db,
        user_id=user.id,
        ip_address=client_ip,
        user_agent=user_agent,
        remember_me=remember_me,
    )

    set_auth_cookies(response=response, session_token=raw_token, persistent=remember_me)

    workspaces = get_user_workspaces(db=db, user_id=user.id)
    active_ws = workspaces[0] if workspaces else None

    return UserProfileResponse(
        user=UserResponse.model_validate(user),
        workspaces=[WorkspaceResponse.model_validate(ws) for ws in workspaces],
        active_workspace=WorkspaceResponse.model_validate(active_ws) if active_ws else None,
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke session and clear cookies",
    dependencies=[Depends(validate_csrf)],
)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """
    Revokes the current server-side session and clears client authentication cookies.
    Protected against CSRF.
    """
    raw_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if raw_token:
        revoke_session_token(db=db, raw_token=raw_token)

    clear_auth_cookies(response=response)
    return MessageResponse(message="Successfully logged out.")


@router.get(
    "/me",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current authenticated user profile",
)
def get_me(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns the authenticated user's profile and membership workspaces.
    Requires a valid, non-expired, non-revoked session cookie.
    """
    workspaces = get_user_workspaces(db=db, user_id=user.id)
    active_ws = workspaces[0] if workspaces else None

    return UserProfileResponse(
        user=UserResponse.model_validate(user),
        workspaces=[WorkspaceResponse.model_validate(ws) for ws in workspaces],
        active_workspace=WorkspaceResponse.model_validate(active_ws) if active_ws else None,
    )


def _send_password_reset(bind, email: str, ip_address: str | None) -> None:
    """Runs after the response, so response time does not depend on whether the account exists."""
    from app.services.audit_service import log_audit_event
    from app.services.email import EmailMessage, get_email_provider, render_email_template

    with Session(bind=bind) as db:
        try:
            issued = issue_password_reset(db=db, email=email, ip_address=ip_address)
            if not issued:
                return
            user, raw_token = issued
            # The token travels in the URL fragment: browsers never send it to a server or in Referer.
            reset_url = f"{settings.FRONTEND_BASE_URL.rstrip('/')}/reset-password#token={raw_token}"
            subject, html_body, text_body = render_email_template(
                "password_reset",
                {
                    "full_name": user.full_name,
                    "action_url": reset_url,
                    "expires_minutes": settings.PASSWORD_RESET_EXPIRE_MINUTES,
                },
            )
            get_email_provider().send_email(
                EmailMessage(to_email=user.email, subject=subject, html_body=html_body, text_body=text_body)
            )
            log_audit_event(
                db=db,
                action="security:password_reset_requested",
                resource_type="user",
                actor_id=user.id,
                resource_id=str(user.id),
                ip_address=ip_address,
            )
            db.commit()
        except Exception as exc:
            db.rollback()
            logger.error("Password reset email could not be sent: %s", type(exc).__name__)


@router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
    status_code=status.HTTP_200_OK,
    summary="Request a password reset email",
)
def forgot_password(
    request: Request,
    payload: ForgotPasswordRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Always returns the same response, whether or not the address has an account."""
    client_ip = request.client.host if request.client else None
    background_tasks.add_task(_send_password_reset, db.get_bind(), payload.email, client_ip)
    return ForgotPasswordResponse(
        message="If an account exists for this email, password reset instructions have been sent.",
        email_delivery_enabled=settings.EMAIL_PROVIDER.lower() != "mock",
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Set a new password with a reset token",
)
def reset_password(
    request: Request,
    response: Response,
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    """Consumes a single-use token, sets the password and signs the user out on every device."""
    from app.services.audit_service import log_audit_event

    user = reset_password_with_token(db=db, raw_token=payload.token, new_password=payload.password)
    client_ip = request.client.host if request.client else None
    log_audit_event(
        db=db,
        action="security:password_reset_completed",
        resource_type="user",
        actor_id=user.id,
        resource_id=str(user.id),
        ip_address=client_ip,
    )
    db.commit()
    brute_force_guard.record_success(user.email, client_ip)
    clear_auth_cookies(response=response)
    return MessageResponse(message="Your password has been updated. Please sign in with your new password.")
