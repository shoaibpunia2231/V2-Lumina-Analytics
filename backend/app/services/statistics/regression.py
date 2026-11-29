"""
Phase 6: Linear Regression and Diagnostics Service

Provides:
1. Ordinary Least Squares (OLS) regression for Simple and Multiple Linear Models
2. Validates observation count vs predictor degrees of freedom (n > k + 1)
3. Detects singular/ill-conditioned design matrices and multicollinearity:
   - Matrix rank check
   - Condition number of design matrix
   - Variance Inflation Factor (VIF) for all predictors
4. Coefficient inference:
   - Parameter estimates
   - Standard errors
   - t-statistics and two-sided p-values
   - 95% Confidence intervals [lower, upper]
5. Overall model fit metrics:
   - R-squared (R^2) and Adjusted R-squared (R_adj^2)
   - F-statistic and model p-value
   - Residual standard error (RSE)
   - Model and residual degrees of freedom
6. Residual diagnostics:
   - Summary: min, Q1, median, Q3, max, mean (~0)
   - Normality test on residuals (Shapiro-Wilk / D'Agostino-Pearson)
   - Durbin-Watson statistic for residual autocorrelation (DW ~ 2 indicates no autocorrelation)
   - Breusch-Pagan or fitted-vs-residual correlation for homoscedasticity
"""
import math
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import stats

from app.core.config import settings
from app.services.profiling_service import _safe_float, _safe_int
from app.services.statistics.assumptions import (
    AssumptionCheckResult,
    AssumptionStatus,
    check_collinearity,
    check_normality,
    check_sample_size,
    derive_overall_status,
)


