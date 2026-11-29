"""
Phase 7: Automated Machine Learning (AutoML) and Model Evaluation Models

Stores training runs, trained model metadata, artifact locations,
and evaluation metrics for both classification and regression workflows.
"""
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


class TaskType:
    """Supported machine learning task types."""
    CLASSIFICATION = "classification"
    REGRESSION = "regression"

    ALL_TYPES = {CLASSIFICATION, REGRESSION}


class TrainingRunStatus:
    """Lifecycle states for AutoML training runs."""
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

    ALL_STATUSES = {QUEUED, RUNNING, COMPLETED, FAILED, CANCELLED}


class TrainedModelStatus:
    """Lifecycle states for trained models."""
    READY = "ready"
    FAILED = "failed"
    ARCHIVED = "archived"

    ALL_STATUSES = {READY, FAILED, ARCHIVED}


class EvaluationType:
    """Evaluation context types."""
    HOLDOUT_TEST = "holdout_test"
    CROSS_VALIDATION = "cross_validation"
    CUSTOM_DATASET = "custom_dataset"

    ALL_TYPES = {HOLDOUT_TEST, CROSS_VALIDATION, CUSTOM_DATASET}


class ModelTrainingRun(Base, TimestampMixin):
    """
    Tracks an end-to-end AutoML training run on a dataset.
    Holds configuration, run status, progress, and candidate models.
    """
    __tablename__ = "ml_training_runs"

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

    task_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
    )  # "classification" or "regression"

    target_column: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    # Feature selection & type configuration (JSONB)
    feature_configuration: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    # Train/Test split parameters (JSONB)
    split_configuration: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    # Validation, CV, and tuning parameters (JSONB)
    evaluation_configuration: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=TrainingRunStatus.QUEUED,
        index=True,
    )

    progress: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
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
    models: Mapped[List["TrainedModel"]] = relationship(
        "TrainedModel",
        back_populates="training_run",
        cascade="all, delete-orphan",
        order_by="TrainedModel.created_at",
    )

    __table_args__ = (
        Index("ix_ml_training_runs_workspace_status", "workspace_id", "status"),
        Index("ix_ml_training_runs_dataset", "dataset_id", "created_at"),
    )


class TrainedModel(Base, TimestampMixin):
    """
    Stores metadata, performance metrics, and storage pointers
    for an individual trained candidate machine learning model.
    """
    __tablename__ = "trained_models"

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
    training_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ml_training_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    model_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )
    algorithm: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )
    task_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
    )
    target_column: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )
    is_recommended: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    # Lakehouse artifact storage pointer
    artifact_storage_key: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
    )
    artifact_size_bytes: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=0,
    )
    artifact_checksum_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="",
    )

    # Serialized pipeline settings and fitted feature names (JSONB)
    preprocessing_configuration: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    # Chosen hyperparameters (JSONB)
    selected_parameters: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    # Cross-validation / validation fold scores (JSONB)
    validation_metrics: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    # Held-out test set performance metrics (JSONB)
    test_metrics: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    # Feature importance ranking and explanations (JSONB)
    feature_importance: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSONB,
        nullable=True,
    )

    training_duration_seconds: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=TrainedModelStatus.READY,
        index=True,
    )

    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Relationships
    workspace: Mapped["Workspace"] = relationship("Workspace")
    training_run: Mapped["ModelTrainingRun"] = relationship("ModelTrainingRun", back_populates="models")
    dataset: Mapped["Dataset"] = relationship("Dataset", foreign_keys=[dataset_id])
    created_by: Mapped[Optional["User"]] = relationship("User")
    evaluations: Mapped[List["ModelEvaluation"]] = relationship(
        "ModelEvaluation",
        back_populates="model",
        cascade="all, delete-orphan",
        order_by="ModelEvaluation.created_at",
    )

    __table_args__ = (
        Index("ix_trained_models_workspace_recommended", "workspace_id", "is_recommended"),
        Index("ix_trained_models_task_algo", "task_type", "algorithm"),
    )


class ModelEvaluation(Base):
    """
    Stores an evaluation record (holdout test, cross-validation, or custom test set)
    with diagnostic data (confusion matrices, ROC/PR curves, residual plots).
    """
    __tablename__ = "model_evaluations"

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
    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("trained_models.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dataset_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    evaluation_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=EvaluationType.HOLDOUT_TEST,
        index=True,
    )

    # Metrics (accuracy, precision, recall, f1, roc_auc / mse, rmse, mae, r2, mape)
    metrics: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    # Visualization and diagnostic payload (roc_curve, confusion_matrix, residuals)
    diagnostic_data: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    # Epistemic warnings and diagnostic alerts
    warnings: Mapped[List[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )

    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
    )

    # Relationships
    workspace: Mapped["Workspace"] = relationship("Workspace")
    model: Mapped["TrainedModel"] = relationship("TrainedModel", back_populates="evaluations")
    dataset: Mapped[Optional["Dataset"]] = relationship("Dataset", foreign_keys=[dataset_id])
    created_by: Mapped[Optional["User"]] = relationship("User")
