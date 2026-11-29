"""Phase 12: Notifications, Preferences, and Operational Hardening Indexes

Revision ID: 0012_notifications_and_hardening
Revises: 0011_billing_subscriptions
Create Date: 2026-11-12 21:33:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0012_notifications_and_hardening"
down_revision: Union[str, None] = "0011_billing_subscriptions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _ensure_index(inspector, table_name: str, index_name: str, columns: list, unique: bool = False) -> None:
    existing = {idx["name"] for idx in inspector.get_indexes(table_name)}
    if index_name not in existing:
        op.create_index(index_name, table_name, columns, unique=unique)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing_tables = set(inspector.get_table_names())

    # 1. notifications table
    if "notifications" not in existing_tables:
        op.create_table(
            "notifications",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "workspace_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=True,
            ),
            sa.Column("type", sa.String(60), nullable=False),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("severity", sa.String(20), nullable=False, server_default="info"),
            sa.Column("link_url", sa.String(500), nullable=True),
            sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "metadata_json",
                postgresql.JSONB(astext_type=sa.Text()),
                nullable=False,
                server_default=sa.text("'{}'::jsonb"),
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )
        inspector = inspect(bind)

    _ensure_index(inspector, "notifications", "ix_notifications_workspace_id", ["workspace_id"])
    _ensure_index(inspector, "notifications", "ix_notifications_user_id", ["user_id"])
    _ensure_index(inspector, "notifications", "ix_notifications_type", ["type"])
    _ensure_index(inspector, "notifications", "ix_notifications_is_read", ["is_read"])
    _ensure_index(inspector, "notifications", "ix_notifications_created_at", ["created_at"])
    _ensure_index(inspector, "notifications", "ix_notifications_ws_created", ["workspace_id", "created_at"])
    _ensure_index(
        inspector,
        "notifications",
        "ix_notifications_ws_user_read",
        ["workspace_id", "user_id", "is_read", "created_at"],
    )

    # 2. user_notification_preferences table
    if "user_notification_preferences" not in existing_tables:
        op.create_table(
            "user_notification_preferences",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("email_notifications", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("in_app_notifications", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("security_notifications", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("billing_notifications", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("job_notifications", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("report_notifications", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )
        inspector = inspect(bind)

    _ensure_index(
        inspector,
        "user_notification_preferences",
        "ix_user_notification_preferences_user_id",
        ["user_id"],
        unique=True,
    )

    # 3. Phase 12 query-pattern performance indexes on existing tables (if missing)
    if "sessions" in existing_tables:
        _ensure_index(inspector, "sessions", "ix_sessions_expires_at", ["expires_at"])
    if "audit_events" in existing_tables:
        _ensure_index(inspector, "audit_events", "ix_audit_events_ws_created", ["workspace_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_audit_events_ws_created", table_name="audit_events", if_exists=True)
    op.drop_index("ix_sessions_expires_at", table_name="sessions", if_exists=True)
    op.drop_table("user_notification_preferences")
    op.drop_table("notifications")

