"""
Phase 8: Pydantic v2 Schemas for Anomaly Detection
"""
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class AnomalyColumnInfo(BaseModel):
    name: str
    data_type: str
    is_numeric: bool
    is_datetime: bool
    is_constant: bool
    null_count: int
    null_percentage: float
    unique_count: int


class AnomalySchemaResponse(BaseModel):
    total_rows: int
    total_columns: int
    columns: List[AnomalyColumnInfo]
    recommended_features: List[str]
    recommended_timestamps: List[str]
    supported_algorithms: List[str]


class AnomalyValidationRequest(BaseModel):
    algorithm: str = Field(..., description="Anomaly detection algorithm (e.g. z_score, isolation_forest, lof, iqr)")
    selected_features: Optional[List[str]] = Field(None, description="Feature columns to analyze; defaults to numeric features")
    timestamp_column: Optional[str] = Field(None, description="Optional timestamp column for time-aware detection")
    configuration: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Algorithm hyperparameters")


class AnomalyValidationResponse(BaseModel):
    is_valid: bool
    errors: List[str] = []
    warnings: List[str] = []
    validated_features: List[str] = []
    timestamp_column: Optional[str] = None
    configuration: Dict[str, Any] = {}


class AnomalyRunRequest(BaseModel):
    algorithm: str = Field(..., description="Detection algorithm")
    selected_features: Optional[List[str]] = Field(None, description="Selected numeric features")
    timestamp_column: Optional[str] = Field(None, description="Optional timestamp column")
    configuration: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Hyperparameters")
    run_async: bool = Field(True, description="Execute in background worker")


class AnomalyDetectionRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    dataset_id: uuid.UUID
    dataset_version: int
    algorithm: str
    selected_features: List[str]
    timestamp_column: Optional[str] = None
    configuration: Dict[str, Any]
    status: str
    progress: float
    anomaly_count: int
    total_observations: int
    anomaly_percentage: float
    summary: Dict[str, Any] = {}
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_summary: Optional[str] = None
    created_at: datetime


class AnomalyResultRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    record_index: int
    record_identifier: Optional[str] = None
    anomaly_label: int
    anomaly_score: float
    severity: str
    feature_contributions: Dict[str, Any] = {}
    record_values: Dict[str, Any] = {}
    created_at: datetime


class AnomalyResultsPageResponse(BaseModel):
    run_id: uuid.UUID
    total_records: int
    page: int
    page_size: int
    results: List[AnomalyResultRecordResponse]


class AnomalyVisualizationResponse(BaseModel):
    run_id: uuid.UUID
    total_observations: int
    anomaly_count: int
    normal_count: int
    anomaly_percentage: float
    severity_counts: Dict[str, int]
    score_histogram: List[Dict[str, Any]]
    feature_summaries: List[Dict[str, Any]]
    time_series_summary: Optional[List[Dict[str, Any]]] = None
    top_flagged_records: List[AnomalyResultRecordResponse]
    warnings: List[str] = []

