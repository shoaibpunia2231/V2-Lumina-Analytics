"""Phase 5: etl_pipelines and etl_pipeline_runs tables for ETL and Data Transformation Engine

Revision ID: 0005_etl_pipelines_and_runs
Revises: 0004_analysis_results
Create Date: 2026-10-22 21:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0005_etl_pipelines_and_runs"
down_revision: Union[str, None] = "0004_analysis_results"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "etl_pipelines",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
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
        sa.Column(
            "source_dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_dataset_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=True),
        sa.Column("destination_layer", sa.String(length=32), nullable=False, server_default="silver"),
        sa.Column("output_dataset_name", sa.String(length=255), nullable=True),
        sa.Column("steps", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_etl_pipelines_workspace_id", "etl_pipelines", ["workspace_id"])
    op.create_index("ix_etl_pipelines_source_dataset_id", "etl_pipelines", ["source_dataset_id"])
    op.create_index("ix_etl_pipelines_name", "etl_pipelines", ["name"])
    op.create_index("ix_etl_pipelines_status", "etl_pipelines", ["status"])
    op.create_index("ix_etl_pipelines_is_deleted", "etl_pipelines", ["is_deleted"])
    op.create_index(
        "ix_etl_pipelines_workspace_status",
        "etl_pipelines",
        ["workspace_id", "status", "is_deleted"],
    )
    op.create_index(
        "ix_etl_pipelines_workspace_source",
        "etl_pipelines",
        ["workspace_id", "source_dataset_id"],
    )

    op.create_table(
        "etl_pipeline_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "pipeline_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("etl_pipelines.id", ondelete="CASCADE"),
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
        sa.Column("status", sa.String(length=32), nullable=False, server_default="queued"),
        sa.Column("pipeline_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("source_dataset_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("steps_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("step_results", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("total_rows_in", sa.Integer(), nullable=True),
        sa.Column("total_rows_out", sa.Integer(), nullable=True),
        sa.Column("duration_seconds", sa.Float(), nullable=True),
        sa.Column("error_message", sa.String(length=1000), nullable=True),
        sa.Column(
            "output_dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "output_artifact_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("lakehouse_artifacts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("output_layer", sa.String(length=32), nullable=True),
        sa.Column("is_cancelled", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_etl_pipeline_runs_pipeline_id", "etl_pipeline_runs", ["pipeline_id"])
    op.create_index("ix_etl_pipeline_runs_workspace_id", "etl_pipeline_runs", ["workspace_id"])
    op.create_index("ix_etl_pipeline_runs_status", "etl_pipeline_runs", ["status"])
    op.create_index(
        "ix_etl_pipeline_runs_workspace_status",
        "etl_pipeline_runs",
        ["workspace_id", "status"],
    )
    op.create_index(
        "ix_etl_pipeline_runs_pipeline_created",
        "etl_pipeline_runs",
        ["pipeline_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_table("etl_pipeline_runs")
    op.drop_table("etl_pipelines")
