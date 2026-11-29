"""
Phase 6: Descriptive Statistics Service

Provides rigorous descriptive summaries across numeric, categorical, and datetime columns.
- Numeric: Count, missing, mean, median, mode, min/max, range, variance (ddof=1), std,
           SEM, Q1, Q3, IQR, configurable percentiles, skewness (Fisher-Pearson, bias=False),
           kurtosis (Fisher excess kurtosis where normal = 0, bias=False), sum, CV.
- Categorical: Count, missing, distinct count, top frequencies, mode, proportions.
- Datetime: Start date, end date, temporal span (days), frequency distribution.
- Edge cases: Empty columns, constant variables, single-observation datasets, NaNs/Infs.
"""
import math
from typing import Any, Dict, List, Optional, Union

import numpy as np
import pandas as pd
from scipy import stats

from app.core.logging import logger
from app.services.profiling_service import _classify_column_type, _safe_float, _safe_int
from app.services.statistics.assumptions import (
    AssumptionCheckResult,
    AssumptionStatus,
    check_sample_size,
    derive_overall_status,
    validate_numeric_series,
)


def compute_numeric_summary(
    series: pd.Series,
    col_name: str,
    percentiles: Optional[List[float]] = None,
) -> Dict[str, Any]:
    """
    Computes mathematically rigorous descriptive statistics for a numeric column.
    """
    default_pcts = [1.0, 5.0, 10.0, 25.0, 50.0, 75.0, 90.0, 95.0, 99.0]
    target_pcts = sorted(list(set(percentiles or default_pcts)))
    # Validate percentiles are in [0, 100]
    target_pcts = [p for p in target_pcts if 0.0 <= p <= 100.0]

    total_count = len(series)
    numeric_s = pd.to_numeric(series, errors="coerce")
    clean = numeric_s[np.isfinite(numeric_s.to_numpy(dtype=float, na_value=np.nan))].to_numpy(dtype=float)
    valid_count = len(clean)
    missing_count = total_count - valid_count
    missing_percentage = _safe_float((missing_count / total_count * 100.0) if total_count > 0 else 0.0)

    warnings: List[str] = []
    checks: List[AssumptionCheckResult] = []

    # Handle empty/insufficient data
    if valid_count == 0:
        warnings.append(f"Column '{col_name}' contains no valid numeric values.")
        checks.append(
            AssumptionCheckResult(
                name="Valid Observations",
                passed=False,
                status=AssumptionStatus.INSUFFICIENT_DATA,
                details="Zero valid finite observations.",
                recommendation="Ensure column contains valid numeric data.",
            )
        )
        return {
            "column_name": col_name,
            "column_type": "numeric",
            "total_count": total_count,
            "valid_count": 0,
            "missing_count": missing_count,
            "missing_percentage": missing_percentage,
            "mean": None,
            "median": None,
            "mode": None,
            "min": None,
            "max": None,
            "range": None,
            "variance": None,
            "std": None,
            "sem": None,
            "q1": None,
            "q3": None,
            "iqr": None,
            "percentiles": {},
            "skewness": None,
            "kurtosis": None,
            "kurtosis_convention": "Fisher's excess kurtosis (normal distribution = 0.0, bias-corrected)",
            "sum": None,
            "coefficient_of_variation": None,
            "assumption_checks": [c.to_dict() for c in checks],
            "status": derive_overall_status(checks, warnings),
            "warnings": warnings,
        }

    # Basic metrics
    val_min = float(np.min(clean))
    val_max = float(np.max(clean))
    val_range = val_max - val_min
    val_sum = float(np.sum(clean))
    val_mean = float(np.mean(clean))
    val_median = float(np.median(clean))

    # Variance and standard deviation (sample, ddof=1)
    if valid_count > 1:
        val_variance = float(np.var(clean, ddof=1))
        val_std = float(np.std(clean, ddof=1))
        val_sem = float(val_std / math.sqrt(valid_count))
    else:
        val_variance = None
        val_std = None
        val_sem = None
        warnings.append(f"Column '{col_name}' has n=1; variance, standard deviation, and SEM are undefined.")

    # Quartiles and percentiles
    q1 = float(np.percentile(clean, 25.0))
    q3 = float(np.percentile(clean, 75.0))
    iqr = q3 - q1

    pct_dict: Dict[str, Optional[float]] = {}
    for p in target_pcts:
        p_val = float(np.percentile(clean, p))
        pct_dict[f"p{int(p) if p.is_integer() else p}"] = _safe_float(p_val)

    # Skewness (Fisher-Pearson standardized moment, bias=False for sample)
    if valid_count >= 3 and val_std is not None and val_std > 0:
        val_skew = float(stats.skew(clean, bias=False))
    else:
        val_skew = None
        if valid_count < 3:
            warnings.append(f"Sample size ({valid_count}) too small for skewness calculation (requires n >= 3).")
        elif val_std == 0:
            warnings.append(f"Column '{col_name}' is constant; skewness is undefined for zero variance.")

    # Kurtosis (Fisher's excess kurtosis, normal = 0.0, bias=False for sample)
    if valid_count >= 4 and val_std is not None and val_std > 0:
        val_kurt = float(stats.kurtosis(clean, fisher=True, bias=False))
    else:
        val_kurt = None
        if valid_count < 4:
            warnings.append(f"Sample size ({valid_count}) too small for kurtosis calculation (requires n >= 4).")
        elif val_std == 0:
            warnings.append(f"Column '{col_name}' is constant; kurtosis is undefined for zero variance.")

    # Mode: where meaningful (e.g. discrete numbers or counts)
    mode_val: Optional[float] = None
    if valid_count > 0:
        mode_res = stats.mode(clean, keepdims=True)
        if hasattr(mode_res, "count") and mode_res.count[0] > 1:
            mode_val = _safe_float(mode_res.mode[0])

    # Coefficient of Variation (CV = std / mean, meaningful only when mean != 0 and data is strictly positive ratio-scale)
    val_cv: Optional[float] = None
    if val_std is not None and val_mean != 0:
        if val_min < 0:
            warnings.append(
                f"Column '{col_name}' contains negative values; coefficient of variation is not ratio-scale meaningful."
            )
        else:
            val_cv = val_std / abs(val_mean)

    # Constant column check
    if val_min == val_max:
        checks.append(
            AssumptionCheckResult(
                name="Variance Check",
                passed=False,
                status=AssumptionStatus.VALID_WITH_WARNINGS,
                details=f"Column '{col_name}' is constant ({val_min}). Variance is zero.",
                recommendation="Constant columns have no informational variability.",
            )
        )
    else:
        checks.append(check_sample_size(valid_count, min_required=2, recommended=30))

    return {
        "column_name": col_name,
        "column_type": "numeric",
        "total_count": total_count,
        "valid_count": valid_count,
        "missing_count": missing_count,
        "missing_percentage": missing_percentage,
        "mean": _safe_float(val_mean),
        "median": _safe_float(val_median),
        "mode": mode_val,
        "min": _safe_float(val_min),
        "max": _safe_float(val_max),
        "range": _safe_float(val_range),
        "variance": _safe_float(val_variance),
        "std": _safe_float(val_std),
        "sem": _safe_float(val_sem),
        "q1": _safe_float(q1),
        "q3": _safe_float(q3),
        "iqr": _safe_float(iqr),
        "percentiles": pct_dict,
        "skewness": _safe_float(val_skew),
        "kurtosis": _safe_float(val_kurt),
        "kurtosis_convention": "Fisher's excess kurtosis (normal distribution = 0.0, bias-corrected)",
        "sum": _safe_float(val_sum),
        "coefficient_of_variation": _safe_float(val_cv),
        "assumption_checks": [c.to_dict() for c in checks],
        "status": derive_overall_status(checks, warnings),
        "warnings": warnings,
    }


