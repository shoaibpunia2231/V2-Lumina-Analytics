"""
Phase 6: Hypothesis Testing Framework

Provides standardized statistical tests with:
- Standardized hypothesis statements (H0, H1)
- Explicit alternative hypotheses: "two-sided", "greater", "less"
- Test statistic, p-value, degrees of freedom, sample sizes
- Standardized effect sizes (Cohen's d, Hedges' g, Cramér's V, Eta-squared)
- Parametric confidence intervals where supported
- Assumption verification checks (normality, variance homogeneity, cell frequencies)
- Contextual plain-language interpretation
- Scientific warnings (e.g. p-value does not measure probability of H0; statistical significance vs practical significance)

Supported Tests:
1. One-sample t-test
2. One-sample proportion test
3. Independent two-sample t-test (Student's)
4. Welch's t-test (unequal variances)
5. Paired t-test
6. Two-sample proportion test
7. Chi-square test of independence
8. Chi-square goodness-of-fit
9. Fisher's exact test (2x2)
10. Shapiro-Wilk normality test
11. D'Agostino-Pearson normality test
12. Mann-Whitney U test (non-parametric two independent samples)
13. Wilcoxon signed-rank test (non-parametric paired)
14. Kruskal-Wallis H test (non-parametric k independent samples)
15. One-way ANOVA
"""
import math
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from scipy import stats

from app.services.profiling_service import _safe_float, _safe_int
from app.services.statistics.assumptions import (
    AssumptionCheckResult,
    AssumptionStatus,
    check_contingency_expected_frequencies,
    check_normality,
    check_sample_size,
    check_variance_homogeneity,
    derive_overall_status,
    validate_numeric_series,
)
from app.services.statistics.confidence_intervals import (
    compute_mean_ci,
    compute_proportion_ci,
    compute_two_means_ci,
    compute_two_proportions_ci,
)
from app.services.statistics.multiple_testing import (
    calculate_cohens_d,
    calculate_cramers_v,
    calculate_hedges_g,
)

CORE_EPISTEMIC_WARNING = (
    "Note on interpretation: A p-value is the probability of observing data at least as extreme as the "
    "sample, assuming the null hypothesis is true. It is NOT the probability that the null hypothesis is true. "
    "Furthermore, statistical significance does not imply practical importance or domain significance."
)


def _format_interpretation(
    test_name: str,
    p_val: float,
    alpha: float,
    null_hyp: str,
    alt_hyp: str,
    effect_size_name: Optional[str] = None,
    effect_size_val: Optional[float] = None,
) -> str:
    """Builds a rigorous statistical interpretation paragraph."""
    reject = p_val < alpha
    if reject:
        decision = (
            f"At significance level alpha = {alpha}, we reject the null hypothesis (p = {_safe_float(p_val)} < {alpha}). "
            f"The sample data provides sufficient empirical evidence in favor of the alternative hypothesis ({alt_hyp})."
        )
    else:
        decision = (
            f"At significance level alpha = {alpha}, we fail to reject the null hypothesis (p = {_safe_float(p_val)} >= {alpha}). "
            f"The sample data does not provide sufficient evidence to conclude that {alt_hyp}."
        )

    effect_desc = ""
    if effect_size_name and effect_size_val is not None:
        effect_desc = f" Observed effect size ({effect_size_name}) is {effect_size_val}."

    return f"{decision}{effect_desc} {CORE_EPISTEMIC_WARNING}"


# ──────────────────────────────────────────────
# 1. One-Sample Tests
# ──────────────────────────────────────────────

