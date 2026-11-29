"""Centralized notification and email delivery service for Lumina Analytics."""

import logging
import math
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc, func, or_, select, update
from sqlalchemy.orm import Session

from app.core.metrics import metrics_registry
from app.db.models.membership import Membership, MembershipRole, MembershipStatus
from app.db.models.notification import (
    Notification,
    NotificationSeverity,
    NotificationType,
    UserNotificationPreferences,
)
from app.db.models.user import User
from app.db.models.workspace import Workspace
from app.services.email import EmailMessage, get_email_provider, render_email_template

logger = logging.getLogger("app.services.notification")

_SECURITY_TYPES = {NotificationType.SECURITY_EVENT}
_BILLING_TYPES = {
    NotificationType.PAYMENT_FAILED,
    NotificationType.SUBSCRIPTION_CHANGED,
    NotificationType.SUBSCRIPTION_CANCELED,
    NotificationType.AI_QUOTA_WARNING,
    NotificationType.STORAGE_QUOTA_WARNING,
    NotificationType.STORAGE_QUOTA_EXCEEDED,
}
_JOB_TYPES = {
    NotificationType.DATASET_UPLOADED,
    NotificationType.DATASET_PROCESSING_COMPLETED,
    NotificationType.DATASET_PROCESSING_FAILED,
    NotificationType.ETL_COMPLETED,
    NotificationType.ETL_FAILED,
    NotificationType.MODEL_TRAINING_COMPLETED,
    NotificationType.MODEL_TRAINING_FAILED,
    NotificationType.FORECAST_COMPLETED,
}
_REPORT_TYPES = {
    NotificationType.REPORT_GENERATED,
    NotificationType.REPORT_FAILED,
}


