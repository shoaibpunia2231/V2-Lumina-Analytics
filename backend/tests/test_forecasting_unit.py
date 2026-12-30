"""
Phase 8: Unit Tests for Time-Series Forecasting Engine

Tests baseline models, statistical models (Exponential Smoothing, ARIMA/SARIMA),
ML models (Random Forest, Gradient Boosting), chronological preprocessing,
frequency inference, zero-leakage splits, metrics, and prediction intervals.
"""
import numpy as np
import pandas as pd
import pytest

from app.db.models.forecast import ForecastAlgorithm, ForecastFrequency
from app.services.forecasting.baseline import (
    MovingAverageForecaster,
    NaiveForecaster,
    SeasonalNaiveForecaster,
)
from app.services.forecasting.evaluator import (
    compute_forecast_metrics,
    compute_prediction_intervals,
)
from app.services.forecasting.ml_forecaster import MLTimeSeriesForecaster
from app.services.forecasting.preprocessor import (
    chronological_split,
    prepare_time_series,
)
from app.services.forecasting.statistical import (
    ARIMAForecaster,
    ExponentialSmoothingForecaster,
)
from app.services.forecasting.validator import (
    ForecastValidationError,
    infer_series_frequency,
    inspect_dataset_forecasting_schema,
    validate_forecasting_request,
)


@pytest.fixture
def synthetic_time_series():
    """
    Deterministic daily time series with linear trend + weekly seasonality + noise.
    100 days from 2026-01-01.
    y = 50 + 0.5 * t + 10 * sin(2 * pi * t / 7) + noise
    """
    np.random.seed(42)
    n = 100
    dates = pd.date_range("2026-01-01", periods=n, freq="D")
    t = np.arange(n)
    trend = 50.0 + 0.5 * t
    seasonality = 10.0 * np.sin(2.0 * np.pi * t / 7.0)
    noise = np.random.normal(0, 1.0, n)
    y = trend + seasonality + noise

    return pd.DataFrame({
        "date": dates,
        "demand": y,
        "promo": (t % 7 == 0).astype(int),
    })


# ─── 1. Baseline Forecasters Tests ────────────────────────────────────────────

def test_naive_forecaster(synthetic_time_series):
    s = synthetic_time_series["demand"]
    model = NaiveForecaster().fit(s)
    preds = model.predict(horizon=5)

    assert len(preds) == 5
    # All predictions equal the last historical value
    assert np.allclose(preds, s.iloc[-1])


def test_seasonal_naive_forecaster(synthetic_time_series):
    s = synthetic_time_series["demand"]
    model = SeasonalNaiveForecaster(seasonal_period=7).fit(s)
    preds = model.predict(horizon=7)

    assert len(preds) == 7
    # Matches the values from the preceding 7 days
    expected = s.iloc[-7:].to_numpy()
    assert np.allclose(preds, expected)


def test_moving_average_forecaster(synthetic_time_series):
    s = synthetic_time_series["demand"]
    model = MovingAverageForecaster(window_size=7).fit(s)
    preds = model.predict(horizon=5)

    assert len(preds) == 5
    expected_mean = float(np.mean(s.iloc[-7:]))
    assert np.allclose(preds, expected_mean)


# ─── 2. Statistical Forecasters Tests ─────────────────────────────────────────

def test_exponential_smoothing_forecaster(synthetic_time_series):
    s = synthetic_time_series["demand"]
    model = ExponentialSmoothingForecaster(trend="add", seasonal="add", seasonal_periods=7).fit(s)
    preds = model.predict(horizon=14)

    assert len(preds) == 14
    assert np.all(np.isfinite(preds))
    # Should project positive demand in the range ~90 to ~120
    assert np.all(preds > 50.0)


def test_arima_forecaster(synthetic_time_series):
    s = synthetic_time_series["demand"]
    model = ARIMAForecaster(order=(1, 1, 1)).fit(s)
    preds, intervals = model.predict(horizon=10)

    assert len(preds) == 10
    assert np.all(np.isfinite(preds))
    if intervals is not None:
        lower, upper = intervals
        assert len(lower) == 10
        assert len(upper) == 10
        assert np.all(lower <= upper)


def test_sarima_forecaster(synthetic_time_series):
    s = synthetic_time_series["demand"]
    model = ARIMAForecaster(order=(1, 1, 1), seasonal_order=(1, 0, 1, 7)).fit(s)
    preds, _ = model.predict(horizon=7)

    assert len(preds) == 7
    assert np.all(np.isfinite(preds))


# ─── 3. Machine Learning Forecasters Tests ────────────────────────────────────

