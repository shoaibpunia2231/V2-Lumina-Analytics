"""
Phase 6: Statistical Analysis Engine Orchestrator

Integrates with Phase 3/4 storage, Lakehouse Silver Parquet artifacts,
and Phase 2 RBAC & audit infrastructure.
Orchestrates:
- Silver Parquet loading & bounded sampling
- Synchronous or background asynchronous execution
- Result persistence into analysis_results table with strict version association
- Audit logging for statistical operations
"""
import asyncio
import time
from typing import Any, Dict, List, Optional
import uuid

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import public_error
from app.core.logging import logger
from app.db.base import utc_now
from app.db.models.analysis import AnalysisResult, AnalysisStatus, AnalysisType
from app.db.models.dataset import Dataset, DatasetStatus
from app.db.models.user import User
from app.db.session import SessionLocal
from app.services.audit_service import log_audit_event
from app.services.profiling_service import (
    _get_silver_parquet_path,
    _load_dataframe,
)
from app.services.statistics.confidence_intervals import (
    compute_bootstrap_ci,
    compute_mean_ci,
    compute_proportion_ci,
    compute_two_means_ci,
    compute_two_proportions_ci,
)
from app.services.statistics.correlations import compute_advanced_correlation
from app.services.statistics.descriptive import compute_descriptive_statistics
from app.services.statistics.distributions import (
    analyze_probability_distribution,
    fit_theoretical_distribution,
)
from app.services.statistics.group_comparisons import run_group_comparison
from app.services.statistics.hypothesis_tests import run_hypothesis_test
from app.services.statistics.regression import run_linear_regression


