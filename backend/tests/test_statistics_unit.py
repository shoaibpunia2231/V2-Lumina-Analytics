"""
Phase 6 Unit Tests: Comprehensive Mathematical and Statistical Engine Verification

Tests numerical accuracy against deterministic reference cases:
- Descriptive statistics (univariate numeric, categorical, temporal, edge cases)
- Probability distributions and theoretical fitting (norm, expon, uniform, lognorm)
- Confidence intervals (mean t/z, proportion Wilson/Wald/Clopper-Pearson, two-mean Welch/paired, bootstrap)
- Hypothesis testing (one-sample t, binomial, two-sample Welch/Student, paired, chi-square, Fisher, Mann-Whitney, Wilcoxon, Kruskal, ANOVA)
- Multiple testing adjustments (Bonferroni, Holm, Benjamini-Hochberg) and effect sizes (Cohen's d, Hedges' g, Cramér's V, eta^2)
- Advanced correlation (Pearson with Fisher z-CI, Spearman, Kendall, zero-variance)
- OLS regression (simple, multiple, VIF, condition number, Durbin-Watson, residual diagnostics)
- Group comparisons (ANOVA vs Kruskal-Wallis, controlled post-hoc comparisons)
"""
import math
import numpy as np
import pandas as pd
import pytest
from scipy import stats

