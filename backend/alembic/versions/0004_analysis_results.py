"""Phase 4: analysis_results table for profiling, quality, and EDA

Revision ID: 0004_analysis_results
Revises: 0003_datasets_lakehouse
Create Date: 2026-10-21 20:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0004_analysis_results"
down_revision: Union[str, None] = "0003_datasets_lakehouse"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "analysis_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_by_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("analysis_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("dataset_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("config", postgresql.JSONB(), nullable=True),
        sa.Column("result", postgresql.JSONB(), nullable=True),
        sa.Column("warnings", postgresql.JSONB(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("is_sampled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sample_size", sa.Integer(), nullable=True),
        sa.Column("duration_seconds", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    # Core lookup indexes
    op.create_index("ix_analysis_results_dataset_id", "analysis_results", ["dataset_id"])
    op.create_index("ix_analysis_results_workspace_id", "analysis_results", ["workspace_id"])
    op.create_index("ix_analysis_results_analysis_type", "analysis_results", ["analysis_type"])
    op.create_index("ix_analysis_results_status", "analysis_results", ["status"])

    # Composite indexes for common query patterns
    op.create_index(
        "ix_analysis_results_dataset_type",
        "analysis_results",
        ["dataset_id", "analysis_type"],
    )
    op.create_index(
        "ix_analysis_results_workspace_type",
        "analysis_results",
        ["workspace_id", "analysis_type"],
    )
    op.create_index(
        "ix_analysis_results_dataset_type_status",
        "analysis_results",
        ["dataset_id", "analysis_type", "status"],
    )


def downgrade() -> None:
    op.drop_table("analysis_results")