def execute_statistical_computation(
    df: pd.DataFrame,
    analysis_category: str,
    params: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Executes core statistical calculation in memory on the prepared DataFrame.
    Guaranteed to run without external AI keys.
    """
    cat = analysis_category.lower().strip()

    if cat in ("descriptive", "descriptive_statistics"):
        columns = params.get("columns")
        percentiles = params.get("percentiles")
        return compute_descriptive_statistics(df, columns=columns, percentiles=percentiles)

    elif cat in ("distribution", "distribution_analysis"):
        col = params["column"]
        bins = params.get("bins", 30)
        return analyze_probability_distribution(df[col], col_name=col, bins=bins)

    elif cat in ("distribution_fit", "theoretical_distribution"):
        col = params["column"]
        dist_name = params.get("distribution", "norm")
        return fit_theoretical_distribution(df[col], col_name=col, distribution_name=dist_name)

    elif cat in ("confidence_interval", "confidence_intervals"):
        ci_type = params.get("ci_type", "mean").lower()
        conf_level = params.get("confidence_level", 0.95)

        if ci_type == "mean":
            col = params["column"]
            clean_arr = pd.to_numeric(df[col], errors="coerce").dropna().to_numpy(dtype=float)
            method = params.get("method", "t")
            return compute_mean_ci(clean_arr, confidence_level=conf_level, method=method, col_name=col)

        elif ci_type == "proportion":
            successes = int(params["success_count"])
            total = int(params["total_count"])
            method = params.get("method", "wilson")
            return compute_proportion_ci(successes, total, confidence_level=conf_level, method=method)

        elif ci_type == "two_means":
            col1 = params["column_1"]
            col2 = params["column_2"]
            arr1 = pd.to_numeric(df[col1], errors="coerce").dropna().to_numpy(dtype=float)
            arr2 = pd.to_numeric(df[col2], errors="coerce").dropna().to_numpy(dtype=float)
            equal_var = params.get("equal_var", False)
            paired = params.get("paired", False)
            return compute_two_means_ci(
                arr1, arr2, confidence_level=conf_level, equal_var=equal_var, paired=paired, label1=col1, label2=col2
            )

        elif ci_type == "two_proportions":
            k1 = int(params["successes_1"])
            n1 = int(params["total_1"])
            k2 = int(params["successes_2"])
            n2 = int(params["total_2"])
            return compute_two_proportions_ci(k1, n1, k2, n2, confidence_level=conf_level)

        elif ci_type == "bootstrap":
            col = params["column"]
            clean_arr = pd.to_numeric(df[col], errors="coerce").dropna().to_numpy(dtype=float)
            stat = params.get("statistic", "mean")
            iters = params.get("iterations", 1000)
            seed = params.get("random_seed", 42)
            return compute_bootstrap_ci(
                clean_arr, statistic=stat, confidence_level=conf_level, iterations=iters, random_seed=seed, col_name=col
            )
        else:
            raise ValueError(f"Unsupported confidence interval type: '{ci_type}'.")

    elif cat in ("hypothesis_test", "hypothesis_tests"):
        test_type = params["test_type"]
        test_params = dict(params)

        # Resolve column names to NumPy arrays if specified as column names
        if test_params.get("column") and test_params["column"] in df.columns:
            col = test_params["column"]
            test_params["data"] = pd.to_numeric(df[col], errors="coerce").dropna().to_numpy(dtype=float)
            test_params["col_name"] = col

        if test_params.get("column_1") and test_params.get("column_2"):
            col1 = test_params["column_1"]
            col2 = test_params["column_2"]
            if col1 in df.columns and col2 in df.columns:
                test_params["group1"] = pd.to_numeric(df[col1], errors="coerce").dropna().to_numpy(dtype=float)
                test_params["group2"] = pd.to_numeric(df[col2], errors="coerce").dropna().to_numpy(dtype=float)
                test_params["label1"] = col1
                test_params["label2"] = col2

        if test_params.get("contingency_columns") and isinstance(test_params["contingency_columns"], list):
            cols = test_params["contingency_columns"]
            if len(cols) == 2 and cols[0] in df.columns and cols[1] in df.columns:
                crosstab = pd.crosstab(df[cols[0]], df[cols[1]]).to_numpy()
                test_params["contingency_table"] = crosstab

        return run_hypothesis_test(test_type, test_params)

    elif cat in ("correlation", "correlations"):
        cols = params.get("columns")
        method = params.get("method", "pearson")
        policy = params.get("missing_policy", "pairwise")
        conf_level = params.get("confidence_level", 0.95)
        return compute_advanced_correlation(
            df, columns=cols, method=method, missing_policy=policy, confidence_level=conf_level
        )

    elif cat in ("regression", "linear_regression"):
        target_col = params["target_column"]
        feature_cols = params["feature_columns"]
        conf_level = params.get("confidence_level", 0.95)
        return run_linear_regression(
            df, target_column=target_col, feature_columns=feature_cols, confidence_level=conf_level
        )

    elif cat in ("group_comparison", "group_comparisons"):
        val_col = params["value_column"]
        grp_col = params["group_column"]
        test_type = params.get("test_type", "auto")
        post_hoc = params.get("run_post_hoc", False)
        ph_method = params.get("post_hoc_method", "holm")
        conf_level = params.get("confidence_level", 0.95)
        return run_group_comparison(
            df,
            value_column=val_col,
            group_column=grp_col,
            test_type=test_type,
            run_post_hoc=post_hoc,
            post_hoc_method=ph_method,
            confidence_level=conf_level,
        )

    else:
        raise ValueError(f"Unknown statistical analysis category: '{analysis_category}'.")


def run_statistical_analysis(
    dataset: Dataset,
    analysis_category: str,
    params: Dict[str, Any],
    db: Session,
    user_id: Optional[uuid.UUID] = None,
    record_id: Optional[uuid.UUID] = None,
) -> AnalysisResult:
    """
    Executes a statistical analysis synchronously or as part of a background worker.
    Loads Silver Parquet, computes results, and updates/persists AnalysisResult.
    """
    start_time = time.time()

    # 1. Resolve Silver Parquet path
    parquet_path = _get_silver_parquet_path(dataset)
    if parquet_path is None:
        raise ValueError(f"No Silver Parquet artifact found for dataset {dataset.id}.")

    # 2. Extract requested columns if specified
    req_cols = None
    if params.get("columns") and isinstance(params["columns"], list):
        req_cols = params["columns"]
    elif params.get("column") and isinstance(params["column"], str):
        req_cols = [params["column"]]
    elif params.get("column_1") and params.get("column_2"):
        req_cols = [params["column_1"], params["column_2"]]
    elif params.get("target_column") and params.get("feature_columns"):
        req_cols = [params["target_column"]] + params["feature_columns"]
    elif params.get("value_column") and params.get("group_column"):
        req_cols = [params["value_column"], params["group_column"]]
    elif params.get("contingency_columns") and isinstance(params["contingency_columns"], list):
        req_cols = params["contingency_columns"]

    # 3. Load DataFrame
    df, is_sampled, sample_size = _load_dataframe(parquet_path, columns=req_cols)

    # 4. Perform computation
    try:
        res_data = execute_statistical_computation(df, analysis_category, params)
        res_data["is_sampled"] = is_sampled
        if is_sampled and sample_size is not None:
            res_data["sample_size"] = sample_size
        elif res_data.get("sample_size") is None:
            res_data["sample_size"] = len(df)
        execution_status = AnalysisStatus.COMPLETED
        error_msg = None
    except Exception as exc:
        logger.exception("Statistical analysis failed for dataset %s: %s", dataset.id, exc)
        res_data = {}
        execution_status = AnalysisStatus.FAILED
        error_msg = public_error(exc)

    duration = round(time.time() - start_time, 3)
    completed_time = utc_now()

    # 5. Persist or update AnalysisResult
    if record_id:
        record = db.query(AnalysisResult).filter(AnalysisResult.id == record_id).first()
        if record:
            record.status = execution_status
            record.result = res_data
            record.warnings = res_data.get("warnings", [])
            record.error_message = error_msg
            record.duration_seconds = duration
            record.completed_at = completed_time
            record.is_sampled = is_sampled
            record.sample_size = sample_size
            db.commit()
            db.refresh(record)
            return record

    record = AnalysisResult(
        id=record_id or uuid.uuid4(),
        dataset_id=dataset.id,
        workspace_id=dataset.workspace_id,
        created_by_id=user_id,
        analysis_type=AnalysisType.STATISTICAL,
        status=execution_status,
        dataset_version=dataset.active_version,
        config={"analysis_category": analysis_category, **params},
        result=res_data,
        warnings=res_data.get("warnings", []),
        error_message=error_msg,
        is_sampled=is_sampled,
        sample_size=sample_size,
        duration_seconds=duration,
        completed_at=completed_time,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def launch_statistical_analysis_async(
    analysis_id: uuid.UUID,
    dataset_id: uuid.UUID,
    analysis_category: str,
    params: Dict[str, Any],
    user_id: Optional[uuid.UUID] = None,
) -> None:
    """
    Background task worker function for long-running statistical calculations.
    Uses its own isolated SessionLocal to safely commit outside the request scope.
    """
    db = SessionLocal()
    try:
        # Update status to RUNNING
        record = db.query(AnalysisResult).filter(AnalysisResult.id == analysis_id).first()
        if record:
            record.status = AnalysisStatus.RUNNING
            db.commit()

        dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not dataset:
            if record:
                record.status = AnalysisStatus.FAILED
                record.error_message = "Dataset not found during async execution."
                record.completed_at = utc_now()
                db.commit()
            return

        run_statistical_analysis(
            dataset=dataset,
            analysis_category=analysis_category,
            params=params,
            db=db,
            user_id=user_id,
            record_id=analysis_id,
        )
    except Exception as exc:
        logger.exception("Background statistical analysis %s crashed: %s", analysis_id, exc)
        try:
            record = db.query(AnalysisResult).filter(AnalysisResult.id == analysis_id).first()
            if record:
                record.status = AnalysisStatus.FAILED
                record.error_message = f"Background execution failed: {public_error(exc)}"
                record.completed_at = utc_now()
                db.commit()
        except Exception:
            pass
    finally:
        db.close()
