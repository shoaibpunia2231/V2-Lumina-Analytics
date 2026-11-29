"""
Phase 8: Anomaly Detection Data Models

Tracks anomaly detection runs, configured algorithms, Lakehouse artifact pointers,
summary metrics, and flagged outlier records.
"""
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, TYPE_CHECKING
from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.user import User
    from app.db.models.workspace import Workspace
    from app.db.models.dataset import Dataset


class AnomalyAlgorithm:
    Z_SCORE = "z_score"
    MODIFIED_Z_SCORE = "modified_z_score"
    IQR = "iqr"
    ROLLING_STATISTICS = "rolling_statistics"
    ISOLATION_FOREST = "isolation_forest"
    LOCAL_OUTLIER_FACTOR = "local_outlier_factor"
    ONE_CLASS_SVM = "one_class_svm"
    DBSCAN = "dbscan"
    ENSEMBLE = "ensemble"

    ALL_ALGORITHMS = {
        Z_SCORE,
        MODIFIED_Z_SCORE,
        IQR,
        ROLLING_STATISTICS,
        ISOLATION_FOREST,
        LOCAL_OUTLIER_FACTOR,
        ONE_CLASS_SVM,
        DBSCAN,
        ENSEMBLE,
    }


class AnomalyRunStatus:
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

    ALL_STATUSES = {QUEUED, RUNNING, COMPLETED, FAILED, CANCELLED}


class AnomalySeverity:
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class AnomalyDetectionRun(Base, TimestampMixin):
    """
    Tracks an anomaly detection run on a dataset with execution status,
    hyperparameters, summary statistics, and artifact pointers.
    """
    __tablename__ = "anomaly_detection_runs"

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
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dataset_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    algorithm: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    selected_features: Mapped[List[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )

    timestamp_column: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )

    configuration: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=AnomalyRunStatus.QUEUED,
        index=True,
    )

    progress: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
    )

    anomaly_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    total_observations: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    anomaly_percentage: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
    )

    summary: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    artifact_storage_key: Mapped[Optional[str]] = mapped_column(
        String(512),
        nullable=True,
    )

    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    error_summary: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    # Relationships
    workspace: Mapped["Workspace"] = relationship("Workspace")
    dataset: Mapped["Dataset"] = relationship("Dataset", foreign_keys=[dataset_id])
    created_by: Mapped[Optional["User"]] = relationship("User")
    results: Mapped[List["AnomalyResultRecord"]] = relationship(
        "AnomalyResultRecord",
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="AnomalyResultRecord.anomaly_score.desc()",
    )

    __table_args__ = (
        Index("ix_anomaly_runs_workspace_status", "workspace_id", "status"),
        Index("ix_anomaly_runs_dataset", "dataset_id", "created_at"),
    )


class AnomalyResultRecord(Base):
    """
    Stores an individual flagged anomaly record or outlier summary
    for quick querying and inspection.
    """
    __tablename__ = "anomaly_result_records"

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
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("anomaly_detection_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    record_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    record_identifier: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )
    anomaly_label: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )
    anomaly_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        index=True,
    )
    severity: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=AnomalySeverity.MEDIUM,
        index=True,
    )
    feature_contributions: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )
    record_values: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
    )

    # Relationships
    run: Mapped["AnomalyDetectionRun"] = relationship("AnomalyDetectionRun", back_populates="results")
    workspace: Mapped["Workspace"] = relationship("Workspace")

    __table_args__ = (
        Index("ix_anomaly_records_run_severity", "run_id", "severity"),
        Index("ix_anomaly_records_run_score", "run_id", "anomaly_score"),
    )

