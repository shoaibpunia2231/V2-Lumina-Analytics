"""
Phase 8: Anomaly Detection Engine Orchestrator

Integrates Lakehouse Parquet loading, pre-execution validation,
algorithm execution, Parquet artifact persistence, relational top-record storage,
and asynchronous background job tracking.
"""
import io
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import public_error
from app.core.logging import logger
from app.db.base import utc_now
from app.db.models.anomaly import (
    AnomalyAlgorithm,
    AnomalyDetectionRun,
    AnomalyResultRecord,
    AnomalyRunStatus,
    AnomalySeverity,
)
from app.db.models.dataset import Dataset
from app.db.models.user import User
from app.db.session import SessionLocal
from app.services.anomaly.algorithms import _classify_severity, run_anomaly_detector
from app.services.anomaly.validator import AnomalyValidationError, validate_anomaly_detection_request
from app.services.audit_service import log_audit_event
from app.services.profiling_service import _get_silver_parquet_path, _load_dataframe
from app.services.storage import get_storage_service


def _clean_for_json(val: Any) -> Any:
    """Recursively converts numpy and pandas types to standard Python types for JSONB."""
    if val is None or pd.isna(val):
        return None
    if isinstance(val, (np.integer, int)):
        return int(val)
    if isinstance(val, (np.floating, float)):
        return float(val) if np.isfinite(val) else None
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return str(val)


