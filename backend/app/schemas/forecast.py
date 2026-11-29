"""
Phase 8: Pydantic v2 Schemas for Time-Series Forecasting
"""
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class ForecastColumnInfo(BaseModel):
    name: str
    data_type: str
    is_numeric: bool
    is_datetime: bool
    null_count: int
    unique_count: int


class ForecastSchemaResponse(BaseModel):
    total_rows: int
    total_columns: int
    columns: List[ForecastColumnInfo]
    recommended_timestamps: List[str]
    recommended_targets: List[str]
    inferred_frequency: str
    frequency_warnings: List[str] = []
    supported_algorithms: List[str]
    supported_frequencies: List[Dict[str, str]]


class ForecastValidationRequest(BaseModel):
    timestamp_column: str = Field(..., description="Timestamp column name")
    target_column: str = Field(..., description="Numeric column to forecast")
    algorithm: str = Field(..., description="Forecasting model algorithm")
    frequency: Optional[str] = Field("D", description="Sampling frequency: 'H', 'D', 'W', 'M', 'Q'")
    forecast_horizon: int = Field(30, ge=1, le=365, description="Future periods to predict")
    explanatory_columns: Optional[List[str]] = Field(None, description="Optional exogenous numeric columns")
    configuration: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Hyperparameters")


class ForecastValidationResponse(BaseModel):
    is_valid: bool
    errors: List[str] = []
    warnings: List[str] = []
    timestamp_column: str
    target_column: str
    frequency: str
    forecast_horizon: int
    explanatory_columns: List[str] = []
    configuration: Dict[str, Any] = {}


class ForecastRunRequest(BaseModel):
    timestamp_column: str = Field(..., description="Timestamp column")
    target_column: str = Field(..., description="Target numeric column")
    algorithm: str = Field(..., description="Forecasting algorithm")
    frequency: Optional[str] = Field("D", description="Frequency: 'H', 'D', 'W', 'M', 'Q'")
    forecast_horizon: int = Field(30, ge=1, le=365, description="Forecast horizon steps")
    explanatory_columns: Optional[List[str]] = Field(None, description="Exogenous variables")
    configuration: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Model parameters")
    run_async: bool = Field(True, description="Run in background worker")


class ForecastRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    dataset_id: uuid.UUID
    dataset_version: int
    timestamp_column: str
    target_column: str
    explanatory_columns: List[str] = []
    algorithm: str
    frequency: str
    forecast_horizon: int
    configuration: Dict[str, Any] = {}
    evaluation_metrics: Dict[str, Any] = {}
    model_metadata: Dict[str, Any] = {}
    status: str
    progress: float
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_summary: Optional[str] = None
    created_at: datetime


class ForecastResultRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    timestamp: datetime
    actual_value: Optional[float] = None
    predicted_value: float
    lower_bound: Optional[float] = None
    upper_bound: Optional[float] = None
    point_type: str


class ForecastResultsPageResponse(BaseModel):
    run_id: uuid.UUID
    total_points: int
    page: int
    page_size: int
    results: List[ForecastResultRecordResponse]


class ForecastVisualizationResponse(BaseModel):
    run_id: uuid.UUID
    algorithm: str
    frequency: str
    forecast_horizon: int
    evaluation_metrics: Dict[str, Any]
    historical_series: List[Dict[str, Any]]
    forecast_series: List[Dict[str, Any]]
    residuals: Optional[List[Dict[str, Any]]] = None
    model_metadata: Dict[str, Any] = {}

