"""Phase 8: Anomaly Detection and Time-Series Forecasting models

Revision ID: 0008_anomaly_and_forecasting
Revises: 0007_ml_models_and_runs
Create Date: 2026-11-03 20:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0008_anomaly_and_forecasting"
down_revision: Union[str, None] = "0007_ml_models_and_runs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. anomaly_detection_runs table
    op.create_table(
        "anomaly_detection_runs",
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
        sa.Column("algorithm", sa.String(length=64), nullable=False),
        sa.Column("selected_features", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("timestamp_column", sa.String(length=255), nullable=True),
        sa.Column("configuration", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="queued"),
        sa.Column("progress", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("anomaly_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_observations", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("anomaly_percentage", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("artifact_storage_key", sa.String(length=512), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_anomaly_detection_runs_workspace_id", "anomaly_detection_runs", ["workspace_id"])
    op.create_index("ix_anomaly_detection_runs_dataset_id", "anomaly_detection_runs", ["dataset_id"])
    op.create_index("ix_anomaly_detection_runs_status", "anomaly_detection_runs", ["status"])
    op.create_index("ix_anomaly_detection_runs_algorithm", "anomaly_detection_runs", ["algorithm"])
    op.create_index("ix_anomaly_runs_workspace_status", "anomaly_detection_runs", ["workspace_id", "status"])
    op.create_index("ix_anomaly_runs_dataset", "anomaly_detection_runs", ["dataset_id", "created_at"])

    # 2. anomaly_result_records table
    op.create_table(
        "anomaly_result_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("anomaly_detection_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("record_index", sa.Integer(), nullable=False),
        sa.Column("record_identifier", sa.String(length=255), nullable=True),
        sa.Column("anomaly_label", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("anomaly_score", sa.Float(), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False, server_default="medium"),
        sa.Column("feature_contributions", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("record_values", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_anomaly_result_records_workspace_id", "anomaly_result_records", ["workspace_id"])
    op.create_index("ix_anomaly_result_records_run_id", "anomaly_result_records", ["run_id"])
    op.create_index("ix_anomaly_records_run_severity", "anomaly_result_records", ["run_id", "severity"])
    op.create_index("ix_anomaly_records_run_score", "anomaly_result_records", ["run_id", "anomaly_score"])

    # 3. forecast_runs table
    op.create_table(
        "forecast_runs",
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
        sa.Column("timestamp_column", sa.String(length=255), nullable=False),
        sa.Column("target_column", sa.String(length=255), nullable=False),
        sa.Column("explanatory_columns", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("algorithm", sa.String(length=64), nullable=False),
        sa.Column("frequency", sa.String(length=32), nullable=False, server_default="D"),
        sa.Column("forecast_horizon", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("configuration", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("evaluation_metrics", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("model_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="queued"),
        sa.Column("progress", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("artifact_storage_key", sa.String(length=512), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_forecast_runs_workspace_id", "forecast_runs", ["workspace_id"])
    op.create_index("ix_forecast_runs_dataset_id", "forecast_runs", ["dataset_id"])
    op.create_index("ix_forecast_runs_status", "forecast_runs", ["status"])
    op.create_index("ix_forecast_runs_algorithm", "forecast_runs", ["algorithm"])
    op.create_index("ix_forecast_runs_workspace_status", "forecast_runs", ["workspace_id", "status"])
    op.create_index("ix_forecast_runs_dataset", "forecast_runs", ["dataset_id", "created_at"])

    # 4. forecast_result_records table
    op.create_table(
        "forecast_result_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("forecast_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actual_value", sa.Float(), nullable=True),
        sa.Column("predicted_value", sa.Float(), nullable=False),
        sa.Column("lower_bound", sa.Float(), nullable=True),
        sa.Column("upper_bound", sa.Float(), nullable=True),
        sa.Column("point_type", sa.String(length=32), nullable=False, server_default="forecast"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_forecast_result_records_workspace_id", "forecast_result_records", ["workspace_id"])
    op.create_index("ix_forecast_result_records_run_id", "forecast_result_records", ["run_id"])
    op.create_index("ix_forecast_records_run_ts", "forecast_result_records", ["run_id", "timestamp"])


def downgrade() -> None:
    op.drop_table("forecast_result_records")
    op.drop_table("forecast_runs")
    op.drop_table("anomaly_result_records")
    op.drop_table("anomaly_detection_runs")

