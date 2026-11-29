"""
Phase 9: Safe Analytical Operation Registry for Natural Language Analytics

Provides an allowlisted, strictly typed execution layer for user queries.
Prevents arbitrary code execution (no eval, no exec, no dynamic SQL) by routing
all operations through verified Pandas and database service routines with
resource constraints.
"""
import math
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import logger
from app.db.models.anomaly import AnomalyDetectionRun, AnomalyResultRecord
from app.db.models.dataset import Dataset
from app.db.models.forecast import ForecastRun, ForecastResultRecord
from app.db.models.ml import TrainedModel


def _clean_val(val: Any) -> Any:
    """Safely converts numpy/pandas scalar types to standard JSON-serializable types."""
    if val is None or pd.isna(val):
        return None
    if isinstance(val, (np.integer, int)):
        return int(val)
    if isinstance(val, (np.floating, float)):
        return round(float(val), 4) if np.isfinite(val) else None
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    return str(val)


class AnalyticalOperationRegistry:
    """
    Registry of safe analytical operations.
    Validates column existence and types before execution.
    """

    @staticmethod
    def describe_dataset(df: pd.DataFrame) -> Dict[str, Any]:
        """Returns verified structural facts about the dataset."""
        total_rows = len(df)
        total_cols = len(df.columns)
        col_summaries: List[Dict[str, Any]] = []

        for col in df.columns:
            series = df[col]
            null_count = int(series.isna().sum())
            null_pct = round((null_count / total_rows) * 100, 2) if total_rows > 0 else 0.0
            unique_count = int(series.nunique())

            col_summaries.append({
                "column": col,
                "data_type": str(series.dtype),
                "null_count": null_count,
                "null_percentage": null_pct,
                "unique_values": unique_count,
            })

        return {
            "operation": "describe_dataset",
            "total_rows": total_rows,
            "total_columns": total_cols,
            "columns": col_summaries,
            "memory_usage_mb": round(df.memory_usage(deep=True).sum() / (1024 * 1024), 2),
        }

    @staticmethod
    def column_summary(df: pd.DataFrame, column: str) -> Dict[str, Any]:
        """Calculates descriptive statistical facts for a single column."""
        if column not in df.columns:
            raise ValueError(f"Column '{column}' does not exist in dataset.")

        series = df[column]
        if pd.api.types.is_numeric_dtype(series):
            clean_s = series.dropna()
            if len(clean_s) == 0:
                return {"operation": "column_summary", "column": column, "error": "Column contains all nulls."}

            return {
                "operation": "column_summary",
                "column": column,
                "data_type": "numeric",
                "count": int(len(clean_s)),
                "null_count": int(series.isna().sum()),
                "mean": _clean_val(clean_s.mean()),
                "std": _clean_val(clean_s.std()),
                "median": _clean_val(clean_s.median()),
                "min": _clean_val(clean_s.min()),
                "max": _clean_val(clean_s.max()),
                "p25": _clean_val(clean_s.quantile(0.25)),
                "p75": _clean_val(clean_s.quantile(0.75)),
            }
        else:
            top_counts = series.value_counts(dropna=False).head(5)
            return {
                "operation": "column_summary",
                "column": column,
                "data_type": "categorical",
                "count": int(len(series.dropna())),
                "null_count": int(series.isna().sum()),
                "unique_values": int(series.nunique()),
                "top_categories": [
                    {"value": str(k), "count": int(v), "percentage": round((v / len(series)) * 100, 2)}
                    for k, v in top_counts.items()
                ],
            }

    @staticmethod
    def aggregate(
        df: pd.DataFrame,
        group_by: str,
        target_column: str,
        aggregation: str = "mean",
        sort_desc: bool = True,
        limit: int = 10,
    ) -> Dict[str, Any]:
        """
        Executes safe group-by aggregation.
        Guarded against excessive cardinality.
        """
        if group_by not in df.columns:
            raise ValueError(f"Group column '{group_by}' does not exist.")
        if target_column not in df.columns:
            raise ValueError(f"Target column '{target_column}' does not exist.")

        agg_fn = aggregation.lower()
        if agg_fn not in ("mean", "sum", "count", "min", "max", "std", "median"):
            raise ValueError(f"Unsupported aggregation: '{aggregation}'")

        if not pd.api.types.is_numeric_dtype(df[target_column]) and agg_fn != "count":
            raise ValueError(f"Target column '{target_column}' is not numeric and cannot use '{agg_fn}'.")

        # Cardinality safeguard
        unique_groups = df[group_by].nunique()
        if unique_groups > 10_000:
            raise ValueError(f"Grouping cardinality ({unique_groups}) exceeds safe limit (10,000).")

        grouped = df.groupby(group_by)[target_column].agg(agg_fn).reset_index()
        grouped = grouped.rename(columns={target_column: f"{agg_fn}_{target_column}"})
        grouped = grouped.sort_values(by=f"{agg_fn}_{target_column}", ascending=not sort_desc)
        
        limit = min(max(1, limit), 100)
        bounded = grouped.head(limit)

        columns = [group_by, f"{agg_fn}_{target_column}"]
        rows = [[_clean_val(r[col]) for col in columns] for _, r in bounded.iterrows()]

        return {
            "operation": "aggregate",
            "group_by": group_by,
            "target_column": target_column,
            "aggregation": agg_fn,
            "total_groups": unique_groups,
            "columns": columns,
            "rows": rows,
            "chart_hint": "bar",
        }

    @staticmethod
    def filter_and_preview(
        df: pd.DataFrame,
        filters: List[Dict[str, Any]],
        columns: Optional[List[str]] = None,
        limit: int = 20,
    ) -> Dict[str, Any]:
        """
        Filters dataframe based on validated conditions without eval or SQL injection.
        """
        filtered = df.copy()

        for cond in filters:
            col = cond.get("column")
            op = cond.get("operator", "eq").lower()
            val = cond.get("value")

            if col not in filtered.columns:
                raise ValueError(f"Filter column '{col}' does not exist.")

            series = filtered[col]
            if op == "eq":
                filtered = filtered[series == val]
            elif op == "ne":
                filtered = filtered[series != val]
            elif op == "gt":
                filtered = filtered[series > float(val)]
            elif op == "gte":
                filtered = filtered[series >= float(val)]
            elif op == "lt":
                filtered = filtered[series < float(val)]
            elif op == "lte":
                filtered = filtered[series <= float(val)]
            elif op == "contains":
                filtered = filtered[series.astype(str).str.contains(str(val), case=False, na=False)]
            elif op == "in" and isinstance(val, list):
                filtered = filtered[series.isin(val)]

        limit = min(max(1, limit), 100)
        sel_cols = [c for c in columns if c in df.columns] if columns else list(df.columns[:8])
        preview_df = filtered[sel_cols].head(limit)

        rows = [[_clean_val(r[c]) for c in sel_cols] for _, r in preview_df.iterrows()]

        return {
            "operation": "filter",
            "matching_rows": len(filtered),
            "total_rows": len(df),
            "columns": sel_cols,
            "rows": rows,
        }

    @staticmethod
    def correlation(df: pd.DataFrame, columns: Optional[List[str]] = None) -> Dict[str, Any]:
        """Calculates pairwise correlation matrix for numerical columns."""
        num_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        if columns:
            num_cols = [c for c in columns if c in num_cols]

        if len(num_cols) < 2:
            raise ValueError("Need at least 2 numerical columns to calculate correlation.")

        corr_matrix = df[num_cols].corr()
        pairs: List[Dict[str, Any]] = []

        for i in range(len(num_cols)):
            for j in range(i + 1, len(num_cols)):
                c1, c2 = num_cols[i], num_cols[j]
                val = corr_matrix.loc[c1, c2]
                if not pd.isna(val):
                    pairs.append({
                        "column_1": c1,
                        "column_2": c2,
                        "correlation": round(float(val), 4),
                        "strength": "strong" if abs(val) >= 0.7 else ("moderate" if abs(val) >= 0.4 else "weak"),
                        "direction": "positive" if val > 0 else "negative",
                    })

        pairs.sort(key=lambda p: abs(p["correlation"]), reverse=True)

        return {
            "operation": "correlation",
            "columns": num_cols,
            "top_correlations": pairs[:15],
            "chart_hint": "heatmap",
        }

    @staticmethod
    def ranking(
        df: pd.DataFrame,
        sort_by: str,
        display_columns: Optional[List[str]] = None,
        ascending: bool = False,
        limit: int = 10,
    ) -> Dict[str, Any]:
        """Ranks dataset observations by a specified column."""
        if sort_by not in df.columns:
            raise ValueError(f"Sort column '{sort_by}' does not exist.")

        limit = min(max(1, limit), 100)
        sorted_df = df.sort_values(by=sort_by, ascending=ascending).head(limit)

        cols = display_columns if display_columns else [sort_by] + [c for c in df.columns if c != sort_by][:5]
        cols = [c for c in cols if c in df.columns]

        rows = [[_clean_val(r[c]) for c in cols] for _, r in sorted_df.iterrows()]

        return {
            "operation": "ranking",
            "sort_by": sort_by,
            "direction": "bottom" if ascending else "top",
            "limit": limit,
            "columns": cols,
            "rows": rows,
            "chart_hint": "table",
        }

    # ── Database Artifact Retrieval Operations ──

    @staticmethod
    def get_ml_summary(db: Session, dataset_id: str) -> Dict[str, Any]:
        """Retrieves best model, task type, validation metrics, and top features."""
        model = db.execute(
            select(TrainedModel)
            .where(TrainedModel.dataset_id == dataset_id)
            .order_by(TrainedModel.created_at.desc())
        ).scalars().first()

        if not model:
            return {
                "operation": "get_ml_summary",
                "has_ml_run": False,
                "message": "No trained machine learning models found for this dataset.",
            }

        return {
            "operation": "get_ml_summary",
            "has_ml_run": True,
            "model_id": str(model.id),
            "algorithm": model.algorithm,
            "task_type": model.task_type,
            "target_column": model.target_column,
            "status": model.status,
            "validation_metrics": model.validation_metrics,
            "test_metrics": model.test_metrics,
            "feature_importance": list(model.feature_importance.items())[:5] if model.feature_importance else [],
        }

    @staticmethod
    def get_anomaly_summary(db: Session, dataset_id: str) -> Dict[str, Any]:
        """Retrieves latest anomaly detection findings."""
        run = db.execute(
            select(AnomalyDetectionRun)
            .where(AnomalyDetectionRun.dataset_id == dataset_id)
            .order_by(AnomalyDetectionRun.created_at.desc())
        ).scalars().first()

        if not run:
            return {
                "operation": "get_anomaly_summary",
                "has_anomaly_run": False,
                "message": "No anomaly detection runs found for this dataset.",
            }

        top_outliers = db.execute(
            select(AnomalyResultRecord)
            .where(AnomalyResultRecord.run_id == run.id)
            .order_by(AnomalyResultRecord.anomaly_score.desc())
            .limit(5)
        ).scalars().all()

        return {
            "operation": "get_anomaly_summary",
            "has_anomaly_run": True,
            "run_id": str(run.id),
            "algorithm": run.algorithm,
            "total_observations": run.total_observations,
            "anomaly_count": run.anomaly_count,
            "anomaly_percentage": run.anomaly_percentage,
            "summary": run.summary,
            "top_flagged_records": [
                {
                    "record_index": r.record_index,
                    "anomaly_score": r.anomaly_score,
                    "severity": r.severity,
                    "contributions": r.feature_contributions,
                }
                for r in top_outliers
            ],
        }

    @staticmethod
    def get_forecast_summary(db: Session, dataset_id: str) -> Dict[str, Any]:
        """Retrieves latest time-series forecast results."""
        run = db.execute(
            select(ForecastRun)
            .where(ForecastRun.dataset_id == dataset_id)
            .order_by(ForecastRun.created_at.desc())
        ).scalars().first()

        if not run:
            return {
                "operation": "get_forecast_summary",
                "has_forecast_run": False,
                "message": "No forecasting runs found for this dataset.",
            }

        forecast_points = db.execute(
            select(ForecastResultRecord)
            .where(ForecastResultRecord.run_id == run.id)
            .where(ForecastResultRecord.point_type == "forecast")
            .order_by(ForecastResultRecord.point_index.asc())
            .limit(10)
        ).scalars().all()

        return {
            "operation": "get_forecast_summary",
            "has_forecast_run": True,
            "run_id": str(run.id),
            "algorithm": run.algorithm,
            "frequency": run.frequency,
            "forecast_horizon": run.forecast_horizon,
            "evaluation_metrics": run.evaluation_metrics,
            "projected_sample": [
                {
                    "timestamp": p.timestamp.isoformat() if p.timestamp else None,
                    "predicted_value": p.predicted_value,
                    "lower_95": p.lower_bound_95,
                    "upper_95": p.upper_bound_95,
                }
                for p in forecast_points
            ],
        }

