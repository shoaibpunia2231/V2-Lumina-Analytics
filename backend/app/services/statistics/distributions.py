"""
Phase 6: Probability Distributions and Theoretical Fitting Service

Provides:
1. Empirical distribution metrics:
   - Histogram bins, counts, and probability densities
   - Cumulative distribution function (ECDF) points
2. Normal distribution comparison:
   - Quantile-Quantile (Q-Q) coordinates comparing sample vs theoretical normal
   - Goodness-of-fit normality tests (Shapiro-Wilk / KS test against fitted normal)
3. Theoretical distribution fitting:
   - Supported distributions: "norm", "expon", "uniform", "lognorm"
   - Data requirement validation (e.g. non-negative support)
   - Maximum Likelihood Estimation (MLE) parameter fitting
   - Kolmogorov-Smirnov goodness-of-fit test statistic and p-value
   - Information criteria: AIC and BIC
   - Documented method, assumptions, and limitations
"""
import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import stats

from app.services.profiling_service import _safe_float, _safe_int
from app.services.statistics.assumptions import (
    AssumptionCheckResult,
    AssumptionStatus,
    check_normality,
    check_sample_size,
    derive_overall_status,
    validate_numeric_series,
)


SUPPORTED_THEORETICAL_DISTRIBUTIONS = {
    "norm": {
        "name": "Normal (Gaussian)",
        "scipy_dist": stats.norm,
        "parameters": ["loc (mean)", "scale (standard deviation)"],
        "assumptions": "Symmetric, continuous distribution with unbounded support (-inf, +inf).",
        "requirements": "Requires real-valued continuous data with non-zero variance.",
    },
    "expon": {
        "name": "Exponential",
        "scipy_dist": stats.expon,
        "parameters": ["loc (shift)", "scale (1/lambda, mean)"],
        "assumptions": "Continuous, memoryless distribution for non-negative waiting times / durations.",
        "requirements": "All observations must be strictly non-negative (x >= 0).",
    },
    "uniform": {
        "name": "Uniform",
        "scipy_dist": stats.uniform,
        "parameters": ["loc (lower bound a)", "scale (range b - a)"],
        "assumptions": "Constant probability density over bounded interval [a, b].",
        "requirements": "Requires continuous bounded data.",
    },
    "lognorm": {
        "name": "Lognormal",
        "scipy_dist": stats.lognorm,
        "parameters": ["s (shape, sigma)", "loc (shift)", "scale (exp(mu))"],
        "assumptions": "Distribution of a random variable whose logarithm is normally distributed.",
        "requirements": "All observations must be strictly positive (x > 0).",
    },
}


