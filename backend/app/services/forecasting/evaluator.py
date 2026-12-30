"""
Phase 8: Time-Series Forecasting Evaluation & Prediction Intervals

Calculates chronological performance metrics (MAE, MSE, RMSE, R², MAPE, sMAPE)
and defensible prediction intervals based on residual variance.
"""
from typing import Any, Dict, List, Optional, Tuple
import numpy as np


def compute_forecast_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
) -> Dict[str, Any]:
    """
    Computes standard time-series evaluation metrics:
    - MAE: Mean Absolute Error
    - MSE: Mean Squared Error
    - RMSE: Root Mean Squared Error
    - R2: Coefficient of determination
    - MAPE: Mean Absolute Percentage Error (with zero-handling)
    - sMAPE: Symmetric Mean Absolute Percentage Error
    """
    warnings: List[str] = []
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)

    n = len(y_true)
    if n == 0 or len(y_pred) == 0:
        return {
            "mae": None,
            "mse": None,
            "rmse": None,
            "r2": None,
            "mape": None,
            "smape": None,
            "warnings": ["Zero evaluation points provided."],
        }

    # Ensure matching lengths
    min_len = min(n, len(y_pred))
    y_t = y_true[:min_len]
    y_p = y_pred[:min_len]

    errors = y_t - y_p
    abs_errors = np.abs(errors)

    mae = float(np.mean(abs_errors))
    mse = float(np.mean(errors ** 2))
    rmse = float(np.sqrt(mse))

    # R-squared
    ss_res = float(np.sum(errors ** 2))
    y_bar = float(np.mean(y_t))
    ss_tot = float(np.sum((y_t - y_bar) ** 2))
    if ss_tot > 1e-9:
        r2 = round(float(1.0 - (ss_res / ss_tot)), 4)
    else:
        r2 = None
        warnings.append("True values have near-zero variance; R² is undefined.")

    # MAPE with zero protection
    near_zeros = np.abs(y_t) < 1e-4
    if np.any(near_zeros):
        warnings.append(
            f"True values contain {int(np.sum(near_zeros))} zero or near-zero points; they are left out of MAPE."
        )
    usable = ~near_zeros
    mape = round(float(np.mean(abs_errors[usable] / np.abs(y_t[usable])) * 100), 2) if usable.any() else None

    # sMAPE
    smape_denom = np.abs(y_t) + np.abs(y_p) + 1e-9
    smape = round(float(np.mean(2.0 * abs_errors / smape_denom) * 100), 2)

    return {
        "mae": round(mae, 4),
        "mse": round(mse, 4),
        "rmse": round(rmse, 4),
        "r2": r2,
        "mape": mape,
        "smape": smape,
        "warnings": warnings,
    }


def compute_prediction_intervals(
    y_pred: np.ndarray,
    residual_std: float,
    confidence_level: float = 0.95,
    non_negative: bool = True,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Generates prediction intervals expanding with horizon step h:
    lower = y_pred - z * residual_std * sqrt(1 + (h-1)/20)
    upper = y_pred + z * residual_std * sqrt(1 + (h-1)/20)
    """
    z_map = {
        0.80: 1.282,
        0.90: 1.645,
        0.95: 1.960,
        0.99: 2.576,
    }
    z_score = z_map.get(confidence_level, 1.960)

    # If residual_std is zero, default to 5% of predictions
    if residual_std < 1e-9:
        residual_std = float(np.std(y_pred)) if len(y_pred) > 1 else 1.0
        if residual_std < 1e-9:
            residual_std = max(1.0, float(np.mean(np.abs(y_pred)) * 0.05))

    horizon = len(y_pred)
    steps = np.arange(1, horizon + 1)
    # Uncertainty expands with step distance
    step_multiplier = np.sqrt(1.0 + (steps - 1) / 20.0)

    half_width = z_score * residual_std * step_multiplier
    lower_bound = y_pred - half_width
    upper_bound = y_pred + half_width

    if non_negative and np.all(y_pred >= 0):
        lower_bound = np.maximum(0.0, lower_bound)

    return np.round(lower_bound, 4), np.round(upper_bound, 4)

