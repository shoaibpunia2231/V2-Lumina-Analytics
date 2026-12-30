"""
Phase 10: Report Data Collector.

Extracts, aggregates, and computes actual analytical metrics, distributions,
correlations, models, anomaly runs, forecast horizons, and AI insights
from PostgreSQL and Lakehouse storage without fabricating data.
"""
import uuid
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.db.models.dataset import Dataset
from app.db.models.analysis import AnalysisType
from app.db.models.anomaly import AnomalyResultRecord
from app.db.models.forecast import ForecastResultRecord
from app.db.models.ai import AIInsight, AIExecutiveSummary
from app.services.latest_results import (
    cv_score,
    latest_analysis,
    latest_anomaly_run,
    latest_forecast_run,
    latest_training_run,
    model_evaluation,
    ranked_models,
)
from app.services.profiling_service import _get_silver_parquet_path
from app.services.quality_scoring import score_quality
from app.services.storage import get_storage_service
from app.services.value_repair import repair_types


class ReportDataError(ValueError):
    """The data a report depends on is missing or unreadable."""


class ReportDataBundle:
    """Holds all gathered real analytical data and verified data lineage."""

    def __init__(self):
        self.dataset_info: Optional[Dict[str, Any]] = None
        self.data_preview: Optional[List[Dict[str, Any]]] = None
        self.schema_columns: List[Dict[str, Any]] = []
        self.column_completeness: List[Dict[str, Any]] = []
        self.numeric_stats: List[Dict[str, Any]] = []
        self.categorical_stats: List[Dict[str, Any]] = []
        self.histograms: List[Dict[str, Any]] = []
        self.correlation_matrix: Optional[Dict[str, Any]] = None
        self.profiling: Optional[Dict[str, Any]] = None
        self.quality: Optional[Dict[str, Any]] = None
        self.eda: Optional[Dict[str, Any]] = None
        self.statistics: Optional[Dict[str, Any]] = None
        self.ml_summary: Optional[Dict[str, Any]] = None
        self.anomaly_summary: Optional[Dict[str, Any]] = None
        self.forecast_summary: Optional[Dict[str, Any]] = None
        self.ai_insights: List[Dict[str, Any]] = []
        self.executive_summary: Optional[Dict[str, Any]] = None
        self.lineage: Dict[str, Any] = {}
        self.include_charts: bool = True
        # None means every section; otherwise only the sections chosen for the report.
        self.included_sections: Optional[List[str]] = None

    def wants(self, section_id: str) -> bool:
        return self.included_sections is None or section_id in self.included_sections


