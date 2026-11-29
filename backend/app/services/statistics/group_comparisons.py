"""
Phase 6: Group Comparisons Service

Provides:
1. Group-level descriptive statistics (n_i, mean, median, std, SEM, 95% CI per group)
2. Assumption verification across groups (normality per group, Levene's variance homogeneity)
3. Omnibus statistical test:
   - One-Way ANOVA (if assumptions met) or Kruskal-Wallis H-test (if non-normal)
   - Effect sizes: Eta-squared (eta^2) and Epsilon-squared (eps^2)
4. Controlled Post-Hoc Pairwise Comparisons:
   - Evaluated only when requested or omnibus test is statistically significant
   - Controls Family-Wise Error Rate or FDR using Bonferroni, Holm, or Benjamini-Hochberg
   - Reports pairwise mean differences, statistics, raw and adjusted p-values, and Cohen's d
"""
import math
import time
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
    check_variance_homogeneity,
    derive_overall_status,
)
from app.services.statistics.confidence_intervals import compute_mean_ci
from app.services.statistics.hypothesis_tests import (
    run_kruskal_wallis_test,
    run_one_way_anova,
)
from app.services.statistics.multiple_testing import (
    adjust_p_values,
    calculate_cohens_d,
)


def run_group_comparison(
    df: pd.DataFrame,
    value_column: str,
    group_column: str,
    test_type: str = "auto",  # "auto", "anova", "kruskal"
    run_post_hoc: bool = False,
    post_hoc_method: str = "holm",  # "bonferroni", "holm", "benjamini_hochberg"
    confidence_level: float = 0.95,
) -> Dict[str, Any]:
    """
    Performs comprehensive group-level comparisons for a numeric variable across categories.
    """
    start_time = time.time()
    warnings: List[str] = []
    checks: List[AssumptionCheckResult] = []

    # 1. Validation
    if value_column not in df.columns:
        raise ValueError(f"Value column '{value_column}' not found in dataset.")
    if group_column not in df.columns:
        raise ValueError(f"Group column '{group_column}' not found in dataset.")

    sub_df = df[[value_column, group_column]].dropna()
    sub_df[value_column] = pd.to_numeric(sub_df[value_column], errors="coerce")
    clean_df = sub_df.dropna()

    if len(clean_df) == 0:
        return {
            "value_column": value_column,
            "group_column": group_column,
            "group_count": 0,
            "total_observations": 0,
            "group_summaries": {},
            "status": AssumptionStatus.INSUFFICIENT_DATA,
            "warnings": ["No valid numeric observations found after cleaning."],
        }

    grouped = clean_df.groupby(group_column)[value_column]
    group_names = [str(k) for k in grouped.groups.keys()]
    group_arrays = [group.to_numpy(dtype=float) for _, group in grouped]
    k_groups = len(group_names)

    if k_groups < 2:
        return {
            "value_column": value_column,
            "group_column": group_column,
            "group_count": k_groups,
            "total_observations": len(clean_df),
            "group_summaries": {},
            "status": AssumptionStatus.INVALID_CONFIGURATION,
            "warnings": [f"Group comparison requires at least 2 distinct groups. Found {k_groups}."],
        }

    # 2. Group-level descriptive summaries
    group_summaries: Dict[str, Any] = {}
    all_normal = True

    for i, name in enumerate(group_names):
        arr = group_arrays[i]
        n_i = len(arr)

        checks.append(check_sample_size(n_i, min_required=2, recommended=15, label=f"Sample Size ({name})"))
        norm_chk = check_normality(arr, label=f"Normality ({name})")
        checks.append(norm_chk)
        if not norm_chk.passed:
            all_normal = False

        ci = compute_mean_ci(arr, confidence_level=confidence_level, col_name=name)

        group_summaries[name] = {
            "sample_size": n_i,
            "mean": _safe_float(np.mean(arr)),
            "median": _safe_float(np.median(arr)),
            "std": _safe_float(np.std(arr, ddof=1)) if n_i > 1 else None,
            "sem": _safe_float(np.std(arr, ddof=1) / math.sqrt(n_i)) if n_i > 1 else None,
            "min": _safe_float(np.min(arr)),
            "max": _safe_float(np.max(arr)),
            "confidence_interval": {
                "confidence_level": confidence_level,
                "lower_bound": ci["lower_bound"],
                "upper_bound": ci["upper_bound"],
            },
            "normality": norm_chk.to_dict(),
        }

    # 3. Variance homogeneity
    homog_check = check_variance_homogeneity(group_arrays, group_names)
    checks.append(homog_check)
    if not homog_check.passed:
        warnings.append(homog_check.details)

    # 4. Determine and run omnibus test
    selected_test = test_type.lower().strip()
    if selected_test == "auto":
        if all_normal and homog_check.passed:
            selected_test = "anova"
            test_selection_reason = "Parametric One-Way ANOVA selected: normality and homogeneity assumptions satisfied."
        else:
            selected_test = "kruskal"
            test_selection_reason = (
                "Non-parametric Kruskal-Wallis selected: data exhibits non-normality or unequal variances across groups."
            )
    elif selected_test == "anova":
        test_selection_reason = "User requested One-Way ANOVA."
        if not all_normal or not homog_check.passed:
            warnings.append("ANOVA assumptions (normality/homogeneity) were violated; results should be interpreted cautiously.")
    elif selected_test in ("kruskal", "kruskal_wallis"):
        test_selection_reason = "User requested non-parametric Kruskal-Wallis H test."
    else:
        raise ValueError(f"Unsupported group comparison test type: '{test_type}'.")

    if selected_test == "anova":
        omnibus_result = run_one_way_anova(group_arrays, group_names)
    else:
        omnibus_result = run_kruskal_wallis_test(group_arrays, group_names)

    omnibus_p = omnibus_result.get("p_value")
    omnibus_significant = (omnibus_p is not None and omnibus_p < 0.05)

    # 5. Controlled Post-Hoc Pairwise Comparisons
    post_hoc_results: List[Dict[str, Any]] = []
    if (run_post_hoc or omnibus_significant) and k_groups >= 3:
        # Generate all pairwise combinations
        raw_pairs = []
        raw_p_values = []
        for i in range(k_groups):
            for j in range(i + 1, k_groups):
                g1_name = group_names[i]
                g2_name = group_names[j]
                arr1 = group_arrays[i]
                arr2 = group_arrays[j]

                # Pairwise test
                if selected_test == "anova":
                    t_res = stats.ttest_ind(arr1, arr2, equal_var=False)
                    p_val = float(t_res.pvalue)
                    stat_val = float(t_res.statistic)
                    stat_name = "t-statistic (Welch)"
                else:
                    u_res = stats.mannwhitneyu(arr1, arr2)
                    p_val = float(u_res.pvalue)
                    stat_val = float(u_res.statistic)
                    stat_name = "Mann-Whitney U"

                d_val = calculate_cohens_d(arr1, arr2, equal_var=False)
                mean_diff = float(np.mean(arr1) - np.mean(arr2))

                raw_pairs.append({
                    "group_a": g1_name,
                    "group_b": g2_name,
                    "mean_difference": _safe_float(mean_diff),
                    "statistic_name": stat_name,
                    "statistic": _safe_float(stat_val),
                    "raw_p_value": _safe_float(p_val),
                    "cohens_d": d_val,
                })
                raw_p_values.append(p_val)

        # Apply multiple testing correction
        adj_p_values = adjust_p_values(raw_p_values, method=post_hoc_method)
        for idx, pair in enumerate(raw_pairs):
            pair["adjusted_p_value"] = adj_p_values[idx]
            pair["significant_adjusted"] = bool(adj_p_values[idx] is not None and adj_p_values[idx] < 0.05)
            post_hoc_results.append(pair)

    duration = round(time.time() - start_time, 3)

    return {
        "value_column": value_column,
        "group_column": group_column,
        "group_count": k_groups,
        "total_observations": len(clean_df),
        "test_selected": selected_test,
        "test_selection_reason": test_selection_reason,
        "group_summaries": group_summaries,
        "omnibus_test": omnibus_result,
        "post_hoc_comparisons": {
            "method": post_hoc_method,
            "family_size": len(post_hoc_results),
            "comparisons": post_hoc_results,
        } if post_hoc_results else None,
        "assumption_checks": [c.to_dict() for c in checks],
        "status": derive_overall_status(checks, warnings),
        "duration_seconds": duration,
        "warnings": warnings,
    }
