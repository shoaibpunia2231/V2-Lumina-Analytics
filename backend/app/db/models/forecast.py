"""
Phase 8: Time-Series Forecasting Data Models

Tracks forecasting runs, model hyperparameter configurations,
evaluation metrics (MAE, RMSE, sMAPE, R²), and forecasted points
with prediction intervals.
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


class ForecastAlgorithm:
    NAIVE = "naive"
    SEASONAL_NAIVE = "seasonal_naive"
    MOVING_AVERAGE = "moving_average"
    EXPONENTIAL_SMOOTHING = "exponential_smoothing"
    HOLT_WINTERS = "holt_winters"
    ARIMA = "arima"
    SARIMA = "sarima"
    RANDOM_FOREST = "random_forest"
    GRADIENT_BOOSTING = "gradient_boosting"

    ALL_ALGORITHMS = {
        NAIVE,
        SEASONAL_NAIVE,
        MOVING_AVERAGE,
        EXPONENTIAL_SMOOTHING,
        HOLT_WINTERS,
        ARIMA,
        SARIMA,
        RANDOM_FOREST,
        GRADIENT_BOOSTING,
    }


class ForecastRunStatus:
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

    ALL_STATUSES = {QUEUED, RUNNING, COMPLETED, FAILED, CANCELLED}


class ForecastFrequency:
    HOURLY = "H"
    DAILY = "D"
    WEEKLY = "W"
    MONTHLY = "M"
    QUARTERLY = "Q"


class ForecastRun(Base, TimestampMixin):
    """
    Tracks an end-to-end time-series forecast run, holding target configuration,
    chronological split points, model parameters, evaluation metrics, and Lakehouse artifacts.
    """
    __tablename__ = "forecast_runs"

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

    timestamp_column: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    target_column: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    explanatory_columns: Mapped[List[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )

    algorithm: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    frequency: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="D",
    )

    forecast_horizon: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=30,
    )

    configuration: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    evaluation_metrics: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    model_metadata: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ForecastRunStatus.QUEUED,
        index=True,
    )

    progress: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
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
    results: Mapped[List["ForecastResultRecord"]] = relationship(
        "ForecastResultRecord",
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="ForecastResultRecord.timestamp.asc()",
    )

    __table_args__ = (
        Index("ix_forecast_runs_workspace_status", "workspace_id", "status"),
        Index("ix_forecast_runs_dataset", "dataset_id", "created_at"),
    )


class ForecastResultRecord(Base):
    """
    Stores an individual time point (historical validation or future projection)
    with bounds for rapid charting and querying.
    """
    __tablename__ = "forecast_result_records"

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
        ForeignKey("forecast_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    actual_value: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    predicted_value: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )
    lower_bound: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    upper_bound: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    point_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="forecast",  # "historical", "validation", "forecast"
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
    )

    # Relationships
    run: Mapped["ForecastRun"] = relationship("ForecastRun", back_populates="results")
    workspace: Mapped["Workspace"] = relationship("Workspace")

    __table_args__ = (
        Index("ix_forecast_records_run_ts", "run_id", "timestamp"),
    )

