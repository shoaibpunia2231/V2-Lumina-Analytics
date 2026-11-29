"""
Phase 6: Confidence Intervals Service

Provides mathematically sound, assumption-aware confidence intervals:
1. Population Mean:
   - Student's t-interval (standard for small and moderate samples)
   - Normal z-interval (asymptotic approximation for large samples)
2. Population Proportion:
   - Wilson score interval (recommended, robust across sample sizes)
   - Wald normal approximation interval (with warnings when np < 5 or n(1-p) < 5)
   - Clopper-Pearson exact binomial interval
3. Difference Between Two Means:
   - Welch's t-interval (for unequal variances, recommended default)
   - Student's t-interval (pooled variance)
   - Paired t-interval (for paired observations)
4. Difference Between Two Proportions:
   - Newcombe hybrid score interval / Wald with continuity correction
5. Bootstrap Confidence Intervals:
   - Percentile bootstrap with configurable iterations (up to STATS_BOOTSTRAP_MAX_ITERATIONS)
   - Supports mean, median, std, variance
"""
import math
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import stats

from app.core.config import settings
from app.services.profiling_service import _safe_float, _safe_int
from app.services.statistics.assumptions import (
    AssumptionCheckResult,
    AssumptionStatus,
    check_normality,
    check_sample_size,
    check_variance_homogeneity,
    derive_overall_status,
    validate_numeric_series,
)


def _validate_confidence_level(confidence_level: float) -> Tuple[float, Optional[str]]:
    """Validates that confidence level is strictly in (0.0, 1.0)."""
    if confidence_level <= 0.0 or confidence_level >= 1.0:
        return 0.95, f"Invalid confidence level ({confidence_level}). Must be between 0 and 1. Defaulted to 0.95."
    return confidence_level, None


def compute_mean_ci(
    data: np.ndarray,
    confidence_level: float = 0.95,
    method: str = "t",  # "t" or "z"
    col_name: str = "variable",
) -> Dict[str, Any]:
    """
    Computes confidence interval for population mean using Student's t or Normal z distribution.
    """
    conf_level, warn_conf = _validate_confidence_level(confidence_level)
    warnings: List[str] = [warn_conf] if warn_conf else []
    checks: List[AssumptionCheckResult] = []

    n = len(data)
    if n < 2:
        return {
            "parameter": "population_mean",
            "column_name": col_name,
            "sample_size": n,
            "estimate": _safe_float(data[0]) if n == 1 else None,
            "confidence_level": conf_level,
            "lower_bound": None,
            "upper_bound": None,
            "method": method,
            "standard_error": None,
            "degrees_of_freedom": None,
            "assumptions": "Requires at least 2 observations for sample variance estimation.",
            "status": AssumptionStatus.INSUFFICIENT_DATA,
            "assumption_checks": [check_sample_size(n, min_required=2).to_dict()],
            "warnings": warnings + ["At least 2 observations are required to compute a confidence interval for the mean."],
        }

    m = float(np.mean(data))
    s = float(np.std(data, ddof=1))
    se = s / math.sqrt(n)

    checks.append(check_sample_size(n, min_required=2, recommended=30))
    norm_check = check_normality(data, label="Normality of Data")
    checks.append(norm_check)

    alpha = 1.0 - conf_level
    method_clean = method.lower().strip()

    if s == 0.0:
        warnings.append(f"Data for '{col_name}' has zero variance. Interval collapsed to point estimate.")
        return {
            "parameter": "population_mean",
            "column_name": col_name,
            "sample_size": n,
            "estimate": _safe_float(m),
            "confidence_level": conf_level,
            "lower_bound": _safe_float(m),
            "upper_bound": _safe_float(m),
            "method": "zero_variance",
            "standard_error": 0.0,
            "degrees_of_freedom": n - 1,
            "assumptions": "Zero variance; all observations identical.",
            "status": AssumptionStatus.VALID_WITH_WARNINGS,
            "assumption_checks": [c.to_dict() for c in checks],
            "warnings": warnings,
        }

    if method_clean == "z":
        if n < 30:
            warnings.append(
                f"Sample size ({n}) is under 30. Student's t-interval is strongly recommended over Normal z-interval."
            )
        z_crit = stats.norm.ppf(1.0 - alpha / 2.0)
        margin = z_crit * se
        lower = m - margin
        upper = m + margin
        df = None
        method_desc = "Normal z-distribution interval (Asymptotic)"
        assumptions_desc = "Assumes known population variance or sufficiently large sample (n >= 30) by Central Limit Theorem."
    else:
        # Default Student's t
        df = n - 1
        t_crit = stats.t.ppf(1.0 - alpha / 2.0, df=df)
        margin = t_crit * se
        lower = m - margin
        upper = m + margin
        method_desc = "Student's t-distribution interval"
        assumptions_desc = "Assumes observations are independent and approximately normally distributed."

    return {
        "parameter": "population_mean",
        "column_name": col_name,
        "sample_size": n,
        "estimate": _safe_float(m),
        "confidence_level": conf_level,
        "lower_bound": _safe_float(lower),
        "upper_bound": _safe_float(upper),
        "margin_of_error": _safe_float(margin),
        "standard_error": _safe_float(se),
        "degrees_of_freedom": df,
        "method": method_desc,
        "assumptions": assumptions_desc,
        "assumption_checks": [c.to_dict() for c in checks],
        "status": derive_overall_status(checks, warnings),
        "warnings": warnings,
    }