def _compute_dataframe_analytics(df: pd.DataFrame, bundle: ReportDataBundle, original: Optional[pd.DataFrame] = None) -> None:
    """
    Computes deterministic quality, distribution, statistical, and correlation analytics on df.
    `original` is the file as uploaded, if df was repaired: quality describes the upload.
    """
    if df is None or len(df) == 0:
        return

    n_rows = len(df)
    n_cols = len(df.columns)
    quality = score_quality(df if original is None else original)

    # Per-column completeness and schema profiling
    col_completeness: List[Dict[str, Any]] = []
    numeric_stats: List[Dict[str, Any]] = []
    categorical_stats: List[Dict[str, Any]] = []
    histograms: List[Dict[str, Any]] = []
    numeric_cols: List[str] = []

    for col in df.columns:
        s = df[col]
        null_cnt = int(s.isna().sum())
        non_null = n_rows - null_cnt
        c_pct = round((non_null / n_rows) * 100.0, 2) if n_rows > 0 else 100.0
        distinct_cnt = int(s.nunique(dropna=True))

        col_completeness.append({
            "column": str(col),
            "dtype": str(s.dtype),
            "non_null": non_null,
            "null_count": null_cnt,
            "distinct_count": distinct_cnt,
            "completeness_pct": c_pct,
        })

        is_bool = pd.api.types.is_bool_dtype(s)
        is_num = pd.api.types.is_numeric_dtype(s) and not is_bool
        if is_num:
            clean = pd.to_numeric(s, errors="coerce").dropna().to_numpy(dtype=float)
            clean = clean[np.isfinite(clean)]
            if len(clean) > 0:
                mean_v = float(np.mean(clean))
                std_v = float(np.std(clean, ddof=1)) if len(clean) > 1 else 0.0
                min_v = float(np.min(clean))
                q1_v = float(np.percentile(clean, 25))
                med_v = float(np.median(clean))
                q3_v = float(np.percentile(clean, 75))
                max_v = float(np.max(clean))
                skew_v = float(pd.Series(clean).skew()) if len(clean) >= 3 and std_v > 0 else 0.0

                numeric_stats.append({
                    "column": str(col),
                    "count": int(len(clean)),
                    "missing": null_cnt,
                    "mean": round(mean_v, 4),
                    "std": round(std_v, 4),
                    "min": round(min_v, 4),
                    "p25": round(q1_v, 4),
                    "median": round(med_v, 4),
                    "p75": round(q3_v, 4),
                    "max": round(max_v, 4),
                    "skewness": round(skew_v, 3),
                })

                if std_v > 0:
                    numeric_cols.append(str(col))
                    if len(histograms) < 6 and min_v < max_v:
                        counts, edges = np.histogram(clean, bins=12)
                        histograms.append({
                            "column": str(col),
                            "mean": round(mean_v, 4),
                            "median": round(med_v, 4),
                            "counts": [int(c) for c in counts],
                            "edges": [round(float(e), 4) for e in edges],
                        })
        elif not pd.api.types.is_datetime64_any_dtype(s):  # single dates are not categories
            vc = s.fillna("Missing").astype(str).value_counts().head(8)
            categorical_stats.append({
                "column": str(col),
                "unique_count": distinct_cnt,
                "top_values": [
                    {
                        "value": str(val),
                        "count": int(cnt),
                        "percentage": round((int(cnt) / n_rows) * 100.0, 1) if n_rows > 0 else 0.0,
                    }
                    for val, cnt in vc.items()
                ],
            })

    bundle.column_completeness = col_completeness
    bundle.numeric_stats = numeric_stats
    bundle.categorical_stats = categorical_stats
    bundle.histograms = histograms
    if not bundle.schema_columns:
        bundle.schema_columns = col_completeness

    bundle.quality = {
        **(bundle.quality or {}),
        "completeness_score": quality["scores"]["completeness"],
        "uniqueness_score": quality["scores"]["uniqueness"],
        "validity_score": quality["scores"]["validity"],
        "consistency_score": quality["scores"]["consistency"],
        "overall_score": quality["scores"]["overall"],
        "formulas": quality["formulas"],
        "duplicate_count": quality["duplicate_rows"],
        "missing_cells_count": quality["missing_cells"],
        "outlier_count": quality["outlier_values"],
        "total_rows": n_rows if original is None else len(original),
        "total_columns": n_cols,
    }

    # Compute correlation matrix across non-constant numeric columns
    if len(numeric_cols) >= 2:
        corr_cols = numeric_cols[:10]
        corr_df = df[corr_cols].apply(pd.to_numeric, errors="coerce").corr(method="pearson")
        matrix: List[List[Optional[float]]] = []
        pairs: List[Dict[str, Any]] = []
        for i, c1 in enumerate(corr_cols):
            row: List[Optional[float]] = []
            for j, c2 in enumerate(corr_cols):
                raw_v = corr_df.loc[c1, c2]
                v = None if pd.isna(raw_v) or not np.isfinite(raw_v) else round(float(raw_v), 4)
                row.append(v)
                if j > i and v is not None:
                    pairs.append({
                        "column_1": c1,
                        "column_2": c2,
                        "correlation": v,
                        "abs_correlation": abs(v),
                    })
            matrix.append(row)
        pairs.sort(key=lambda p: p["abs_correlation"], reverse=True)
        bundle.correlation_matrix = {
            "columns": corr_cols,
            "matrix": matrix,
            "top_pairs": pairs[:8],
        }