def compute_categorical_summary(
    series: pd.Series,
    col_name: str,
    top_n: int = 50,
) -> Dict[str, Any]:
    """
    Computes observation counts, distinct counts, frequency distribution, and proportions for categorical columns.
    """
    total_count = len(series)
    missing_count = int(series.isnull().sum())
    valid_count = total_count - missing_count
    missing_percentage = _safe_float((missing_count / total_count * 100.0) if total_count > 0 else 0.0)

    clean_series = series.dropna().astype(str)
    distinct_count = int(clean_series.nunique())

    warnings: List[str] = []
    checks: List[AssumptionCheckResult] = []

    if valid_count == 0:
        warnings.append(f"Categorical column '{col_name}' contains no valid observations.")
        return {
            "column_name": col_name,
            "column_type": "categorical",
            "total_count": total_count,
            "valid_count": 0,
            "missing_count": missing_count,
            "missing_percentage": missing_percentage,
            "distinct_count": 0,
            "most_frequent_category": None,
            "frequency_distribution": [],
            "proportions": {},
            "assumption_checks": [],
            "status": AssumptionStatus.INSUFFICIENT_DATA,
            "warnings": warnings,
        }

    val_counts = clean_series.value_counts()
    most_frequent = str(val_counts.index[0]) if len(val_counts) > 0 else None

    # Frequency distribution and proportions
    freq_dist: List[Dict[str, Any]] = []
    props: Dict[str, float] = {}
    top_items = val_counts.head(top_n)

    for val, count in top_items.items():
        prop = count / valid_count if valid_count > 0 else 0.0
        prop_f = _safe_float(prop)
        freq_dist.append({
            "category": str(val),
            "count": int(count),
            "proportion": prop_f,
            "percentage": _safe_float(prop * 100.0),
        })
        props[str(val)] = prop_f

    other_count = int(val_counts.iloc[top_n:].sum()) if len(val_counts) > top_n else 0
    if other_count > 0:
        other_prop = other_count / valid_count
        freq_dist.append({
            "category": "_other_",
            "count": other_count,
            "proportion": _safe_float(other_prop),
            "percentage": _safe_float(other_prop * 100.0),
        })

    if distinct_count == 1:
        warnings.append(f"Column '{col_name}' contains only one distinct category ('{most_frequent}').")

    return {
        "column_name": col_name,
        "column_type": "categorical",
        "total_count": total_count,
        "valid_count": valid_count,
        "missing_count": missing_count,
        "missing_percentage": missing_percentage,
        "distinct_count": distinct_count,
        "most_frequent_category": most_frequent,
        "frequency_distribution": freq_dist,
        "proportions": props,
        "assumption_checks": [c.to_dict() for c in checks],
        "status": derive_overall_status(checks, warnings),
        "warnings": warnings,
    }


