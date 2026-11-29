"""
Phase 10: Reports, Exports, and Scheduled Reporting Data Models.

Provides persistent multi-tenant storage for reports, versioned report artifacts,
and scheduled report automations.
"""
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, TYPE_CHECKING
from sqlalchemy import (
    BigInteger,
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
    from app.db.models.user import User
    from app.db.models.workspace import Workspace
    from app.db.models.dataset import Dataset


class ReportType:
    DATASET_ANALYSIS = "dataset_analysis"
    STATISTICAL_ANALYSIS = "statistical_analysis"
    MACHINE_LEARNING = "machine_learning"
    ANOMALY_DETECTION = "anomaly_detection"
    FORECASTING = "forecasting"
    EXECUTIVE = "executive"
    CUSTOM = "custom"

    ALL_TYPES = {
        DATASET_ANALYSIS,
        STATISTICAL_ANALYSIS,
        MACHINE_LEARNING,
        ANOMALY_DETECTION,
        FORECASTING,
        EXECUTIVE,
        CUSTOM,
    }


class ReportStatus:
    DRAFT = "draft"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

    ALL_STATUSES = {
        DRAFT,
        QUEUED,
        RUNNING,
        COMPLETED,
        FAILED,
        CANCELLED,
    }


class ReportFormat:
    PDF = "pdf"
    XLSX = "xlsx"
    CSV = "csv"

    ALL_FORMATS = {PDF, XLSX, CSV}


class ReportSectionId:
    COVER = "cover"
    EXECUTIVE_SUMMARY = "executive_summary"
    DATASET_OVERVIEW = "dataset_overview"
    DATA_QUALITY = "data_quality"
    EDA = "eda"
    STATISTICAL_ANALYSIS = "statistical_analysis"
    MACHINE_LEARNING = "machine_learning"
    ANOMALY_DETECTION = "anomaly_detection"
    FORECASTING = "forecasting"
    AI_INSIGHTS = "ai_insights"
    RECOMMENDATIONS = "recommendations"
    METHODOLOGY = "methodology"
    LIMITATIONS = "limitations"
    DATA_DICTIONARY = "data_dictionary"
    APPENDIX = "appendix"

    ALL_SECTIONS = {
        COVER,
        EXECUTIVE_SUMMARY,
        DATASET_OVERVIEW,
        DATA_QUALITY,
        EDA,
        STATISTICAL_ANALYSIS,
        MACHINE_LEARNING,
        ANOMALY_DETECTION,
        FORECASTING,
        AI_INSIGHTS,
        RECOMMENDATIONS,
        METHODOLOGY,
        LIMITATIONS,
        DATA_DICTIONARY,
        APPENDIX,
    }


class ReportScheduleFrequency:
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"

    ALL_FREQUENCIES = {DAILY, WEEKLY, MONTHLY}


class Report(Base, TimestampMixin):
    """
    Main Report entity storing report configuration, generation status,
    artifact metadata, and data lineage.
    """
    __tablename__ = "reports"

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
    dataset_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    dataset_version: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    report_type: Mapped[str] = mapped_column(String(64), nullable=False, default=ReportType.CUSTOM)
    output_format: Mapped[str] = mapped_column(String(32), nullable=False, default=ReportFormat.PDF)

    # Configuration specifying included sections, charts, AI summary flags, branding options
    configuration: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default="{}",
    )

    # Execution status & lifecycle tracking
    status: Mapped[str] = mapped_column(String(32), nullable=False, default=ReportStatus.DRAFT, index=True)
    progress_stage: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    progress_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # Storage artifact pointers
    artifact_location: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    artifact_format: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    file_size_bytes: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    checksum_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    # Comprehensive data lineage: dataset_id, dataset_version, analysis_ids, ml_ids, anomaly_ids, forecast_ids, ai_summary_id
    lineage: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default="{}",
    )

    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    workspace: Mapped["Workspace"] = relationship("Workspace")
    created_by: Mapped[Optional["User"]] = relationship("User")
    dataset: Mapped[Optional["Dataset"]] = relationship("Dataset")
    versions: Mapped[List["ReportVersion"]] = relationship(
        "ReportVersion",
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="desc(ReportVersion.version)",
    )
    schedules: Mapped[List["ReportSchedule"]] = relationship(
        "ReportSchedule",
        back_populates="report",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_reports_workspace_type", "workspace_id", "report_type"),
        Index("ix_reports_workspace_status", "workspace_id", "status"),
        Index("ix_reports_workspace_dataset", "workspace_id", "dataset_id"),
    )


class ReportVersion(Base):
    """
    Historical immutable snapshot of a generated report artifact and its configuration.
    """
    __tablename__ = "report_versions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("reports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    configuration_snapshot: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    artifact_location: Mapped[str] = mapped_column(String(1024), nullable=False)
    artifact_format: Mapped[str] = mapped_column(String(32), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    checksum_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    lineage_snapshot: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
    )

    report: Mapped["Report"] = relationship("Report", back_populates="versions")
    created_by: Mapped[Optional["User"]] = relationship("User")

    __table_args__ = (
        Index("ix_report_versions_report_ver", "report_id", "version", unique=True),
    )


class ReportSchedule(Base, TimestampMixin):
    """
    Recurring automation schedule for automated report generation.
    """
    __tablename__ = "report_schedules"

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
    report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("reports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    frequency: Mapped[str] = mapped_column(String(32), nullable=False, default=ReportScheduleFrequency.WEEKLY)
    schedule_configuration: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    output_format: Mapped[str] = mapped_column(String(32), nullable=False, default=ReportFormat.PDF)

    start_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    end_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    report: Mapped["Report"] = relationship("Report", back_populates="schedules")
    created_by: Mapped[Optional["User"]] = relationship("User")

    __table_args__ = (
        Index("ix_report_schedules_workspace_enabled", "workspace_id", "enabled"),
    )