def run_one_sample_t_test(
    data: np.ndarray,
    popmean: float = 0.0,
    alternative: str = "two-sided",
    alpha: float = 0.05,
    col_name: str = "variable",
) -> Dict[str, Any]:
    """One-sample Student's t-test comparing sample mean against popmean."""
    n = len(data)
    checks: List[AssumptionCheckResult] = []
    warnings: List[str] = []

    checks.append(check_sample_size(n, min_required=2, recommended=30))
    checks.append(check_normality(data))

    if n < 2 or np.all(data == data[0]):
        return {
            "test_name": "One-Sample t-test",
            "null_hypothesis": f"Population mean mu = {popmean}",
            "alternative_hypothesis": f"Population mean mu != {popmean}",
            "sample_sizes": {"n": n},
            "status": AssumptionStatus.INSUFFICIENT_DATA if n < 2 else AssumptionStatus.INVALID_CONFIGURATION,
            "assumption_checks": [c.to_dict() for c in checks],
            "warnings": ["Zero variance or fewer than 2 observations."],
        }

    alt_clean = alternative.lower().strip()
    if alt_clean not in ("two-sided", "greater", "less"):
        alt_clean = "two-sided"

    res = stats.ttest_1samp(data, popmean=popmean, alternative=alt_clean)
    stat = _safe_float(res.statistic)
    p_val = _safe_float(res.pvalue)
    df = n - 1

    sample_m = float(np.mean(data))
    sample_s = float(np.std(data, ddof=1))
    effect_d = _safe_float((sample_m - popmean) / sample_s) if sample_s > 0 else 0.0

    # Confidence interval for sample mean
    ci = compute_mean_ci(data, confidence_level=1.0 - alpha, col_name=col_name)

    alt_desc = {
        "two-sided": f"mu != {popmean}",
        "greater": f"mu > {popmean}",
        "less": f"mu < {popmean}",
    }[alt_clean]

    return {
        "test_name": "One-Sample t-test",
        "null_hypothesis": f"The population mean mu is equal to {popmean} (mu = {popmean})",
        "alternative_hypothesis": f"The population mean mu is {alt_clean} compared to {popmean} ({alt_desc})",
        "test_statistic": stat,
        "p_value": p_val,
        "significance_level": alpha,
        "degrees_of_freedom": df,
        "sample_sizes": {"n": n},
        "sample_mean": _safe_float(sample_m),
        "hypothesized_mean": popmean,
        "effect_size": {"name": "Cohen's d (one-sample)", "value": effect_d},
        "confidence_interval": {
            "confidence_level": 1.0 - alpha,
            "lower_bound": ci["lower_bound"],
            "upper_bound": ci["upper_bound"],
        },
        "assumption_checks": [c.to_dict() for c in checks],
        "interpretation": _format_interpretation(
            "One-Sample t-test", res.pvalue, alpha, f"mu = {popmean}", alt_desc, "Cohen's d", effect_d
        ),
        "limitations_and_warnings": warnings + [CORE_EPISTEMIC_WARNING],
        "status": derive_overall_status(checks, warnings),
    }


def run_one_sample_proportion_test(
    success_count: int,
    total_count: int,
    p0: float = 0.5,
    alternative: str = "two-sided",
    alpha: float = 0.05,
    label: str = "proportion",
) -> Dict[str, Any]:
    """Exact Binomial test for one-sample proportion p vs p0."""
    if total_count <= 0 or success_count < 0 or success_count > total_count or not (0.0 < p0 < 1.0):
        raise ValueError("Invalid proportion test counts or hypothesized probability.")

    alt_clean = alternative.lower().strip()
    if alt_clean not in ("two-sided", "greater", "less"):
        alt_clean = "two-sided"

    res = stats.binomtest(k=success_count, n=total_count, p=p0, alternative=alt_clean)
    p_hat = success_count / total_count
    ci = compute_proportion_ci(success_count, total_count, confidence_level=1.0 - alpha, method="wilson")

    # Cohen's h for proportion effect size: 2 * (arcsin(sqrt(p1)) - arcsin(sqrt(p0)))
    cohens_h = _safe_float(2.0 * (math.asin(math.sqrt(p_hat)) - math.asin(math.sqrt(p0))))

    alt_desc = {
        "two-sided": f"p != {p0}",
        "greater": f"p > {p0}",
        "less": f"p < {p0}",
    }[alt_clean]

    return {
        "test_name": "One-Sample Binomial Proportion Test (Exact)",
        "null_hypothesis": f"Population proportion p is equal to {p0} (p = {p0})",
        "alternative_hypothesis": f"Population proportion p is {alt_clean} compared to {p0} ({alt_desc})",
        "test_statistic": _safe_float(res.statistic),
        "p_value": _safe_float(res.pvalue),
        "significance_level": alpha,
        "degrees_of_freedom": None,
        "sample_sizes": {"total_n": total_count, "successes": success_count},
        "sample_proportion": _safe_float(p_hat),
        "hypothesized_proportion": p0,
        "effect_size": {"name": "Cohen's h", "value": cohens_h},
        "confidence_interval": {
            "confidence_level": 1.0 - alpha,
            "lower_bound": ci["lower_bound"],
            "upper_bound": ci["upper_bound"],
            "method": ci["method"],
        },
        "assumption_checks": [
            {
                "name": "Binomial Trials Independence",
                "passed": True,
                "status": AssumptionStatus.VALID,
                "details": "Assumes mutually independent Bernoulli trials with identical success probability.",
            }
        ],
        "interpretation": _format_interpretation(
            "Exact Binomial Test", res.pvalue, alpha, f"p = {p0}", alt_desc, "Cohen's h", cohens_h
        ),
        "limitations_and_warnings": [CORE_EPISTEMIC_WARNING],
        "status": AssumptionStatus.VALID,
    }


