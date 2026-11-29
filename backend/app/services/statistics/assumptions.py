"""
Phase 6: Statistical Assumptions and Interpretation Framework

Provides reusable diagnostics for verifying statistical assumptions:
- Minimum sample size & missing-value checks
- Normality testing (Shapiro-Wilk for n <= 5000, D'Agostino-Pearson for larger n)
- Homogeneity of variance (Levene's test / Brown-Forsythe)
- Contingency table expected frequency evaluation (Cochran's rule)
- Multicollinearity and matrix conditioning (Condition number, VIF)
- Constant variable and zero-variance detection
"""
from dataclasses import asdict, dataclass
import math
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from scipy import stats

from app.services.profiling_service import _safe_float, _safe_int


class AssumptionStatus:
    """Standardized statistical assumption check statuses."""
    VALID = "valid"
    VALID_WITH_WARNINGS = "valid_with_warnings"
    INSUFFICIENT_DATA = "insufficient_data"
    INVALID_CONFIGURATION = "invalid_configuration"
    UNSUPPORTED = "unsupported"


@dataclass
class AssumptionCheckResult:
    """Standardized structure for individual assumption checks."""
    name: str
    passed: bool
    status: str
    statistic: Optional[float] = None
    p_value: Optional[float] = None
    details: str = ""
    recommendation: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def derive_overall_status(
    checks: List[Union[AssumptionCheckResult, Dict[str, Any]]],
    warnings: Optional[List[str]] = None,
) -> str:
    """
    Derives the composite analysis status from individual assumption checks.
    Order of precedence:
    1. invalid_configuration
    2. unsupported
    3. insufficient_data
    4. valid_with_warnings (if any check failed or warnings exist)
    5. valid
    """
    statuses = set()
    for c in checks:
        st = c.status if isinstance(c, AssumptionCheckResult) else c.get("status")
        if st:
            statuses.add(st)

    if AssumptionStatus.INVALID_CONFIGURATION in statuses:
        return AssumptionStatus.INVALID_CONFIGURATION
    if AssumptionStatus.UNSUPPORTED in statuses:
        return AssumptionStatus.UNSUPPORTED
    if AssumptionStatus.INSUFFICIENT_DATA in statuses:
        return AssumptionStatus.INSUFFICIENT_DATA
    if AssumptionStatus.VALID_WITH_WARNINGS in statuses or (warnings and len(warnings) > 0):
        return AssumptionStatus.VALID_WITH_WARNINGS

    # Check if any check failed
    for c in checks:
        passed = c.passed if isinstance(c, AssumptionCheckResult) else c.get("passed", True)
        if not passed:
            return AssumptionStatus.VALID_WITH_WARNINGS

    return AssumptionStatus.VALID


def check_sample_size(
    n: int,
    min_required: int = 2,
    recommended: int = 30,
    label: str = "Sample Size",
) -> AssumptionCheckResult:
    """Validates observation count against statistical minimums and CLT guidance."""
    if n < min_required:
        return AssumptionCheckResult(
            name=label,
            passed=False,
            status=AssumptionStatus.INSUFFICIENT_DATA,
            details=f"Observation count ({n}) is below the required minimum of {min_required}.",
            recommendation="Gather additional observations before performing statistical inference.",
        )
    if n < recommended:
        return AssumptionCheckResult(
            name=label,
            passed=True,
            status=AssumptionStatus.VALID_WITH_WARNINGS,
            details=f"Sample size ({n}) is small (recommended >= {recommended} for asymptotic validity).",
            recommendation="Consider exact or non-parametric alternatives if normality cannot be established.",
        )
    return AssumptionCheckResult(
        name=label,
        passed=True,
        status=AssumptionStatus.VALID,
        details=f"Sample size ({n}) satisfies asymptotic adequacy criteria.",
    )