def compute_datetime_summary(
    series: pd.Series,
    col_name: str,
) -> Dict[str, Any]:
    """
    Computes temporal coverage (start, end, duration) and observation distribution over time.
    """
    total_count = len(series)
    dt_series = pd.to_datetime(series, errors="coerce")
    clean = dt_series.dropna()
    valid_count = len(clean)
    missing_count = total_count - valid_count
    missing_percentage = _safe_float((missing_count / total_count * 100.0) if total_count > 0 else 0.0)

    warnings: List[str] = []

    if valid_count == 0:
        warnings.append(f"Datetime column '{col_name}' contains no parseable datetime values.")
        return {
            "column_name": col_name,
            "column_type": "datetime",
            "total_count": total_count,
            "valid_count": 0,
            "missing_count": missing_count,
            "missing_percentage": missing_percentage,
            "min_timestamp": None,
            "max_timestamp": None,
            "duration_days": None,
            "temporal_distribution": [],
            "status": AssumptionStatus.INSUFFICIENT_DATA,
            "warnings": warnings,
        }

    dt_min = clean.min()
    dt_max = clean.max()
    span_days = (dt_max - dt_min).total_seconds() / 86400.0

    # Aggregate by sensible frequency (daily, monthly, yearly)
    if span_days <= 90:
        freq = "D"
    elif span_days <= 1825:
        freq = "M"
    else:
        freq = "Y"

    try:
        counts = clean.dt.to_period(freq).value_counts().sort_index()
        temp_dist = [
            {"period": str(p), "count": int(c)}
            for p, c in counts.items()
        ]
    except Exception:
        temp_dist = []

    return {
        "column_name": col_name,
        "column_type": "datetime",
        "total_count": total_count,
        "valid_count": valid_count,
        "missing_count": missing_count,
        "missing_percentage": missing_percentage,
        "min_timestamp": dt_min.isoformat(),
        "max_timestamp": dt_max.isoformat(),
        "duration_days": _safe_float(span_days),
        "aggregation_frequency": freq,
        "temporal_distribution": temp_dist,
        "status": AssumptionStatus.VALID,
        "warnings": warnings,
    }


def compute_descriptive_statistics(
    df: pd.DataFrame,
    columns: Optional[List[str]] = None,
    percentiles: Optional[List[float]] = None,
) -> Dict[str, Any]:
    """
    Orchestrates full descriptive statistics computation across selected columns.
    """
    target_cols = columns or list(df.columns)
    column_summaries: Dict[str, Any] = {}
    overall_warnings: List[str] = []

    if len(df) == 0:
        return {
            "row_count": 0,
            "column_count": len(target_cols),
            "columns": {},
            "status": AssumptionStatus.INSUFFICIENT_DATA,
            "warnings": ["Dataset contains zero rows."],
        }

    for col in target_cols:
        if col not in df.columns:
            overall_warnings.append(f"Column '{col}' does not exist in dataset.")
            continue

        series = df[col]
        col_type = _classify_column_type(series)

        if col_type == "numeric":
            column_summaries[col] = compute_numeric_summary(series, col, percentiles=percentiles)
        elif col_type == "datetime":
            column_summaries[col] = compute_datetime_summary(series, col)
        else:
            column_summaries[col] = compute_categorical_summary(series, col)

    return {
        "row_count": len(df),
        "column_count": len(column_summaries),
        "columns": column_summaries,
        "status": AssumptionStatus.VALID if not overall_warnings else AssumptionStatus.VALID_WITH_WARNINGS,
        "warnings": overall_warnings,
    }
