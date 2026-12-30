"""
Phase 7: Model Evaluator & Diagnostics

Computes standard classification and regression metrics, confusion matrices,
ROC/PR curve coordinates, actual-vs-predicted, and residual diagnostics.
"""
import math
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_absolute_percentage_error,
    mean_squared_error,
    precision_recall_curve,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)


def _safe_float(val: Any, decimals: int = 4) -> Optional[float]:
    """Converts a value to float, safely handling NaN, inf, or None."""
    if val is None:
        return None
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, decimals)
    except (TypeError, ValueError):
        return None


def evaluate_classifier(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_prob: Optional[np.ndarray] = None,
    classes: Optional[np.ndarray] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any], List[str]]:
    """
    Computes classification evaluation metrics and diagnostic chart data.
    Returns: (metrics, diagnostic_data, warnings)
    """
    warnings: List[str] = []
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)

    unique_classes = classes if classes is not None else np.unique(np.concatenate([y_true, y_pred]))
    n_classes = len(unique_classes)
    is_binary = n_classes == 2

    # Basic metrics
    acc = _safe_float(accuracy_score(y_true, y_pred))
    prec_macro = _safe_float(precision_score(y_true, y_pred, average="macro", zero_division=0))
    prec_weighted = _safe_float(precision_score(y_true, y_pred, average="weighted", zero_division=0))
    rec_macro = _safe_float(recall_score(y_true, y_pred, average="macro", zero_division=0))
    rec_weighted = _safe_float(recall_score(y_true, y_pred, average="weighted", zero_division=0))
    f1_macro = _safe_float(f1_score(y_true, y_pred, average="macro", zero_division=0))
    f1_weighted = _safe_float(f1_score(y_true, y_pred, average="weighted", zero_division=0))

    # Per-class metrics
    try:
        prec_per_class = precision_score(y_true, y_pred, labels=unique_classes, average=None, zero_division=0)
        rec_per_class = recall_score(y_true, y_pred, labels=unique_classes, average=None, zero_division=0)
        f1_per_class = f1_score(y_true, y_pred, labels=unique_classes, average=None, zero_division=0)
        per_class_metrics = {
            str(c): {
                "precision": _safe_float(prec_per_class[i]),
                "recall": _safe_float(rec_per_class[i]),
                "f1_score": _safe_float(f1_per_class[i]),
            }
            for i, c in enumerate(unique_classes)
            if i < len(prec_per_class)
        }
    except Exception:
        per_class_metrics = {}

    # Confusion Matrix
    cm = confusion_matrix(y_true, y_pred, labels=unique_classes)
    cm_list = cm.tolist()

    binary_cm = None
    if is_binary and cm.shape == (2, 2):
        tn, fp, fn, tp = cm.ravel()
        binary_cm = {
            "tn": int(tn),
            "fp": int(fp),
            "fn": int(fn),
            "tp": int(tp),
        }

    # ROC-AUC and PR-AUC
    roc_auc = None
    pr_auc = None
    roc_curve_data = None
    pr_curve_data = None

    if y_prob is not None:
        try:
            if is_binary:
                # y_prob can be 1D (positive class) or 2D
                prob_positive = y_prob[:, 1] if (y_prob.ndim == 2 and y_prob.shape[1] > 1) else y_prob.ravel()
                # Ensure y_true binary mapping for roc_auc
                pos_label = unique_classes[1]
                y_true_binary = (y_true == pos_label).astype(int)

                roc_auc = _safe_float(roc_auc_score(y_true_binary, prob_positive))
                pr_auc = _safe_float(average_precision_score(y_true_binary, prob_positive))

                # Compute ROC curve coordinates
                fpr, tpr, thresh = roc_curve(y_true_binary, prob_positive)
                step = max(1, len(fpr) // 50)
                roc_curve_data = {
                    "fpr": [_safe_float(x) for x in fpr[::step]],
                    "tpr": [_safe_float(y) for y in tpr[::step]],
                    "auc": roc_auc,
                }

                # Compute PR curve coordinates
                prec_c, rec_c, _ = precision_recall_curve(y_true_binary, prob_positive)
                step_pr = max(1, len(prec_c) // 50)
                pr_curve_data = {
                    "precision": [_safe_float(p) for p in prec_c[::step_pr]],
                    "recall": [_safe_float(r) for r in rec_c[::step_pr]],
                    "auc": pr_auc,
                }
            else:
                # Multiclass ROC-AUC (One-vs-Rest)
                if y_prob.ndim == 2 and y_prob.shape[1] == n_classes:
                    roc_auc = _safe_float(roc_auc_score(y_true, y_prob, multi_class="ovr", average="macro"))
                else:
                    warnings.append("Probability dimension mismatch for multiclass ROC-AUC calculation.")
        except Exception as e:
            warnings.append(f"ROC-AUC calculation skipped: {str(e)}")

    metrics = {
        "accuracy": acc,
        "precision_macro": prec_macro,
        "precision_weighted": prec_weighted,
        "recall_macro": rec_macro,
        "recall_weighted": rec_weighted,
        "f1_macro": f1_macro,
        "f1_weighted": f1_weighted,
        "roc_auc": roc_auc,
        "pr_auc": pr_auc,
        "n_classes": n_classes,
        "per_class": per_class_metrics,
    }

    diagnostic_data = {
        "confusion_matrix": cm_list,
        "binary_confusion_matrix": binary_cm,
        "classes": [str(c) for c in unique_classes],
        "roc_curve": roc_curve_data,
        "pr_curve": pr_curve_data,
    }

    return metrics, diagnostic_data, warnings


def evaluate_regressor(
    y_true: np.ndarray,
    y_pred: np.ndarray,
) -> Tuple[Dict[str, Any], Dict[str, Any], List[str]]:
    """
    Computes regression evaluation metrics and diagnostic chart data.
    Returns: (metrics, diagnostic_data, warnings)
    """
    warnings: List[str] = []
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)

    # Filter out NaNs if present
    mask = ~(np.isnan(y_true) | np.isnan(y_pred))
    y_true = y_true[mask]
    y_pred = y_pred[mask]

    n_samples = len(y_true)
    if n_samples == 0:
        return {}, {}, ["Zero valid samples available for regression evaluation."]

    mae = _safe_float(mean_absolute_error(y_true, y_pred))
    mse = _safe_float(mean_squared_error(y_true, y_pred))
    rmse = _safe_float(np.sqrt(mse)) if mse is not None else None
    r2 = _safe_float(r2_score(y_true, y_pred))

    # MAPE with zero/near-zero safeguards
    mape = None
    if np.any(np.abs(y_true) < 1e-6):
        warnings.append("Target column contains zero or near-zero values. MAPE calculation is mathematically unsuitable.")
    else:
        try:
            val_mape = mean_absolute_percentage_error(y_true, y_pred)
            if val_mape > 10.0:  # > 1000%
                warnings.append(f"MAPE value ({round(val_mape * 100, 1)}%) is excessively high due to small target magnitudes.")
            mape = _safe_float(val_mape)
        except Exception:
            pass

    # Residuals
    residuals = y_true - y_pred
    res_mean = _safe_float(np.mean(residuals))
    res_std = _safe_float(np.std(residuals))

    # Scatter points sample (up to 150 points for responsive frontend chart)
    step = max(1, n_samples // 150)
    actual_vs_predicted = [
        {"actual": _safe_float(y_true[i]), "predicted": _safe_float(y_pred[i])}
        for i in range(0, n_samples, step)
    ]
    residual_scatter = [
        {"predicted": _safe_float(y_pred[i]), "residual": _safe_float(residuals[i])}
        for i in range(0, n_samples, step)
    ]

    # Residual histogram (15 bins)
    hist, bin_edges = np.histogram(residuals, bins=15)
    residual_histogram = [
        {
            "bin_start": _safe_float(bin_edges[i]),
            "bin_end": _safe_float(bin_edges[i + 1]),
            "count": int(hist[i]),
        }
        for i in range(len(hist))
    ]

    metrics = {
        "mae": mae,
        "mse": mse,
        "rmse": rmse,
        "r2": r2,
        "mape": mape,
        "residual_mean": res_mean,
        "residual_std": res_std,
        "n_samples": n_samples,
    }

    diagnostic_data = {
        "actual_vs_predicted": actual_vs_predicted,
        "residual_scatter": residual_scatter,
        "residual_histogram": residual_histogram,
    }

    return metrics, diagnostic_data, warnings