def compute_proportion_ci(
    success_count: int,
    total_count: int,
    confidence_level: float = 0.95,
    method: str = "wilson",  # "wilson", "clopper_pearson", "wald"
    label: str = "proportion",
) -> Dict[str, Any]:
    """
    Computes confidence interval for a population proportion p = k / n.
    """
    conf_level, warn_conf = _validate_confidence_level(confidence_level)
    warnings: List[str] = [warn_conf] if warn_conf else []
    checks: List[AssumptionCheckResult] = []

    if total_count <= 0 or success_count < 0 or success_count > total_count:
        return {
            "parameter": "population_proportion",
            "label": label,
            "sample_size": total_count,
            "successes": success_count,
            "estimate": None,
            "confidence_level": conf_level,
            "lower_bound": None,
            "upper_bound": None,
            "method": method,
            "status": AssumptionStatus.INVALID_CONFIGURATION,
            "warnings": [f"Invalid counts: successes={success_count}, total={total_count}."],
        }

    p_hat = success_count / total_count
    alpha = 1.0 - conf_level
    z = stats.norm.ppf(1.0 - alpha / 2.0)
    method_clean = method.lower().strip()

    # Rule of thumb for normal approximation: np >= 5 and n(1-p) >= 5
    np_val = success_count
    nq_val = total_count - success_count
    normal_approx_valid = np_val >= 5 and nq_val >= 5

    if method_clean in ("clopper_pearson", "exact"):
        # Exact Clopper-Pearson interval based on Beta quantiles
        if success_count == 0:
            lower = 0.0
            upper = 1.0 - (alpha / 2.0) ** (1.0 / total_count)
        elif success_count == total_count:
            lower = (alpha / 2.0) ** (1.0 / total_count)
            upper = 1.0
        else:
            lower = stats.beta.ppf(alpha / 2.0, success_count, total_count - success_count + 1)
            upper = stats.beta.ppf(1.0 - alpha / 2.0, success_count + 1, total_count - success_count)
        method_desc = "Clopper-Pearson Exact Binomial Interval"
        assumptions_desc = "Exact non-parametric interval for binomial sampling; guarantees actual coverage >= nominal level."

    elif method_clean == "wald":
        if not normal_approx_valid:
            warnings.append(
                f"Wald normal approximation is inaccurate because np={np_val} or n(1-p)={nq_val} is < 5. "
                "Wilson score interval is strongly recommended."
            )
        se = math.sqrt(p_hat * (1.0 - p_hat) / total_count) if total_count > 0 else 0.0
        margin = z * se
        lower = max(0.0, p_hat - margin)
        upper = min(1.0, p_hat + margin)
        method_desc = "Wald Normal Approximation Interval"
        assumptions_desc = "Assumes normal approximation to binomial distribution (requires np >= 5 and n(1-p) >= 5)."

    else:
        # Default Wilson Score Interval
        # (p_hat + z^2/(2n) +/- z * sqrt(p_hat*(1-p_hat)/n + z^2/(4n^2))) / (1 + z^2/n)
        denom = 1.0 + (z ** 2) / total_count
        center = (p_hat + (z ** 2) / (2.0 * total_count)) / denom
        margin = (z * math.sqrt((p_hat * (1.0 - p_hat) / total_count) + (z ** 2) / (4.0 * (total_count ** 2)))) / denom
        lower = max(0.0, center - margin)
        upper = min(1.0, center + margin)
        method_desc = "Wilson Score Interval"
        assumptions_desc = "Asymmetric score interval with good coverage properties even for small n or extreme proportions."

    checks.append(
        AssumptionCheckResult(
            name="Binomial Normal Approximation Adequacy",
            passed=normal_approx_valid,
            status=AssumptionStatus.VALID if normal_approx_valid else AssumptionStatus.VALID_WITH_WARNINGS,
            statistic=_safe_float(min(np_val, nq_val)),
            details=f"Successes={np_val}, Failures={nq_val} (criterion >= 5).",
        )
    )

    return {
        "parameter": "population_proportion",
        "label": label,
        "sample_size": total_count,
        "successes": success_count,
        "estimate": _safe_float(p_hat),
        "confidence_level": conf_level,
        "lower_bound": _safe_float(lower),
        "upper_bound": _safe_float(upper),
        "method": method_desc,
        "assumptions": assumptions_desc,
        "assumption_checks": [c.to_dict() for c in checks],
        "status": derive_overall_status(checks, warnings),
        "warnings": warnings,
    }


