import uuid
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ForecastConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timestamp_column: str = Field(min_length=1, max_length=255)
    target_column: str = Field(min_length=1, max_length=255)
    frequency: Optional[Literal["H", "D", "W", "M", "Q"]] = None
    horizon: int = Field(default=12, ge=1, le=365)


class WorkflowStartRequest(BaseModel):
    """What to include. Without a target column or forecast settings those phases are skipped."""

    model_config = ConfigDict(extra="forbid")

    target_column: Optional[str] = Field(default=None, min_length=1, max_length=255)
    task_type: Optional[Literal["classification", "regression"]] = None
    cv_folds: int = Field(default=5, ge=2, le=10)
    contamination: float = Field(default=0.05, gt=0, le=0.5)
    forecast: Optional[ForecastConfig] = None


class WorkflowCheck(BaseModel):
    name: str
    passed: bool
    blocking: bool
    detail: str


class WorkflowPhaseResponse(BaseModel):
    phase: str
    label: str
    position: int
    required: bool
    status: str
    attempt: int
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    checks: List[WorkflowCheck]
    error_message: Optional[str]
    skip_reason: Optional[str]
    can_retry: bool


class WorkflowExecutionResponse(BaseModel):
    id: uuid.UUID
    dataset_id: uuid.UUID
    dataset_version: int
    status: str
    is_current: bool
    config: Dict[str, Any]
    error_message: Optional[str]
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    summary_available: bool
    phases: List[WorkflowPhaseResponse]


class BlockingPhase(BaseModel):
    phase: str
    label: str
    status: str
    message: str
    action: str


class WorkflowSummaryResponse(BaseModel):
    available: bool
    reason: Optional[str] = None
    blocking: List[BlockingPhase] = []
    summary: Optional[Dict[str, Any]] = None


class WorkflowOptionsResponse(BaseModel):
    targets: List[Dict[str, Any]]
    date_columns: List[str]
    value_columns: List[str]
    frequencies: List[Dict[str, str]]
    suggested_frequency: Optional[str]
    rows: int
