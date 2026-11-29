"""Phase 7: AutoML and Model Evaluation models

Revision ID: 0007_ml_models_and_runs
Revises: 0006_statistical_analysis
Create Date: 2026-10-29 20:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0007_ml_models_and_runs"
down_revision: Union[str, None] = "0006_statistical_analysis"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. ml_training_runs table
    op.create_table(
        "ml_training_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("dataset_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "created_by_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("task_type", sa.String(length=32), nullable=False),
        sa.Column("target_column", sa.String(length=255), nullable=False),
        sa.Column("feature_configuration", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("split_configuration", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("evaluation_configuration", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="queued"),
        sa.Column("progress", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_ml_training_runs_workspace_id", "ml_training_runs", ["workspace_id"])
    op.create_index("ix_ml_training_runs_dataset_id", "ml_training_runs", ["dataset_id"])
    op.create_index("ix_ml_training_runs_status", "ml_training_runs", ["status"])
    op.create_index("ix_ml_training_runs_task_type", "ml_training_runs", ["task_type"])
    op.create_index("ix_ml_training_runs_workspace_status", "ml_training_runs", ["workspace_id", "status"])
    op.create_index("ix_ml_training_runs_dataset", "ml_training_runs", ["dataset_id", "created_at"])

    # 2. trained_models table
    op.create_table(
        "trained_models",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "training_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("ml_training_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("model_name", sa.String(length=255), nullable=False),
        sa.Column("algorithm", sa.String(length=64), nullable=False),
        sa.Column("task_type", sa.String(length=32), nullable=False),
        sa.Column("target_column", sa.String(length=255), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_recommended", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("artifact_storage_key", sa.String(length=512), nullable=False),
        sa.Column("artifact_size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("artifact_checksum_sha256", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("preprocessing_configuration", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("selected_parameters", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("validation_metrics", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("test_metrics", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("feature_importance", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("training_duration_seconds", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="ready"),
        sa.Column(
            "created_by_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_trained_models_workspace_id", "trained_models", ["workspace_id"])
    op.create_index("ix_trained_models_training_run_id", "trained_models", ["training_run_id"])
    op.create_index("ix_trained_models_dataset_id", "trained_models", ["dataset_id"])
    op.create_index("ix_trained_models_model_name", "trained_models", ["model_name"])
    op.create_index("ix_trained_models_algorithm", "trained_models", ["algorithm"])
    op.create_index("ix_trained_models_task_type", "trained_models", ["task_type"])
    op.create_index("ix_trained_models_is_recommended", "trained_models", ["is_recommended"])
    op.create_index("ix_trained_models_status", "trained_models", ["status"])
    op.create_index("ix_trained_models_workspace_recommended", "trained_models", ["workspace_id", "is_recommended"])
    op.create_index("ix_trained_models_task_algo", "trained_models", ["task_type", "algorithm"])

    # 3. model_evaluations table
    op.create_table(
        "model_evaluations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "model_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("trained_models.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("evaluation_type", sa.String(length=32), nullable=False, server_default="holdout_test"),
        sa.Column("metrics", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("diagnostic_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column(
            "created_by_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_model_evaluations_workspace_id", "model_evaluations", ["workspace_id"])
    op.create_index("ix_model_evaluations_model_id", "model_evaluations", ["model_id"])
    op.create_index("ix_model_evaluations_dataset_id", "model_evaluations", ["dataset_id"])
    op.create_index("ix_model_evaluations_evaluation_type", "model_evaluations", ["evaluation_type"])


def downgrade() -> None:
    op.drop_table("model_evaluations")
    op.drop_table("trained_models")
    op.drop_table("ml_training_runs")