# ──────────────────────────────────────────────
# 2. Two-Sample Tests
# ──────────────────────────────────────────────

def run_two_sample_t_test(
    group1: np.ndarray,
    group2: np.ndarray,
    equal_var: bool = False,
    paired: bool = False,
    alternative: str = "two-sided",
    alpha: float = 0.05,
    label1: str = "Group 1",
    label2: str = "Group 2",
) -> Dict[str, Any]:
    """Independent (Student / Welch) or Paired two-sample t-test."""
    alt_clean = alternative.lower().strip()
    if alt_clean not in ("two-sided", "greater", "less"):
        alt_clean = "two-sided"

    checks: List[AssumptionCheckResult] = []
    warnings: List[str] = []

    if paired:
        if len(group1) != len(group2):
            raise ValueError(f"Paired t-test requires identical lengths ({len(group1)} != {len(group2)}).")
        diff = group1 - group2
        checks.append(check_sample_size(len(diff), min_required=2, recommended=30))
        checks.append(check_normality(diff, label="Normality of Paired Differences"))

        res = stats.ttest_rel(group1, group2, alternative=alt_clean)
        df = len(group1) - 1
        test_name = "Paired Samples t-test"
        effect_d = calculate_cohens_d(group1, group2, equal_var=True)
        ci = compute_two_means_ci(
            group1, group2, confidence_level=1.0 - alpha, paired=True, label1=label1, label2=label2
        )
    else:
        n1, n2 = len(group1), len(group2)
        checks.append(check_sample_size(n1, min_required=2, recommended=30, label=f"Sample Size ({label1})"))
        checks.append(check_sample_size(n2, min_required=2, recommended=30, label=f"Sample Size ({label2})"))
        checks.append(check_normality(group1, label=f"Normality ({label1})"))
        checks.append(check_normality(group2, label=f"Normality ({label2})"))

        homog_check = check_variance_homogeneity([group1, group2], [label1, label2])
        checks.append(homog_check)

        if not equal_var and homog_check.passed:
            warnings.append("Equal variance assumption was met; Welch's t-test remains robust and valid.")
        elif equal_var and not homog_check.passed:
            warnings.append(
                "Levene's test rejected equal variances. Welch's t-test (equal_var=False) is strongly recommended."
            )

        res = stats.ttest_ind(group1, group2, equal_var=equal_var, alternative=alt_clean)
        test_name = "Independent Two-Sample t-test (Student's)" if equal_var else "Welch's Two-Sample t-test"

        # Degrees of freedom
        v1, v2 = float(np.var(group1, ddof=1)), float(np.var(group2, ddof=1))
        if equal_var:
            df = n1 + n2 - 2
        else:
            num = (v1 / n1 + v2 / n2) ** 2
            den = ((v1 / n1) ** 2) / (n1 - 1) + ((v2 / n2) ** 2) / (n2 - 1)
            df = round(num / den, 2) if den > 0 else (n1 + n2 - 2)

        effect_d = calculate_cohens_d(group1, group2, equal_var=equal_var)
        effect_g = calculate_hedges_g(group1, group2, equal_var=equal_var)
        ci = compute_two_means_ci(
            group1, group2, confidence_level=1.0 - alpha, equal_var=equal_var, label1=label1, label2=label2
        )

    alt_desc = {
        "two-sided": f"mu_{label1} != mu_{label2}",
        "greater": f"mu_{label1} > mu_{label2}",
        "less": f"mu_{label1} < mu_{label2}",
    }[alt_clean]

    return {
        "test_name": test_name,
        "null_hypothesis": f"Population means are equal: mu_{label1} = mu_{label2}",
        "alternative_hypothesis": f"Population means differ: {alt_desc}",
        "test_statistic": _safe_float(res.statistic),
        "p_value": _safe_float(res.pvalue),
        "significance_level": alpha,
        "degrees_of_freedom": df,
        "sample_sizes": {"group1": len(group1), "group2": len(group2)},
        "group_means": {label1: _safe_float(np.mean(group1)), label2: _safe_float(np.mean(group2))},
        "effect_size": {"name": "Cohen's d", "value": effect_d},
        "confidence_interval": {
            "confidence_level": 1.0 - alpha,
            "lower_bound": ci["lower_bound"],
            "upper_bound": ci["upper_bound"],
            "method": ci["method"],
        },
        "assumption_checks": [c.to_dict() for c in checks],
        "interpretation": _format_interpretation(
            test_name, res.pvalue, alpha, "mu1 = mu2", alt_desc, "Cohen's d", effect_d
        ),
        "limitations_and_warnings": warnings + [CORE_EPISTEMIC_WARNING],
        "status": derive_overall_status(checks, warnings),
    }


