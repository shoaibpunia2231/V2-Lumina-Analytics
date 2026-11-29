"""
Phase 8: Statistical Time-Series Models

Implements:
1. Exponential Smoothing (Simple, Holt Linear, Holt-Winters Seasonal)
2. ARIMA(p, d, q) and SARIMA(p, d, q)(P, D, Q)_s
Using statsmodels with convergence safeguards and empirical/native prediction intervals.
"""
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import ExponentialSmoothing


class ExponentialSmoothingForecaster:
    """
    Holt-Winters and Exponential Smoothing Forecaster.
    Supports:
    - Simple Exponential Smoothing (trend=None, seasonal=None)
    - Holt's Linear Trend (trend='add', seasonal=None)
    - Holt-Winters Additive / Multiplicative Seasonal (trend='add', seasonal='add'/'mul')
    """
    def __init__(
        self,
        trend: Optional[str] = "add",
        seasonal: Optional[str] = None,
        seasonal_periods: Optional[int] = 7,
    ):
        self.trend = trend
        self.seasonal = seasonal
        self.seasonal_periods = seasonal_periods
        self.model_fit = None
        self.residual_std: float = 0.0
        self.model_info: Dict[str, Any] = {}

    def fit(self, y: pd.Series) -> "ExponentialSmoothingForecaster":
        vals = y.dropna().to_numpy(dtype=float)
        n = len(vals)

        # Check feasibility of seasonal parameters
        trend_param = self.trend
        seasonal_param = self.seasonal
        sp_param = self.seasonal_periods

        # Multiplicative cannot have <= 0 values
        if seasonal_param == "mul" and np.any(vals <= 0):
            seasonal_param = "add"

        if seasonal_param and sp_param:
            if n < 2 * sp_param:
                seasonal_param = None
                sp_param = None

        if trend_param and n < 5:
            trend_param = None

        try:
            model = ExponentialSmoothing(
                vals,
                trend=trend_param,
                seasonal=seasonal_param,
                seasonal_periods=sp_param,
                initialization_method="estimated",
            )
            self.model_fit = model.fit(optimized=True)
            residuals = self.model_fit.resid
            self.residual_std = float(np.std(residuals)) if len(residuals) > 0 else 1.0
            self.model_info = {
                "trend": trend_param,
                "seasonal": seasonal_param,
                "seasonal_periods": sp_param,
                "aic": round(float(self.model_fit.aic), 2) if hasattr(self.model_fit, "aic") and np.isfinite(self.model_fit.aic) else None,
                "bic": round(float(self.model_fit.bic), 2) if hasattr(self.model_fit, "bic") and np.isfinite(self.model_fit.bic) else None,
            }
        except Exception:
            # Fallback to Simple Exponential Smoothing if Holt-Winters fails
            model = ExponentialSmoothing(vals, trend=None, seasonal=None)
            self.model_fit = model.fit()
            self.residual_std = float(np.std(self.model_fit.resid)) if len(self.model_fit.resid) > 0 else 1.0
            self.model_info = {"trend": None, "seasonal": None, "fallback": True}

        return self

    def predict(self, horizon: int) -> np.ndarray:
        if self.model_fit is None:
            return np.zeros(horizon, dtype=float)
        forecast = self.model_fit.forecast(horizon)
        return np.asarray(forecast, dtype=float)


class ARIMAForecaster:
    """
    ARIMA(p, d, q) and Seasonal ARIMA (SARIMA) Forecaster.
    """
    def __init__(
        self,
        order: Tuple[int, int, int] = (1, 1, 1),
        seasonal_order: Optional[Tuple[int, int, int, int]] = None,
    ):
        self.order = order
        self.seasonal_order = seasonal_order
        self.model_fit = None
        self.residual_std: float = 0.0
        self.model_info: Dict[str, Any] = {}

    def fit(self, y: pd.Series) -> "ARIMAForecaster":
        vals = y.dropna().to_numpy(dtype=float)
        n = len(vals)

        # Simplify order if series is short
        order = self.order
        seasonal_order = self.seasonal_order

        if n < 20:
            order = (1, 1, 0)
            seasonal_order = None
        elif seasonal_order and n < 3 * seasonal_order[3]:
            seasonal_order = None

        try:
            model = ARIMA(
                vals,
                order=order,
                seasonal_order=seasonal_order,
                enforce_stationarity=False,
                enforce_invertibility=False,
            )
            self.model_fit = model.fit()
            resid = self.model_fit.resid
            self.residual_std = float(np.std(resid)) if len(resid) > 0 else 1.0
            self.model_info = {
                "order": list(order),
                "seasonal_order": list(seasonal_order) if seasonal_order else None,
                "aic": round(float(self.model_fit.aic), 2) if hasattr(self.model_fit, "aic") and np.isfinite(self.model_fit.aic) else None,
                "bic": round(float(self.model_fit.bic), 2) if hasattr(self.model_fit, "bic") and np.isfinite(self.model_fit.bic) else None,
            }
        except Exception:
            # Fallback to simple AR(1)
            model = ARIMA(vals, order=(1, 0, 0))
            self.model_fit = model.fit()
            self.residual_std = float(np.std(self.model_fit.resid)) if len(self.model_fit.resid) > 0 else 1.0
            self.model_info = {"order": [1, 0, 0], "seasonal_order": None, "fallback": True}

        return self

    def predict(self, horizon: int) -> Tuple[np.ndarray, Optional[Tuple[np.ndarray, np.ndarray]]]:
        if self.model_fit is None:
            return np.zeros(horizon, dtype=float), None

        try:
            forecast_res = self.model_fit.get_forecast(steps=horizon)
            point_pred = forecast_res.predicted_mean
            conf_int = forecast_res.conf_int(alpha=0.05)
            lower = np.asarray(conf_int[:, 0], dtype=float)
            upper = np.asarray(conf_int[:, 1], dtype=float)
            return np.asarray(point_pred, dtype=float), (lower, upper)
        except Exception:
            forecast = self.model_fit.forecast(steps=horizon)
            return np.asarray(forecast, dtype=float), None