def check_missing_values(
    total_count: int,
    missing_count: int,
    policy: str = "drop",
    max_missing_pct: float = 0.5,
    label: str = "Missing Values",
) -> AssumptionCheckResult:
    """Evaluates data completeness and missing-value handling policy."""
    if total_count == 0:
        return AssumptionCheckResult(
            name=label,
            passed=False,
            status=AssumptionStatus.INSUFFICIENT_DATA,
            details="Dataset contains no observations.",
            recommendation="Provide a dataset with non-empty rows.",
        )

    missing_pct = missing_count / total_count
    if missing_count == total_count:
        return AssumptionCheckResult(
            name=label,
            passed=False,
            status=AssumptionStatus.INSUFFICIENT_DATA,
            details="All observations in the target column(s) are missing/null.",
            recommendation="Ensure target column contains valid, non-null values.",
        )

    if missing_pct > max_missing_pct:
        return AssumptionCheckResult(
            name=label,
            passed=True,
            status=AssumptionStatus.VALID_WITH_WARNINGS,
            details=(
                f"Missing values account for {round(missing_pct * 100, 2)}% of records. "
                f"Policy '{policy}' will exclude missing cases, potentially introducing attrition bias."
            ),
            recommendation="Investigate mechanisms of missingness (MCAR vs MAR vs MNAR).",
        )

    return AssumptionCheckResult(
        name=label,
        passed=True,
        status=AssumptionStatus.VALID,
        details=f"Missing values ({missing_count} rows, {round(missing_pct * 100, 2)}%) handled by policy '{policy}'.",
    )


def validate_numeric_series(
    series: pd.Series,
    col_name: str,
    allow_constant: bool = False,
    min_observations: int = 2,
) -> Tuple[np.ndarray, List[AssumptionCheckResult], List[str]]:
    """
    Cleans a series to a 1D NumPy array of finite floats.
    Returns: (clean_array, assumption_checks, warnings)
    """
    checks: List[AssumptionCheckResult] = []
    warnings: List[str] = []

    total_len = len(series)
    numeric_s = pd.to_numeric(series, errors="coerce")
    valid_mask = np.isfinite(numeric_s.to_numpy(dtype=float, na_value=np.nan))
    clean_arr = numeric_s[valid_mask].to_numpy(dtype=float)

    missing_count = total_len - len(clean_arr)
    checks.append(check_missing_values(total_len, missing_count))

    if len(clean_arr) < min_observations:
        checks.append(check_sample_size(len(clean_arr), min_required=min_observations))
        warnings.append(
            f"Column '{col_name}' has insufficient valid numeric observations ({len(clean_arr)} < {min_observations})."
        )
        return clean_arr, checks, warnings

    # Check for constant column (zero variance)
    val_min = np.min(clean_arr)
    val_max = np.max(clean_arr)
    if val_min == val_max:
        if not allow_constant:
            checks.append(
                AssumptionCheckResult(
                    name=f"Variance Check ({col_name})",
                    passed=False,
                    status=AssumptionStatus.INVALID_CONFIGURATION,
                    details=f"Column '{col_name}' has constant value ({val_min}) with zero variance.",
                    recommendation="Remove constant columns from statistical analyses.",
                )
            )
            warnings.append(f"Column '{col_name}' has zero variance.")
        else:
            checks.append(
                AssumptionCheckResult(
                    name=f"Variance Check ({col_name})",
                    passed=True,
                    status=AssumptionStatus.VALID_WITH_WARNINGS,
                    details=f"Column '{col_name}' is constant ({val_min}).",
                )
            )

    return clean_arr, checks, warnings


def check_normality(
    data: np.ndarray,
    alpha: float = 0.05,
    label: str = "Normality",
) -> AssumptionCheckResult:
    """
    Evaluates empirical data normality.
    Uses Shapiro-Wilk for 3 <= n <= 5000, D'Agostino-Pearson for n > 5000.
    """
    n = len(data)
    if n < 3:
        return AssumptionCheckResult(
            name=label,
            passed=False,
            status=AssumptionStatus.INSUFFICIENT_DATA,
            details=f"Sample size ({n}) is too small to perform normality test (minimum 3 required).",
            recommendation="Collect more data or use non-parametric methods.",
        )

    # Check for constant data
    if np.all(data == data[0]):
        return AssumptionCheckResult(
            name=label,
            passed=False,
            status=AssumptionStatus.INVALID_CONFIGURATION,
            details="Data is constant. Normality is undefined for zero variance.",
            recommendation="Exclude constant variables.",
        )

    try:
        if n <= 5000:
            stat, p_val = stats.shapiro(data)
            test_used = "Shapiro-Wilk"
        else:
            stat, p_val = stats.normaltest(data)
            test_used = "D'Agostino-Pearson"

        stat_f = _safe_float(stat)
        p_val_f = _safe_float(p_val)
        passed = bool(p_val >= alpha) if p_val is not None else False

        if passed:
            details = (
                f"{test_used} test did not reject normality (statistic={stat_f}, p={p_val_f} >= {alpha}). "
                "Parametric normality assumption is tenable."
            )
            rec = None
            st = AssumptionStatus.VALID
        else:
            details = (
                f"{test_used} test rejected normality (statistic={stat_f}, p={p_val_f} < {alpha}). "
                "Data deviates significantly from a Gaussian distribution."
            )
            rec = "Consider non-parametric tests (e.g. Mann-Whitney U, Wilcoxon, Kruskal-Wallis) or data transformation."
            st = AssumptionStatus.VALID_WITH_WARNINGS

        return AssumptionCheckResult(
            name=f"{label} ({test_used})",
            passed=passed,
            status=st,
            statistic=stat_f,
            p_value=p_val_f,
            details=details,
            recommendation=rec,
        )
    except Exception as exc:
        return AssumptionCheckResult(
            name=label,
            passed=False,
            status=AssumptionStatus.VALID_WITH_WARNINGS,
            details=f"Normality test could not be computed: {str(exc)[:150]}",
            recommendation="Inspect data visually via histogram or Q-Q plot.",
        )


