"""
Phase 10: High-Performance CSV Export Generator.

Exports tabular data slices, anomaly records, and forecasting horizons
directly into RFC 4180 compliant CSV streams.
"""
import uuid
from typing import Any, Dict, List, Optional
import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models.anomaly import AnomalyResultRecord
from app.db.models.dataset import Dataset
from app.db.models.forecast import ForecastResultRecord
from app.db.models.ml import ModelTrainingRun
from app.services.dtypes import is_text
from app.services.latest_results import cv_score, ranked_models
from app.services.profiling_service import _get_silver_parquet_path
from app.services.reports.data_collector import describe_contributions
from app.services.storage import get_storage_service


def _neutralize_formula(value: Any) -> Any:
    """Prefix text a spreadsheet would run as a formula. Numbers such as "-5" stay as they are."""
    if not isinstance(value, str) or value[:1] not in ("=", "@", "\t", "\r", "+", "-"):
        return value
    if value[0] in "+-":
        try:
            float(value)
            return value
        except ValueError:
            pass
    return "'" + value


def _to_csv_bytes(df: pd.DataFrame) -> bytes:
    df = df.copy()
    for position in range(len(df.columns)):
        if is_text(df.iloc[:, position]):
            df.isetitem(position, df.iloc[:, position].astype(object).map(_neutralize_formula))
    df.columns = [_neutralize_formula(str(column)) for column in df.columns]
    return df.to_csv(index=False).encode("utf-8-sig")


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
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.workspace_id == workspace_id, Dataset.is_deleted.is_(False)).first()
    if not dataset:
        raise FileNotFoundError(f"Dataset '{dataset_id}' not found.")

    storage = get_storage_service()
    df: Optional[pd.DataFrame] = None

    parquet_path = _get_silver_parquet_path(dataset, storage)
    if parquet_path:
        df = pd.read_parquet(parquet_path)
    elif dataset.storage_key and storage.exists(dataset.storage_key):
        local_path = storage.get_local_path(dataset.storage_key)
        if dataset.file_format == "csv":
            df = pd.read_csv(local_path)
        elif dataset.file_format in ("xlsx", "xls"):
            df = pd.read_excel(local_path)
        elif dataset.file_format == "json":
            df = pd.read_json(local_path)
        else:
            df = pd.read_parquet(local_path)
    else:
        raise FileNotFoundError(f"No storage artifact available for dataset '{dataset_id}'.")

    max_rows = min(limit or settings.REPORT_MAX_EXPORT_ROWS_CSV, settings.REPORT_MAX_EXPORT_ROWS_CSV)
    if columns:
        valid_cols = [c for c in columns if c in df.columns]
        if valid_cols:
            df = df[valid_cols]

    if len(df) > max_rows:
        df = df.head(max_rows)

    return _to_csv_bytes(df)


def export_anomaly_run_csv(db: Session, anomaly_run_id: uuid.UUID) -> bytes:
    """
    Exports all flagged anomaly records for a run to CSV bytes.
    """
    records = (
        db.query(AnomalyResultRecord)
        .filter(AnomalyResultRecord.run_id == anomaly_run_id)
        .order_by(AnomalyResultRecord.record_index.asc())
        .limit(settings.REPORT_MAX_EXPORT_ROWS_CSV)
        .all()
    )
    rows = []
    for r in records:
        row_dict = {
            "row_index": r.record_index,
            "record_identifier": r.record_identifier,
            "anomaly_score": r.anomaly_score,
            "anomaly_label": r.anomaly_label,
            "severity": r.severity,
            "main_contributors": describe_contributions(r.feature_contributions),
        }
        for column, value in (r.record_values or {}).items():
            row_dict[f"value_{column}"] = value
        rows.append(row_dict)

    df = pd.DataFrame(rows)
    return _to_csv_bytes(df)


def export_forecast_run_csv(db: Session, forecast_run_id: uuid.UUID) -> bytes:
    """
    Exports all historical and projected forecast points to CSV bytes.
    """
    records = (
        db.query(ForecastResultRecord)
        .filter(ForecastResultRecord.run_id == forecast_run_id)
        .order_by(ForecastResultRecord.timestamp.asc())
        .limit(settings.REPORT_MAX_EXPORT_ROWS_CSV)
        .all()
    )
    rows = [
        {
            "timestamp": r.timestamp.isoformat() if r.timestamp else "",
            "point_type": r.point_type,
            "actual_value": r.actual_value,
            "forecast_value": r.predicted_value,
            "lower_bound_95": r.lower_bound,
            "upper_bound_95": r.upper_bound,
        }
        for r in records
    ]
    df = pd.DataFrame(rows)
    return _to_csv_bytes(df)


def export_ml_run_csv(db: Session, ml_run_id: uuid.UUID) -> bytes:
    """
    Exports the trained model leaderboard for an AutoML run to CSV bytes.
    """
    run = db.get(ModelTrainingRun, ml_run_id)
    models = ranked_models(db, run) if run else []
    rows = [
        {
            "model_id": str(m.id),
            "algorithm": m.algorithm,
            "is_recommended": m.is_recommended,
            "cv_metric": (m.validation_metrics or {}).get("metric"),
            "cv_mean_score": cv_score(m),
            "cv_std_score": (m.validation_metrics or {}).get("std_score"),
            **{f"test_{name}": value for name, value in (m.test_metrics or {}).items() if isinstance(value, (int, float))},
            "training_time_seconds": m.training_duration_seconds,
            "created_at": m.created_at.isoformat() if m.created_at else "",
        }
        for m in models
    ]
    df = pd.DataFrame(rows)
    return _to_csv_bytes(df)