def compute_two_means_ci(
    data1: np.ndarray,
    data2: np.ndarray,
    confidence_level: float = 0.95,
    equal_var: bool = False,
    paired: bool = False,
    label1: str = "Group 1",
    label2: str = "Group 2",
) -> Dict[str, Any]:
    """
    Computes confidence interval for the difference between two population means (mu1 - mu2).
    """
    conf_level, warn_conf = _validate_confidence_level(confidence_level)
    warnings: List[str] = [warn_conf] if warn_conf else []
    checks: List[AssumptionCheckResult] = []

    alpha = 1.0 - conf_level

    if paired:
        if len(data1) != len(data2):
            raise ValueError(f"Paired data must have equal lengths ({len(data1)} != {len(data2)}).")
        diff = data1 - data2
        ci_res = compute_mean_ci(diff, confidence_level=conf_level, method="t", col_name=f"{label1} - {label2}")
        ci_res["parameter"] = "mean_difference_paired"
        ci_res["method"] = "Paired Student's t-interval"
        ci_res["assumptions"] = "Assumes differences are independent and normally distributed."
        return ci_res

    n1, n2 = len(data1), len(data2)
    if n1 < 2 or n2 < 2:
        return {
            "parameter": "difference_between_means",
            "group1": label1,
            "group2": label2,
            "sample_sizes": {"n1": n1, "n2": n2},
            "estimate": None,
            "confidence_level": conf_level,
            "lower_bound": None,
            "upper_bound": None,
            "status": AssumptionStatus.INSUFFICIENT_DATA,
            "warnings": ["Both groups must have at least 2 observations."],
        }

    m1, m2 = float(np.mean(data1)), float(np.mean(data2))
    v1, v2 = float(np.var(data1, ddof=1)), float(np.var(data2, ddof=1))
    diff = m1 - m2

    checks.append(check_sample_size(n1, min_required=2, recommended=30, label=f"Sample Size ({label1})"))
    checks.append(check_sample_size(n2, min_required=2, recommended=30, label=f"Sample Size ({label2})"))
    checks.append(check_normality(data1, label=f"Normality ({label1})"))
    checks.append(check_normality(data2, label=f"Normality ({label2})"))

    homog_check = check_variance_homogeneity([data1, data2], [label1, label2])
    checks.append(homog_check)

    if equal_var:
        # Pooled variance Student's t
        df = n1 + n2 - 2
        sp2 = ((n1 - 1) * v1 + (n2 - 1) * v2) / df
        se = math.sqrt(sp2 * (1.0 / n1 + 1.0 / n2))
        method_desc = "Student's Two-Sample t-interval (Equal Variances)"
        assumptions_desc = "Assumes independent samples, normality, and homogeneous population variances."
    else:
        # Welch-Satterthwaite degrees of freedom
        se = math.sqrt(v1 / n1 + v2 / n2)
        if se > 0:
            df_num = (v1 / n1 + v2 / n2) ** 2
            df_denom = ((v1 / n1) ** 2) / (n1 - 1) + ((v2 / n2) ** 2) / (n2 - 1)
            df = df_num / df_denom if df_denom > 0 else (n1 + n2 - 2)
        else:
            df = n1 + n2 - 2
        method_desc = "Welch's Two-Sample t-interval (Unequal Variances)"
        assumptions_desc = "Assumes independent samples and approximate normality; robust to unequal variances."

    if se == 0:
        lower, upper, margin = diff, diff, 0.0
    else:
        t_crit = stats.t.ppf(1.0 - alpha / 2.0, df=df)
        margin = t_crit * se
        lower = diff - margin
        upper = diff + margin

    return {
        "parameter": "difference_between_means",
        "group1": label1,
        "group2": label2,
        "sample_sizes": {"n1": n1, "n2": n2},
        "estimate": _safe_float(diff),
        "mean1": _safe_float(m1),
        "mean2": _safe_float(m2),
        "confidence_level": conf_level,
        "lower_bound": _safe_float(lower),
        "upper_bound": _safe_float(upper),
        "standard_error": _safe_float(se),
        "degrees_of_freedom": _safe_float(df),
        "margin_of_error": _safe_float(margin),
        "method": method_desc,
        "assumptions": assumptions_desc,
        "assumption_checks": [c.to_dict() for c in checks],
        "status": derive_overall_status(checks, warnings),
        "warnings": warnings,
    }


