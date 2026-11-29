import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, TYPE_CHECKING
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.user import User
    from app.db.models.workspace import Workspace
    from app.db.models.dataset import Dataset
    from app.db.models.lakehouse import LakehouseArtifact


class PipelineStatus:
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"

    ALL_STATUSES = {DRAFT, ACTIVE, ARCHIVED}


class PipelineRunStatus:
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

    ALL_STATUSES = {QUEUED, RUNNING, COMPLETED, FAILED, CANCELLED}


class EtlPipeline(Base, TimestampMixin):
    __tablename__ = "etl_pipelines"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source_dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_dataset_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    destination_layer: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="silver",
    )  # "silver" or "gold"
    output_dataset_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    steps: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=PipelineStatus.ACTIVE,
        index=True,
    )
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    workspace: Mapped["Workspace"] = relationship("Workspace")
    created_by: Mapped[Optional["User"]] = relationship("User")
    source_dataset: Mapped["Dataset"] = relationship("Dataset", foreign_keys=[source_dataset_id])
    runs: Mapped[List["EtlPipelineRun"]] = relationship(
        "EtlPipelineRun",
        back_populates="pipeline",
        cascade="all, delete-orphan",
        order_by="EtlPipelineRun.created_at.desc()",
    )

    __table_args__ = (
        Index("ix_etl_pipelines_workspace_status", "workspace_id", "status", "is_deleted"),
        Index("ix_etl_pipelines_workspace_source", "workspace_id", "source_dataset_id"),
    )

    def __repr__(self) -> str:
        return f"<EtlPipeline id={self.id} workspace_id={self.workspace_id} name={self.name} version={self.version}>"


class EtlPipelineRun(Base, TimestampMixin):
    __tablename__ = "etl_pipeline_runs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    pipeline_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("etl_pipelines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=PipelineRunStatus.QUEUED,
        index=True,
    )
    pipeline_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    source_dataset_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    steps_snapshot: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    step_results: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    total_rows_in: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_rows_out: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    output_dataset_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    output_artifact_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lakehouse_artifacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    output_layer: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    is_cancelled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    pipeline: Mapped["EtlPipeline"] = relationship("EtlPipeline", back_populates="runs")
    workspace: Mapped["Workspace"] = relationship("Workspace")
    created_by: Mapped[Optional["User"]] = relationship("User")
    output_dataset: Mapped[Optional["Dataset"]] = relationship("Dataset", foreign_keys=[output_dataset_id])
    output_artifact: Mapped[Optional["LakehouseArtifact"]] = relationship("LakehouseArtifact", foreign_keys=[output_artifact_id])

    __table_args__ = (
        Index("ix_etl_pipeline_runs_workspace_status", "workspace_id", "status"),
        Index("ix_etl_pipeline_runs_pipeline_created", "pipeline_id", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<EtlPipelineRun id={self.id} pipeline_id={self.pipeline_id} status={self.status}>"
