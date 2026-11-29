"""
Phase 4: Analysis Results Model

Stores profiling, data quality, and EDA analysis results.
Uses JSONB for variable result structures while keeping core
relationships and queryable metadata in structured columns.
"""
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, TYPE_CHECKING
from sqlalchemy import (
    Boolean,
    DateTime,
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
    from app.db.models.dataset import Dataset
    from app.db.models.workspace import Workspace
    from app.db.models.user import User


class AnalysisType:
    """Enumeration of analysis types stored in analysis_results."""
    PROFILING = "profiling"
    QUALITY = "quality"
    EDA = "eda"
    STATISTICAL = "statistical"

    ALL_TYPES = {PROFILING, QUALITY, EDA, STATISTICAL}


class AnalysisStatus:
    """Lifecycle states for analysis operations."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

    TERMINAL_STATES = {COMPLETED, FAILED, CANCELLED}


class AnalysisResult(Base, TimestampMixin):
    """
    Stores profiling, quality assessment, and EDA analysis results.

    Result data is stored in JSONB columns for flexibility.
    Core metadata (dataset_id, workspace_id, type, status, version)
    is in structured columns for efficient querying and indexing.
    """
    __tablename__ = "analysis_results"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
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
    )

    analysis_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
    )  # "profiling", "quality", "eda"

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=AnalysisStatus.PENDING,
        index=True,
    )

    dataset_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )

    # Analysis configuration / request parameters (JSONB)
    config: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
    )

    # Main analysis results (JSONB)
    result: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
    )

    # Warnings and diagnostic messages (JSONB array)
    warnings: Mapped[Optional[List[str]]] = mapped_column(
        JSONB,
        nullable=True,
    )

    # Error message if status == FAILED
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    # Whether the results are from a sampled subset
    is_sampled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    # Sample size used (null if full dataset)
    sample_size: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    # Processing duration in seconds
    duration_seconds: Mapped[Optional[float]] = mapped_column(
        nullable=True,
    )

    # Completion timestamp
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    dataset: Mapped["Dataset"] = relationship("Dataset")
    workspace: Mapped["Workspace"] = relationship("Workspace")
    created_by: Mapped[Optional["User"]] = relationship("User")

    __table_args__ = (
        Index(
            "ix_analysis_results_dataset_type",
            "dataset_id", "analysis_type",
        ),
        Index(
            "ix_analysis_results_workspace_type",
            "workspace_id", "analysis_type",
        ),
        Index(
            "ix_analysis_results_dataset_type_status",
            "dataset_id", "analysis_type", "status",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<AnalysisResult id={self.id} dataset_id={self.dataset_id} "
            f"type={self.analysis_type} status={self.status}>"
        )