def compute_two_proportions_ci(
    k1: int,
    n1: int,
    k2: int,
    n2: int,
    confidence_level: float = 0.95,
    label1: str = "Group 1",
    label2: str = "Group 2",
) -> Dict[str, Any]:
    """
    Computes confidence interval for difference between two independent proportions (p1 - p2).
    Uses Newcombe-Wilson hybrid score interval.
    """
    conf_level, warn_conf = _validate_confidence_level(confidence_level)
    warnings: List[str] = [warn_conf] if warn_conf else []

    if n1 <= 0 or n2 <= 0 or k1 < 0 or k1 > n1 or k2 < 0 or k2 > n2:
        return {
            "parameter": "difference_between_proportions",
            "estimate": None,
            "status": AssumptionStatus.INVALID_CONFIGURATION,
            "warnings": ["Invalid proportion counts."],
        }

    p1 = k1 / n1
    p2 = k2 / n2
    diff = p1 - p2

    # Compute individual Wilson score intervals
    ci1 = compute_proportion_ci(k1, n1, confidence_level=conf_level, method="wilson")
    ci2 = compute_proportion_ci(k2, n2, confidence_level=conf_level, method="wilson")

    l1, u1 = ci1["lower_bound"], ci1["upper_bound"]
    l2, u2 = ci2["lower_bound"], ci2["upper_bound"]

    if None in (l1, u1, l2, u2):
        return {
            "parameter": "difference_between_proportions",
            "estimate": _safe_float(diff),
            "status": AssumptionStatus.INSUFFICIENT_DATA,
            "warnings": ["Failed to construct Wilson bounds for components."],
        }

    # Newcombe's method 10
    lower = diff - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    upper = diff + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)

    return {
        "parameter": "difference_between_proportions",
        "group1": label1,
        "group2": label2,
        "sample_sizes": {"n1": n1, "n2": n2},
        "proportion1": _safe_float(p1),
        "proportion2": _safe_float(p2),
        "estimate": _safe_float(diff),
        "confidence_level": conf_level,
        "lower_bound": _safe_float(max(-1.0, lower)),
        "upper_bound": _safe_float(min(1.0, upper)),
        "method": "Newcombe-Wilson Hybrid Score Interval",
        "assumptions": "Independent binomial samples; robust across small and large sample sizes.",
        "status": AssumptionStatus.VALID,
        "warnings": warnings,
    }


