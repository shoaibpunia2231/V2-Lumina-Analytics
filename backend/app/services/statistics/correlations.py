"""
Phase 6: Advanced Correlation Analysis Service

Provides:
1. Pearson product-moment correlation (linear association, with Fisher z-transform CI and p-values)
2. Spearman rank correlation (monotonic association)
3. Kendall's Tau-b correlation (ordinal association, robust to small samples and ties)
4. Pairwise and listwise missing value handling policies
5. Constant column and zero-variance detection
6. Configurable column limits to bound O(p^2) complexity
7. Explicit documentation that correlation does not establish causation
"""
import math
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import stats

from app.core.config import settings
from app.services.profiling_service import _classify_column_type, _safe_float, _safe_int
from app.services.statistics.assumptions import (
    AssumptionCheckResult,
    AssumptionStatus,
    derive_overall_status,
)


def _compute_pearson_ci(
    r: float,
    n: int,
    confidence_level: float = 0.95,
) -> Tuple[Optional[float], Optional[float]]:
    """
    Computes confidence interval for Pearson correlation coefficient via Fisher's z-transformation:
    z = arctanh(r)
    SE = 1 / sqrt(n - 3)
    """
    if n <= 3 or abs(r) >= 1.0:
        return None, None

    alpha = 1.0 - confidence_level
    z_crit = stats.norm.ppf(1.0 - alpha / 2.0)
    try:
        z = math.atanh(r)
        se = 1.0 / math.sqrt(n - 3)
        lower_z = z - z_crit * se
        upper_z = z + z_crit * se
        lower_r = math.tanh(lower_z)
        upper_r = math.tanh(upper_z)
        return _safe_float(lower_r), _safe_float(upper_r)
    except Exception:
        return None, None


