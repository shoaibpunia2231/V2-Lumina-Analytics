from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field


class DatasetUpdateRequest(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=255, description="New display name for the dataset")


class ColumnMetadataSchema(BaseModel):
    name: str
    original_name: Optional[str] = None
    type: str
    nullable: bool
    null_count: int
    non_null_count: Optional[int] = None


class LakehouseArtifactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dataset_id: uuid.UUID
    workspace_id: uuid.UUID
    layer: str
    format: str
    file_size_bytes: int
    row_count: Optional[int] = None
    column_count: Optional[int] = None
    transformation_summary: Optional[Dict[str, Any]] = None
    lineage_parent_artifact_id: Optional[uuid.UUID] = None
    created_at: datetime


class DatasetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    created_by_id: Optional[uuid.UUID] = None
    original_filename: str
    display_name: str
    file_format: str
    mime_type: Optional[str] = None
    file_size_bytes: int
    checksum_sha256: str
    status: str
    error_message: Optional[str] = None
    row_count: Optional[int] = None
    column_count: Optional[int] = None
    schema_metadata: Optional[List[Dict[str, Any]]] = None
    active_version: int
    quality_score: Optional[float] = Field(None, description="Overall score of the latest quality check of this version, if any")
    created_at: datetime
    updated_at: datetime


class DatasetDetailResponse(DatasetResponse):
    data_quality_summary: Optional[Dict[str, Any]] = None
    artifacts: List[LakehouseArtifactResponse] = []


class DatasetListResponse(BaseModel):
    items: List[DatasetResponse]
    total: int
    page: int
    size: int
    total_pages: int


class DatasetPreviewResponse(BaseModel):
    dataset_id: uuid.UUID
    columns: List[Dict[str, Any]]
    rows: List[Dict[str, Any]]
    total_rows: int
    preview_rows: int
    offset: int
    limit: int
    is_truncated: bool


class DatasetSchemaResponse(BaseModel):
    dataset_id: uuid.UUID
    row_count: Optional[int] = None
    column_count: Optional[int] = None
    columns: List[Dict[str, Any]] = []


class DatasetStatusResponse(BaseModel):
    dataset_id: uuid.UUID
    status: str
    error_message: Optional[str] = None
    active_version: int
    created_at: datetime
    updated_at: datetime


class DatasetLineageResponse(BaseModel):
    dataset_id: uuid.UUID
    artifacts: List[LakehouseArtifactResponse] = []


class StorageQuotaResponse(BaseModel):
    workspace_id: uuid.UUID
    used_bytes: int
    quota_bytes: int
    usage_percentage: float
    remaining_bytes: int
    is_exceeded: bool