def test_ml_random_forest_forecaster(synthetic_time_series):
    df = synthetic_time_series.set_index("date")
    model = MLTimeSeriesForecaster(algorithm="random_forest", n_lags=7, rolling_window=7)
    model.fit(df["demand"], frequency="D")
    preds = model.predict(horizon=10)

    assert len(preds) == 10
    assert np.all(np.isfinite(preds))
    assert len(model.feature_importance) > 0


def test_ml_gradient_boosting_forecaster(synthetic_time_series):
    df = synthetic_time_series.set_index("date")
    model = MLTimeSeriesForecaster(algorithm="gradient_boosting", n_lags=7, rolling_window=7)
    model.fit(df["demand"], frequency="D")
    preds = model.predict(horizon=7)

    assert len(preds) == 7
    assert np.all(np.isfinite(preds))


# ─── 4. Preprocessing & Chronological Splitting ───────────────────────────────

def test_frequency_inference():
    daily_ts = pd.date_range("2026-01-01", periods=30, freq="D")
    freq, warnings = infer_series_frequency(pd.Series(daily_ts))
    assert freq == ForecastFrequency.DAILY

    hourly_ts = pd.date_range("2026-01-01", periods=48, freq="h")
    freq, _ = infer_series_frequency(pd.Series(hourly_ts))
    assert freq == ForecastFrequency.HOURLY

    monthly_ts = pd.date_range("2026-01-01", periods=24, freq="MS")
    freq, _ = infer_series_frequency(pd.Series(monthly_ts))
    assert freq == ForecastFrequency.MONTHLY


def test_prepare_time_series_dedup_and_impute():
    # Dataset with duplicate date and missing middle date
    df_raw = pd.DataFrame({
        "ts": [
            "2026-01-01 10:00:00",
            "2026-01-01 14:00:00",  # Duplicate date
            "2026-01-02 09:00:00",
            # missing 2026-01-03
            "2026-01-04 12:00:00",
            "2026-01-05 11:00:00",
        ],
        "val": [10.0, 20.0, 30.0, 50.0, 60.0],
    })

    clean_df, log, warnings = prepare_time_series(
        df=df_raw,
        timestamp_column="ts",
        target_column="val",
        frequency="D",
        aggregation_policy="mean",
        missing_value_policy="interpolate",
    )

    assert len(clean_df) >= 5
    # The duplicate 2026-01-01 values (10.0, 20.0) should average to 15.0
    assert np.isclose(clean_df.iloc[0]["val"], 15.0)
    # The missing 2026-01-03 should be interpolated between 30 and 50 to 40.0
    assert np.isclose(clean_df.loc["2026-01-03"]["val"], 40.0)


def test_chronological_split_zero_leakage():
    dates = pd.date_range("2026-01-01", periods=50, freq="D")
    df = pd.DataFrame({"demand": range(50)}, index=dates)

    train_df, val_df, test_df = chronological_split(df, forecast_horizon=7)

    # Confirm strict chronological ordering without overlap
    assert train_df.index.max() < val_df.index.min()
    assert val_df.index.max() < test_df.index.min()
    assert len(test_df) == 7
    assert len(val_df) == 7
    assert len(train_df) == 50 - 14


# ─── 5. Evaluation Metrics & Prediction Intervals ─────────────────────────────

def test_compute_forecast_metrics():
    y_true = np.array([10.0, 20.0, 30.0, 40.0])
    y_pred = np.array([12.0, 18.0, 31.0, 39.0])

    metrics = compute_forecast_metrics(y_true, y_pred)

    assert metrics["mae"] == 1.5
    assert metrics["mse"] == 2.5
    assert np.isclose(metrics["rmse"], np.sqrt(2.5), atol=1e-3)
    assert metrics["r2"] > 0.95
    assert metrics["mape"] > 0.0
    assert metrics["smape"] > 0.0


def test_prediction_intervals_expansion():
    preds = np.array([100.0, 102.0, 105.0, 110.0])
    lower, upper = compute_prediction_intervals(
        y_pred=preds,
        residual_std=5.0,
        confidence_level=0.95,
        non_negative=True,
    )

    assert len(lower) == 4
    assert len(upper) == 4
    assert np.all(lower < preds)
    assert np.all(upper > preds)
    # Interval width should expand as step distance increases
    width_1 = upper[0] - lower[0]
    width_4 = upper[3] - lower[3]
    assert width_4 > width_1


def test_repeated_dates_do_not_change_the_frequency_and_year_is_not_suggested_first():
    days = pd.date_range("2021-01-01", periods=40)
    df = pd.DataFrame({"year": range(2000, 2200), "sales": range(200), "day_of_sale": days.repeat(5)})
    result = inspect_dataset_forecasting_schema(df)
    assert result["inferred_frequency"] == "D" and result["frequency_warnings"] == []
    assert result["recommended_targets"] == ["sales", "year"]
