import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import select, func, desc
from sqlalchemy.orm import Session
from app.db.models.audit_event import AuditEvent
from app.db.models.user import User

# Sensitive key names that must NEVER be persisted in audit logs
SENSITIVE_KEYS = {
    "password",
    "hashed_password",
    "token",
    "token_hash",
    "raw_token",
    "secret",
    "session",
    "cookie",
    "authorization",
    "api_key",
    "csrf",
    "secret_key",
}


def sanitize_metadata(data: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Recursively removes sensitive keys from audit event metadata."""
    if not data or not isinstance(data, dict):
        return data

    sanitized = {}
    for key, val in data.items():
        if any(sensitive in key.lower() for sensitive in SENSITIVE_KEYS):
            continue
        if isinstance(val, dict):
            sanitized[key] = sanitize_metadata(val)
        elif isinstance(val, (list, tuple)):
            sanitized[key] = [
                sanitize_metadata(item) if isinstance(item, dict) else item
                for item in val
            ]
        else:
            sanitized[key] = val
    return sanitized


def log_audit_event(
    db: Session,
    action: str,
    resource_type: str,
    workspace_id: Optional[uuid.UUID] = None,
    actor_id: Optional[uuid.UUID] = None,
    resource_id: Optional[str] = None,
    correlation_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> AuditEvent:
    """
    Persists an immutable audit log entry in PostgreSQL within the active transaction.
    Guarantees secrets and sensitive payloads are redacted.
    """
    clean_metadata = sanitize_metadata(metadata)

    event = AuditEvent(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id else None,
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent[:512] if user_agent else None,
        event_metadata=clean_metadata,
    )
    db.add(event)
    db.flush()
    return event


def query_workspace_audit_logs(
    db: Session,
    workspace_id: uuid.UUID,
    action: Optional[str] = None,
    resource_type: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    page: int = 1,
    page_size: int = 50,
) -> Tuple[List[Dict[str, Any]], int]:
    """
    Queries audit events for a specific workspace with pagination and filtering.
    Enforces tenant isolation by always scoping to workspace_id.
    """
    stmt = select(AuditEvent, User.email).outerjoin(User, AuditEvent.actor_id == User.id).where(
        AuditEvent.workspace_id == workspace_id
    )

    count_stmt = select(func.count(AuditEvent.id)).where(AuditEvent.workspace_id == workspace_id)

    if action:
        stmt = stmt.where(AuditEvent.action == action)
        count_stmt = count_stmt.where(AuditEvent.action == action)

    if resource_type:
        stmt = stmt.where(AuditEvent.resource_type == resource_type)
        count_stmt = count_stmt.where(AuditEvent.resource_type == resource_type)

    if start_date:
        stmt = stmt.where(AuditEvent.created_at >= start_date)
        count_stmt = count_stmt.where(AuditEvent.created_at >= start_date)

    if end_date:
        stmt = stmt.where(AuditEvent.created_at <= end_date)
        count_stmt = count_stmt.where(AuditEvent.created_at <= end_date)

    total = db.execute(count_stmt).scalar() or 0

    offset = (page - 1) * page_size
    stmt = stmt.order_by(desc(AuditEvent.created_at)).offset(offset).limit(page_size)

    results = db.execute(stmt).all()

    items = []
    for event, actor_email in results:
        items.append({
            "id": event.id,
            "workspace_id": event.workspace_id,
            "actor_id": event.actor_id,
            "actor_email": actor_email,
            "action": event.action,
            "resource_type": event.resource_type,
            "resource_id": event.resource_id,
            "correlation_id": event.correlation_id,
            "ip_address": event.ip_address,
            "user_agent": event.user_agent,
            "event_metadata": event.event_metadata,
            "created_at": event.created_at,
        })

    return items, total