def describe_contributions(contributions: Any) -> str:
    """Short text naming the features that contributed most to an anomaly score."""
    if isinstance(contributions, dict):
        ranked = sorted(contributions.items(), key=lambda item: abs(float(item[1] or 0)), reverse=True)
        return "; ".join(f"{name} ({float(value or 0):.2f})" for name, value in ranked[:3])
    return "; ".join(str(item) for item in (contributions or [])[:3])


def _synthesize_deterministic_summary(bundle: ReportDataBundle) -> Dict[str, Any]:
    """Creates an evidence-grounded executive summary if no AI summary record is stored yet."""
    ds = bundle.dataset_info or {}
    ds_name = ds.get("name", "Workspace Dataset")
    rows = ds.get("row_count") or 0
    cols = ds.get("column_count") or len(bundle.schema_columns) or 0
    comp = (bundle.quality or {}).get("completeness_score")
    comp_text = f"{comp:.1f}%" if comp is not None else "not measured"
    dups = (bundle.quality or {}).get("duplicate_count", 0)
    missing_cells = (bundle.quality or {}).get("missing_cells_count", 0)

    summary_parts = [
        f"This report summarizes verified analytical findings for {ds_name} ({rows:,} rows across {cols} columns). "
        f"Dataset completeness is {comp_text} with {missing_cells:,} missing cells and {dups:,} duplicate rows."
    ]
    findings: List[str] = [
        f"Dataset scale: {rows:,} total observations across {len(bundle.numeric_stats)} numeric and {len(bundle.categorical_stats)} categorical features.",
        f"Data quality completeness is {comp_text} ({missing_cells:,} missing cells, {dups:,} exact duplicates).",
    ]
    recommendations: List[str] = []

    if bundle.correlation_matrix and bundle.correlation_matrix.get("top_pairs"):
        top = bundle.correlation_matrix["top_pairs"][0]
        findings.append(
            f"Strongest linear relationship observed between '{top['column_1']}' and '{top['column_2']}' (r = {top['correlation']:.3f})."
        )
        summary_parts.append(
            f"Exploratory correlation analysis highlights '{top['column_1']}' and '{top['column_2']}' as the most correlated pair (r = {top['correlation']:.3f})."
        )

    if bundle.ml_summary and bundle.ml_summary.get("best_model"):
        best = bundle.ml_summary["best_model"]
        metric_name = bundle.ml_summary.get("primary_metric", "score")
        val = best.get("primary_metric_value")
        val_str = f"{val:.4f}" if isinstance(val, (int, float)) else "N/A"
        findings.append(
            f"Top ML model ({best.get('algorithm', 'N/A')}) achieved {metric_name} = {val_str} predicting '{bundle.ml_summary.get('target_column')}'."
        )

    if bundle.anomaly_summary:
        findings.append(
            f"Anomaly detection ({bundle.anomaly_summary.get('algorithm', 'isolation_forest')}) flagged {bundle.anomaly_summary.get('anomaly_count', 0)} anomalous records ({bundle.anomaly_summary.get('anomaly_percentage', 0):.2f}%)."
        )

    if missing_cells > 0:
        recommendations.append("Run an ETL imputation step on columns containing missing values before downstream ML modeling.")
    if dups > 0:
        recommendations.append("Enable deduplication in the Silver ETL pipeline to remove duplicate records.")
    if bundle.correlation_matrix and bundle.correlation_matrix.get("top_pairs"):
        top = bundle.correlation_matrix["top_pairs"][0]
        if abs(top.get("correlation", 0)) >= 0.8:
            recommendations.append(
                f"Evaluate multicollinearity between '{top['column_1']}' and '{top['column_2']}' (r = {top['correlation']:.2f}) during feature selection."
            )
    if not recommendations and bundle.quality:
        recommendations.append("No missing values, duplicate rows or strongly collinear columns were found, so no cleaning step is recommended.")

    return {
        "summary_type": "deterministic_grounded",
        "executive_summary": " ".join(summary_parts),
        "key_findings": findings,
        "recommendations": recommendations,
    }


