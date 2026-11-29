"""
Phase 8: Baseline Forecasting Models

Implements:
1. Naive Forecaster: Projects the last observed value forward.
2. Seasonal Naive Forecaster: Projects values from the corresponding seasonal lag.
3. Moving Average Forecaster: Projects the mean of the trailing k observations.
"""
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd


class NaiveForecaster:
    """
    Naive (persistence) forecaster: y_{t+h} = y_t.
    """
    def __init__(self):
        self.last_value: float = 0.0
        self.residual_std: float = 0.0

    def fit(self, y: pd.Series) -> "NaiveForecaster":
        vals = y.dropna().to_numpy(dtype=float)
        if len(vals) > 0:
            self.last_value = float(vals[-1])
            # In-sample 1-step errors
            if len(vals) > 1:
                residuals = vals[1:] - vals[:-1]
                self.residual_std = float(np.std(residuals))
            else:
                self.residual_std = 1.0
        return self

    def predict(self, horizon: int) -> np.ndarray:
        return np.full(horizon, self.last_value, dtype=float)


class SeasonalNaiveForecaster:
    """
    Seasonal Naive forecaster: y_{t+h} = y_{t+h - m * ceil(h/m)}.
    m = seasonal period.
    """
    def __init__(self, seasonal_period: int = 7):
        self.m = max(2, int(seasonal_period))
        self.history: np.ndarray = np.array([])
        self.residual_std: float = 0.0

    def fit(self, y: pd.Series) -> "SeasonalNaiveForecaster":
        vals = y.dropna().to_numpy(dtype=float)
        self.history = vals
        if len(vals) > self.m:
            residuals = vals[self.m:] - vals[:-self.m]
            self.residual_std = float(np.std(residuals))
        elif len(vals) > 1:
            residuals = vals[1:] - vals[:-1]
            self.residual_std = float(np.std(residuals))
        else:
            self.residual_std = 1.0
        return self

    def predict(self, horizon: int) -> np.ndarray:
        if len(self.history) == 0:
            return np.zeros(horizon, dtype=float)

        preds = []
        n = len(self.history)
        effective_m = min(self.m, n)

        for h in range(1, horizon + 1):
            lag_idx = n - effective_m + ((h - 1) % effective_m)
            preds.append(self.history[lag_idx])

        return np.array(preds, dtype=float)


class MovingAverageForecaster:
    """
    Moving Average forecaster: y_{t+h} = mean(y_{t-k+1 ... t}).
    """
    def __init__(self, window_size: int = 7):
        self.k = max(2, int(window_size))
        self.ma_value: float = 0.0
        self.residual_std: float = 0.0

    def fit(self, y: pd.Series) -> "MovingAverageForecaster":
        vals = y.dropna().to_numpy(dtype=float)
        if len(vals) > 0:
            tail = vals[-self.k:]
            self.ma_value = float(np.mean(tail))
            if len(vals) > self.k:
                rolling_s = pd.Series(vals).rolling(window=self.k).mean().dropna().to_numpy()
                residuals = vals[self.k - 1:] - rolling_s
                self.residual_std = float(np.std(residuals))
            else:
                self.residual_std = 1.0
        return self

    def predict(self, horizon: int) -> np.ndarray:
        return np.full(horizon, self.ma_value, dtype=float)