def compute_advanced_correlation(
    df: pd.DataFrame,
    columns: Optional[List[str]] = None,
    method: str = "pearson",
    missing_policy: str = "pairwise",  # "pairwise" or "complete" (listwise)
    confidence_level: float = 0.95,
    max_columns: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Computes pairwise correlation matrix with coefficients, p-values, sample sizes, and CIs.
    """
    start_time = time.time()
    method_clean = method.lower().strip()
    if method_clean not in ("pearson", "spearman", "kendall"):
        raise ValueError(
            f"Unsupported correlation method: '{method}'. Valid options: 'pearson', 'spearman', 'kendall'."
        )

    policy_clean = missing_policy.lower().strip()
    if policy_clean not in ("pairwise", "complete"):
        policy_clean = "pairwise"

    warnings: List[str] = []
    checks: List[AssumptionCheckResult] = []

    # Filter to requested or eligible numeric columns
    requested_cols = columns or list(df.columns)
    valid_numeric_cols: List[str] = []
    constant_cols: List[str] = []

    for col in requested_cols:
        if col not in df.columns:
            warnings.append(f"Column '{col}' does not exist in dataset.")
            continue

        s = pd.to_numeric(df[col], errors="coerce")
        clean = s[np.isfinite(s.to_numpy(dtype=float, na_value=np.nan))]
        if len(clean) < 3:
            warnings.append(f"Column '{col}' has fewer than 3 valid numeric values; excluded.")
            continue

        if np.min(clean) == np.max(clean):
            constant_cols.append(col)
            warnings.append(f"Column '{col}' has zero variance (constant); excluded from correlation.")
            continue

        valid_numeric_cols.append(col)

    limit_cols = max_columns or settings.STATS_MAX_CORRELATION_COLUMNS
    if len(valid_numeric_cols) > limit_cols:
        warnings.append(
            f"Selected {len(valid_numeric_cols)} columns exceeds maximum limit of {limit_cols}. "
            f"Truncated to first {limit_cols} columns."
        )
        valid_numeric_cols = valid_numeric_cols[:limit_cols]

    p = len(valid_numeric_cols)
    if p < 2:
        return {
            "method": method_clean,
            "missing_policy": policy_clean,
            "column_count": p,
            "columns": valid_numeric_cols,
            "matrix": [],
            "pairs": [],
            "causation_disclaimer": "Correlation measures statistical association, NOT causation.",
            "status": AssumptionStatus.INSUFFICIENT_DATA,
            "assumption_checks": [
                {
                    "name": "Minimum Numeric Columns",
                    "passed": False,
                    "status": AssumptionStatus.INSUFFICIENT_DATA,
                    "details": f"Found {p} eligible columns (minimum 2 required).",
                }
            ],
            "warnings": warnings + ["At least 2 non-constant numeric columns are required for correlation analysis."],
        }

    # Extract target dataframe
    sub_df = df[valid_numeric_cols].apply(pd.to_numeric, errors="coerce")
    if policy_clean == "complete":
        sub_df = sub_df.dropna()
        if len(sub_df) < 3:
            warnings.append(
                f"Complete-case listwise deletion left only {len(sub_df)} rows. Results may be unreliable."
            )

    # Compute correlation matrix and pairwise details
    matrix_rows: List[Dict[str, Any]] = []
    pairs_list: List[Dict[str, Any]] = []

    # Map scipy test functions
    if method_clean == "spearman":
        test_fn = stats.spearmanr
        method_label = "Spearman Rank Correlation"
    elif method_clean == "kendall":
        test_fn = stats.kendalltau
        method_label = "Kendall Tau-b Correlation"
    else:
        test_fn = stats.pearsonr
        method_label = "Pearson Product-Moment Correlation"

    for i, col_i in enumerate(valid_numeric_cols):
        row_dict: Dict[str, Any] = {"column": col_i, "values": {}}
        for j, col_j in enumerate(valid_numeric_cols):
            if i == j:
                row_dict["values"][col_j] = 1.0
                continue

            s_i = sub_df[col_i]
            s_j = sub_df[col_j]

            # Pairwise mask
            mask = np.isfinite(s_i) & np.isfinite(s_j)
            x = s_i[mask].to_numpy(dtype=float)
            y = s_j[mask].to_numpy(dtype=float)
            n_pair = len(x)

            if n_pair < 3 or np.min(x) == np.max(x) or np.min(y) == np.max(y):
                coeff = None
                p_val = None
                ci_lower, ci_upper = None, None
            else:
                try:
                    res = test_fn(x, y)
                    coeff = _safe_float(res.statistic)
                    p_val = _safe_float(res.pvalue)
                    if method_clean == "pearson" and coeff is not None:
                        ci_lower, ci_upper = _compute_pearson_ci(coeff, n_pair, confidence_level=confidence_level)
                    else:
                        ci_lower, ci_upper = None, None
                except Exception:
                    coeff, p_val, ci_lower, ci_upper = None, None, None, None

            row_dict["values"][col_j] = coeff

            # Only record unique unordered pairs (i < j) for pairs list
            if i < j:
                pairs_list.append({
                    "column_x": col_i,
                    "column_y": col_j,
                    "coefficient": coeff,
                    "p_value": p_val,
                    "sample_size": n_pair,
                    "confidence_interval": {
                        "confidence_level": confidence_level,
                        "lower_bound": ci_lower,
                        "upper_bound": ci_upper,
                    } if method_clean == "pearson" else None,
                })

        matrix_rows.append(row_dict)

    duration = round(time.time() - start_time, 3)

    return {
        "method": method_clean,
        "method_label": method_label,
        "missing_policy": policy_clean,
        "column_count": p,
        "columns": valid_numeric_cols,
        "matrix": matrix_rows,
        "pairs": pairs_list,
        "duration_seconds": duration,
        "causation_disclaimer": "Important: Correlation measures statistical association and does NOT establish causation.",
        "assumption_checks": [
            {
                "name": "Non-Zero Variance",
                "passed": len(constant_cols) == 0,
                "status": AssumptionStatus.VALID if len(constant_cols) == 0 else AssumptionStatus.VALID_WITH_WARNINGS,
                "details": f"{len(valid_numeric_cols)} columns with valid non-zero variance.",
            }
        ],
        "status": derive_overall_status([], warnings),
        "warnings": warnings,
    }