def compute_bootstrap_ci(
    data: np.ndarray,
    statistic: str = "mean",
    confidence_level: float = 0.95,
    iterations: int = 1000,
    random_seed: int = 42,
    col_name: str = "variable",
) -> Dict[str, Any]:
    """
    Computes a non-parametric bootstrap percentile confidence interval.
    """
    conf_level, warn_conf = _validate_confidence_level(confidence_level)
    warnings: List[str] = [warn_conf] if warn_conf else []

    n = len(data)
    if n < 3:
        return {
            "parameter": f"bootstrap_{statistic}",
            "sample_size": n,
            "estimate": None,
            "status": AssumptionStatus.INSUFFICIENT_DATA,
            "warnings": ["Bootstrap requires at least 3 observations."],
        }

    # Bound iterations by settings
    max_iter = settings.STATS_BOOTSTRAP_MAX_ITERATIONS
    b_iter = max(100, min(iterations, max_iter))
    if iterations > max_iter:
        warnings.append(f"Requested bootstrap iterations ({iterations}) capped at maximum {max_iter}.")

    stat_fn: Callable[[np.ndarray], float]
    if statistic == "median":
        stat_fn = lambda x: float(np.median(x))
    elif statistic == "std":
        stat_fn = lambda x: float(np.std(x, ddof=1))
    elif statistic == "variance":
        stat_fn = lambda x: float(np.var(x, ddof=1))
    else:
        stat_fn = lambda x: float(np.mean(x))

    original_stat = stat_fn(data)

    rng = np.random.default_rng(random_seed)
    # Generate resamples
    boot_indices = rng.integers(0, n, size=(b_iter, n))
    boot_samples = data[boot_indices]
    boot_stats = np.apply_along_axis(stat_fn, axis=1, arr=boot_samples)

    alpha = 1.0 - conf_level
    lower_pct = (alpha / 2.0) * 100.0
    upper_pct = (1.0 - alpha / 2.0) * 100.0

    lower = float(np.percentile(boot_stats, lower_pct))
    upper = float(np.percentile(boot_stats, upper_pct))
    boot_se = float(np.std(boot_stats, ddof=1))

    return {
        "parameter": f"bootstrap_{statistic}",
        "column_name": col_name,
        "sample_size": n,
        "estimate": _safe_float(original_stat),
        "confidence_level": conf_level,
        "lower_bound": _safe_float(lower),
        "upper_bound": _safe_float(upper),
        "standard_error": _safe_float(boot_se),
        "bootstrap_iterations": b_iter,
        "random_seed": random_seed,
        "method": "Non-parametric Percentile Bootstrap",
        "assumptions": "Assumes data is an empirical representative sample of the underlying population.",
        "status": AssumptionStatus.VALID,
        "warnings": warnings,
    }