class NotificationService:
    """Service layer managing workspace/user notifications and user alert preferences."""

    @staticmethod
    def get_or_create_preferences(db: Session, user_id: uuid.UUID) -> UserNotificationPreferences:
        """Fetch existing preferences for a user or initialize safe defaults."""
        prefs = db.scalar(
            select(UserNotificationPreferences).where(
                UserNotificationPreferences.user_id == user_id
            )
        )
        if prefs is None:
            prefs = UserNotificationPreferences(
                id=uuid.uuid4(),
                user_id=user_id,
                email_notifications=True,
                in_app_notifications=True,
                security_notifications=True,
                billing_notifications=True,
                job_notifications=True,
                report_notifications=True,
            )
            db.add(prefs)
            db.commit()
            db.refresh(prefs)
        return prefs

    @staticmethod
    def update_preferences(
        db: Session,
        user_id: uuid.UUID,
        updates: Dict[str, Any],
    ) -> UserNotificationPreferences:
        """Update mutable user notification preference flags while keeping security alerts enabled."""
        prefs = NotificationService.get_or_create_preferences(db, user_id)
        for field in (
            "email_notifications",
            "in_app_notifications",
            "billing_notifications",
            "job_notifications",
            "report_notifications",
        ):
            if field in updates and updates[field] is not None:
                setattr(prefs, field, bool(updates[field]))
        # Mandatory security alerts cannot be silenced by preference
        prefs.security_notifications = True
        prefs.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(prefs)
        return prefs

    @staticmethod
    def _is_category_enabled(prefs: UserNotificationPreferences, notification_type: str, channel: str) -> bool:
        """Check whether notification delivery is permitted for the given type and channel."""
        if notification_type in _SECURITY_TYPES:
            return True

        if channel == "in_app" and not prefs.in_app_notifications:
            return False
        if channel == "email" and not prefs.email_notifications:
            return False

        if notification_type in _BILLING_TYPES:
            return bool(prefs.billing_notifications)
        if notification_type in _JOB_TYPES:
            return bool(prefs.job_notifications)
        if notification_type in _REPORT_TYPES:
            return bool(prefs.report_notifications)
        return True

    @classmethod
    def create_notification(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
        notification_type: str,
        title: str,
        message: str,
        severity: str = NotificationSeverity.INFO,
        user_id: Optional[uuid.UUID] = None,
        link_url: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        send_email: bool = False,
        email_template: Optional[str] = None,
        email_context: Optional[Dict[str, Any]] = None,
        commit: bool = True,
    ) -> Optional[Notification]:
        """Create a workspace or user notification and optionally dispatch email."""
        ntype = str(notification_type)
        sev = str(severity)

        prefs: Optional[UserNotificationPreferences] = None
        if user_id is not None:
            prefs = cls.get_or_create_preferences(db, user_id)
            if not cls._is_category_enabled(prefs, ntype, "in_app"):
                if send_email:
                    cls._dispatch_user_email(
                        db=db,
                        user_id=user_id,
                        workspace_id=workspace_id,
                        notification_type=ntype,
                        title=title,
                        message=message,
                        severity=sev,
                        link_url=link_url,
                        email_template=email_template,
                        email_context=email_context,
                        prefs=prefs,
                    )
                return None

        notification = Notification(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            user_id=user_id,
            type=ntype[:60],
            title=title[:255],
            message=message,
            severity=sev[:20],
            link_url=link_url[:500] if link_url else None,
            is_read=False,
            metadata_json=metadata or {},
        )
        db.add(notification)
        if commit:
            db.commit()
            db.refresh(notification)
        else:
            db.flush()

        metrics_registry.inc("notifications_created_total", 1)

        if send_email:
            if user_id is not None:
                cls._dispatch_user_email(
                    db=db,
                    user_id=user_id,
                    workspace_id=workspace_id,
                    notification_type=ntype,
                    title=title,
                    message=message,
                    severity=sev,
                    link_url=link_url,
                    email_template=email_template,
                    email_context=email_context,
                    prefs=prefs,
                )
            else:
                cls._dispatch_workspace_owner_emails(
                    db=db,
                    workspace_id=workspace_id,
                    notification_type=ntype,
                    title=title,
                    message=message,
                    severity=sev,
                    link_url=link_url,
                    email_template=email_template,
                    email_context=email_context,
                )

        return notification

    @classmethod
    def notify_user(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        notification_type: str,
        title: str,
        message: str,
        severity: str = NotificationSeverity.INFO,
        link_url: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        send_email: bool = False,
        email_template: Optional[str] = None,
        email_context: Optional[Dict[str, Any]] = None,
    ) -> Optional[Notification]:
        """Convenience wrapper for targeted user notifications."""
        return cls.create_notification(
            db=db,
            workspace_id=workspace_id,
            user_id=user_id,
            notification_type=notification_type,
            title=title,
            message=message,
            severity=severity,
            link_url=link_url,
            metadata=metadata,
            send_email=send_email,
            email_template=email_template,
            email_context=email_context,
        )

    @classmethod
    def notify_workspace(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
        notification_type: str,
        title: str,
        message: str,
        severity: str = NotificationSeverity.INFO,
        link_url: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        send_email: bool = False,
        email_template: Optional[str] = None,
        email_context: Optional[Dict[str, Any]] = None,
    ) -> Optional[Notification]:
        """Create a workspace-scoped notification visible to members of that workspace."""
        return cls.create_notification(
            db=db,
            workspace_id=workspace_id,
            user_id=None,
            notification_type=notification_type,
            title=title,
            message=message,
            severity=severity,
            link_url=link_url,
            metadata=metadata,
            send_email=send_email,
            email_template=email_template,
            email_context=email_context,
        )

    @staticmethod
    def _send_email_safe(
        to_email: str,
        template_name: str,
        context: Dict[str, Any],
    ) -> None:
        """Render and transmit an email without throwing into calling business workflows."""
        try:
            subject, html_body, text_body = render_email_template(template_name, context)
            provider = get_email_provider()
            res = provider.send_email(
                EmailMessage(
                    to_email=to_email,
                    subject=subject,
                    html_body=html_body,
                    text_body=text_body,
                )
            )
            if res.success:
                metrics_registry.inc("emails_sent_total", 1)
            else:
                metrics_registry.inc("emails_failed_total", 1)
        except Exception as exc:
            metrics_registry.inc("emails_failed_total", 1)
            logger.warning("Non-blocking email dispatch skipped/failed: %s", type(exc).__name__)

    @classmethod
    def _dispatch_user_email(
        cls,
        db: Session,
        user_id: uuid.UUID,
        workspace_id: uuid.UUID,
        notification_type: str,
        title: str,
        message: str,
        severity: str,
        link_url: Optional[str],
        email_template: Optional[str],
        email_context: Optional[Dict[str, Any]],
        prefs: Optional[UserNotificationPreferences] = None,
    ) -> None:
        user = db.scalar(select(User).where(User.id == user_id, User.account_status == "active"))
        if not user or not user.email:
            return
        user_prefs = prefs or cls.get_or_create_preferences(db, user_id)
        if not cls._is_category_enabled(user_prefs, notification_type, "email"):
            return

        workspace = db.scalar(select(Workspace).where(Workspace.id == workspace_id))
        ctx = {
            "title": title,
            "message": message,
            "severity": severity,
            "action_url": link_url,
            "workspace_name": workspace.name if workspace else "Workspace",
            "full_name": user.full_name or user.email,
            **(email_context or {}),
        }
        cls._send_email_safe(user.email, email_template or "base", ctx)

    @classmethod
    def _dispatch_workspace_owner_emails(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
        notification_type: str,
        title: str,
        message: str,
        severity: str,
        link_url: Optional[str],
        email_template: Optional[str],
        email_context: Optional[Dict[str, Any]],
    ) -> None:
        workspace = db.scalar(select(Workspace).where(Workspace.id == workspace_id))
        members = db.scalars(
            select(Membership).where(
                Membership.workspace_id == workspace_id,
                Membership.status == MembershipStatus.ACTIVE,
                Membership.role.in_([MembershipRole.OWNER, MembershipRole.ADMIN]),
            )
        ).all()
        for member in members:
            cls._dispatch_user_email(
                db=db,
                user_id=member.user_id,
                workspace_id=workspace_id,
                notification_type=notification_type,
                title=title,
                message=message,
                severity=severity,
                link_url=link_url,
                email_template=email_template,
                email_context={
                    "workspace_name": workspace.name if workspace else "Workspace",
                    **(email_context or {}),
                },
            )

    @staticmethod
    def get_notifications(
        db: Session,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        unread_only: bool = False,
        notification_type: Optional[str] = None,
        severity: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[Notification], int, int, int]:
        """Return paginated notifications visible to `user_id` within `workspace_id`."""
        base_filter = [
            Notification.workspace_id == workspace_id,
            or_(Notification.user_id == user_id, Notification.user_id.is_(None)),
        ]

        unread_count = (
            db.scalar(
                select(func.count(Notification.id)).where(
                    *base_filter,
                    Notification.is_read.is_(False),
                )
            )
            or 0
        )

        filters = list(base_filter)
        if unread_only:
            filters.append(Notification.is_read.is_(False))
        if notification_type:
            filters.append(Notification.type == notification_type.strip())
        if severity:
            filters.append(Notification.severity == severity.strip().lower())

        query = select(Notification).where(*filters)
        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        total_pages = max(1, math.ceil(total / page_size)) if page_size > 0 else 1
        offset = max(0, (page - 1) * page_size)

        items = list(
            db.scalars(
                query.order_by(desc(Notification.created_at))
                .offset(offset)
                .limit(page_size)
            ).all()
        )
        return items, total, total_pages, unread_count

    @staticmethod
    def get_user_workspace_ids(db: Session, user_id: uuid.UUID) -> List[uuid.UUID]:
        """Return active workspace UUIDs where the user holds membership."""
        return list(
            db.scalars(
                select(Membership.workspace_id).where(
                    Membership.user_id == user_id,
                    Membership.status == MembershipStatus.ACTIVE,
                )
            ).all()
        )

    @classmethod
    def get_user_notifications(
        cls,
        db: Session,
        user_id: uuid.UUID,
        workspace_id: Optional[uuid.UUID] = None,
        unread_only: bool = False,
        notification_type: Optional[str] = None,
        severity: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[Notification], int, int, int]:
        """Return notifications across active user memberships (or a verified workspace)."""
        member_ws_ids = cls.get_user_workspace_ids(db, user_id)
        if not member_ws_ids:
            return [], 0, 1, 0

        if workspace_id is not None:
            if workspace_id not in member_ws_ids:
                return [], 0, 1, 0
            ws_filter = Notification.workspace_id == workspace_id
        else:
            ws_filter = Notification.workspace_id.in_(member_ws_ids)

        base_filter = [
            ws_filter,
            or_(Notification.user_id == user_id, Notification.user_id.is_(None)),
        ]
        unread_count = (
            db.scalar(
                select(func.count(Notification.id)).where(
                    *base_filter,
                    Notification.is_read.is_(False),
                )
            )
            or 0
        )

        filters = list(base_filter)
        if unread_only:
            filters.append(Notification.is_read.is_(False))
        if notification_type:
            filters.append(Notification.type == notification_type.strip())
        if severity:
            filters.append(Notification.severity == severity.strip().lower())

        query = select(Notification).where(*filters)
        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        total_pages = max(1, math.ceil(total / page_size)) if page_size > 0 else 1
        offset = max(0, (page - 1) * page_size)

        items = list(
            db.scalars(
                query.order_by(desc(Notification.created_at))
                .offset(offset)
                .limit(page_size)
            ).all()
        )
        return items, total, total_pages, unread_count

    @staticmethod
    def get_unread_count(
        db: Session,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> int:
        """Count unread notifications in a workspace visible to the current user."""
        return (
            db.scalar(
                select(func.count(Notification.id)).where(
                    Notification.workspace_id == workspace_id,
                    or_(Notification.user_id == user_id, Notification.user_id.is_(None)),
                    Notification.is_read.is_(False),
                )
            )
            or 0
        )

    @staticmethod
    def mark_as_read(
        db: Session,
        notification_id: uuid.UUID,
        user_id: uuid.UUID,
        workspace_id: Optional[uuid.UUID] = None,
    ) -> Optional[Notification]:
        """Mark a single notification as read if user owns or shares membership visibility."""
        member_ws_ids = NotificationService.get_user_workspace_ids(db, user_id)
        if not member_ws_ids:
            return None

        conditions = [
            Notification.id == notification_id,
            or_(Notification.user_id == user_id, Notification.user_id.is_(None)),
        ]
        if workspace_id is not None:
            if workspace_id not in member_ws_ids:
                return None
            conditions.append(Notification.workspace_id == workspace_id)
        else:
            conditions.append(Notification.workspace_id.in_(member_ws_ids))

        notification = db.scalar(select(Notification).where(*conditions))
        if notification is None:
            return None

        if not notification.is_read:
            now = datetime.now(timezone.utc)
            notification.is_read = True
            notification.read_at = now
            notification.updated_at = now
            db.commit()
            db.refresh(notification)
        return notification

    @staticmethod
    def mark_all_as_read(
        db: Session,
        user_id: uuid.UUID,
        workspace_id: Optional[uuid.UUID] = None,
    ) -> int:
        """Mark all visible unread notifications as read and return the updated row count."""
        member_ws_ids = NotificationService.get_user_workspace_ids(db, user_id)
        if not member_ws_ids:
            return 0

        if workspace_id is not None:
            if workspace_id not in member_ws_ids:
                return 0
            ws_condition = Notification.workspace_id == workspace_id
        else:
            ws_condition = Notification.workspace_id.in_(member_ws_ids)

        now = datetime.now(timezone.utc)
        stmt = (
            update(Notification)
            .where(
                ws_condition,
                or_(Notification.user_id == user_id, Notification.user_id.is_(None)),
                Notification.is_read.is_(False),
            )
            .values(is_read=True, read_at=now, updated_at=now)
        )
        result = db.execute(stmt)
        db.commit()
        return int(result.rowcount or 0)
