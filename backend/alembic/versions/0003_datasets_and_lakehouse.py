"""datasets and medallion lakehouse artifacts schema

Revision ID: 0003_datasets_lakehouse
Revises: 0002_multi_tenancy
Create Date: 2026-10-19 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0003_datasets_lakehouse"
down_revision: Union[str, None] = "0002_multi_tenancy"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create datasets table
    op.create_table(
        "datasets",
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
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("file_format", sa.String(length=32), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=True),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("checksum_sha256", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("error_message", sa.String(length=1000), nullable=True),
        sa.Column("row_count", sa.Integer(), nullable=True),
        sa.Column("column_count", sa.Integer(), nullable=True),
        sa.Column("schema_metadata", sa.JSON(), nullable=True),
        sa.Column("preview_data", sa.JSON(), nullable=True),
        sa.Column("data_quality_summary", sa.JSON(), nullable=True),
        sa.Column("active_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_index("ix_datasets_workspace_id", "datasets", ["workspace_id"])
    op.create_index("ix_datasets_created_by_id", "datasets", ["created_by_id"])
    op.create_index("ix_datasets_display_name", "datasets", ["display_name"])
    op.create_index("ix_datasets_file_format", "datasets", ["file_format"])
    op.create_index("ix_datasets_checksum_sha256", "datasets", ["checksum_sha256"])
    op.create_index("ix_datasets_status", "datasets", ["status"])
    op.create_index("ix_datasets_is_deleted", "datasets", ["is_deleted"])
    op.create_index("ix_datasets_workspace_status", "datasets", ["workspace_id", "status", "is_deleted"])
    op.create_index("ix_datasets_workspace_created", "datasets", ["workspace_id", "created_at"])

    # 2. Create lakehouse_artifacts table
    op.create_table(
        "lakehouse_artifacts",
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
        sa.Column("layer", sa.String(length=32), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("format", sa.String(length=32), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("row_count", sa.Integer(), nullable=True),
        sa.Column("column_count", sa.Integer(), nullable=True),
        sa.Column("schema_metadata", sa.JSON(), nullable=True),
        sa.Column("transformation_summary", sa.JSON(), nullable=True),
        sa.Column(
            "lineage_parent_artifact_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("lakehouse_artifacts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_index("ix_lakehouse_artifacts_dataset_id", "lakehouse_artifacts", ["dataset_id"])
    op.create_index("ix_lakehouse_artifacts_workspace_id", "lakehouse_artifacts", ["workspace_id"])
    op.create_index("ix_lakehouse_artifacts_layer", "lakehouse_artifacts", ["layer"])
    op.create_index(
        "ix_lakehouse_artifacts_lineage_parent",
        "lakehouse_artifacts",
        ["lineage_parent_artifact_id"],
    )
    op.create_index(
        "ix_lakehouse_artifacts_workspace_layer",
        "lakehouse_artifacts",
        ["workspace_id", "layer"],
    )
    op.create_index(
        "ix_lakehouse_artifacts_dataset_layer",
        "lakehouse_artifacts",
        ["dataset_id", "layer"],
    )


def downgrade() -> None:
    op.drop_table("lakehouse_artifacts")
    op.drop_table("datasets")
