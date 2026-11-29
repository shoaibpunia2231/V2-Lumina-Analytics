"""
Phase 6: Multiple Testing Corrections and Effect Sizes

Implements:
1. Multiple testing adjustment procedures:
   - Bonferroni (Family-Wise Error Rate control, conservative)
   - Holm-Bonferroni (Step-down FWER control, uniformly more powerful than Bonferroni)
   - Benjamini-Hochberg (False Discovery Rate control, less conservative for discovery)
2. Standardized effect size metrics:
   - Cohen's d (Standardized mean difference for two independent samples)
   - Hedges' g (Small-sample corrected standardized mean difference)
   - Cramér's V (Association strength for contingency tables)
   - Eta-squared & Partial Eta-squared (Proportion of variance explained in ANOVA)
"""
import math
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np

from app.services.profiling_service import _safe_float


def adjust_p_values(
    p_values: List[float],
    method: str = "bonferroni",
) -> List[Optional[float]]:
    """
    Adjusts a list of p-values for multiple comparisons.
    Supported methods: 'bonferroni', 'holm', 'benjamini_hochberg' (or 'fdr_bh').
    Returns adjusted p-values preserving the original input order.
    """
    m = len(p_values)
    if m == 0:
        return []
    if m == 1:
        return [_safe_float(p_values[0])]

    method_clean = method.lower().replace("-", "_")

    # Map indices to valid p-values (handle None if any)
    valid_pairs = [(i, float(p)) for i, p in enumerate(p_values) if p is not None and not math.isnan(p)]
    if not valid_pairs:
        return [None] * m

    adj_dict: Dict[int, float] = {}

    if method_clean in ("bonferroni", "bonf"):
        # Bonferroni: p_adj = min(1.0, p * m)
        for orig_idx, p in valid_pairs:
            adj_p = min(1.0, max(0.0, p * m))
            adj_dict[orig_idx] = adj_p

    elif method_clean in ("holm", "holm_bonferroni"):
        # Holm step-down procedure:
        # Sort p-values ascending: p_(1) <= p_(2) <= ... <= p_(m)
        # p_adj_(k) = min(1.0, (m - k + 1) * p_(k))
        # Monotonicity enforced: p_adj_(k) = max(p_adj_(k), p_adj_(k-1))
        sorted_pairs = sorted(valid_pairs, key=lambda x: x[1])
        k_count = len(sorted_pairs)
        running_max = 0.0
        for rank, (orig_idx, p) in enumerate(sorted_pairs):
            multiplier = k_count - rank
            val = p * multiplier
            running_max = max(running_max, val)
            adj_p = min(1.0, max(0.0, running_max))
            adj_dict[orig_idx] = adj_p

    elif method_clean in ("benjamini_hochberg", "bh", "fdr", "fdr_bh"):
        # Benjamini-Hochberg step-up procedure:
        # Sort p-values ascending: p_(1) <= ... <= p_(m)
        # p_adj_(k) = (m / k) * p_(k)
        # Monotonicity enforced backwards: p_adj_(k) = min(p_adj_(k), p_adj_(k+1))
        sorted_pairs = sorted(valid_pairs, key=lambda x: x[1])
        k_count = len(sorted_pairs)
        raw_adj = []
        for rank, (orig_idx, p) in enumerate(sorted_pairs):
            k = rank + 1  # 1-indexed rank
            val = (k_count / k) * p
            raw_adj.append((orig_idx, val))

        # Backward pass for cumulative minimum
        running_min = 1.0
        for orig_idx, val in reversed(raw_adj):
            running_min = min(running_min, val)
            adj_p = min(1.0, max(0.0, running_min))
            adj_dict[orig_idx] = adj_p
    else:
        raise ValueError(
            f"Unsupported multiple testing method: '{method}'. "
            "Supported options: 'bonferroni', 'holm', 'benjamini_hochberg'."
        )

    # Reconstruct result in original order
    results: List[Optional[float]] = []
    for i in range(m):
        if i in adj_dict:
            results.append(_safe_float(adj_dict[i]))
        else:
            results.append(None)

    return results


def calculate_cohens_d(
    group1: np.ndarray,
    group2: np.ndarray,
    equal_var: bool = True,
) -> Optional[float]:
    """
    Computes Cohen's d effect size for two independent samples:
    d = (m1 - m2) / s_pooled
    """
    n1 = len(group1)
    n2 = len(group2)
    if n1 < 2 or n2 < 2:
        return None

    m1 = np.mean(group1)
    m2 = np.mean(group2)
    v1 = np.var(group1, ddof=1)
    v2 = np.var(group2, ddof=1)

    if equal_var:
        pooled_var = ((n1 - 1) * v1 + (n2 - 1) * v2) / (n1 + n2 - 2)
    else:
        pooled_var = (v1 + v2) / 2.0

    if pooled_var <= 0:
        return 0.0

    d = (m1 - m2) / math.sqrt(pooled_var)
    return _safe_float(d)


def calculate_hedges_g(
    group1: np.ndarray,
    group2: np.ndarray,
    equal_var: bool = True,
) -> Optional[float]:
    """
    Computes Hedges' g (bias-corrected Cohen's d for small samples):
    g = d * (1 - 3 / (4 * df - 1)), where df = n1 + n2 - 2.
    """
    d = calculate_cohens_d(group1, group2, equal_var=equal_var)
    if d is None:
        return None

    df = len(group1) + len(group2) - 2
    if df < 1:
        return None

    correction = 1.0 - (3.0 / (4.0 * df - 1.0))
    g = d * correction
    return _safe_float(g)


def calculate_cramers_v(
    contingency_table: np.ndarray,
) -> Optional[float]:
    """
    Computes Cramér's V effect size for categorical contingency tables:
    V = sqrt(chi2 / (n * min(r-1, c-1)))
    """
    r, c = contingency_table.shape
    if r < 2 or c < 2:
        return None

    total_n = contingency_table.sum()
    if total_n <= 0:
        return None

    # Compute Chi-square statistic
    row_sums = contingency_table.sum(axis=1, keepdims=True)
    col_sums = contingency_table.sum(axis=0, keepdims=True)
    expected = (row_sums @ col_sums) / total_n

    # Zero-division protection
    with np.errstate(divide="ignore", invalid="ignore"):
        chi2_elements = np.where(expected > 0, ((contingency_table - expected) ** 2) / expected, 0.0)
    chi2 = float(np.sum(chi2_elements))

    min_dim = min(r - 1, c - 1)
    if min_dim == 0:
        return None

    v = math.sqrt(chi2 / (total_n * min_dim))
    return _safe_float(min(1.0, max(0.0, v)))


def calculate_eta_squared(
    ss_between: float,
    ss_total: float,
) -> Optional[float]:
    """
    Computes Eta-squared (eta^2) effect size for ANOVA:
    eta^2 = SS_between / SS_total
    """
    if ss_total <= 0:
        return 0.0
    val = ss_between / ss_total
    return _safe_float(min(1.0, max(0.0, val)))


def calculate_partial_eta_squared(
    ss_between: float,
    ss_error: float,
) -> Optional[float]:
    """
    Computes Partial Eta-squared (eta_p^2) for ANOVA:
    eta_p^2 = SS_between / (SS_between + SS_error)
    """
    denom = ss_between + ss_error
    if denom <= 0:
        return 0.0
    val = ss_between / denom
    return _safe_float(min(1.0, max(0.0, val)))
