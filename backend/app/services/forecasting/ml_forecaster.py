"""
Phase 8: Machine Learning Time-Series Forecasters

Implements:
1. Random Forest Regressor Forecaster
2. Gradient Boosting Regressor Forecaster
Featuring leak-free lag generation, rolling statistics, calendar features,
and recursive autoregressive multi-step projection.
"""
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor


class MLTimeSeriesForecaster:
    """
    Autoregressive machine learning forecaster with lag engineering and recursive roll-forward.
    """
    def __init__(
        self,
        algorithm: str = "random_forest",
        n_lags: int = 7,
        rolling_window: int = 7,
        n_estimators: int = 100,
        random_state: int = 42,
    ):
        self.algorithm = algorithm.lower().strip()
        self.n_lags = max(1, int(n_lags))
        self.rolling_window = max(2, int(rolling_window))
        self.random_state = int(random_state)
        self.model = None
        self.feature_names: List[str] = []
        self.feature_importance: List[Dict[str, Any]] = []
        self.residual_std: float = 0.0
        self.history_tail: np.ndarray = np.array([])
        self.last_timestamp: Optional[pd.Timestamp] = None
        self.frequency: str = "D"

    def _engineer_features(
        self,
        series: pd.Series,
    ) -> Tuple[pd.DataFrame, pd.Series]:
        """
        Creates lag, rolling, and calendar features strictly without lookahead bias.
        """
        df = pd.DataFrame({"y": series.values}, index=series.index)

        # Lags
        for lag in range(1, self.n_lags + 1):
            df[f"lag_{lag}"] = df["y"].shift(lag)

        # Rolling window statistics (shifted by 1 to exclude current value)
        df[f"rolling_mean_{self.rolling_window}"] = df["y"].shift(1).rolling(self.rolling_window).mean()
        df[f"rolling_std_{self.rolling_window}"] = df["y"].shift(1).rolling(self.rolling_window).std()

        # Calendar features
        if isinstance(series.index, pd.DatetimeIndex):
            df["day_of_week"] = series.index.dayofweek
            df["month"] = series.index.month
            df["day_of_month"] = series.index.day
            if series.index.hour.nunique() > 1:
                df["hour"] = series.index.hour

        # Drop NaN rows caused by initial lags
        clean_df = df.dropna()
        X = clean_df.drop(columns=["y"])
        y = clean_df["y"]

        return X, y

    def fit(self, y: pd.Series, frequency: str = "D") -> "MLTimeSeriesForecaster":
        self.frequency = frequency
        vals = y.dropna()
        n = len(vals)

        # Adjust lag count if series is short
        if n < self.n_lags + self.rolling_window + 5:
            self.n_lags = max(1, int(n * 0.2))
            self.rolling_window = max(2, int(n * 0.2))

        X, y_train = self._engineer_features(vals)
        if len(X) == 0:
            # Fallback if too short
            self.history_tail = vals.to_numpy()[-max(self.n_lags, self.rolling_window):]
            self.residual_std = 1.0
            return self

        self.feature_names = list(X.columns)

        if self.algorithm == "gradient_boosting":
            self.model = GradientBoostingRegressor(
                n_estimators=100,
                max_depth=4,
                random_state=self.random_state,
            )
        else:
            self.model = RandomForestRegressor(
                n_estimators=100,
                max_depth=8,
                random_state=self.random_state,
                n_jobs=-1,
            )

        self.model.fit(X, y_train)

        # In-sample residuals
        train_preds = self.model.predict(X)
        residuals = y_train.to_numpy() - train_preds
        self.residual_std = float(np.std(residuals)) if len(residuals) > 0 else 1.0

        # Feature importances
        if hasattr(self.model, "feature_importances_"):
            importances = self.model.feature_importances_
            ranked = sorted(
                [{"feature": f, "importance": round(float(imp), 4)} for f, imp in zip(self.feature_names, importances)],
                key=lambda x: x["importance"],
                reverse=True,
            )
            self.feature_importance = ranked

        # Save buffer for recursive forecasting
        self.history_tail = vals.to_numpy()[-max(self.n_lags, self.rolling_window + 1):]
        if isinstance(vals.index, pd.DatetimeIndex) and len(vals.index) > 0:
            self.last_timestamp = vals.index[-1]

        return self

    def predict(self, horizon: int) -> np.ndarray:
        if self.model is None or len(self.history_tail) == 0:
            return np.zeros(horizon, dtype=float)

        predictions: List[float] = []
        current_buffer = list(self.history_tail)
        curr_ts = self.last_timestamp

        for step in range(1, horizon + 1):
            if curr_ts is not None:
                # Increment timestamp
                curr_ts = curr_ts + pd.tseries.frequencies.to_offset(self.frequency)

            # Build single row feature vector
            feature_row: Dict[str, float] = {}

            # Lags
            for lag in range(1, self.n_lags + 1):
                feature_row[f"lag_{lag}"] = current_buffer[-lag] if len(current_buffer) >= lag else current_buffer[0]

            # Rolling stats from trailing window
            trailing_window = current_buffer[-self.rolling_window:]
            feature_row[f"rolling_mean_{self.rolling_window}"] = float(np.mean(trailing_window))
            feature_row[f"rolling_std_{self.rolling_window}"] = float(np.std(trailing_window))

            # Calendar features
            if curr_ts is not None:
                feature_row["day_of_week"] = curr_ts.dayofweek
                feature_row["month"] = curr_ts.month
                feature_row["day_of_month"] = curr_ts.day
                if "hour" in self.feature_names:
                    feature_row["hour"] = curr_ts.hour

            # Align columns with model training
            x_step = pd.DataFrame([[feature_row.get(col, 0.0) for col in self.feature_names]], columns=self.feature_names)

            pred_val = float(self.model.predict(x_step)[0])
            predictions.append(pred_val)
            current_buffer.append(pred_val)

        return np.array(predictions, dtype=float)

