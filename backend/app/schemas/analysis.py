"""
Phase 4: Pydantic Schemas for Profiling, Quality, and EDA

All request/response models for the analysis API endpoints.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


# ──────────────────────────────────────────────
# Shared / Common
# ──────────────────────────────────────────────

class AnalysisStatusEnum(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AnalysisTypeEnum(str, Enum):
    PROFILING = "profiling"
    QUALITY = "quality"
    EDA = "eda"


class AnalysisResultResponse(BaseModel):
    """Generic analysis result response."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dataset_id: uuid.UUID
    workspace_id: uuid.UUID
    analysis_type: str
    status: str
    dataset_version: int
    config: Optional[Dict[str, Any]] = None
    result: Optional[Dict[str, Any]] = None
    warnings: Optional[List[str]] = None
    error_message: Optional[str] = None
    is_sampled: bool = False
    sample_size: Optional[int] = None
    duration_seconds: Optional[float] = None
    created_at: datetime
    updated_at: datetime


class AnalysisStatusResponse(BaseModel):
    """Minimal status check response."""
    id: uuid.UUID
    dataset_id: uuid.UUID
    analysis_type: str
    status: str
    error_message: Optional[str] = None
    is_sampled: bool = False
    created_at: datetime


# ──────────────────────────────────────────────
# Profiling
# ──────────────────────────────────────────────

class ProfileRequest(BaseModel):
    """Request to run dataset profiling."""
    columns: Optional[List[str]] = Field(
        None,
        description="Specific columns to profile. If empty/null, profiles all columns.",
    )
    force_refresh: bool = Field(
        False,
        description="If true, re-runs profiling even if a valid result exists for the current dataset version.",
    )


class ColumnProfileResult(BaseModel):
    """Column-level profiling statistics."""
    name: str
    original_name: Optional[str] = None
    inferred_type: str
    total_count: int
    non_null_count: int
    null_count: int
    null_percentage: float
    distinct_count: int

    # Numeric stats (present only for numeric columns)
    mean: Optional[float] = None
    median: Optional[float] = None
    std: Optional[float] = None
    variance: Optional[float] = None
    min_value: Optional[Any] = None
    max_value: Optional[Any] = None
    range_value: Optional[float] = None
    q1: Optional[float] = None
    q3: Optional[float] = None
    iqr: Optional[float] = None
    percentiles: Optional[Dict[str, float]] = None
    zero_count: Optional[int] = None
    zero_percentage: Optional[float] = None
    outlier_count: Optional[int] = None
    outlier_method: Optional[str] = None

    # Categorical stats (present for categorical/text columns)
    top_values: Optional[List[Dict[str, Any]]] = None
    empty_string_count: Optional[int] = None
    whitespace_only_count: Optional[int] = None
    min_length: Optional[int] = None
    max_length: Optional[int] = None
    mean_length: Optional[float] = None
    is_high_cardinality: Optional[bool] = None

    # DateTime stats
    min_datetime: Optional[str] = None
    max_datetime: Optional[str] = None
    datetime_range: Optional[str] = None

    # Boolean stats
    true_count: Optional[int] = None
    false_count: Optional[int] = None

    # Warnings
    warnings: Optional[List[str]] = None


class DatasetProfileResult(BaseModel):
    """Full dataset profiling result."""
    dataset_id: uuid.UUID
    dataset_version: int
    status: str

    # Dataset-level metrics
    row_count: int
    column_count: int
    total_missing_cells: int
    missing_percentage: float
    duplicate_row_count: int
    estimated_memory_bytes: Optional[int] = None
    type_distribution: Dict[str, int] = {}

    # Column profiles
    columns: List[ColumnProfileResult] = []

    # Metadata
    is_sampled: bool = False
    sample_size: Optional[int] = None
    profiled_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    warnings: List[str] = []


# ──────────────────────────────────────────────
# Data Quality
# ──────────────────────────────────────────────

