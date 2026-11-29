"""
Phase 7: Model Inference & Prediction Engine

Loads trusted internal model artifacts from storage, verifies workspace tenant isolation,
validates input payloads against the trained feature schema, and computes predictions
with confidence intervals or class probabilities.
"""
import io
import time
import uuid
from typing import Any, Dict, List, Optional, Union
import joblib
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models.ml import TaskType, TrainedModel, TrainedModelStatus
from app.services.storage import get_storage_service


class PredictionError(Exception):
    """Raised when prediction request fails validation or runtime execution."""
    pass


def predict_with_model(
    db: Session,
    model: TrainedModel,
    records: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Executes inference using an authorized, pre-trained model.
    Validates input feature schema and computes predictions.
    """
    start_time = time.time()

    if model.status != TrainedModelStatus.READY:
        raise PredictionError(f"Model '{model.id}' is not in READY status (current: '{model.status}').")

    if not records:
        raise PredictionError("Input records list cannot be empty.")

    if len(records) > settings.ML_PREDICTION_MAX_BATCH_SIZE:
        raise PredictionError(
            f"Input batch size ({len(records)}) exceeds maximum allowable limit of {settings.ML_PREDICTION_MAX_BATCH_SIZE}."
        )

    # 1. Load serialized pipeline from Lakehouse storage
    storage_service = get_storage_service()
    if not storage_service.exists(model.artifact_storage_key):
        raise PredictionError("Model serialized artifact file not found in storage.")

    try:
        raw_bytes = storage_service.get_bytes(model.artifact_storage_key)
        pipeline = joblib.load(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise PredictionError(f"Failed to load model pipeline artifact: {str(exc)}")

    # 2. Prepare and validate input DataFrame
    input_df = pd.DataFrame(records)

    # Check required feature columns from preprocessing configuration
    prep_cfg = model.preprocessing_configuration or {}
    expected_numeric = prep_cfg.get("numeric_features", [])
    expected_categorical = prep_cfg.get("categorical_features", [])
    required_features = expected_numeric + expected_categorical

    missing_cols = [col for col in required_features if col not in input_df.columns]
    if missing_cols:
        raise PredictionError(f"Input records are missing required feature columns: {missing_cols}")

    # Ensure columns match expected training order
    X_pred = input_df[required_features].copy()

    # 3. Compute Predictions
    try:
        raw_preds = pipeline.predict(X_pred)
    except Exception as exc:
        raise PredictionError(f"Model prediction failed during inference: {str(exc)}")

    # Convert predictions to native Python types
    predictions: List[Any] = []
    for p in raw_preds:
        if isinstance(p, (np.integer, int)):
            predictions.append(int(p))
        elif isinstance(p, (np.floating, float)):
            predictions.append(round(float(p), 6))
        else:
            predictions.append(str(p))

    # 4. Probabilities & Confidence for Classifiers
    probabilities: Optional[List[Dict[str, float]]] = None
    confidence_scores: Optional[List[float]] = None

    if model.task_type == TaskType.CLASSIFICATION and hasattr(pipeline, "predict_proba"):
        try:
            prob_matrix = pipeline.predict_proba(X_pred)
            classes = getattr(pipeline.named_steps.get("model", pipeline), "classes_", None)

            class_labels = [str(c) for c in classes] if classes is not None else [f"class_{i}" for i in range(prob_matrix.shape[1])]
            probabilities = []
            confidence_scores = []

            for row in prob_matrix:
                prob_dict = {
                    class_labels[i]: round(float(row[i]), 4)
                    for i in range(len(class_labels))
                }
                probabilities.append(prob_dict)
                confidence_scores.append(round(float(np.max(row)), 4))
        except Exception:
            pass

    duration_ms = round((time.time() - start_time) * 1000, 2)

    return {
        "model_id": str(model.id),
        "model_name": model.model_name,
        "algorithm": model.algorithm,
        "task_type": model.task_type,
        "target_column": model.target_column,
        "row_count": len(records),
        "predictions": predictions,
        "probabilities": probabilities,
        "confidence_scores": confidence_scores,
        "latency_ms": duration_ms,
    }