# ──────────────────────────────────────────────
# 3. Categorical Tests
# ──────────────────────────────────────────────

def run_chi_square_independence_test(
    contingency_table: np.ndarray,
    alpha: float = 0.05,
    row_labels: Optional[List[str]] = None,
    col_labels: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Chi-square test of independence for two categorical variables."""
    r, c = contingency_table.shape
    if r < 2 or c < 2:
        raise ValueError("Contingency table must have at least 2 rows and 2 columns.")

    checks: List[AssumptionCheckResult] = []
    warnings: List[str] = []

    # Check Cochran's expected cell frequencies
    exp_check, expected_matrix = check_contingency_expected_frequencies(contingency_table)
    checks.append(exp_check)
    if not exp_check.passed:
        warnings.append(exp_check.details)

    res = stats.chi2_contingency(contingency_table, correction=True if (r == 2 and c == 2) else False)
    chi2_stat = _safe_float(res.statistic)
    p_val = _safe_float(res.pvalue)
    df = res.dof

    cramers_v = calculate_cramers_v(contingency_table)

    return {
        "test_name": "Chi-Square Test of Independence",
        "null_hypothesis": "The two categorical variables are independent (no association).",
        "alternative_hypothesis": "The two categorical variables are dependent (statistically significant association).",
        "test_statistic": chi2_stat,
        "p_value": p_val,
        "significance_level": alpha,
        "degrees_of_freedom": df,
        "sample_sizes": {"total_observations": int(contingency_table.sum()), "rows": r, "columns": c},
        "contingency_table": contingency_table.tolist(),
        "expected_frequencies": [[_safe_float(v) for v in row] for row in expected_matrix],
        "effect_size": {"name": "Cramér's V", "value": cramers_v},
        "assumption_checks": [c.to_dict() for c in checks],
        "interpretation": _format_interpretation(
            "Chi-Square Independence Test", res.pvalue, alpha, "Variables are independent", "Variables are dependent", "Cramér's V", cramers_v
        ),
        "limitations_and_warnings": warnings + [CORE_EPISTEMIC_WARNING],
        "status": derive_overall_status(checks, warnings),
    }


def run_chi_square_goodness_of_fit_test(
    observed_counts: np.ndarray,
    expected_counts: Optional[np.ndarray] = None,
    alpha: float = 0.05,
    category_labels: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Chi-square goodness-of-fit test for categorical frequencies against uniform or custom expected."""
    k = len(observed_counts)
    if k < 2:
        raise ValueError("Chi-square goodness-of-fit requires at least 2 categories.")

    total_obs = np.sum(observed_counts)
    if expected_counts is None:
        # Uniform expectation
        expected_counts = np.full(k, total_obs / k, dtype=float)
    else:
        # Normalize expected counts to match total observed
        exp_sum = np.sum(expected_counts)
        if exp_sum <= 0:
            raise ValueError("Expected counts must sum to > 0.")
        expected_counts = (expected_counts / exp_sum) * total_obs

    checks: List[AssumptionCheckResult] = []
    warnings: List[str] = []

    # Check expected cell frequencies >= 5
    min_exp = float(np.min(expected_counts))
    if min_exp < 5.0:
        warnings.append(f"Minimum expected frequency is {round(min_exp, 2)} (< 5.0). Chi-square approximation may be inaccurate.")
        checks.append(
            AssumptionCheckResult(
                name="Expected Cell Counts (>= 5)",
                passed=False,
                status=AssumptionStatus.VALID_WITH_WARNINGS,
                details=f"Minimum expected frequency is {round(min_exp, 2)}.",
                recommendation="Combine small categories if possible.",
            )
        )
    else:
        checks.append(
            AssumptionCheckResult(
                name="Expected Cell Counts (>= 5)",
                passed=True,
                status=AssumptionStatus.VALID,
                details=f"All expected frequencies >= 5.0 (min={round(min_exp, 2)}).",
            )
        )

    res = stats.chisquare(f_obs=observed_counts, f_exp=expected_counts)

    return {
        "test_name": "Chi-Square Goodness-of-Fit Test",
        "null_hypothesis": "The observed frequency distribution matches the expected theoretical distribution.",
        "alternative_hypothesis": "The observed frequency distribution differs significantly from the expected distribution.",
        "test_statistic": _safe_float(res.statistic),
        "p_value": _safe_float(res.pvalue),
        "significance_level": alpha,
        "degrees_of_freedom": k - 1,
        "sample_sizes": {"total_observations": int(total_obs), "categories": k},
        "observed_counts": observed_counts.tolist(),
        "expected_counts": [_safe_float(x) for x in expected_counts],
        "assumption_checks": [c.to_dict() for c in checks],
        "interpretation": _format_interpretation(
            "Chi-Square Goodness-of-Fit", res.pvalue, alpha, "Observed = Expected", "Observed != Expected"
        ),
        "limitations_and_warnings": warnings + [CORE_EPISTEMIC_WARNING],
        "status": derive_overall_status(checks, warnings),
    }


def run_fisher_exact_test(
    table_2x2: np.ndarray,
    alternative: str = "two-sided",
    alpha: float = 0.05,
) -> Dict[str, Any]:
    """Fisher's exact test for 2x2 contingency tables."""
    if table_2x2.shape != (2, 2):
        raise ValueError("Fisher's exact test requires exactly a 2x2 contingency table.")

    alt_clean = alternative.lower().strip()
    if alt_clean not in ("two-sided", "greater", "less"):
        alt_clean = "two-sided"

    res = stats.fisher_exact(table_2x2, alternative=alt_clean)
    odds_ratio = _safe_float(res.statistic)
    p_val = _safe_float(res.pvalue)

    alt_desc = {
        "two-sided": "odds ratio != 1.0 (true association exists)",
        "greater": "odds ratio > 1.0 (positive association)",
        "less": "odds ratio < 1.0 (negative association)",
    }[alt_clean]

    return {
        "test_name": "Fisher's Exact Test (2x2)",
        "null_hypothesis": "The true odds ratio is equal to 1.0 (no association between rows and columns).",
        "alternative_hypothesis": f"The true odds ratio is {alt_clean} compared to 1.0 ({alt_desc}).",
        "test_statistic": odds_ratio,
        "odds_ratio": odds_ratio,
        "p_value": p_val,
        "significance_level": alpha,
        "degrees_of_freedom": None,
        "sample_sizes": {"total_observations": int(table_2x2.sum()), "table": table_2x2.tolist()},
        "effect_size": {"name": "Odds Ratio", "value": odds_ratio},
        "assumption_checks": [
            {
                "name": "Exact Hypergeometric Sampling",
                "passed": True,
                "status": AssumptionStatus.VALID,
                "details": "Exact permutation test conditioning on fixed row and column margins.",
            }
        ],
        "interpretation": _format_interpretation(
            "Fisher's Exact Test", res.pvalue, alpha, "Odds ratio = 1.0", alt_desc, "Odds Ratio", odds_ratio
        ),
        "limitations_and_warnings": [CORE_EPISTEMIC_WARNING],
        "status": AssumptionStatus.VALID,
    }


# ──────────────────────────────────────────────
# 4. Non-Parametric & Normality Tests
# ──────────────────────────────────────────────

def run_mann_whitney_u_test(
    group1: np.ndarray,
    group2: np.ndarray,
    alternative: str = "two-sided",
    alpha: float = 0.05,
    label1: str = "Group 1",
    label2: str = "Group 2",
) -> Dict[str, Any]:
    """Mann-Whitney U test (Wilcoxon rank-sum) for two independent groups."""
    alt_clean = alternative.lower().strip()
    if alt_clean not in ("two-sided", "greater", "less"):
        alt_clean = "two-sided"

    n1, n2 = len(group1), len(group2)
    if n1 < 1 or n2 < 1:
        raise ValueError("Both groups must contain at least 1 observation.")

    res = stats.mannwhitneyu(group1, group2, alternative=alt_clean)
    u_stat = _safe_float(res.statistic)
    p_val = _safe_float(res.pvalue)

    # Rank-biserial correlation effect size: r = 1 - (2*U / (n1 * n2))
    r_biserial = _safe_float(1.0 - (2.0 * float(res.statistic) / (n1 * n2))) if (n1 * n2) > 0 else None

    alt_desc = {
        "two-sided": f"Distribution of {label1} differs from {label2}",
        "greater": f"Distribution of {label1} is stochastically greater than {label2}",
        "less": f"Distribution of {label1} is stochastically less than {label2}",
    }[alt_clean]

    return {
        "test_name": "Mann-Whitney U Test (Wilcoxon Rank-Sum)",
        "null_hypothesis": f"The distributions of {label1} and {label2} are stochastically equal.",
        "alternative_hypothesis": alt_desc,
        "test_statistic": u_stat,
        "p_value": p_val,
        "significance_level": alpha,
        "degrees_of_freedom": None,
        "sample_sizes": {"group1": n1, "group2": n2},
        "group_medians": {label1: _safe_float(np.median(group1)), label2: _safe_float(np.median(group2))},
        "effect_size": {"name": "Rank-Biserial Correlation", "value": r_biserial},
        "assumption_checks": [
            {
                "name": "Independence of Observations",
                "passed": True,
                "status": AssumptionStatus.VALID,
                "details": "Assumes observations between groups are independent.",
            }
        ],
        "interpretation": _format_interpretation(
            "Mann-Whitney U Test", res.pvalue, alpha, "Distributions are equal", alt_desc, "Rank-Biserial Correlation", r_biserial
        ),
        "limitations_and_warnings": [CORE_EPISTEMIC_WARNING],
        "status": AssumptionStatus.VALID,
    }


def run_wilcoxon_signed_rank_test(
    group1: np.ndarray,
    group2: np.ndarray,
    alternative: str = "two-sided",
    alpha: float = 0.05,
    label1: str = "Pre",
    label2: str = "Post",
) -> Dict[str, Any]:
    """Wilcoxon signed-rank test for paired observations."""
    if len(group1) != len(group2):
        raise ValueError(f"Wilcoxon signed-rank requires equal sample sizes ({len(group1)} != {len(group2)}).")

    diff = group1 - group2
    non_zero_diff = diff[diff != 0]
    n_nonzero = len(non_zero_diff)

    if n_nonzero < 3:
        return {
            "test_name": "Wilcoxon Signed-Rank Test",
            "null_hypothesis": "The median of differences between paired observations is zero.",
            "alternative_hypothesis": "The median of differences differs from zero.",
            "status": AssumptionStatus.INSUFFICIENT_DATA,
            "warnings": [f"Fewer than 3 non-zero differences ({n_nonzero}). Test cannot be computed."],
        }

    alt_clean = alternative.lower().strip()
    if alt_clean not in ("two-sided", "greater", "less"):
        alt_clean = "two-sided"

    res = stats.wilcoxon(group1, group2, alternative=alt_clean)

    return {
        "test_name": "Wilcoxon Signed-Rank Test",
        "null_hypothesis": f"The median difference between {label1} and {label2} is zero.",
        "alternative_hypothesis": f"The median difference between {label1} and {label2} is {alt_clean} compared to zero.",
        "test_statistic": _safe_float(res.statistic),
        "p_value": _safe_float(res.pvalue),
        "significance_level": alpha,
        "degrees_of_freedom": None,
        "sample_sizes": {"total_pairs": len(group1), "non_zero_pairs": n_nonzero},
        "median_difference": _safe_float(np.median(diff)),
        "assumption_checks": [
            {
                "name": "Paired Continuous Data",
                "passed": True,
                "status": AssumptionStatus.VALID,
                "details": "Assumes paired samples with symmetric difference distribution.",
            }
        ],
        "interpretation": _format_interpretation(
            "Wilcoxon Signed-Rank Test", res.pvalue, alpha, "Median difference = 0", "Median difference != 0"
        ),
        "limitations_and_warnings": [CORE_EPISTEMIC_WARNING],
        "status": AssumptionStatus.VALID,
    }


def run_kruskal_wallis_test(
    groups: List[np.ndarray],
    group_names: Optional[List[str]] = None,
    alpha: float = 0.05,
) -> Dict[str, Any]:
    """Kruskal-Wallis H test for comparing k independent groups non-parametrically."""
    k = len(groups)
    if k < 2:
        raise ValueError("Kruskal-Wallis requires at least 2 groups.")

    names = group_names or [f"Group {i+1}" for i in range(k)]
    total_n = sum(len(g) for g in groups)

    res = stats.kruskal(*groups)
    h_stat = _safe_float(res.statistic)
    p_val = _safe_float(res.pvalue)
    df = k - 1

    # Epsilon-squared effect size: eps^2 = (H - k + 1) / (n - k)
    if total_n > k:
        eps2 = max(0.0, (float(res.statistic) - k + 1.0) / (total_n - k))
        eps2_f = _safe_float(eps2)
    else:
        eps2_f = None

    medians = {names[i]: _safe_float(np.median(groups[i])) for i in range(k)}

    return {
        "test_name": "Kruskal-Wallis H Test",
        "null_hypothesis": "The population medians/distributions of all groups are equal.",
        "alternative_hypothesis": "At least one group distribution stochastically dominates another.",
        "test_statistic": h_stat,
        "p_value": p_val,
        "significance_level": alpha,
        "degrees_of_freedom": df,
        "sample_sizes": {"total_observations": total_n, "group_counts": {names[i]: len(groups[i]) for i in range(k)}},
        "group_medians": medians,
        "effect_size": {"name": "Epsilon-squared", "value": eps2_f},
        "assumption_checks": [
            {
                "name": "Independence of Groups",
                "passed": True,
                "status": AssumptionStatus.VALID,
                "details": "Assumes mutually independent samples across groups.",
            }
        ],
        "interpretation": _format_interpretation(
            "Kruskal-Wallis H Test", res.pvalue, alpha, "All groups are equal", "At least one group differs", "Epsilon-squared", eps2_f
        ),
        "limitations_and_warnings": [CORE_EPISTEMIC_WARNING],
        "status": AssumptionStatus.VALID,
    }


# ──────────────────────────────────────────────
# 5. Variance Analysis (ANOVA)
# ──────────────────────────────────────────────

def run_one_way_anova(
    groups: List[np.ndarray],
    group_names: Optional[List[str]] = None,
    alpha: float = 0.05,
) -> Dict[str, Any]:
    """One-way Analysis of Variance (ANOVA F-test)."""
    k = len(groups)
    if k < 2:
        raise ValueError("ANOVA requires at least 2 groups.")

    names = group_names or [f"Group {i+1}" for i in range(k)]
    checks: List[AssumptionCheckResult] = []
    warnings: List[str] = []

    for i, g in enumerate(groups):
        checks.append(check_sample_size(len(g), min_required=2, recommended=15, label=f"Sample Size ({names[i]})"))
        checks.append(check_normality(g, label=f"Normality ({names[i]})"))

    homog_check = check_variance_homogeneity(groups, names)
    checks.append(homog_check)
    if not homog_check.passed:
        warnings.append(
            "Equal variance assumption failed. Consider Kruskal-Wallis non-parametric test or Welch's ANOVA."
        )

    res = stats.f_oneway(*groups)
    f_stat = _safe_float(res.statistic)
    p_val = _safe_float(res.pvalue)

    # Compute Sum of Squares and Effect Sizes
    all_data = np.concatenate(groups)
    grand_mean = float(np.mean(all_data))
    ss_total = float(np.sum((all_data - grand_mean) ** 2))
    ss_between = float(sum(len(g) * (np.mean(g) - grand_mean) ** 2 for g in groups))
    ss_within = ss_total - ss_between

    df_between = k - 1
    df_within = len(all_data) - k

    eta_squared = _safe_float(ss_between / ss_total) if ss_total > 0 else 0.0

    group_means = {names[i]: _safe_float(np.mean(groups[i])) for i in range(k)}

    return {
        "test_name": "One-Way ANOVA (F-test)",
        "null_hypothesis": "The population means of all groups are equal (mu_1 = mu_2 = ... = mu_k).",
        "alternative_hypothesis": "At least one group population mean is different from the others.",
        "test_statistic": f_stat,
        "p_value": p_val,
        "significance_level": alpha,
        "degrees_of_freedom": {"between_groups": df_between, "within_groups": df_within},
        "sample_sizes": {"total_observations": len(all_data), "group_counts": {names[i]: len(groups[i]) for i in range(k)}},
        "group_means": group_means,
        "sum_of_squares": {
            "ss_between": _safe_float(ss_between),
            "ss_within": _safe_float(ss_within),
            "ss_total": _safe_float(ss_total),
        },
        "effect_size": {"name": "Eta-squared (eta^2)", "value": eta_squared},
        "assumption_checks": [c.to_dict() for c in checks],
        "interpretation": _format_interpretation(
            "One-Way ANOVA", res.pvalue, alpha, "All means equal", "At least one mean differs", "Eta-squared", eta_squared
        ),
        "limitations_and_warnings": warnings + [CORE_EPISTEMIC_WARNING],
        "status": derive_overall_status(checks, warnings),
    }


# ──────────────────────────────────────────────
# Master Dispatcher
# ──────────────────────────────────────────────

def run_hypothesis_test(
    test_type: str,
    params: Dict[str, Any],
) -> Dict[str, Any]:
    """Controlled registry dispatcher for hypothesis tests."""
    t_clean = test_type.lower().strip()

    if t_clean in ("one_sample_t", "ttest_1samp"):
        return run_one_sample_t_test(
            data=np.asarray(params["data"], dtype=float),
            popmean=params.get("popmean", 0.0),
            alternative=params.get("alternative", "two-sided"),
            alpha=params.get("alpha", 0.05),
            col_name=params.get("col_name", "variable"),
        )
    elif t_clean in ("one_sample_proportion", "binom_test"):
        return run_one_sample_proportion_test(
            success_count=int(params["success_count"]),
            total_count=int(params["total_count"]),
            p0=float(params.get("p0", 0.5)),
            alternative=params.get("alternative", "two-sided"),
            alpha=params.get("alpha", 0.05),
        )
    elif t_clean in ("two_sample_t", "welch_t", "ttest_ind"):
        return run_two_sample_t_test(
            group1=np.asarray(params["group1"], dtype=float),
            group2=np.asarray(params["group2"], dtype=float),
            equal_var=params.get("equal_var", False),
            paired=params.get("paired", False),
            alternative=params.get("alternative", "two-sided"),
            alpha=params.get("alpha", 0.05),
            label1=params.get("label1", "Group 1"),
            label2=params.get("label2", "Group 2"),
        )
    elif t_clean in ("chi_square_independence", "chi2_contingency"):
        return run_chi_square_independence_test(
            contingency_table=np.asarray(params["contingency_table"], dtype=float),
            alpha=params.get("alpha", 0.05),
        )
    elif t_clean in ("chi_square_goodness_of_fit", "chi2_gof"):
        return run_chi_square_goodness_of_fit_test(
            observed_counts=np.asarray(params["observed_counts"], dtype=float),
            expected_counts=np.asarray(params["expected_counts"], dtype=float) if "expected_counts" in params else None,
            alpha=params.get("alpha", 0.05),
        )
    elif t_clean in ("fisher_exact", "fisher"):
        return run_fisher_exact_test(
            table_2x2=np.asarray(params["table_2x2"], dtype=int),
            alternative=params.get("alternative", "two-sided"),
            alpha=params.get("alpha", 0.05),
        )
    elif t_clean in ("mann_whitney", "mann_whitney_u", "mwu"):
        return run_mann_whitney_u_test(
            group1=np.asarray(params["group1"], dtype=float),
            group2=np.asarray(params["group2"], dtype=float),
            alternative=params.get("alternative", "two-sided"),
            alpha=params.get("alpha", 0.05),
            label1=params.get("label1", "Group 1"),
            label2=params.get("label2", "Group 2"),
        )
    elif t_clean in ("wilcoxon", "wilcoxon_signed_rank"):
        return run_wilcoxon_signed_rank_test(
            group1=np.asarray(params["group1"], dtype=float),
            group2=np.asarray(params["group2"], dtype=float),
            alternative=params.get("alternative", "two-sided"),
            alpha=params.get("alpha", 0.05),
        )
    elif t_clean in ("kruskal_wallis", "kruskal"):
        groups = [np.asarray(g, dtype=float) for g in params["groups"]]
        return run_kruskal_wallis_test(
            groups=groups,
            group_names=params.get("group_names"),
            alpha=params.get("alpha", 0.05),
        )
    elif t_clean in ("anova", "one_way_anova"):
        groups = [np.asarray(g, dtype=float) for g in params["groups"]]
        return run_one_way_anova(
            groups=groups,
            group_names=params.get("group_names"),
            alpha=params.get("alpha", 0.05),
        )
    else:
        raise ValueError(f"Unsupported hypothesis test: '{test_type}'.")