def run_linear_regression(
    df: pd.DataFrame,
    target_column: str,
    feature_columns: List[str],
    confidence_level: float = 0.95,
) -> Dict[str, Any]:
    """
    Fits an Ordinary Least Squares (OLS) linear regression model with full diagnostic outputs.
    """
    start_time = time.time()
    warnings: List[str] = []
    checks: List[AssumptionCheckResult] = []

    # 1. Validate column presence
    if target_column not in df.columns:
        raise ValueError(f"Target column '{target_column}' not found in dataset.")

    missing_features = [f for f in feature_columns if f not in df.columns]
    if missing_features:
        raise ValueError(f"Feature column(s) not found: {', '.join(missing_features)}.")

    if not feature_columns:
        raise ValueError("At least one feature column (predictor) must be specified.")

    # Guard against too many predictors
    max_preds = settings.STATS_MAX_REGRESSION_PREDICTORS
    if len(feature_columns) > max_preds:
        raise ValueError(
            f"Too many predictors specified ({len(feature_columns)}). Maximum allowed is {max_preds}."
        )

    # 2. Extract numeric observations and clean missing values (complete cases)
    all_cols = [target_column] + feature_columns
    sub_df = df[all_cols].apply(pd.to_numeric, errors="coerce")
    clean_df = sub_df.dropna()

    total_rows = len(df)
    n = len(clean_df)
    k = len(feature_columns)
    missing_rows = total_rows - n

    checks.append(
        check_sample_size(
            n,
            min_required=k + 2,
            recommended=max(30, 10 * k),
            label="Sample Adequacy vs Degrees of Freedom",
        )
    )

    if n <= k + 1:
        warnings.append(
            f"Observations ({n}) must exceed predictors + intercept ({k + 1}) to estimate residual variance."
        )
        return {
            "target_column": target_column,
            "feature_columns": feature_columns,
            "sample_size": n,
            "predictor_count": k,
            "status": AssumptionStatus.INSUFFICIENT_DATA,
            "coefficients": [],
            "model_metrics": {},
            "residual_diagnostics": {},
            "assumption_checks": [c.to_dict() for c in checks],
            "warnings": warnings,
        }

    y = clean_df[target_column].to_numpy(dtype=float)
    X_raw = clean_df[feature_columns].to_numpy(dtype=float)

    # Check for constant target
    if np.min(y) == np.max(y):
        warnings.append(f"Target column '{target_column}' is constant ({np.min(y)}). Variance is zero.")
        return {
            "target_column": target_column,
            "feature_columns": feature_columns,
            "sample_size": n,
            "predictor_count": k,
            "status": AssumptionStatus.INVALID_CONFIGURATION,
            "coefficients": [],
            "model_metrics": {},
            "residual_diagnostics": {},
            "assumption_checks": [c.to_dict() for c in checks],
            "warnings": warnings,
        }

    # Add intercept column (column of 1s)
    X = np.column_stack([np.ones(n), X_raw])
    p_params = k + 1  # intercept + k predictors

    # Check matrix rank and collinearity
    matrix_rank = np.linalg.matrix_rank(X)
    collinear_check, vif_dict = check_collinearity(X_raw, feature_columns)
    checks.append(collinear_check)
    if not collinear_check.passed:
        warnings.append(collinear_check.details)

    if matrix_rank < p_params:
        warnings.append(
            f"Design matrix is rank-deficient (rank={matrix_rank} < parameters={p_params}). "
            "Exact multicollinearity detected among predictors."
        )
        return {
            "target_column": target_column,
            "feature_columns": feature_columns,
            "sample_size": n,
            "predictor_count": k,
            "status": AssumptionStatus.INVALID_CONFIGURATION,
            "coefficients": [],
            "model_metrics": {"matrix_rank": matrix_rank, "required_rank": p_params},
            "residual_diagnostics": {},
            "multicollinearity": {"vif": vif_dict},
            "assumption_checks": [c.to_dict() for c in checks],
            "warnings": warnings,
        }

    # 3. Solve OLS: beta = (X^T X)^(-1) X^T y
    try:
        # Using lstsq for numerical stability
        beta, residuals_sum, rank, s_vals = np.linalg.lstsq(X, y, rcond=None)
    except Exception as exc:
        raise ValueError(f"OLS solver failed: {str(exc)[:150]}")

    y_pred = X @ beta
    residuals = y - y_pred

    # Degrees of freedom
    df_model = k
    df_resid = n - p_params

    # Sum of Squares
    y_mean = float(np.mean(y))
    ss_total = float(np.sum((y - y_mean) ** 2))
    ss_residual = float(np.sum(residuals ** 2))
    ss_regression = max(0.0, ss_total - ss_residual)

    # R^2 and Adjusted R^2
    r_squared = 1.0 - (ss_residual / ss_total) if ss_total > 0 else 0.0
    r_squared = max(0.0, min(1.0, r_squared))
    adj_r_squared = 1.0 - ((1.0 - r_squared) * (n - 1) / df_resid) if df_resid > 0 else r_squared
    adj_r_squared = max(0.0, min(1.0, adj_r_squared))

    # Residual Standard Error (RSE)
    s2 = ss_residual / df_resid if df_resid > 0 else 0.0
    rse = math.sqrt(s2) if s2 > 0 else 0.0

    # Covariance matrix of coefficients: Var(beta) = s^2 * (X^T X)^(-1)
    try:
        XtX_inv = np.linalg.inv(X.T @ X)
        var_beta = np.diagonal(XtX_inv) * s2
        se_beta = np.sqrt(np.maximum(var_beta, 0.0))
    except Exception:
        se_beta = np.full(p_params, np.nan)

    # F-statistic for overall model significance
    ms_regression = ss_regression / df_model if df_model > 0 else 0.0
    ms_residual = ss_residual / df_resid if df_resid > 0 else 1.0
    f_stat = ms_regression / ms_residual if ms_residual > 0 else None
    f_p_value = 1.0 - stats.f.cdf(f_stat, df_model, df_resid) if f_stat is not None else None

    # Coefficient t-statistics, p-values, and confidence intervals
    alpha = 1.0 - confidence_level
    t_crit = stats.t.ppf(1.0 - alpha / 2.0, df=df_resid) if df_resid > 0 else 1.96

    param_names = ["Intercept"] + feature_columns
    coef_list: List[Dict[str, Any]] = []

    for idx, name in enumerate(param_names):
        b = float(beta[idx])
        se = float(se_beta[idx]) if not np.isnan(se_beta[idx]) else None

        if se is not None and se > 0:
            t_val = b / se
            p_val = 2.0 * (1.0 - stats.t.cdf(abs(t_val), df=df_resid))
            ci_lower = b - t_crit * se
            ci_upper = b + t_crit * se
        else:
            t_val, p_val, ci_lower, ci_upper = None, None, None, None

        vif_val = vif_dict.get(name) if name != "Intercept" else None

        coef_list.append({
            "variable": name,
            "coefficient": _safe_float(b),
            "standard_error": _safe_float(se),
            "t_statistic": _safe_float(t_val),
            "p_value": _safe_float(p_val),
            "confidence_interval": {
                "confidence_level": confidence_level,
                "lower_bound": _safe_float(ci_lower),
                "upper_bound": _safe_float(ci_upper),
            },
            "vif": vif_val,
        })

    # 4. Residual Diagnostics
    res_min = float(np.min(residuals))
    res_q1 = float(np.percentile(residuals, 25.0))
    res_med = float(np.median(residuals))
    res_q3 = float(np.percentile(residuals, 75.0))
    res_max = float(np.max(residuals))
    res_mean = float(np.mean(residuals))

    # Durbin-Watson statistic for autocorrelation: DW = sum(e_t - e_{t-1})^2 / sum(e_t^2)
    diff_residuals = np.diff(residuals)
    dw_stat = float(np.sum(diff_residuals ** 2) / ss_residual) if ss_residual > 0 else None

    # Normality of residuals
    norm_res_check = check_normality(residuals, label="Normality of Residuals")
    checks.append(norm_res_check)

    # Homoscedasticity heuristic: correlation between fitted values and squared residuals
    fitted_res_corr, fitted_res_p = stats.pearsonr(y_pred, residuals ** 2)
    homo_passed = bool(fitted_res_p >= 0.05) if fitted_res_p is not None else False
    checks.append(
        AssumptionCheckResult(
            name="Homoscedasticity (Residual Variance Consistency)",
            passed=homo_passed,
            status=AssumptionStatus.VALID if homo_passed else AssumptionStatus.VALID_WITH_WARNINGS,
            statistic=_safe_float(fitted_res_corr),
            p_value=_safe_float(fitted_res_p),
            details=(
                f"Correlation between fitted values and squared residuals: r={_safe_float(fitted_res_corr)}, p={_safe_float(fitted_res_p)}. "
                + ("No severe heteroscedasticity detected." if homo_passed else "Evidence of heteroscedasticity.")
            ),
            recommendation="Consider weighted least squares or log-transforming the target." if not homo_passed else None,
        )
    )

    duration = round(time.time() - start_time, 3)

    return {
        "target_column": target_column,
        "feature_columns": feature_columns,
        "model_type": "Simple Linear Regression" if k == 1 else "Multiple Linear Regression",
        "sample_size": n,
        "missing_rows_excluded": missing_rows,
        "predictor_count": k,
        "coefficients": coef_list,
        "model_metrics": {
            "r_squared": _safe_float(r_squared),
            "adjusted_r_squared": _safe_float(adj_r_squared),
            "f_statistic": _safe_float(f_stat),
            "f_p_value": _safe_float(f_p_value),
            "residual_standard_error": _safe_float(rse),
            "df_model": df_model,
            "df_residuals": df_resid,
            "sum_of_squares_regression": _safe_float(ss_regression),
            "sum_of_squares_residual": _safe_float(ss_residual),
            "sum_of_squares_total": _safe_float(ss_total),
        },
        "residual_diagnostics": {
            "five_number_summary": {
                "min": _safe_float(res_min),
                "q1": _safe_float(res_q1),
                "median": _safe_float(res_med),
                "q3": _safe_float(res_q3),
                "max": _safe_float(res_max),
                "mean": _safe_float(res_mean),
            },
            "durbin_watson": _safe_float(dw_stat),
            "durbin_watson_interpretation": (
                "DW near 2.0 indicates no residual autocorrelation; "
                "< 1.5 indicates positive autocorrelation; > 2.5 indicates negative."
            ),
            "residual_normality": norm_res_check.to_dict(),
        },
        "assumption_checks": [c.to_dict() for c in checks],
        "status": derive_overall_status(checks, warnings),
        "duration_seconds": duration,
        "warnings": warnings,
    }