def _compute_summary_metrics(
    df: pd.DataFrame,
    is_anomaly: np.ndarray,
    scores: np.ndarray,
    severities: List[str],
    features: List[str],
    contributions: List[Dict[str, float]],
    timestamp_column: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Computes aggregated statistical breakdown of anomalies:
    - Overall counts and percentages
    - Severity distribution (high, medium, low)
    - Feature-level anomaly contributions and contrast statistics
    - Score distribution histogram bins
    - Time-series frequency breakdown if timestamp column is present
    """
    total_obs = len(is_anomaly)
    anomaly_cnt = int(np.sum(is_anomaly))
    normal_cnt = total_obs - anomaly_cnt
    anomaly_pct = round(float((anomaly_cnt / total_obs) * 100), 2) if total_obs > 0 else 0.0

    # Severity counts
    high_cnt = sum(1 for s in severities if s == AnomalySeverity.HIGH)
    med_cnt = sum(1 for s in severities if s == AnomalySeverity.MEDIUM)
    low_cnt = sum(1 for s in severities if s == AnomalySeverity.LOW)

    # Score distribution histogram (10 bins from 0.0 to 1.0)
    bins = np.linspace(0.0, 1.0, 11)
    hist_counts, bin_edges = np.histogram(scores, bins=bins)
    histogram_data = [
        {
            "bin_start": round(float(bin_edges[i]), 2),
            "bin_end": round(float(bin_edges[i + 1]), 2),
            "count": int(hist_counts[i]),
        }
        for i in range(len(hist_counts))
    ]

    # Feature-level anomaly stats
    feature_summaries: List[Dict[str, Any]] = []
    anom_indices = np.where(is_anomaly == 1)[0]

    for f in features:
        s_full = pd.to_numeric(df[f], errors="coerce").dropna()
        if len(s_full) == 0:
            continue

        normal_mean = float(s_full.mean())
        normal_std = float(s_full.std()) if len(s_full) > 1 else 0.0

        if len(anom_indices) > 0:
            anom_vals = pd.to_numeric(df.iloc[anom_indices][f], errors="coerce").dropna()
            anom_mean = float(anom_vals.mean()) if len(anom_vals) > 0 else normal_mean
            anom_min = float(anom_vals.min()) if len(anom_vals) > 0 else 0.0
            anom_max = float(anom_vals.max()) if len(anom_vals) > 0 else 0.0
        else:
            anom_mean = normal_mean
            anom_min = float(s_full.min())
            anom_max = float(s_full.max())

        # Count how many times this feature was the primary contributor to an anomaly
        primary_contrib_cnt = 0
        if len(anom_indices) > 0:
            for idx in anom_indices:
                row_contribs = contributions[idx]
                if row_contribs:
                    top_f = max(row_contribs.items(), key=lambda kv: kv[1])[0]
                    if top_f == f:
                        primary_contrib_cnt += 1

        feature_summaries.append({
            "feature": f,
            "overall_mean": round(normal_mean, 3),
            "overall_std": round(normal_std, 3),
            "anomaly_mean": round(anom_mean, 3),
            "anomaly_min": round(anom_min, 3),
            "anomaly_max": round(anom_max, 3),
            "primary_anomaly_flags": primary_contrib_cnt,
        })

    # Time-based frequency breakdown if timestamp column exists
    time_series_summary: Optional[List[Dict[str, Any]]] = None
    if timestamp_column and timestamp_column in df.columns:
        try:
            ts_series = pd.to_datetime(df[timestamp_column], errors="coerce")
            if not ts_series.isna().all():
                temp_df = pd.DataFrame({
                    "timestamp": ts_series,
                    "is_anomaly": is_anomaly,
                }).dropna(subset=["timestamp"])

                # Group by appropriate period (e.g. daily or monthly)
                date_range_days = (temp_df["timestamp"].max() - temp_df["timestamp"].min()).days
                freq = "D" if date_range_days <= 180 else "ME"
                grouped = temp_df.set_index("timestamp").resample(freq).agg(
                    total_count=("is_anomaly", "count"),
                    anomaly_count=("is_anomaly", "sum"),
                ).reset_index()

                time_series_summary = [
                    {
                        "period": row["timestamp"].isoformat(),
                        "total_count": int(row["total_count"]),
                        "anomaly_count": int(row["anomaly_count"]),
                    }
                    for _, row in grouped.head(60).iterrows()
                ]
        except Exception as e:
            logger.warning("Could not compute time series anomaly summary: %s", e)

    return {
        "total_observations": total_obs,
        "anomaly_count": anomaly_cnt,
        "normal_count": normal_cnt,
        "anomaly_percentage": anomaly_pct,
        "severity_counts": {
            "high": high_cnt,
            "medium": med_cnt,
            "low": low_cnt,
        },
        "score_histogram": histogram_data,
        "feature_summaries": feature_summaries,
        "time_series_summary": time_series_summary,
    }


def execute_anomaly_detection(
    db: Session,
    run: AnomalyDetectionRun,
    dataset: Dataset,
    user_id: Optional[uuid.UUID] = None,
) -> AnomalyDetectionRun:
    """
    Executes synchronous or background anomaly detection pipeline.
    """
    start_time = time.time()
    run.status = AnomalyRunStatus.RUNNING
    run.started_at = utc_now()
    run.progress = 0.10
    db.commit()

    try:
        # 1. Load Dataset from Lakehouse Silver Parquet
        parquet_path = _get_silver_parquet_path(dataset)
        if not parquet_path:
            raise AnomalyValidationError(f"Dataset '{dataset.id}' has no processed Silver Parquet artifact.")

        df, is_sampled, _ = _load_dataframe(parquet_path)
        if df.empty:
            raise AnomalyValidationError("Dataset contains zero records.")

        run.progress = 0.25
        db.commit()

        # 2. Validate configuration and features
        val_res = validate_anomaly_detection_request(
            df=df,
            algorithm=run.algorithm,
            selected_features=run.selected_features,
            timestamp_column=run.timestamp_column,
            configuration=run.configuration,
        )
        if not val_res["is_valid"]:
            raise AnomalyValidationError(
                f"Validation failed: {', '.join(val_res['errors'])}",
                errors=val_res["errors"],
            )

        features = val_res["validated_features"]
        timestamp_col = val_res["timestamp_column"]
        run.selected_features = features
        run.timestamp_column = timestamp_col
        run.configuration = val_res["configuration"]

        # Sort chronologically if timestamp exists
        if timestamp_col and timestamp_col in df.columns:
            try:
                df["_parsed_ts"] = pd.to_datetime(df[timestamp_col], errors="coerce")
                df = df.sort_values(by="_parsed_ts").drop(columns=["_parsed_ts"]).reset_index(drop=True)
            except Exception:
                pass

        run.progress = 0.45
        db.commit()

        # 3. Execute Detector
        is_anomaly, scores, contributions, warnings = run_anomaly_detector(
            df=df,
            algorithm=run.algorithm,
            features=features,
            configuration=run.configuration,
        )

        run.progress = 0.70
        db.commit()

        # 4. Classify Severities
        severities = [_classify_severity(scores[i], bool(is_anomaly[i])) for i in range(len(scores))]

        # 5. Compute Summary Metrics
        summary = _compute_summary_metrics(
            df=df,
            is_anomaly=is_anomaly,
            scores=scores,
            severities=severities,
            features=features,
            contributions=contributions,
            timestamp_column=timestamp_col,
        )
        summary["warnings"] = warnings + val_res.get("warnings", [])

        # 6. Save Full Result Parquet in Lakehouse Storage
        annotated_df = df.copy()
        annotated_df["_is_anomaly"] = is_anomaly
        annotated_df["_anomaly_score"] = scores
        annotated_df["_anomaly_severity"] = severities

        storage = get_storage_service()
        storage_key = (
            f"workspaces/{run.workspace_id}/datasets/{dataset.id}/anomaly_runs/{run.id}/results.parquet"
        )
        parquet_buffer = io.BytesIO()
        annotated_df.to_parquet(parquet_buffer, engine="pyarrow", index=False)
        parquet_bytes = parquet_buffer.getvalue()

        storage.save_bytes(parquet_bytes, storage_key)
        run.artifact_storage_key = storage_key

        run.progress = 0.85
        db.commit()

        # 7. Record Top Anomalies into Relational Table (up to 500 for fast queries)
        anom_indices = np.where(is_anomaly == 1)[0]
        # Sort anomalous indices by score descending
        if len(anom_indices) > 0:
            sorted_anom = sorted(anom_indices, key=lambda idx: scores[idx], reverse=True)[:500]
            records_to_add: List[AnomalyResultRecord] = []
            for rank, idx in enumerate(sorted_anom):
                row_vals = {}
                for col in df.columns[:20]:  # Capture key row values
                    v = df.iloc[idx][col]
                    row_vals[col] = _clean_for_json(v)

                identifier_val = None
                if timestamp_col and timestamp_col in df.columns:
                    identifier_val = str(df.iloc[idx][timestamp_col])
                else:
                    identifier_val = f"Row #{idx + 1}"

                row_contribs = {k: float(v) for k, v in contributions[idx].items()}

                rec = AnomalyResultRecord(
                    workspace_id=run.workspace_id,
                    run_id=run.id,
                    record_index=int(idx),
                    record_identifier=identifier_val,
                    anomaly_label=1,
                    anomaly_score=float(scores[idx]),
                    severity=severities[idx],
                    feature_contributions=row_contribs,
                    record_values=row_vals,
                )
                records_to_add.append(rec)

            db.add_all(records_to_add)

        # 8. Complete Run
        run.anomaly_count = summary["anomaly_count"]
        run.total_observations = summary["total_observations"]
        run.anomaly_percentage = summary["anomaly_percentage"]
        run.summary = summary
        run.status = AnomalyRunStatus.COMPLETED
        run.progress = 1.0
        run.completed_at = utc_now()
        db.commit()
        db.refresh(run)

        # 9. Audit Logging
        log_audit_event(
            db=db,
            workspace_id=run.workspace_id,
            actor_id=user_id,
            action="anomaly.detection.completed",
            resource_type="anomaly_detection_run",
            resource_id=str(run.id),
            metadata={
                "dataset_id": str(dataset.id),
                "algorithm": run.algorithm,
                "anomalies_detected": run.anomaly_count,
                "anomaly_percentage": run.anomaly_percentage,
                "duration_seconds": round(time.time() - start_time, 2),
            },
        )

        return run

    except Exception as exc:
        db.rollback()
        logger.error("Anomaly detection failed for run %s: %s", run.id, exc, exc_info=True)
        run.status = AnomalyRunStatus.FAILED
        run.completed_at = utc_now()
        run.error_summary = public_error(exc)
        db.commit()

        log_audit_event(
            db=db,
            workspace_id=run.workspace_id,
            actor_id=user_id,
            action="anomaly.detection.failed",
            resource_type="anomaly_detection_run",
            resource_id=str(run.id),
            metadata={"error": public_error(exc)},
        )
        raise exc


def launch_anomaly_detection_async(
    run_id: uuid.UUID,
    dataset_id: uuid.UUID,
    user_id: Optional[uuid.UUID] = None,
) -> None:
    """
    Background worker task for asynchronous anomaly detection.
    """
    db = SessionLocal()
    try:
        run = db.query(AnomalyDetectionRun).filter(AnomalyDetectionRun.id == run_id).first()
        dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not run or not dataset:
            logger.error("Async anomaly worker: Run or Dataset not found.")
            return

        execute_anomaly_detection(
            db=db,
            run=run,
            dataset=dataset,
            user_id=user_id,
        )
    except Exception as e:
        logger.error("Async anomaly worker exception for run %s: %s", run_id, e)
    finally:
        db.close()