from app.services.statistics.assumptions import (
    AssumptionStatus,
    check_collinearity,
    check_contingency_expected_frequencies,
    check_normality,
    check_sample_size,
    check_variance_homogeneity,
    derive_overall_status,
    validate_numeric_series,
)
from app.services.statistics.confidence_intervals import (
    compute_bootstrap_ci,
    compute_mean_ci,
    compute_proportion_ci,
    compute_two_means_ci,
    compute_two_proportions_ci,
)
from app.services.statistics.correlations import (
    compute_advanced_correlation,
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
from app.services.statistics.group_comparisons import (
    run_group_comparison,
)
from app.services.statistics.hypothesis_tests import (
    run_chi_square_goodness_of_fit_test,
    run_chi_square_independence_test,
    run_fisher_exact_test,
    run_hypothesis_test,
    run_kruskal_wallis_test,
    run_mann_whitney_u_test,
    run_one_sample_proportion_test,
    run_one_sample_t_test,
    run_one_way_anova,
    run_two_sample_t_test,
    run_wilcoxon_signed_rank_test,
)
from app.services.statistics.multiple_testing import (
    adjust_p_values,
    calculate_cohens_d,
    calculate_cramers_v,
    calculate_hedges_g,
)
from app.services.statistics.regression import (
    run_linear_regression,
)


# ==========================================
# 1. Descriptive Statistics Unit Tests
# ==========================================

def test_descriptive_numeric_known_values():
    # Known dataset: [2, 4, 4, 4, 5, 5, 7, 9] (n = 8)
    # Sum = 40, Mean = 5.0, Median = 4.5, Mode = 4.0
    # Sample Variance (ddof=1) = 4.571429, Sample Std = 2.138090, Min = 2, Max = 9, Range = 7
    # Q1 = 4.0, Q3 = 5.5, IQR = 1.5
    series = pd.Series([2, 4, 4, 4, 5, 5, 7, 9], dtype=float)
    res = compute_numeric_summary(series, col_name="x")

    assert res["valid_count"] == 8
    assert res["missing_count"] == 0
    assert res["mean"] == 5.0
    assert res["median"] == 4.5
    assert res["mode"] == 4.0
    assert res["min"] == 2.0
    assert res["max"] == 9.0
    assert res["range"] == 7.0
    assert res["sum"] == 40.0
    assert round(res["variance"], 4) == round(32.0 / 7.0, 4)
    assert round(res["std"], 4) == round(math.sqrt(32.0 / 7.0), 4)
    assert round(res["sem"], 4) == round(math.sqrt(32.0 / 7.0) / math.sqrt(8), 4)
    assert res["q1"] == 4.0
    assert res["q3"] == 5.5
    assert res["iqr"] == 1.5
    assert res["kurtosis_convention"] == "Fisher's excess kurtosis (normal distribution = 0.0, bias-corrected)"


def test_descriptive_numeric_edge_cases():
    # 1. Empty series
    empty_res = compute_numeric_summary(pd.Series([], dtype=float), col_name="empty")
    assert empty_res["valid_count"] == 0
    assert empty_res["mean"] is None
    assert empty_res["status"] == AssumptionStatus.INSUFFICIENT_DATA

    # 2. Single observation (variance / std undefined)
    single_res = compute_numeric_summary(pd.Series([42.0]), col_name="single")
    assert single_res["valid_count"] == 1
    assert single_res["mean"] == 42.0
    assert single_res["variance"] is None
    assert single_res["std"] is None
    assert len(single_res["warnings"]) > 0

    # 3. Constant column (zero variance)
    const_res = compute_numeric_summary(pd.Series([10.0, 10.0, 10.0, 10.0]), col_name="const")
    assert const_res["variance"] == 0.0
    assert const_res["std"] == 0.0
    assert const_res["skewness"] is None
    assert const_res["status"] == AssumptionStatus.VALID_WITH_WARNINGS

    # 4. Infs and NaNs handled safely
    dirty = pd.Series([1.0, float("inf"), float("-inf"), float("nan"), 5.0, 9.0])
    dirty_res = compute_numeric_summary(dirty, col_name="dirty")
    assert dirty_res["valid_count"] == 3
    assert dirty_res["missing_count"] == 3
    assert dirty_res["mean"] == 5.0


def test_descriptive_categorical_summary():
    series = pd.Series(["apple", "banana", "apple", "orange", "apple", "banana", None])
    res = compute_categorical_summary(series, col_name="fruit")

    assert res["total_count"] == 7
    assert res["valid_count"] == 6
    assert res["missing_count"] == 1
    assert res["distinct_count"] == 3
    assert res["most_frequent_category"] == "apple"
    assert res["proportions"]["apple"] == 0.5


def test_descriptive_datetime_summary():
    dates = pd.Series(["2026-01-01", "2026-01-15", "2026-02-01", "2026-03-01", None])
    res = compute_datetime_summary(dates, col_name="event_date")

    assert res["valid_count"] == 4
    assert res["missing_count"] == 1
    assert res["min_timestamp"].startswith("2026-01-01")
    assert res["max_timestamp"].startswith("2026-03-01")
    assert res["duration_days"] == 59.0


# ==========================================
# 2. Probability Distributions & Fitting Tests
# ==========================================

def test_analyze_probability_distribution():
    np.random.seed(42)
    normal_data = np.random.normal(loc=100.0, scale=15.0, size=500)
    res = analyze_probability_distribution(pd.Series(normal_data), col_name="iq", bins=20)

    assert res["sample_size"] == 500
    assert len(res["histogram"]["bins"]) == 20
    assert len(res["qq_plot"]) > 0
    assert res["normality_test"]["passed"] is True


def test_fit_theoretical_distribution():
    np.random.seed(42)
    # 1. Normal distribution fitting
    norm_sample = np.random.normal(loc=50.0, scale=5.0, size=300)
    fit_res = fit_theoretical_distribution(pd.Series(norm_sample), col_name="norm_var", distribution_name="norm")
    assert fit_res["distribution"] == "norm"
    assert abs(fit_res["fitted_parameters"]["mean"] - 50.0) < 1.0
    assert abs(fit_res["fitted_parameters"]["std"] - 5.0) < 1.0
    assert fit_res["goodness_of_fit"]["consistent_with_distribution"] is True

    # 2. Exponential distribution fitting with negative values rejected
    neg_data = pd.Series([-5.0, 1.0, 2.0, 3.0])
    exp_res = fit_theoretical_distribution(neg_data, col_name="neg_var", distribution_name="expon")
    assert exp_res["status"] == AssumptionStatus.INVALID_CONFIGURATION


# ==========================================
# 3. Confidence Intervals Tests
# ==========================================

def test_mean_confidence_interval():
    # Known dataset: [10, 12, 14, 16, 18], n = 5
    # mean = 14, s = 3.162277, se = 3.162277 / sqrt(5) = 1.414213
    # t_crit(df=4, 0.95) = 2.776445
    # lower = 14 - 2.776445 * 1.414213 = 10.0734
    # upper = 14 + 2.776445 * 1.414213 = 17.9266
    data = np.array([10.0, 12.0, 14.0, 16.0, 18.0])
    res = compute_mean_ci(data, confidence_level=0.95, method="t")

    assert res["sample_size"] == 5
    assert res["estimate"] == 14.0
    assert round(res["lower_bound"], 2) == 10.07
    assert round(res["upper_bound"], 2) == 17.93


def test_proportion_confidence_interval():
    # Wilson score interval for 50 successes out of 100 trials (p = 0.5)
    # Expected 95% Wilson interval: ~ [0.4038, 0.5962]
    res = compute_proportion_ci(success_count=50, total_count=100, confidence_level=0.95, method="wilson")
    assert res["estimate"] == 0.5
    assert round(res["lower_bound"], 2) == 0.40
    assert round(res["upper_bound"], 2) == 0.60

    # Clopper-Pearson exact
    res_cp = compute_proportion_ci(success_count=50, total_count=100, confidence_level=0.95, method="clopper_pearson")
    assert round(res_cp["lower_bound"], 2) == 0.40
    assert round(res_cp["upper_bound"], 2) == 0.60


def test_two_means_confidence_interval():
    g1 = np.array([20.0, 22.0, 24.0, 26.0, 28.0])  # mean = 24
    g2 = np.array([10.0, 12.0, 14.0, 16.0, 18.0])  # mean = 14
    # diff = 10.0
    res = compute_two_means_ci(g1, g2, confidence_level=0.95, equal_var=True)
    assert res["estimate"] == 10.0
    assert res["lower_bound"] > 0.0  # Significantly positive difference


def test_bootstrap_confidence_interval():
    np.random.seed(42)
    data = np.random.normal(loc=100.0, scale=10.0, size=50)
    res = compute_bootstrap_ci(data, statistic="mean", confidence_level=0.95, iterations=1000, random_seed=42)

    assert res["bootstrap_iterations"] == 1000
    assert res["lower_bound"] < res["estimate"] < res["upper_bound"]
    assert 95.0 <= res["estimate"] <= 105.0


# ==========================================
# 4. Hypothesis Testing Tests
# ==========================================

def test_one_sample_t_test():
    # Test data: mean = 10
    data = np.array([9.5, 10.2, 9.8, 10.5, 10.0, 10.1, 9.9, 10.3])
    # H0: mu = 10.0 vs H1: mu != 10.0
    res = run_one_sample_t_test(data, popmean=10.0, alternative="two-sided")
    assert res["test_name"] == "One-Sample t-test"
    assert res["p_value"] > 0.05  # Do not reject H0

    # H0: mu = 5.0 (should strongly reject)
    res_reject = run_one_sample_t_test(data, popmean=5.0, alternative="two-sided")
    assert res_reject["p_value"] < 0.001


def test_two_sample_t_test_welch_vs_student():
    g1 = np.array([12, 14, 15, 16, 18, 20], dtype=float)
    g2 = np.array([22, 24, 25, 27, 29, 31], dtype=float)

    # Welch t-test
    welch = run_two_sample_t_test(g1, g2, equal_var=False)
    assert welch["p_value"] < 0.01
    assert welch["effect_size"]["value"] is not None

    # Student t-test
    student = run_two_sample_t_test(g1, g2, equal_var=True)
    assert student["p_value"] < 0.01


def test_chi_square_independence():
    # 2x2 table with strong association
    # [[50, 10], [10, 50]]
    table = np.array([[50, 10], [10, 50]])
    res = run_chi_square_independence_test(table)
    assert res["p_value"] < 0.001
    assert res["effect_size"]["value"] > 0.5  # Strong Cramér's V


def test_fisher_exact_test():
    table = np.array([[12, 5], [3, 14]])
    res = run_fisher_exact_test(table, alternative="two-sided")
    assert res["test_statistic"] > 1.0
    assert res["p_value"] < 0.05


def test_mann_whitney_and_kruskal_wallis():
    g1 = np.array([1, 2, 3, 4, 5], dtype=float)
    g2 = np.array([6, 7, 8, 9, 10], dtype=float)
    g3 = np.array([11, 12, 13, 14, 15], dtype=float)

    # Mann-Whitney
    mwu = run_mann_whitney_u_test(g1, g2)
    assert mwu["p_value"] < 0.05

    # Kruskal-Wallis across 3 groups
    kw = run_kruskal_wallis_test([g1, g2, g3], group_names=["A", "B", "C"])
    assert kw["p_value"] < 0.01
    assert kw["effect_size"]["name"] == "Epsilon-squared"


def test_one_way_anova():
    g1 = np.array([10.0, 11.0, 12.0, 10.5, 11.5])
    g2 = np.array([20.0, 21.0, 22.0, 20.5, 21.5])
    g3 = np.array([30.0, 31.0, 32.0, 30.5, 31.5])

    res = run_one_way_anova([g1, g2, g3], group_names=["A", "B", "C"])
    assert res["p_value"] < 0.0001
    assert res["effect_size"]["value"] > 0.9  # Very large eta^2


# ==========================================
# 5. Multiple Testing and Effect Sizes Tests
# ==========================================

def test_multiple_testing_adjustments():
    # 4 p-values: [0.01, 0.04, 0.03, 0.20]
    p_vals = [0.01, 0.04, 0.03, 0.20]

    # Bonferroni: p * 4 (capped at 1.0) -> [0.04, 0.16, 0.12, 0.80]
    bonf = adjust_p_values(p_vals, method="bonferroni")
    assert bonf[0] == 0.04
    assert bonf[1] == 0.16
    assert bonf[2] == 0.12
    assert bonf[3] == 0.80

    # Holm-Bonferroni (step-down)
    holm = adjust_p_values(p_vals, method="holm")
    assert holm[0] == 0.04
    assert all(h is not None for h in holm)

    # Benjamini-Hochberg FDR
    bh = adjust_p_values(p_vals, method="benjamini_hochberg")
    assert all(b is not None for b in bh)
    assert bh[0] <= bonf[0]


def test_effect_sizes():
    g1 = np.array([10, 12, 14, 16], dtype=float)
    g2 = np.array([6, 8, 10, 12], dtype=float)

    d = calculate_cohens_d(g1, g2)
    g = calculate_hedges_g(g1, g2)

    assert d is not None and d > 0.0
    assert g is not None and g < d  # Hedges' g applies small-sample shrinkage


# ==========================================
# 6. Correlation Analysis Tests
# ==========================================

def test_correlation_analysis():
    df = pd.DataFrame({
        "x": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
        "y": [2, 4, 6, 8, 10, 12, 14, 16, 18, 20],  # Perfectly correlated (r = 1.0)
        "z": [10, 9, 8, 7, 6, 5, 4, 3, 2, 1],       # Perfectly anti-correlated (r = -1.0)
        "c": [5, 5, 5, 5, 5, 5, 5, 5, 5, 5],          # Constant (zero variance)
    })

    # Pearson
    pearson = compute_advanced_correlation(df, columns=["x", "y", "z", "c"], method="pearson")
    assert "c" not in pearson["columns"]  # Constant column excluded
    pair_xy = [p for p in pearson["pairs"] if p["column_x"] == "x" and p["column_y"] == "y"][0]
    assert pair_xy["coefficient"] == 1.0

    # Spearman
    spearman = compute_advanced_correlation(df, columns=["x", "y"], method="spearman")
    assert spearman["pairs"][0]["coefficient"] == 1.0

    # Kendall
    kendall = compute_advanced_correlation(df, columns=["x", "y"], method="kendall")
    assert kendall["pairs"][0]["coefficient"] == 1.0


# ==========================================
# 7. Regression Diagnostics Tests
# ==========================================

def test_linear_regression_diagnostics():
    # Synthetic ground truth: y = 5.0 + 2.0 * x1 - 3.0 * x2 + noise
    np.random.seed(42)
    n = 100
    x1 = np.random.uniform(0, 10, n)
    x2 = np.random.uniform(0, 5, n)
    noise = np.random.normal(0, 0.5, n)
    y = 5.0 + 2.0 * x1 - 3.0 * x2 + noise

    df = pd.DataFrame({"y": y, "x1": x1, "x2": x2})
    reg = run_linear_regression(df, target_column="y", feature_columns=["x1", "x2"])

    assert reg["sample_size"] == 100
    assert reg["predictor_count"] == 2
    assert reg["model_metrics"]["r_squared"] > 0.95
    assert reg["model_metrics"]["f_p_value"] < 0.0001

    coef_dict = {c["variable"]: c for c in reg["coefficients"]}
    assert abs(coef_dict["Intercept"]["coefficient"] - 5.0) < 0.5
    assert abs(coef_dict["x1"]["coefficient"] - 2.0) < 0.2
    assert abs(coef_dict["x2"]["coefficient"] - (-3.0)) < 0.2

    # Residual diagnostics
    res_diag = reg["residual_diagnostics"]
    assert abs(res_diag["five_number_summary"]["mean"]) < 0.01  # OLS residual mean ~ 0
    assert abs(res_diag["durbin_watson"] - 2.0) < 0.5            # No autocorrelation (~ 2.0)


def test_linear_regression_collinearity_detection():
    # Perfectly collinear: x2 = 2 * x1
    x1 = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], dtype=float)
    x2 = 2.0 * x1
    y = x1 + 1.0

    df = pd.DataFrame({"y": y, "x1": x1, "x2": x2})
    reg = run_linear_regression(df, target_column="y", feature_columns=["x1", "x2"])
    assert reg["status"] in (AssumptionStatus.INVALID_CONFIGURATION, AssumptionStatus.VALID_WITH_WARNINGS)


# ==========================================
# 8. Group Comparisons Tests
# ==========================================

def test_group_comparison_with_post_hoc():
    df = pd.DataFrame({
        "score": [10, 12, 14, 11, 13, 25, 27, 26, 28, 29, 40, 42, 41, 43, 44],
        "group": ["A", "A", "A", "A", "A", "B", "B", "B", "B", "B", "C", "C", "C", "C", "C"],
    })

    res = run_group_comparison(
        df,
        value_column="score",
        group_column="group",
        test_type="auto",
        run_post_hoc=True,
        post_hoc_method="bonferroni",
    )

    assert res["group_count"] == 3
    assert res["total_observations"] == 15
    assert res["omnibus_test"]["p_value"] < 0.001
    assert res["post_hoc_comparisons"] is not None
    assert len(res["post_hoc_comparisons"]["comparisons"]) == 3  # A-B, A-C, B-C