class QualityCheckRequest(BaseModel):
    """Request to run quality checks."""
    categories: Optional[List[str]] = Field(
        None,
        description="Quality check categories: completeness, uniqueness, validity, consistency, outliers. Null = all.",
    )
    force_refresh: bool = Field(
        False,
        description="If true, re-runs checks even if a valid result exists.",
    )


class QualityCheckResult(BaseModel):
    """Individual quality check result."""
    check_id: str
    check_name: str
    category: str  # completeness, uniqueness, validity, consistency, outliers
    column: Optional[str] = None
    status: str  # pass, warning, fail, not_applicable, error
    severity: str  # info, low, medium, high, critical
    description: str
    metric_value: Optional[Any] = None
    metric_denominator: Optional[int] = None
    recommendation: Optional[str] = None
    is_exact: bool = True


class QualityAssessmentResult(BaseModel):
    """Full quality assessment response."""
    dataset_id: uuid.UUID
    dataset_version: int
    status: str
    total_checks: int
    passed: int
    warnings: int
    failed: int
    not_applicable: int
    checks: List[QualityCheckResult] = []
    quality: Optional[Dict[str, Any]] = Field(None, description="Scores, the counts behind them and their formulas")
    assessed_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    is_sampled: bool = False
    sample_size: Optional[int] = None
    analysis_warnings: List[str] = []


# ──────────────────────────────────────────────
# EDA
# ──────────────────────────────────────────────

class EdaRequest(BaseModel):
    """Request to run exploratory data analysis."""
    analysis_type: str = Field(
        ...,
        description="Type of EDA: 'summary', 'univariate', 'bivariate', 'timeseries'",
    )
    columns: Optional[List[str]] = Field(
        None,
        description="Columns to analyze. Required for some analysis types.",
    )
    config: Optional[Dict[str, Any]] = Field(
        None,
        description="Analysis-specific configuration.",
    )


class CorrelationRequest(BaseModel):
    """Request for correlation analysis."""
    columns: Optional[List[str]] = Field(
        None,
        description="Columns to correlate. If null, uses all numeric columns (up to configured limit).",
    )
    method: str = Field(
        "pearson",
        description="Correlation method: 'pearson' or 'spearman'.",
    )


class DistributionRequest(BaseModel):
    """Request for column distribution analysis."""
    column: str = Field(..., description="Column name to analyze.")
    bins: Optional[int] = Field(None, ge=2, le=200, description="Number of histogram bins (numeric columns).")
    top_n: Optional[int] = Field(None, ge=1, le=500, description="Number of top categories (categorical columns).")


class RelationshipRequest(BaseModel):
    """Request for bivariate relationship analysis."""
    column_x: str = Field(..., description="First column (x-axis).")
    column_y: str = Field(..., description="Second column (y-axis).")
    sample_size: Optional[int] = Field(
        None, ge=100, le=50000,
        description="Max points for scatter plots.",
    )


class ChartSpec(BaseModel):
    """Chart-ready data specification for frontend rendering."""
    chart_type: str  # histogram, bar, boxplot, scatter, line, heatmap, crosstab
    title: str
    x_label: Optional[str] = None
    y_label: Optional[str] = None
    columns: List[str] = []
    data: Any = None  # Chart-specific data structure
    series: Optional[List[Dict[str, Any]]] = None
    metadata: Optional[Dict[str, Any]] = None  # units, formatting hints, etc.
    is_sampled: bool = False
    sample_size: Optional[int] = None
    truncated: bool = False
    warnings: Optional[List[str]] = None


class EdaResultResponse(BaseModel):
    """EDA analysis result."""
    dataset_id: uuid.UUID
    dataset_version: int
    analysis_type: str
    status: str
    charts: List[ChartSpec] = []
    summary: Optional[Dict[str, Any]] = None
    is_sampled: bool = False
    sample_size: Optional[int] = None
    created_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    warnings: List[str] = []