def check_variance_homogeneity(
    groups: List[np.ndarray],
    group_names: Optional[List[str]] = None,
    alpha: float = 0.05,
    label: str = "Homogeneity of Variance (Levene)",
) -> AssumptionCheckResult:
    """
    Evaluates homoscedasticity across 2 or more groups using Levene's test (median center / Brown-Forsythe).
    """
    if len(groups) < 2:
        return AssumptionCheckResult(
            name=label,
            passed=False,
            status=AssumptionStatus.INVALID_CONFIGURATION,
            details="At least 2 groups are required for homogeneity testing.",
        )

    for i, g in enumerate(groups):
        grp_lbl = group_names[i] if group_names and i < len(group_names) else f"Group {i+1}"
        if len(g) < 2:
            return AssumptionCheckResult(
                name=label,
                passed=False,
                status=AssumptionStatus.INSUFFICIENT_DATA,
                details=f"{grp_lbl} has fewer than 2 valid observations.",
                recommendation="Ensure each group has at least 2 distinct observations.",
            )

    try:
        stat, p_val = stats.levene(*groups, center="median")
        stat_f = _safe_float(stat)
        p_val_f = _safe_float(p_val)
        passed = bool(p_val >= alpha) if p_val is not None else False

        if passed:
            details = (
                f"Levene's test did not reject equal variances (statistic={stat_f}, p={p_val_f} >= {alpha}). "
                "Assumption of equal group variances is met."
            )
            rec = None
            st = AssumptionStatus.VALID
        else:
            details = (
                f"Levene's test rejected equal variances (statistic={stat_f}, p={p_val_f} < {alpha}). "
                "Heteroscedasticity detected across groups."
            )
            rec = "Use Welch's t-test or Welch's ANOVA, which do not assume equal variances."
            st = AssumptionStatus.VALID_WITH_WARNINGS

        return AssumptionCheckResult(
            name=label,
            passed=passed,
            status=st,
            statistic=stat_f,
            p_value=p_val_f,
            details=details,
            recommendation=rec,
        )
    except Exception as exc:
        return AssumptionCheckResult(
            name=label,
            passed=False,
            status=AssumptionStatus.VALID_WITH_WARNINGS,
            details=f"Homogeneity test could not be computed: {str(exc)[:150]}",
            recommendation="Verify group sample sizes and variances.",
        )


