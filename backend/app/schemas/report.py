"""
Phase 10: Reports, Exports, and Scheduled Reporting Pydantic Schemas.
"""
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.db.models.report import (
    ReportFormat,
    ReportScheduleFrequency,
    ReportSectionId,
    ReportStatus,
    ReportType,
)


class ReportSectionConfig(BaseModel):
    section_id: str = Field(..., description="Unique section identifier")
    title: str = Field(..., description="Human-readable section title")
    order: int = Field(0, description="Display order")
    visible: bool = Field(True, description="Whether section is included in generation")
    custom_notes: Optional[str] = Field(None, description="Optional analyst notes")


class ReportConfiguration(BaseModel):
    report_types: List[str] = Field(
        default_factory=list,
        max_length=len(ReportType.ALL_TYPES),
        description="Types combined in this report; the default sections cover all of them",
    )
    sections: List[ReportSectionConfig] = Field(
        default_factory=list,
        description="List of report sections and their configurations",
    )
    include_ai_summary: bool = Field(True, description="Include Phase 9 AI executive summary")
    include_ai_insights: bool = Field(True, description="Include automated AI dataset insights")
    include_charts: bool = Field(True, description="Include analytical data visualizations")
    summary_type: str = Field("executive", description="AI summary audience style: executive, technical, business, beginner")
    theme: str = Field("default", description="Styling theme (default, corporate, minimal)")
    custom_branding: Optional[Dict[str, Any]] = Field(None, description="Custom company logo or brand text")

    @field_validator("report_types")
    @classmethod
    def known_types(cls, value: List[str]) -> List[str]:
        unknown = [v for v in value if v not in ReportType.ALL_TYPES]
        if unknown:
            raise ValueError(f"Unknown report type: {', '.join(unknown)}")
        return list(dict.fromkeys(value))


class ReportCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255, description="Report title")
    description: Optional[str] = Field(None, max_length=2000, description="Report description")
    dataset_id: Optional[uuid.UUID] = Field(None, description="Target dataset ID")
    dataset_version: Optional[int] = Field(None, description="Target dataset version (defaults to active_version)")
    report_type: str = Field(ReportType.CUSTOM, description="Report type")
    output_format: str = Field(ReportFormat.PDF, description="Output format (pdf, xlsx, csv)")
    configuration: Optional[ReportConfiguration] = Field(None, description="Section and module configuration")


class ReportUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=2000)
    output_format: Optional[str] = Field(None)
    configuration: Optional[ReportConfiguration] = Field(None)


class ReportGenerateRequest(BaseModel):
    output_format: Optional[str] = Field(None, description="Override format (pdf, xlsx, csv)")


class ReportVersionResponse(BaseModel):
    id: uuid.UUID
    report_id: uuid.UUID
    workspace_id: uuid.UUID
    version: int
    title: str
    artifact_location: str
    artifact_format: str
    file_size_bytes: int
    checksum_sha256: Optional[str] = None
    configuration_snapshot: Dict[str, Any]
    lineage_snapshot: Dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ReportVersionListResponse(BaseModel):
    items: List[ReportVersionResponse]
    total: int


class ReportScheduleCreateRequest(BaseModel):
    frequency: str = Field(ReportScheduleFrequency.WEEKLY, description="Schedule frequency (daily, weekly, monthly)")
    schedule_configuration: Dict[str, Any] = Field(
        default_factory=lambda: {"day_of_week": 0, "hour": 9, "minute": 0},
        description="Configuration parameters (day_of_week, day_of_month, hour, minute)",
    )
    timezone: str = Field("UTC", description="Target timezone name (e.g. UTC, America/New_York)")
    enabled: bool = Field(True, description="Whether schedule is currently active")
    output_format: str = Field(ReportFormat.PDF, description="Target report format")
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None


class ReportScheduleUpdateRequest(BaseModel):
    frequency: Optional[str] = None
    schedule_configuration: Optional[Dict[str, Any]] = None
    timezone: Optional[str] = None
    enabled: Optional[bool] = None
    output_format: Optional[str] = None
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None


class ReportScheduleResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    report_id: uuid.UUID
    created_by_id: Optional[uuid.UUID] = None
    frequency: str
    schedule_configuration: Dict[str, Any]
    timezone: str
    enabled: bool
    output_format: str
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    last_run_at: Optional[datetime] = None
    next_run_at: Optional[datetime] = None
    last_status: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ReportScheduleListResponse(BaseModel):
    items: List[ReportScheduleResponse]
    total: int


class ReportResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    created_by_id: Optional[uuid.UUID] = None
    dataset_id: Optional[uuid.UUID] = None
    dataset_version: Optional[int] = None
    title: str
    description: Optional[str] = None
    report_type: str
    output_format: str
    configuration: Dict[str, Any]
    status: str
    progress_stage: Optional[str] = None
    progress_percent: int
    current_version: int
    artifact_location: Optional[str] = None
    artifact_format: Optional[str] = None
    file_size_bytes: Optional[int] = None
    checksum_sha256: Optional[str] = None
    lineage: Dict[str, Any]
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ReportListResponse(BaseModel):
    items: List[ReportResponse]
    total: int
    page: int
    page_size: int


class ReportStatusResponse(BaseModel):
    id: uuid.UUID
    status: str
    progress_stage: Optional[str] = None
    progress_percent: int
    artifact_format: Optional[str] = None
    file_size_bytes: Optional[int] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None


class ReportPreviewSection(BaseModel):
    section_id: str
    title: str
    summary: str
    table_preview: Optional[List[Dict[str, Any]]] = None
    metrics_preview: Optional[Dict[str, Any]] = None
    chart_available: bool = False


class ReportPreviewResponse(BaseModel):
    report_id: uuid.UUID
    title: str
    report_type: str
    output_format: str
    dataset_id: Optional[uuid.UUID] = None
    dataset_name: Optional[str] = None
    sections: List[ReportPreviewSection]
    lineage_sources: Dict[str, Any]


class DatasetExportRequest(BaseModel):
    columns: Optional[List[str]] = Field(None, description="Selected columns to export")
    limit: Optional[int] = Field(None, description="Max rows to export")
    filter_criteria: Optional[Dict[str, Any]] = Field(None, description="Optional column filter criteria")
