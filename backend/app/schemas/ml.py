"""
Phase 7: Pydantic v2 Schemas for AutoML & Model Evaluation
"""
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


# ─── Schema Inspection & Validation ──────────────────────────────────────────

class MLColumnInfo(BaseModel):
    name: str
    data_type: str
    feature_type: str
    null_count: int
    null_percentage: float
    unique_count: int
    is_constant: bool
    is_identifier: bool
    eligible_feature: bool


class MLPotentialTarget(BaseModel):
    column_name: str
    suggested_task: str
    unique_values: int
    sample_values: List[str]
    warnings: List[str]


class MLSelectedTargetAnalysis(BaseModel):
    target_column: str
    inferred_task_type: str
    unique_classes_count: int
    class_distribution: Optional[Dict[str, float]] = None
    warnings: List[str] = []


class MLSchemaResponse(BaseModel):
    total_rows: int
    total_columns: int
    columns: List[MLColumnInfo]
    potential_targets: List[MLPotentialTarget]
    selected_target_analysis: Optional[MLSelectedTargetAnalysis] = None


class MLValidationRequest(BaseModel):
    target_column: str = Field(..., description="Target column to predict")
    task_type: Optional[str] = Field(None, description="'classification' or 'regression'")
    included_features: Optional[List[str]] = Field(None, description="Explicit feature columns to include")
    excluded_features: Optional[List[str]] = Field(None, description="Feature columns to exclude")
    test_size: float = Field(0.2, ge=0.05, le=0.5, description="Holdout test split ratio")
    cv_folds: int = Field(5, ge=2, le=20, description="Cross-validation folds")


class MLValidationResponse(BaseModel):
    is_valid: bool
    errors: List[str] = []
    warnings: List[str] = []
    resolved_task_type: Optional[str] = None
    validated_features: List[str] = []
    train_rows_estimate: Optional[int] = None
    test_rows_estimate: Optional[int] = None


# ─── Training Runs ────────────────────────────────────────────────────────────

class MLTrainingRequest(BaseModel):
    target_column: str = Field(..., description="Target column name")
    task_type: Optional[str] = Field(None, description="'classification' or 'regression'")
    included_features: Optional[List[str]] = None
    excluded_features: Optional[List[str]] = None
    test_size: float = Field(0.2, ge=0.05, le=0.5)
    random_seed: int = Field(42, description="RNG seed for reproducibility")
    cv_folds: int = Field(5, ge=2, le=20)
    primary_metric: Optional[str] = Field(None, description="Ranking metric (accuracy, roc_auc, r2, rmse)")
    enable_tuning: bool = Field(False, description="Enable bounded hyperparameter search")
    algorithms: Optional[List[str]] = Field(None, description="Selected algorithms to evaluate")
    run_async: bool = Field(False, description="Execute in background task")


class ModelTrainingRunResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    dataset_id: uuid.UUID
    dataset_version: int
    task_type: str
    target_column: str
    status: str
    progress: float
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_summary: Optional[str] = None
    created_at: datetime
    models_count: int = 0

    model_config = ConfigDict(from_attributes=True)


# ─── Trained Models & Evaluations ─────────────────────────────────────────────

class TrainedModelSummary(BaseModel):
    id: uuid.UUID
    model_name: str
    algorithm: str
    task_type: str
    target_column: str
    version: int
    is_recommended: bool
    status: str
    validation_score: Optional[float] = None
    test_metrics: Dict[str, Any] = {}
    training_duration_seconds: float
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TrainedModelDetail(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    training_run_id: uuid.UUID
    dataset_id: uuid.UUID
    model_name: str
    algorithm: str
    task_type: str
    target_column: str
    version: int
    is_recommended: bool
    status: str
    artifact_storage_key: str
    artifact_size_bytes: int
    validation_metrics: Dict[str, Any]
    test_metrics: Dict[str, Any]
    feature_importance: Optional[List[Dict[str, Any]]] = None
    selected_parameters: Dict[str, Any]
    preprocessing_configuration: Dict[str, Any]
    training_duration_seconds: float
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MLRunResultsResponse(BaseModel):
    run: ModelTrainingRunResponse
    models: List[TrainedModelSummary]
    recommended_model: Optional[TrainedModelDetail] = None


class ModelEvaluationResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    model_id: uuid.UUID
    dataset_id: Optional[uuid.UUID] = None
    evaluation_type: str
    metrics: Dict[str, Any]
    diagnostic_data: Dict[str, Any]
    warnings: List[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ─── Prediction & Inference ───────────────────────────────────────────────────

class ModelPredictionRequest(BaseModel):
    records: List[Dict[str, Any]] = Field(..., min_length=1, max_length=10000, description="List of feature records")


class ModelPredictionResponse(BaseModel):
    model_id: str
    model_name: str
    algorithm: str
    task_type: str
    target_column: str
    row_count: int
    predictions: List[Any]
    probabilities: Optional[List[Dict[str, float]]] = None
    confidence_scores: Optional[List[float]] = None
    latency_ms: float