def analyze_probability_distribution(
    series: pd.Series,
    col_name: str,
    bins: int = 30,
) -> Dict[str, Any]:
    """
    Computes empirical distribution, histogram bins with density, and normal comparison (Q-Q points).
    """
    clean_arr, checks, warnings = validate_numeric_series(
        series, col_name=col_name, allow_constant=False, min_observations=4
    )
    n = len(clean_arr)

    if n < 4:
        return {
            "column_name": col_name,
            "sample_size": n,
            "status": derive_overall_status(checks, warnings),
            "histogram": {"bins": []},
            "ecdf": [],
            "qq_plot": [],
            "normality_test": None,
            "assumption_checks": [c.to_dict() for c in checks],
            "warnings": warnings,
        }

    # 1. Histogram & empirical probability density
    num_bins = max(5, min(bins, 100))
    counts, bin_edges = np.histogram(clean_arr, bins=num_bins)
    densities, _ = np.histogram(clean_arr, bins=num_bins, density=True)

    hist_bins = []
    for i in range(len(counts)):
        hist_bins.append({
            "bin_start": _safe_float(bin_edges[i]),
            "bin_end": _safe_float(bin_edges[i + 1]),
            "bin_center": _safe_float((bin_edges[i] + bin_edges[i + 1]) / 2.0),
            "count": int(counts[i]),
            "density": _safe_float(densities[i]),
            "relative_frequency": _safe_float(counts[i] / n),
        })

    # 2. Empirical Cumulative Distribution Function (ECDF) sampled to max 100 points
    sorted_data = np.sort(clean_arr)
    ecdf_probs = np.arange(1, n + 1) / n
    step = max(1, n // 100)
    ecdf_points = [
        {"value": _safe_float(sorted_data[i]), "probability": _safe_float(ecdf_probs[i])}
        for i in range(0, n, step)
    ]
    if (n - 1) % step != 0:
        ecdf_points.append({"value": _safe_float(sorted_data[-1]), "probability": 1.0})

    # 3. Normal distribution comparison & Q-Q plot points
    m = float(np.mean(clean_arr))
    s = float(np.std(clean_arr, ddof=1))

    # Standardize data for Q-Q comparison
    qq_points = []
    # Plotting positions using Blom's formula: (i - 0.375) / (n + 0.25)
    indices = np.arange(0, n, step)
    for idx in indices:
        rank = idx + 1
        p_val = (rank - 0.375) / (n + 0.25)
        theoretical_q = stats.norm.ppf(p_val)
        sample_q = (sorted_data[idx] - m) / s if s > 0 else 0.0
        qq_points.append({
            "theoretical_quantile": _safe_float(theoretical_q),
            "sample_quantile": _safe_float(sample_q),
            "sample_value": _safe_float(sorted_data[idx]),
        })

    # Normality test
    normality_check = check_normality(clean_arr, label="Normal Comparison")
    checks.append(normality_check)

    return {
        "column_name": col_name,
        "sample_size": n,
        "mean": _safe_float(m),
        "std": _safe_float(s),
        "histogram": {"bins": hist_bins, "bin_count": len(hist_bins)},
        "ecdf": ecdf_points,
        "qq_plot": qq_points,
        "normality_test": normality_check.to_dict(),
        "assumption_checks": [c.to_dict() for c in checks],
        "status": derive_overall_status(checks, warnings),
        "warnings": warnings,
    }


def fit_theoretical_distribution(
    series: pd.Series,
    col_name: str,
    distribution_name: str = "norm",
) -> Dict[str, Any]:
    """
    Fits a theoretical distribution via Maximum Likelihood Estimation (MLE) and evaluates goodness-of-fit.
    """
    dist_key = distribution_name.lower().strip()
    if dist_key not in SUPPORTED_THEORETICAL_DISTRIBUTIONS:
        valid_keys = ", ".join(SUPPORTED_THEORETICAL_DISTRIBUTIONS.keys())
        raise ValueError(
            f"Unsupported theoretical distribution: '{distribution_name}'. Supported: {valid_keys}."
        )

    dist_meta = SUPPORTED_THEORETICAL_DISTRIBUTIONS[dist_key]
    scipy_dist = dist_meta["scipy_dist"]

    clean_arr, checks, warnings = validate_numeric_series(
        series, col_name=col_name, allow_constant=False, min_observations=10
    )
    n = len(clean_arr)

    # Validate distribution-specific support requirements
    if dist_key == "expon" and len(clean_arr) > 0 and np.any(clean_arr < 0):
        warnings.append("Exponential distribution requires non-negative data (x >= 0). Found negative values.")
        checks.append(
            AssumptionCheckResult(
                name="Support Requirement (x >= 0)",
                passed=False,
                status=AssumptionStatus.INVALID_CONFIGURATION,
                details=f"Minimum observed value is {np.min(clean_arr)}, violating exponential support.",
                recommendation="Filter or shift data to be non-negative.",
            )
        )
        return {
            "column_name": col_name,
            "distribution": dist_key,
            "distribution_label": dist_meta["name"],
            "sample_size": n,
            "status": AssumptionStatus.INVALID_CONFIGURATION,
            "fitted_parameters": {},
            "goodness_of_fit": None,
            "assumptions": dist_meta["assumptions"],
            "requirements": dist_meta["requirements"],
            "assumption_checks": [c.to_dict() for c in checks],
            "warnings": warnings,
        }

    if dist_key == "lognorm" and len(clean_arr) > 0 and np.any(clean_arr <= 0):
        warnings.append("Lognormal distribution requires strictly positive data (x > 0). Found zero or negative values.")
        checks.append(
            AssumptionCheckResult(
                name="Support Requirement (x > 0)",
                passed=False,
                status=AssumptionStatus.INVALID_CONFIGURATION,
                details=f"Minimum observed value is {np.min(clean_arr)}, violating lognormal support.",
                recommendation="Filter or transform data to strictly positive values.",
            )
        )
        return {
            "column_name": col_name,
            "distribution": dist_key,
            "distribution_label": dist_meta["name"],
            "sample_size": n,
            "status": AssumptionStatus.INVALID_CONFIGURATION,
            "fitted_parameters": {},
            "goodness_of_fit": None,
            "assumptions": dist_meta["assumptions"],
            "requirements": dist_meta["requirements"],
            "assumption_checks": [c.to_dict() for c in checks],
            "warnings": warnings,
        }

    if n < 10:
        return {
            "column_name": col_name,
            "distribution": dist_key,
            "distribution_label": dist_meta["name"],
            "sample_size": n,
            "status": AssumptionStatus.INSUFFICIENT_DATA,
            "fitted_parameters": {},
            "goodness_of_fit": None,
            "assumptions": dist_meta["assumptions"],
            "requirements": dist_meta["requirements"],
            "assumption_checks": [c.to_dict() for c in checks],
            "warnings": warnings + [f"Fitting {dist_meta['name']} requires at least 10 observations."],
        }

    # Bounded MLE fitting
    try:
        fit_params = scipy_dist.fit(clean_arr)
    except Exception as exc:
        warnings.append(f"MLE parameter optimization failed: {str(exc)[:150]}")
        return {
            "column_name": col_name,
            "distribution": dist_key,
            "distribution_label": dist_meta["name"],
            "sample_size": n,
            "status": AssumptionStatus.INVALID_CONFIGURATION,
            "fitted_parameters": {},
            "goodness_of_fit": None,
            "assumptions": dist_meta["assumptions"],
            "requirements": dist_meta["requirements"],
            "assumption_checks": [c.to_dict() for c in checks],
            "warnings": warnings,
        }

    # Map parameters to dictionary
    param_dict: Dict[str, Optional[float]] = {}
    if dist_key == "norm":
        param_dict["mean"] = _safe_float(fit_params[0])
        param_dict["std"] = _safe_float(fit_params[1])
    elif dist_key == "expon":
        param_dict["loc"] = _safe_float(fit_params[0])
        param_dict["scale"] = _safe_float(fit_params[1])
        param_dict["rate_lambda"] = _safe_float(1.0 / fit_params[1]) if fit_params[1] > 0 else None
    elif dist_key == "uniform":
        param_dict["lower_bound"] = _safe_float(fit_params[0])
        param_dict["upper_bound"] = _safe_float(fit_params[0] + fit_params[1])
        param_dict["range"] = _safe_float(fit_params[1])
    elif dist_key == "lognorm":
        param_dict["shape_sigma"] = _safe_float(fit_params[0])
        param_dict["loc"] = _safe_float(fit_params[1])
        param_dict["scale_exp_mu"] = _safe_float(fit_params[2])

    # Kolmogorov-Smirnov goodness-of-fit test
    ks_res = stats.kstest(clean_arr, dist_key, args=fit_params)
    ks_stat = _safe_float(ks_res.statistic)
    ks_p = _safe_float(ks_res.pvalue)

    # Compute Log-Likelihood, AIC, and BIC
    try:
        ll = float(np.sum(scipy_dist.logpdf(clean_arr, *fit_params)))
        k = len(fit_params)
        aic = 2 * k - 2 * ll
        bic = k * math.log(n) - 2 * ll
        ll_f = _safe_float(ll)
        aic_f = _safe_float(aic)
        bic_f = _safe_float(bic)
    except Exception:
        ll_f, aic_f, bic_f = None, None, None

    ks_passed = bool(ks_res.pvalue >= 0.05) if ks_res.pvalue is not None else False
    checks.append(
        AssumptionCheckResult(
            name=f"Goodness of Fit (KS Test vs {dist_meta['name']})",
            passed=ks_passed,
            status=AssumptionStatus.VALID if ks_passed else AssumptionStatus.VALID_WITH_WARNINGS,
            statistic=ks_stat,
            p_value=ks_p,
            details=(
                f"KS statistic = {ks_stat}, p-value = {ks_p}. "
                + (f"Data is consistent with fitted {dist_meta['name']} (p >= 0.05)."
                   if ks_passed else
                   f"Data significantly deviates from fitted {dist_meta['name']} (p < 0.05).")
            ),
        )
    )

    return {
        "column_name": col_name,
        "distribution": dist_key,
        "distribution_label": dist_meta["name"],
        "sample_size": n,
        "fitted_parameters": param_dict,
        "goodness_of_fit": {
            "test_name": "Kolmogorov-Smirnov Test",
            "statistic": ks_stat,
            "p_value": ks_p,
            "consistent_with_distribution": ks_passed,
            "log_likelihood": ll_f,
            "aic": aic_f,
            "bic": bic_f,
        },
        "assumptions": dist_meta["assumptions"],
        "requirements": dist_meta["requirements"],
        "estimation_method": "Maximum Likelihood Estimation (MLE)",
        "assumption_checks": [c.to_dict() for c in checks],
        "status": derive_overall_status(checks, warnings),
        "warnings": warnings,
    }
