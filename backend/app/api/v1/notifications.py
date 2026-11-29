"""Workspace-scoped and user-scoped Notification & Preferences REST endpoints."""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import WorkspaceContext, get_current_user, require_capability
from app.core.csrf import validate_csrf
from app.core.permissions import WorkspaceCapability
from app.db.models.user import User
from app.db.session import get_db
from app.schemas.notification import (
    MarkReadResponse,
    NotificationListResponse,
    NotificationPreferencesResponse,
    NotificationPreferencesUpdateRequest,
    NotificationResponse,
    UnreadCountResponse,
)
from app.services.notification_service import NotificationService

router = APIRouter(tags=["Notifications"])


# ─── Workspace-Scoped Notification Endpoints ────────────────────────────────


@router.get(
    "/workspaces/{workspace_id}/notifications",
    response_model=NotificationListResponse,
    summary="List notifications for the active workspace",
)
def list_workspace_notifications(
    unread_only: bool = Query(False, description="Only return unread notifications"),
    notification_type: Optional[str] = Query(None, description="Optional type filter"),
    severity: Optional[str] = Query(None, description="Optional severity filter"),
    page: int = Query(1, ge=1, description="1-indexed page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page (max 100)"),
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.NOTIFICATION_VIEW)),
    db: Session = Depends(get_db),
):
    items, total, total_pages, unread_count = NotificationService.get_notifications(
        db=db,
        workspace_id=ctx.workspace.id,
        user_id=ctx.user.id,
        unread_only=unread_only,
        notification_type=notification_type,
        severity=severity,
        page=page,
        page_size=page_size,
    )
    return NotificationListResponse(
        items=[NotificationResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        unread_count=unread_count,
    )


@router.get(
    "/workspaces/{workspace_id}/notifications/unread-count",
    response_model=UnreadCountResponse,
    summary="Get unread notification count for workspace",
)
def get_workspace_unread_count(
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.NOTIFICATION_VIEW)),
    db: Session = Depends(get_db),
):
    count = NotificationService.get_unread_count(
        db=db,
        workspace_id=ctx.workspace.id,
        user_id=ctx.user.id,
    )
    return UnreadCountResponse(unread_count=count)


@router.post(
    "/workspaces/{workspace_id}/notifications/read-all",
    response_model=MarkReadResponse,
    dependencies=[Depends(validate_csrf)],
    summary="Mark all workspace notifications visible to current user as read",
)
def mark_all_workspace_notifications_read(
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.NOTIFICATION_VIEW)),
    db: Session = Depends(get_db),
):
    updated = NotificationService.mark_all_as_read(
        db=db,
        user_id=ctx.user.id,
        workspace_id=ctx.workspace.id,
    )
    return MarkReadResponse(updated_count=updated)


@router.patch(
    "/workspaces/{workspace_id}/notifications/{notification_id}/read",
    response_model=MarkReadResponse,
    dependencies=[Depends(validate_csrf)],
    summary="Mark a single workspace notification as read",
)
def mark_workspace_notification_read(
    notification_id: uuid.UUID,
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.NOTIFICATION_VIEW)),
    db: Session = Depends(get_db),
):
    notif = NotificationService.mark_as_read(
        db=db,
        notification_id=notification_id,
        user_id=ctx.user.id,
        workspace_id=ctx.workspace.id,
    )
    if notif is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found in this workspace.",
        )
    return MarkReadResponse(
        updated_count=1,
        notification=NotificationResponse.model_validate(notif),
    )


# ─── User-Scoped Notification & Preferences Endpoints ───────────────────────


@router.get(
    "/notifications/preferences",
    response_model=NotificationPreferencesResponse,
    summary="Get notification preferences for the current user",
)
def get_notification_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = NotificationService.get_or_create_preferences(db, current_user.id)
    return NotificationPreferencesResponse.model_validate(prefs)


@router.patch(
    "/notifications/preferences",
    response_model=NotificationPreferencesResponse,
    dependencies=[Depends(validate_csrf)],
    summary="Update notification preferences for the current user",
)
def update_notification_preferences(
    payload: NotificationPreferencesUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = NotificationService.update_preferences(
        db=db,
        user_id=current_user.id,
        updates=payload.model_dump(exclude_unset=True),
    )
    return NotificationPreferencesResponse.model_validate(prefs)


@router.get(
    "/notifications/unread-count",
    response_model=UnreadCountResponse,
    summary="Get unread notification count for user across memberships or selected workspace",
)
def get_user_unread_count(
    workspace_id: Optional[uuid.UUID] = Query(None, description="Optional workspace UUID filter"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if workspace_id is not None:
        member_ws = NotificationService.get_user_workspace_ids(db, current_user.id)
        if workspace_id not in member_ws:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: you are not an active member of this workspace.",
            )
    _, _, _, unread_count = NotificationService.get_user_notifications(
        db=db,
        user_id=current_user.id,
        workspace_id=workspace_id,
        page=1,
        page_size=1,
    )
    return UnreadCountResponse(unread_count=unread_count)


@router.post(
    "/notifications/read-all",
    response_model=MarkReadResponse,
    dependencies=[Depends(validate_csrf)],
    summary="Mark all accessible notifications for current user as read",
)
def mark_all_user_notifications_read(
    workspace_id: Optional[uuid.UUID] = Query(None, description="Optional workspace UUID filter"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if workspace_id is not None:
        member_ws = NotificationService.get_user_workspace_ids(db, current_user.id)
        if workspace_id not in member_ws:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: you are not an active member of this workspace.",
            )
    updated = NotificationService.mark_all_as_read(
        db=db,
        user_id=current_user.id,
        workspace_id=workspace_id,
    )
    return MarkReadResponse(updated_count=updated)


@router.get(
    "/notifications",
    response_model=NotificationListResponse,
    summary="List notifications across workspaces the user belongs to",
)
def list_user_notifications(
    workspace_id: Optional[uuid.UUID] = Query(None, description="Optional workspace UUID filter"),
    unread_only: bool = Query(False, description="Only return unread notifications"),
    notification_type: Optional[str] = Query(None, description="Optional type filter"),
    severity: Optional[str] = Query(None, description="Optional severity filter"),
    page: int = Query(1, ge=1, description="1-indexed page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page (max 100)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if workspace_id is not None:
        member_ws = NotificationService.get_user_workspace_ids(db, current_user.id)
        if workspace_id not in member_ws:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: you are not an active member of this workspace.",
            )

    items, total, total_pages, unread_count = NotificationService.get_user_notifications(
        db=db,
        user_id=current_user.id,
        workspace_id=workspace_id,
        unread_only=unread_only,
        notification_type=notification_type,
        severity=severity,
        page=page,
        page_size=page_size,
    )
    return NotificationListResponse(
        items=[NotificationResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        unread_count=unread_count,
    )


@router.patch(
    "/notifications/{notification_id}/read",
    response_model=MarkReadResponse,
    dependencies=[Depends(validate_csrf)],
    summary="Mark a notification as read for current user",
)
def mark_user_notification_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = NotificationService.mark_as_read(
        db=db,
        notification_id=notification_id,
        user_id=current_user.id,
    )
    if notif is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )
    return MarkReadResponse(
        updated_count=1,
        notification=NotificationResponse.model_validate(notif),
    )

