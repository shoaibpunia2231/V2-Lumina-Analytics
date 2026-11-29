import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class StepType(str, Enum):
    SELECT_COLUMNS = "select_columns"
    RENAME_COLUMNS = "rename_columns"
    DROP_COLUMNS = "drop_columns"
    REORDER_COLUMNS = "reorder_columns"
    DERIVED_COLUMN = "derived_column"
    HANDLE_MISSING = "handle_missing"
    CAST_TYPES = "cast_types"
    DEDUPLICATE = "deduplicate"
    NORMALIZE_STRINGS = "normalize_strings"
    TRANSFORM_NUMERIC = "transform_numeric"
    FILTER_ROWS = "filter_rows"
    SORT_ROWS = "sort_rows"
    AGGREGATE = "aggregate"
    JOIN_DATASETS = "join_datasets"


class PipelineStep(BaseModel):
    step_id: Optional[str] = None
    type: str = Field(..., description="Transformation operation type")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Configuration parameters for the operation")


class PipelineCreateRequest(BaseModel):
    workspace_id: uuid.UUID
    source_dataset_id: uuid.UUID
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=1000)
    destination_layer: Optional[str] = Field("silver", description="'silver' or 'gold'")
    output_dataset_name: Optional[str] = Field(None, max_length=255)
    steps: List[PipelineStep] = Field(default_factory=list)


class PipelineUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=1000)
    destination_layer: Optional[str] = Field(None, description="'silver' or 'gold'")
    output_dataset_name: Optional[str] = Field(None, max_length=255)
    steps: Optional[List[PipelineStep]] = None
    status: Optional[str] = None


class PipelineResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    created_by_id: Optional[uuid.UUID]
    source_dataset_id: uuid.UUID
    source_dataset_version: int
    name: str
    description: Optional[str]
    destination_layer: str
    output_dataset_name: Optional[str]
    steps: List[Dict[str, Any]]
    version: int
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PipelineListResponse(BaseModel):
    pipelines: List[PipelineResponse]
    total: int


class ValidationErrorItem(BaseModel):
    step_index: Optional[int] = None
    step_type: Optional[str] = None
    column: Optional[str] = None
    severity: str = "error"  # "error" or "warning"
    message: str


class PipelineValidationResponse(BaseModel):
    is_valid: bool
    errors: List[ValidationErrorItem] = Field(default_factory=list)
    warnings: List[ValidationErrorItem] = Field(default_factory=list)
    inferred_schema: Optional[List[Dict[str, Any]]] = None


class PipelinePreviewRequest(BaseModel):
    sample_size: Optional[int] = Field(100, ge=1, le=500)
    steps_override: Optional[List[PipelineStep]] = None


class PipelinePreviewResponse(BaseModel):
    preview_rows: List[Dict[str, Any]]
    column_names: List[str]
    row_count: int
    is_sampled: bool
    sample_size: int
    steps_applied_count: int
    duration_seconds: float


class PipelineRunResponse(BaseModel):
    id: uuid.UUID
    pipeline_id: uuid.UUID
    workspace_id: uuid.UUID
    created_by_id: Optional[uuid.UUID]
    status: str
    pipeline_version: int
    source_dataset_version: int
    step_results: List[Dict[str, Any]]
    total_rows_in: Optional[int]
    total_rows_out: Optional[int]
    duration_seconds: Optional[float]
    error_message: Optional[str]
    output_dataset_id: Optional[uuid.UUID]
    output_artifact_id: Optional[uuid.UUID]
    output_layer: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PipelineRunListResponse(BaseModel):
    runs: List[PipelineRunResponse]
    total: int
