"""
Phase 6: Statistical Analysis and Advanced Analytics Engine

Provides reusable, mathematically rigorous, reproducible statistical analyses:
1. Descriptive Statistics (univariate numeric, categorical, temporal)
2. Probability Distributions and Theoretical Distribution Fitting
3. Confidence Intervals (parametric, non-parametric, bootstrap)
4. Hypothesis Testing Framework (one-sample, two-sample, categorical, non-parametric, variance)
5. Correlation Analysis (Pearson, Spearman, Kendall with p-values and CIs)
6. Regression Diagnostics (simple and multiple OLS with residual diagnostics and collinearity)
7. Group Comparisons (ANOVA, Kruskal-Wallis, effect sizes, and post-hoc pairwise adjustments)
8. Statistical Assumption Verification & Multiple Testing Corrections
"""
from app.services.statistics.assumptions import (
    AssumptionCheckResult,
    AssumptionStatus,
    check_collinearity,
    check_contingency_expected_frequencies,
    check_normality,
    check_sample_size,
    check_variance_homogeneity,
    derive_overall_status,
    validate_numeric_series,
)
from app.services.statistics.descriptive import (
    compute_categorical_summary,
    compute_datetime_summary,
    compute_descriptive_statistics,
    compute_numeric_summary,
)
from app.services.statistics.distributions import (
    analyze_probability_distribution,
    fit_theoretical_distribution,
)
from app.services.statistics.confidence_intervals import (
    compute_bootstrap_ci,
    compute_mean_ci,
    compute_proportion_ci,
    compute_two_means_ci,
    compute_two_proportions_ci,
)
from app.services.statistics.hypothesis_tests import (
    run_hypothesis_test,
)
from app.services.statistics.correlations import (
    compute_advanced_correlation,
)
from app.services.statistics.regression import (
    run_linear_regression,
)
from app.services.statistics.group_comparisons import (
    run_group_comparison,
)
from app.services.statistics.multiple_testing import (
    adjust_p_values,
    calculate_cohens_d,
    calculate_cramers_v,
    calculate_hedges_g,
)

__all__ = [
    "AssumptionCheckResult",
    "AssumptionStatus",
    "check_collinearity",
    "check_contingency_expected_frequencies",
    "check_normality",
    "check_sample_size",
    "check_variance_homogeneity",
    "derive_overall_status",
    "validate_numeric_series",
    "compute_categorical_summary",
    "compute_datetime_summary",
    "compute_descriptive_statistics",
    "compute_numeric_summary",
    "analyze_probability_distribution",
    "fit_theoretical_distribution",
    "compute_bootstrap_ci",
    "compute_mean_ci",
    "compute_proportion_ci",
    "compute_two_means_ci",
    "compute_two_proportions_ci",
    "run_hypothesis_test",
    "compute_advanced_correlation",
    "run_linear_regression",
    "run_group_comparison",
    "adjust_p_values",
    "calculate_cohens_d",
    "calculate_cramers_v",
    "calculate_hedges_g",
]