def check_contingency_expected_frequencies(
    observed_table: np.ndarray,
    label: str = "Expected Cell Frequencies (Cochran's Rule)",
) -> Tuple[AssumptionCheckResult, np.ndarray]:
    """
    Validates contingency table for Chi-Square test of independence.
    Cochran (1954): All expected frequencies >= 1, and at least 80% >= 5.
    Returns: (AssumptionCheckResult, expected_frequencies_matrix)
    """
    row_sums = observed_table.sum(axis=1, keepdims=True)
    col_sums = observed_table.sum(axis=0, keepdims=True)
    total = observed_table.sum()

    if total == 0:
        return (
            AssumptionCheckResult(
                name=label,
                passed=False,
                status=AssumptionStatus.INSUFFICIENT_DATA,
                details="Contingency table sum is zero.",
            ),
            np.zeros_like(observed_table, dtype=float),
        )

    expected = (row_sums @ col_sums) / total
    min_exp = float(np.min(expected))
    pct_under_5 = float(np.mean(expected < 5.0) * 100.0)

    if min_exp < 1.0:
        return (
            AssumptionCheckResult(
                name=label,
                passed=False,
                status=AssumptionStatus.VALID_WITH_WARNINGS,
                details=(
                    f"Minimum expected cell frequency is {round(min_exp, 2)} (< 1.0). "
                    "Chi-square approximation is unreliable."
                ),
                recommendation="Combine categories or use Fisher's exact test if a 2x2 table.",
            ),
            expected,
        )

    if pct_under_5 > 20.0:
        return (
            AssumptionCheckResult(
                name=label,
                passed=False,
                status=AssumptionStatus.VALID_WITH_WARNINGS,
                details=(
                    f"{round(pct_under_5, 1)}% of cells have expected frequencies < 5.0 "
                    "(Cochran's rule requires <= 20%)."
                ),
                recommendation="Consider combining sparse categories or using Fisher's exact test.",
            ),
            expected,
        )

    return (
        AssumptionCheckResult(
            name=label,
            passed=True,
            status=AssumptionStatus.VALID,
            details=(
                f"All expected frequencies >= 1.0 (min={round(min_exp, 2)}) and "
                f"{round(100.0 - pct_under_5, 1)}% >= 5.0, satisfying Cochran's rule."
            ),
        ),
        expected,
    )


def check_collinearity(
    X: np.ndarray,
    feature_names: List[str],
    max_condition_number: float = 30.0,
    max_vif: float = 10.0,
    label: str = "Multicollinearity & Conditioning",
) -> Tuple[AssumptionCheckResult, Dict[str, Optional[float]]]:
    """
    Checks multicollinearity among regression predictors using:
    1. Condition number of design matrix X (including intercept column).
    2. Variance Inflation Factor (VIF) for each predictor.
    """
    n, p = X.shape
    vif_dict: Dict[str, Optional[float]] = {}

    if n <= p:
        return (
            AssumptionCheckResult(
                name=label,
                passed=False,
                status=AssumptionStatus.INVALID_CONFIGURATION,
                details=f"Observation count ({n}) must exceed the number of predictors ({p}).",
                recommendation="Reduce predictor count or acquire additional samples.",
            ),
            {name: None for name in feature_names},
        )

    # Compute condition number
    try:
        cond_num = float(np.linalg.cond(X))
    except Exception:
        cond_num = float("inf")

    # Compute VIF per predictor (regressing X_j against all other X)
    high_vif_features = []
    for j, name in enumerate(feature_names):
        # Target feature j vs rest
        y_j = X[:, j]
        other_indices = [idx for idx in range(p) if idx != j]
        if not other_indices:
            vif_dict[name] = 1.0
            continue

        X_other = X[:, other_indices]
        # Add intercept to X_other
        X_other_with_const = np.column_stack([np.ones(n), X_other])
        try:
            beta, residuals, rank, s = np.linalg.lstsq(X_other_with_const, y_j, rcond=None)
            y_pred = X_other_with_const @ beta
            ss_tot = np.sum((y_j - np.mean(y_j)) ** 2)
            ss_res = np.sum((y_j - y_pred) ** 2)
            if ss_tot == 0:
                vif = float("inf")
            else:
                r2 = max(0.0, min(1.0 - (ss_res / ss_tot), 0.999999))
                vif = 1.0 / (1.0 - r2)
        except Exception:
            vif = None

        vif_f = _safe_float(vif)
        vif_dict[name] = vif_f
        if vif_f is not None and vif_f > max_vif:
            high_vif_features.append(f"{name} (VIF={vif_f})")

    cond_f = _safe_float(cond_num)
    if cond_num > max_condition_number or len(high_vif_features) > 0:
        details_msg = f"Matrix condition number: {cond_f} (threshold: {max_condition_number}). "
        if high_vif_features:
            details_msg += f"Features exceeding VIF {max_vif}: {', '.join(high_vif_features)}."
        return (
            AssumptionCheckResult(
                name=label,
                passed=False,
                status=AssumptionStatus.VALID_WITH_WARNINGS,
                statistic=cond_f,
                details=details_msg,
                recommendation="Address collinearity by removing correlated predictors or applying regularization.",
            ),
            vif_dict,
        )

    return (
        AssumptionCheckResult(
            name=label,
            passed=True,
            status=AssumptionStatus.VALID,
            statistic=cond_f,
            details=f"Condition number ({cond_f}) is well-conditioned (< {max_condition_number}). VIFs are acceptable.",
        ),
        vif_dict,
    )