def collect_report_data(
    db: Session,
    workspace_id: uuid.UUID,
    dataset_id: Optional[uuid.UUID],
    dataset_version: Optional[int] = None,
    included_sections: Optional[List[str]] = None,
    include_ai_summary: bool = True,
    include_ai_insights: bool = True,
    include_charts: bool = True,
    summary_type: str = "executive",
) -> ReportDataBundle:
    """
    Collects real persisted results and live Lakehouse statistics/distributions for all report sections.
    """
    bundle = ReportDataBundle()
    bundle.include_charts = include_charts
    bundle.included_sections = included_sections

    lineage: Dict[str, Any] = {
        "workspace_id": str(workspace_id),
        "analysis_run_ids": [],
        "ml_model_ids": [],
        "anomaly_run_ids": [],
        "forecast_run_ids": [],
        "ai_insight_ids": [],
        "ai_summary_id": None,
    }

    dataset: Optional[Dataset] = None
    ver: Optional[int] = dataset_version
    loaded_df: Optional[pd.DataFrame] = None

    # 1. Dataset Overview & Live DataFrame Loading
    if dataset_id:
        dataset = (
            db.query(Dataset)
            .filter(Dataset.id == dataset_id, Dataset.workspace_id == workspace_id, Dataset.is_deleted.is_(False))
            .first()
        )
        if not dataset:
            raise ReportDataError("The dataset of this report no longer exists.")
        if dataset:
            ver = dataset_version if dataset_version is not None else dataset.active_version
            bundle.dataset_info = {
                "id": str(dataset.id),
                "name": dataset.display_name,
                "file_format": dataset.file_format,
                "row_count": dataset.row_count,
                "column_count": dataset.column_count,
                "version": ver,
                "status": dataset.status,
                "size_bytes": dataset.file_size_bytes,
                "created_at": dataset.created_at.isoformat() if dataset.created_at else None,
            }
            if isinstance(dataset.schema_metadata, list):
                bundle.schema_columns = [
                    {
                        "column": c.get("name", ""),
                        "dtype": c.get("type", "unknown"),
                        "null_count": c.get("null_count", 0),
                        "non_null": (dataset.row_count or 0) - int(c.get("null_count", 0) or 0),
                        "distinct_count": c.get("distinct_count", 0),
                        "completeness_pct": round(
                            (((dataset.row_count or 0) - int(c.get("null_count", 0) or 0)) / dataset.row_count) * 100.0, 2
                        ) if dataset.row_count else 100.0,
                    }
                    for c in dataset.schema_metadata
                    if isinstance(c, dict) and c.get("name")
                ]

            lineage["dataset_id"] = str(dataset.id)
            lineage["dataset_name"] = dataset.display_name
            lineage["dataset_version"] = ver

            try:
                storage = get_storage_service()
                parquet_path = _get_silver_parquet_path(dataset, storage)
                if parquet_path:
                    loaded_df = pd.read_parquet(parquet_path)
                elif dataset.storage_key and storage.exists(dataset.storage_key):
                    local_path = storage.get_local_path(dataset.storage_key)
                    if dataset.file_format == "csv":
                        loaded_df = pd.read_csv(local_path)
                    elif dataset.file_format in ("xlsx", "xls"):
                        loaded_df = pd.read_excel(local_path)
                    elif dataset.file_format == "json":
                        loaded_df = pd.read_json(local_path)
                    else:
                        loaded_df = pd.read_parquet(local_path)
            except (OSError, ValueError) as exc:
                raise ReportDataError(
                    f"The stored file of dataset '{dataset.display_name}' could not be read, so no report was produced."
                ) from exc

            if loaded_df is not None:
                bundle.data_preview = loaded_df.head(10).to_dict(orient="records")
                # Numbers and dates that a stray row turned into text get their type back.
                _compute_dataframe_analytics(repair_types(loaded_df)[0], bundle, original=loaded_df)
            elif dataset.preview_data:
                bundle.data_preview = dataset.preview_data[:10]

    # 2. Profiling & Data Quality (stored AnalysisResult uses `.result`)
    if dataset:
        profiling_res = latest_analysis(db, workspace_id, dataset.id, ver, AnalysisType.PROFILING)
        if profiling_res and profiling_res.result:
            bundle.profiling = profiling_res.result
            lineage["analysis_run_ids"].append(str(profiling_res.id))

        quality_res = latest_analysis(db, workspace_id, dataset.id, ver, AnalysisType.QUALITY)
        if quality_res and quality_res.result:
            # Scores computed from the data above win over anything stored under the same name.
            bundle.quality = {**quality_res.result, **(bundle.quality or {})}
            lineage["analysis_run_ids"].append(str(quality_res.id))

        # 3. EDA & Statistical Analysis
        eda_res = latest_analysis(db, workspace_id, dataset.id, ver, AnalysisType.EDA)
        if eda_res and eda_res.result:
            bundle.eda = eda_res.result
            lineage["analysis_run_ids"].append(str(eda_res.id))

        stats_res = latest_analysis(db, workspace_id, dataset.id, ver, AnalysisType.STATISTICAL)
        if stats_res and stats_res.result:
            bundle.statistics = stats_res.result
            lineage["analysis_run_ids"].append(str(stats_res.id))

    run_dataset_id = dataset.id if dataset else None

    # 4. Machine Learning
    latest_ml_run = latest_training_run(db, workspace_id, run_dataset_id, ver)
    if latest_ml_run:
        models = ranked_models(db, latest_ml_run)
        best = models[0] if models else None
        evaluation = model_evaluation(db, best) if best else None
        bundle.ml_summary = {
            "run_id": str(latest_ml_run.id),
            "task_type": latest_ml_run.task_type,
            "target_column": latest_ml_run.target_column,
            "feature_columns": [
                item["feature"] for item in ((best.feature_importance if best else None) or [])
            ],
            "primary_metric": (best.validation_metrics or {}).get("metric") if best else None,
            "models_evaluated_count": len(models),
            "best_model": {
                "id": str(best.id),
                "algorithm": best.algorithm,
                "primary_metric_value": cv_score(best),
                "hyperparameters": best.selected_parameters or {},
                "feature_importances": {
                    item["feature"]: item["importance"] for item in (best.feature_importance or [])
                },
            } if best else None,
            "leaderboard": [
                {
                    "algorithm": m.algorithm,
                    "primary_metric_value": cv_score(m),
                    "training_time_seconds": m.training_duration_seconds,
                }
                for m in models
            ],
            "evaluation_metrics": (evaluation.metrics if evaluation else (best.test_metrics if best else None)) or {},
        }
        lineage["ml_model_ids"] = [str(m.id) for m in models]

    # 5. Anomaly Detection
    latest_anomaly = latest_anomaly_run(db, workspace_id, run_dataset_id, ver)
    if latest_anomaly:
        top_records = (
            db.query(AnomalyResultRecord)
            .filter(AnomalyResultRecord.run_id == latest_anomaly.id)
            .order_by(desc(AnomalyResultRecord.anomaly_score))
            .limit(10)
            .all()
        )
        bundle.anomaly_summary = {
            "run_id": str(latest_anomaly.id),
            "algorithm": latest_anomaly.algorithm,
            "feature_columns": latest_anomaly.selected_features,
            "total_observations": latest_anomaly.total_observations,
            "anomaly_count": latest_anomaly.anomaly_count,
            "anomaly_percentage": latest_anomaly.anomaly_percentage,
            "severity_distribution": (latest_anomaly.summary or {}).get("severity_counts") or {},
            "top_anomalies": [
                {
                    "row_index": record.record_index,
                    "score": record.anomaly_score,
                    "severity": record.severity,
                    "details": describe_contributions(record.feature_contributions),
                }
                for record in top_records
            ],
        }
        lineage["anomaly_run_ids"] = [str(latest_anomaly.id)]

    # 6. Forecasting: the last observed values followed by every forecast point
    latest_forecast = latest_forecast_run(db, workspace_id, run_dataset_id, ver)
    if latest_forecast:
        points = (
            db.query(ForecastResultRecord)
            .filter(ForecastResultRecord.run_id == latest_forecast.id)
            .order_by(ForecastResultRecord.timestamp.asc())
            .all()
        )
        observed = [p for p in points if p.point_type == "historical"][-30:]
        forecast = [p for p in points if p.point_type != "historical"]
        bundle.forecast_summary = {
            "run_id": str(latest_forecast.id),
            "algorithm": latest_forecast.algorithm,
            "target_column": latest_forecast.target_column,
            "timestamp_column": latest_forecast.timestamp_column,
            "forecast_horizon": latest_forecast.forecast_horizon,
            "frequency": latest_forecast.frequency,
            "evaluation_metrics": latest_forecast.evaluation_metrics,
            "predictions_sample": [
                {
                    "timestamp": p.timestamp.isoformat() if p.timestamp else None,
                    "point_type": p.point_type,
                    "actual_value": p.actual_value,
                    "forecast_value": p.predicted_value,
                    "lower_bound": p.lower_bound,
                    "upper_bound": p.upper_bound,
                }
                for p in observed + forecast
            ],
        }
        lineage["forecast_run_ids"] = [str(latest_forecast.id)]

    # 7. AI Insights (uses `grounded_facts`)
    if include_ai_insights and dataset:
        insights = (
            db.query(AIInsight)
            .filter(
                AIInsight.workspace_id == workspace_id,
                AIInsight.dataset_id == dataset.id,
                AIInsight.dataset_version == ver,
            )
            .order_by(desc(AIInsight.created_at))
            .limit(12)
            .all()
        )
        bundle.ai_insights = [
            {
                "id": str(ins.id),
                "category": ins.category,
                "title": ins.title,
                "summary": ins.summary,
                "details": ins.details,
                "business_implications": ins.business_implications,
                "recommended_action": ins.recommended_action,
                "evidence_strength": ins.evidence_strength,
                "facts": ins.grounded_facts,
            }
            for ins in insights
        ]
        lineage["ai_insight_ids"] = [str(ins.id) for ins in insights]

    # 8. AI Executive Summary (uses `content` & `evidence_references`, with deterministic fallback)
    if include_ai_summary and dataset:
        exec_sum = (
            db.query(AIExecutiveSummary)
            .filter(
                AIExecutiveSummary.workspace_id == workspace_id,
                AIExecutiveSummary.dataset_id == dataset.id,
                AIExecutiveSummary.dataset_version == ver,
                AIExecutiveSummary.summary_type == summary_type,
            )
            .order_by(desc(AIExecutiveSummary.created_at))
            .first()
        )
        if exec_sum:
            findings_list = []
            for f in (exec_sum.key_findings or []):
                findings_list.append(f.get("finding", str(f)) if isinstance(f, dict) else str(f))
            bundle.executive_summary = {
                "id": str(exec_sum.id),
                "summary_type": exec_sum.summary_type,
                "executive_summary": exec_sum.content,
                "key_findings": findings_list,
                "limitations": exec_sum.limitations,
                "citations": exec_sum.evidence_references,
            }
            lineage["ai_summary_id"] = str(exec_sum.id)
        else:
            bundle.executive_summary = _synthesize_deterministic_summary(bundle)

    bundle.lineage = lineage
    return bundle
