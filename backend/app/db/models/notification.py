"""
Phase 12: Centralized Notification & User Preference Models.
"""
import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class NotificationSeverity:
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"

    ALL = {INFO, SUCCESS, WARNING, ERROR}


class NotificationType:
    DATASET_UPLOADED = "dataset_uploaded"
    DATASET_PROCESSING_COMPLETED = "dataset_processing_completed"
    DATASET_PROCESSING_FAILED = "dataset_processing_failed"
    ETL_COMPLETED = "etl_completed"
    ETL_FAILED = "etl_failed"
    MODEL_TRAINING_COMPLETED = "model_training_completed"
    MODEL_TRAINING_FAILED = "model_training_failed"
    FORECAST_COMPLETED = "forecast_completed"
    REPORT_GENERATED = "report_generated"
    REPORT_FAILED = "report_failed"
    AI_QUOTA_WARNING = "ai_quota_warning"
    STORAGE_QUOTA_WARNING = "storage_quota_warning"
    STORAGE_QUOTA_EXCEEDED = "storage_quota_exceeded"
    SUBSCRIPTION_CHANGED = "subscription_changed"
    PAYMENT_FAILED = "payment_failed"
    SUBSCRIPTION_CANCELED = "subscription_canceled"
    SECURITY_EVENT = "security_event"

    ALL = {
        DATASET_UPLOADED,
        DATASET_PROCESSING_COMPLETED,
        DATASET_PROCESSING_FAILED,
        ETL_COMPLETED,
        ETL_FAILED,
        MODEL_TRAINING_COMPLETED,
        MODEL_TRAINING_FAILED,
        FORECAST_COMPLETED,
        REPORT_GENERATED,
        REPORT_FAILED,
        AI_QUOTA_WARNING,
        STORAGE_QUOTA_WARNING,
        STORAGE_QUOTA_EXCEEDED,
        SUBSCRIPTION_CHANGED,
        PAYMENT_FAILED,
        SUBSCRIPTION_CANCELED,
        SECURITY_EVENT,
    }


class Notification(Base, TimestampMixin):
    """
    Tenant-aware application notification persisted in PostgreSQL.
    If user_id is None, notification targets workspace members (filtered per workspace membership).
    """

    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(
        String(20), nullable=False, default=NotificationSeverity.INFO
    )
    link_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_read: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, index=True
    )
    read_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )

    __table_args__ = (
        Index("ix_notifications_created_at", "created_at"),
        Index("ix_notifications_ws_created", "workspace_id", "created_at"),
        Index(
            "ix_notifications_ws_user_read",
            "workspace_id",
            "user_id",
            "is_read",
            "created_at",
        ),
    )


class UserNotificationPreferences(Base, TimestampMixin):
    """
    Per-user notification delivery and category preferences.
    Security-critical notifications remain enforced regardless of opt-out attempts.
    """

    __tablename__ = "user_notification_preferences"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    email_notifications: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    in_app_notifications: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    security_notifications: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    billing_notifications: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    job_notifications: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    report_notifications: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )

