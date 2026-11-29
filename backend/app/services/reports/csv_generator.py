"""
Phase 10: High-Performance CSV Export Generator.

Exports tabular data slices, anomaly records, and forecasting horizons
directly into RFC 4180 compliant CSV streams.
"""
import io
import uuid
from typing import Any, Dict, List, Optional
import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models.anomaly import AnomalyResultRecord
from app.db.models.dataset import Dataset
from app.db.models.forecast import ForecastResultRecord
from app.db.models.ml import ModelTrainingRun, TrainedModel
from app.services.storage import get_storage_service


def export_dataset_csv(
    db: Session,
    workspace_id: uuid.UUID,
    dataset_id: uuid.UUID,
    version: int,
    columns: Optional[List[str]] = None,
    limit: Optional[int] = None,
) -> bytes:
    """
    Loads dataset from Silver/Gold Lakehouse Parquet or Bronze storage and converts to CSV bytes with row limits.
    """
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.workspace_id == workspace_id).first()
    if not dataset:
        raise FileNotFoundError(f"Dataset '{dataset_id}' not found.")

    storage = get_storage_service()
    df: Optional[pd.DataFrame] = None

    # Check for Silver/Gold Parquet artifact
    parquet_art = next((a for a in dataset.artifacts if a.layer in ("gold", "silver") and storage.exists(a.storage_key)), None)
    if parquet_art:
        local_path = storage.get_local_path(parquet_art.storage_key)
        df = pd.read_parquet(local_path)
    elif dataset.storage_key and storage.exists(dataset.storage_key):
        local_path = storage.get_local_path(dataset.storage_key)
        if dataset.file_format == "csv":
            df = pd.read_csv(local_path)
        else:
            df = pd.read_parquet(local_path)
    elif dataset.preview_data:
        df = pd.DataFrame(dataset.preview_data)
    else:
        raise FileNotFoundError(f"No storage artifact available for dataset '{dataset_id}'.")

    max_rows = min(limit or settings.REPORT_MAX_EXPORT_ROWS_CSV, settings.REPORT_MAX_EXPORT_ROWS_CSV)
    if columns:
        valid_cols = [c for c in columns if c in df.columns]
        if valid_cols:
            df = df[valid_cols]

    if len(df) > max_rows:
        df = df.head(max_rows)

    buffer = io.BytesIO()
    df.to_csv(buffer, index=False, encoding="utf-8-sig")
    buffer.seek(0)
    return buffer.getvalue()


def export_anomaly_run_csv(db: Session, anomaly_run_id: uuid.UUID) -> bytes:
    """
    Exports all flagged anomaly records for a run to CSV bytes.
    """
    records = (
        db.query(AnomalyResultRecord)
        .filter(AnomalyResultRecord.anomaly_run_id == anomaly_run_id)
        .order_by(AnomalyResultRecord.row_index.asc())
        .limit(settings.REPORT_MAX_EXPORT_ROWS_CSV)
        .all()
    )
    rows = []
    for r in records:
        row_dict = {
            "row_index": r.row_index,
            "anomaly_score": r.anomaly_score,
            "is_anomaly": r.is_anomaly,
            "severity": r.severity,
            "flagged_reasons": "; ".join(r.flagged_reasons) if isinstance(r.flagged_reasons, list) else str(r.flagged_reasons),
        }
        if isinstance(r.feature_contributions, dict):
            for k, v in r.feature_contributions.items():
                row_dict[f"feature_{k}"] = v
        rows.append(row_dict)

    df = pd.DataFrame(rows)
    buffer = io.BytesIO()
    df.to_csv(buffer, index=False, encoding="utf-8-sig")
    buffer.seek(0)
    return buffer.getvalue()


def export_forecast_run_csv(db: Session, forecast_run_id: uuid.UUID) -> bytes:
    """
    Exports all historical and projected forecast points to CSV bytes.
    """
    records = (
        db.query(ForecastResultRecord)
        .filter(ForecastResultRecord.forecast_run_id == forecast_run_id)
        .order_by(ForecastResultRecord.timestamp.asc())
        .limit(settings.REPORT_MAX_EXPORT_ROWS_CSV)
        .all()
    )
    rows = [
        {
            "timestamp": r.timestamp.isoformat() if r.timestamp else "",
            "point_type": r.point_type,
            "forecast_value": r.forecast_value,
            "lower_bound_95": r.lower_bound,
            "upper_bound_95": r.upper_bound,
        }
        for r in records
    ]
    df = pd.DataFrame(rows)
    buffer = io.BytesIO()
    df.to_csv(buffer, index=False, encoding="utf-8-sig")
    buffer.seek(0)
    return buffer.getvalue()


def export_ml_run_csv(db: Session, ml_run_id: uuid.UUID) -> bytes:
    """
    Exports the trained model leaderboard for an AutoML run to CSV bytes.
    """
    models = (
        db.query(TrainedModel)
        .filter(TrainedModel.training_run_id == ml_run_id)
        .order_by(TrainedModel.primary_metric_value.desc())
        .all()
    )
    rows = [
        {
            "model_id": str(m.id),
            "algorithm": m.algorithm,
            "primary_metric": m.primary_metric_name,
            "primary_metric_value": m.primary_metric_value,
            "training_time_seconds": m.training_time_seconds,
            "status": m.status,
            "created_at": m.created_at.isoformat() if m.created_at else "",
        }
        for m in models
    ]
    df = pd.DataFrame(rows)
    buffer = io.BytesIO()
    df.to_csv(buffer, index=False, encoding="utf-8-sig")
    buffer.seek(0)
    return buffer.getvalue()
