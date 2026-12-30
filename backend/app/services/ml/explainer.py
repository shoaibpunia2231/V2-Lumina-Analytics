"""
Phase 7: Feature Importance & Model Interpretability

Extracts native model feature importances, linear model coefficients,
or permutation importance on evaluation splits. Groups one-hot encoded categories
back to source features and provides explicit epistemic guardrails.
"""
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance


EPISTEMIC_CAUSAL_WARNING = (
    "Feature importance measures predictive association and variance reduction "
    "within this specific model architecture; it does NOT demonstrate or imply a causal mechanism."
)


def compute_feature_importance(
    fitted_pipeline: Any,
    original_features: List[str],
    transformed_feature_names: List[str],
    X_val: Optional[pd.DataFrame] = None,
    y_val: Optional[np.ndarray] = None,
) -> Tuple[List[Dict[str, Any]], str, List[str]]:
    """
    Computes normalized feature importance rankings.
    Returns: (importance_list, calculation_method, warnings)
    """
    warnings: List[str] = [EPISTEMIC_CAUSAL_WARNING]
    estimator = fitted_pipeline.named_steps.get("model", fitted_pipeline)

    raw_importances: Optional[np.ndarray] = None
    method = "unknown"

    # 1. Native tree feature_importances_
    if hasattr(estimator, "feature_importances_"):
        raw_importances = estimator.feature_importances_
        method = "tree_gini_gain"

    # 2. Linear model coefficients
    elif hasattr(estimator, "coef_"):
        coef = estimator.coef_
        if coef.ndim == 1:
            raw_importances = np.abs(coef)
        else:
            # Multiclass: take mean of absolute coefficients across classes
            raw_importances = np.mean(np.abs(coef), axis=0)
        method = "linear_coefficient_magnitude"

    # 3. Permutation importance fallback if validation data provided
    elif X_val is not None and y_val is not None:
        try:
            perm = permutation_importance(
                fitted_pipeline,
                X_val,
                y_val,
                n_repeats=5,
                random_state=42,
                n_jobs=1,
            )
            raw_importances = np.maximum(0, perm.importances_mean)
            method = "permutation_importance"
        except Exception as e:
            warnings.append(f"Permutation importance calculation failed: {str(e)}")

    if raw_importances is None or len(raw_importances) == 0:
        return [], "unavailable", warnings

    # Map raw importances to transformed names
    feat_scores: Dict[str, float] = {}
    for idx, imp in enumerate(raw_importances):
        if idx < len(transformed_feature_names):
            name = transformed_feature_names[idx]
        else:
            name = f"feature_{idx}"

        # Resolve one-hot encoded categories back to original feature name if matched
        matched_orig = None
        # Longest names first, so "city_size" is not credited to a feature called "city".
        for orig in sorted(original_features, key=len, reverse=True):
            if name == orig or name.startswith(f"{orig}_"):
                matched_orig = orig
                break

        target_name = matched_orig or name
        feat_scores[target_name] = feat_scores.get(target_name, 0.0) + float(imp)

    # Normalize to percentages
    total_score = sum(feat_scores.values())
    if total_score > 0:
        norm_scores = {k: v / total_score for k, v in feat_scores.items()}
    else:
        norm_scores = {k: 0.0 for k in feat_scores}

    # Sort descending
    sorted_feats = sorted(norm_scores.items(), key=lambda item: item[1], reverse=True)

    ranked_results: List[Dict[str, Any]] = [
        {
            "feature": feat,
            "importance": round(score, 6),
            "percentage": round(score * 100, 2),
            "rank": rank + 1,
        }
        for rank, (feat, score) in enumerate(sorted_feats)
    ]

    return ranked_results, method, warnings
