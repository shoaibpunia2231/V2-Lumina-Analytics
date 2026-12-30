"""Password reset tokens, analytics workflow executions, and workflow summaries

Additive only: new tables plus two nullable columns on ai_executive_summaries.

Revision ID: 0013_password_reset_and_workflow
Revises: 0012_notifications_and_hardening
Create Date: 2026-12-30 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql

revision: str = "0013_password_reset_and_workflow"
down_revision: Union[str, None] = "0012_notifications_and_hardening"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUID = postgresql.UUID(as_uuid=True)
JSONB = postgresql.JSONB(astext_type=sa.Text())


def _fk(name: str, target: str, ondelete: str = "CASCADE", nullable: bool = False) -> sa.Column:
    return sa.Column(name, UUID, sa.ForeignKey(target, ondelete=ondelete), nullable=nullable)


def _timestamps() -> list:
    return [
        sa.Column(col, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
        for col in ("created_at", "updated_at")
    ]


def upgrade() -> None:
    inspector = inspect(op.get_bind())
    tables = set(inspector.get_table_names())

    if "password_reset_tokens" not in tables:
        op.create_table(
            "password_reset_tokens",
            sa.Column("id", UUID, primary_key=True),
            _fk("user_id", "users.id"),
            sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("ip_address", sa.String(45), nullable=True),
            *_timestamps(),
        )
        op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"])

    if "workflow_executions" not in tables:
        op.create_table(
            "workflow_executions",
            sa.Column("id", UUID, primary_key=True),
            _fk("workspace_id", "workspaces.id"),
            _fk("dataset_id", "datasets.id"),
            _fk("created_by", "users.id", "SET NULL", nullable=True),
            sa.Column("dataset_version", sa.Integer(), nullable=False),
            sa.Column("dataset_fingerprint", sa.String(64), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
            sa.Column("config", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            *_timestamps(),
        )
        op.create_index("ix_workflow_executions_workspace_id", "workflow_executions", ["workspace_id"])
        op.create_index("ix_workflow_executions_status", "workflow_executions", ["status"])
        op.create_index("ix_workflow_executions_dataset_created", "workflow_executions", ["dataset_id", "created_at"])

    if "workflow_phase_executions" not in tables:
        op.create_table(
            "workflow_phase_executions",
            sa.Column("id", UUID, primary_key=True),
            _fk("execution_id", "workflow_executions.id"),
            _fk("workspace_id", "workspaces.id"),
            _fk("dataset_id", "datasets.id"),
            _fk("user_id", "users.id", "SET NULL", nullable=True),
            sa.Column("phase", sa.String(40), nullable=False),
            sa.Column("position", sa.Integer(), nullable=False),
            sa.Column("required", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("status", sa.String(20), nullable=False, server_default="not_started"),
            sa.Column("attempt", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("validation_results", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("skip_reason", sa.Text(), nullable=True),
            sa.Column("output_refs", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
            *_timestamps(),
            sa.UniqueConstraint("execution_id", "phase", name="uq_workflow_phase_execution_phase"),
        )
        op.create_index("ix_workflow_phase_executions_execution_id", "workflow_phase_executions", ["execution_id"])
        op.create_index("ix_workflow_phase_executions_workspace_id", "workflow_phase_executions", ["workspace_id"])

    if "ai_executive_summaries" in tables:
        columns = {c["name"] for c in inspector.get_columns("ai_executive_summaries")}
        if "execution_id" not in columns:
            op.add_column("ai_executive_summaries", sa.Column("execution_id", UUID, nullable=True))
            op.create_foreign_key(
                "fk_ai_executive_summaries_execution_id",
                "ai_executive_summaries",
                "workflow_executions",
                ["execution_id"],
                ["id"],
                ondelete="CASCADE",
            )
            op.create_unique_constraint(
                "uq_ai_executive_summaries_execution_id", "ai_executive_summaries", ["execution_id"]
            )
        if "payload" not in columns:
            op.add_column("ai_executive_summaries", sa.Column("payload", JSONB, nullable=True))


def downgrade() -> None:
    op.drop_column("ai_executive_summaries", "payload")
    op.drop_constraint("uq_ai_executive_summaries_execution_id", "ai_executive_summaries", type_="unique")
    op.drop_constraint("fk_ai_executive_summaries_execution_id", "ai_executive_summaries", type_="foreignkey")
    op.drop_column("ai_executive_summaries", "execution_id")
    op.drop_table("workflow_phase_executions")
    op.drop_table("workflow_executions")
    op.drop_table("password_reset_tokens")
