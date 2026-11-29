"""Pydantic schemas for notifications and user notification preferences."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class NotificationResponse(BaseModel):
    """Serialized notification record returned by REST endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    type: str
    title: str
    message: str
    severity: str
    link_url: Optional[str] = None
    is_read: bool
    read_at: Optional[datetime] = None
    metadata_json: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class NotificationListResponse(BaseModel):
    """Paginated notification collection with unread count."""

    items: List[NotificationResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
    unread_count: int


class UnreadCountResponse(BaseModel):
    """Unread notification badge count."""

    unread_count: int


class MarkReadResponse(BaseModel):
    """Outcome of marking a single notification or all notifications as read."""

    updated_count: int
    notification: Optional[NotificationResponse] = None


class NotificationPreferencesResponse(BaseModel):
    """User notification channel and category preferences."""

    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    email_notifications: bool
    in_app_notifications: bool
    security_notifications: bool
    billing_notifications: bool
    job_notifications: bool
    report_notifications: bool
    updated_at: datetime


class NotificationPreferencesUpdateRequest(BaseModel):
    """Partial update request for user notification preferences."""

    email_notifications: Optional[bool] = None
    in_app_notifications: Optional[bool] = None
    billing_notifications: Optional[bool] = None
    job_notifications: Optional[bool] = None
    report_notifications: Optional[bool] = None
    # Note: security_notifications is mandatory and always forced True in the service layer.
    security_notifications: Optional[bool] = None

