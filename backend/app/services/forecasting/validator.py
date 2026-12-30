"""
Phase 8: Time-Series Forecasting Request Validator

Inspects dataset columns for time-series suitability, infers timestamp frequencies,
validates target series, horizon limits, and algorithm configurations.
"""
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

from app.db.models.forecast import ForecastAlgorithm, ForecastFrequency
from app.services.dtypes import is_datetime_like


CALENDAR_PARTS = {"year", "quarter", "month", "week", "day", "weekday", "hour", "minute"}


class ForecastValidationError(Exception):
    """Raised when time-series forecasting request fails validation."""
    def __init__(self, message: str, errors: Optional[List[str]] = None):
        super().__init__(message)
        self.errors = errors or [message]


def infer_series_frequency(timestamps: pd.Series) -> Tuple[str, List[str]]:
    """
    Infers the standard frequency ('H', 'D', 'W', 'M', 'Q') of a timestamp series
    by inspecting the median difference between consecutive sorted timestamps.
    Returns inferred frequency code and diagnostic warnings.
    """
    warnings: List[str] = []
    # Many rows can share a date (one per region, for example); only the distance between dates counts.
    clean_ts = pd.to_datetime(timestamps, errors="coerce").dropna().drop_duplicates().sort_values()

    if len(clean_ts) < 3:
        return ForecastFrequency.DAILY, ["Insufficient unique timestamps to infer frequency; defaulted to Daily ('D')."]

    deltas = clean_ts.diff().dropna()
    median_delta = deltas.median()
    median_seconds = median_delta.total_seconds()

    # Heuristic frequency resolution based on median seconds
    if median_seconds < 1800:  # < 30 minutes
        inferred = ForecastFrequency.HOURLY
        warnings.append("Median timestamp spacing is sub-hourly; resampled/aggregated to Hourly ('H').")
    elif 1800 <= median_seconds < 7200:  # ~1 hour
        inferred = ForecastFrequency.HOURLY
    elif 7200 <= median_seconds < 172800:  # 2 hours to 2 days (~1 day)
        inferred = ForecastFrequency.DAILY
    elif 172800 <= median_seconds < 1209600:  # 2 days to 14 days (~1 week)
        inferred = ForecastFrequency.WEEKLY
    elif 1209600 <= median_seconds < 5184000:  # 14 days to 60 days (~1 month)
        inferred = ForecastFrequency.MONTHLY
    else:  # >= 60 days (~1 quarter)
        inferred = ForecastFrequency.QUARTERLY

    # Check for irregular spacing
    std_seconds = deltas.dt.total_seconds().std() if len(deltas) > 1 else 0.0
    if std_seconds > median_seconds * 0.5:
        warnings.append(
            f"Timestamps exhibit irregular spacing (std = {round(std_seconds / 3600, 1)} hrs vs median {round(median_seconds / 3600, 1)} hrs). "
            f"Automated resampling with aggregation will be applied."
        )

    return inferred, warnings


def inspect_dataset_forecasting_schema(
    df: pd.DataFrame,
) -> Dict[str, Any]:
    """
    Examines dataset columns and returns recommendations for:
    - timestamp columns
    - target numeric columns
    - potential explanatory variables
    - inferred frequency
    """
    total_rows = len(df)
    columns_info: List[Dict[str, Any]] = []
    recommended_timestamps: List[str] = []
    recommended_targets: List[str] = []
    inferred_freq = ForecastFrequency.DAILY
    freq_warnings: List[str] = []

    for col in df.columns:
        s = df[col]
        dtype_str = str(s.dtype)
        null_count = int(s.isna().sum())
        n_unique = int(s.nunique(dropna=True))

        is_numeric = pd.api.types.is_numeric_dtype(s)
        is_datetime = is_datetime_like(s)

        info = {
            "name": col,
            "data_type": dtype_str,
            "is_numeric": bool(is_numeric),
            "is_datetime": bool(is_datetime),
            "null_count": null_count,
            "unique_count": n_unique,
        }
        columns_info.append(info)

        if is_datetime and null_count < total_rows * 0.5:
            recommended_timestamps.append(col)

        if is_numeric and n_unique > 5:
            col_lower = col.lower()
            if not (col_lower in ("id", "index", "uuid", "pk") or col_lower.endswith("_id")):
                recommended_targets.append(col)

    # Parts of a date can be forecast, but they are never the best suggestion.
    recommended_targets.sort(key=lambda name: name.lower() in CALENDAR_PARTS)

    if recommended_timestamps:
        inferred_freq, freq_warnings = infer_series_frequency(df[recommended_timestamps[0]])

    return {
        "total_rows": total_rows,
        "total_columns": len(df.columns),
        "columns": columns_info,
        "recommended_timestamps": recommended_timestamps,
        "recommended_targets": recommended_targets,
        "inferred_frequency": inferred_freq,
        "frequency_warnings": freq_warnings,
        "supported_algorithms": sorted(list(ForecastAlgorithm.ALL_ALGORITHMS)),
        "supported_frequencies": [
            {"code": ForecastFrequency.HOURLY, "label": "Hourly ('H')"},
            {"code": ForecastFrequency.DAILY, "label": "Daily ('D')"},
            {"code": ForecastFrequency.WEEKLY, "label": "Weekly ('W')"},
            {"code": ForecastFrequency.MONTHLY, "label": "Monthly ('M')"},
            {"code": ForecastFrequency.QUARTERLY, "label": "Quarterly ('Q')"},
        ],
    }


def validate_forecasting_request(
    df: pd.DataFrame,
    timestamp_column: str,
    target_column: str,
    algorithm: str,
    frequency: Optional[str] = None,
    forecast_horizon: int = 30,
    explanatory_columns: Optional[List[str]] = None,
    configuration: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Validates all inputs for time-series forecasting.
    Returns:
    {
        "is_valid": bool,
        "errors": List[str],
        "warnings": List[str],
        "timestamp_column": str,
        "target_column": str,
        "frequency": str,
        "forecast_horizon": int,
        "explanatory_columns": List[str],
        "configuration": Dict[str, Any],
    }
    """
    errors: List[str] = []
    warnings: List[str] = []
    config = dict(configuration or {})

    # 1. Dataset Shape Checks
    total_rows = len(df)
    if total_rows < 10:
        errors.append(f"Dataset has only {total_rows} rows. Time-series forecasting requires at least 10 observations.")
        return {
            "is_valid": False,
            "errors": errors,
            "warnings": warnings,
            "timestamp_column": timestamp_column,
            "target_column": target_column,
            "frequency": frequency or ForecastFrequency.DAILY,
            "forecast_horizon": forecast_horizon,
            "explanatory_columns": [],
            "configuration": config,
        }

    # 2. Timestamp Column Validation
    if not timestamp_column:
        errors.append("Timestamp column must be specified.")
    elif timestamp_column not in df.columns:
        errors.append(f"Timestamp column '{timestamp_column}' does not exist in dataset.")
    else:
        parsed_ts = pd.to_datetime(df[timestamp_column], errors="coerce")
        na_ts = int(parsed_ts.isna().sum())
        if na_ts == total_rows:
            errors.append(f"Column '{timestamp_column}' could not be parsed as datetime.")
        elif na_ts > 0:
            warnings.append(f"Timestamp column '{timestamp_column}' contains {na_ts} unparseable values.")

        # Check duplicate timestamps
        dups = int(parsed_ts.duplicated().sum())
        if dups > 0:
            dup_pct = round((dups / total_rows) * 100, 1)
            warnings.append(
                f"Timestamp column contains {dups} ({dup_pct}%) duplicate timestamps. "
                f"They will be aggregated using '{config.get('aggregation_method', 'mean')}'."
            )

    # 3. Target Column Validation
    if not target_column:
        errors.append("Target column must be specified.")
    elif target_column not in df.columns:
        errors.append(f"Target column '{target_column}' does not exist in dataset.")
    else:
        target_series = pd.to_numeric(df[target_column], errors="coerce")
        na_target = int(target_series.isna().sum())
        if na_target == total_rows:
            errors.append(f"Target column '{target_column}' contains no valid numeric values.")
        else:
            if na_target > 0:
                warnings.append(
                    f"Target column '{target_column}' has {na_target} missing values; linear interpolation will be applied."
                )

            valid_target = target_series.dropna()
            if valid_target.std() < 1e-9:
                warnings.append(f"Target column '{target_column}' has zero variance (constant values).")

    # 4. Forecast Horizon Validation
    try:
        horizon = int(forecast_horizon)
        if horizon < 1:
            errors.append("Forecast horizon must be at least 1.")
        elif horizon > 365:
            errors.append("Forecast horizon exceeds maximum supported limit of 365 periods.")
        elif horizon >= total_rows:
            warnings.append(
                f"Forecast horizon ({horizon}) is very large relative to historical observations ({total_rows}); "
                f"forecast uncertainty will increase significantly with step distance."
            )
    except (ValueError, TypeError):
        errors.append(f"Invalid forecast horizon: {forecast_horizon}")
        horizon = 30

    # 5. Frequency Selection & Inference
    resolved_freq = frequency
    if not resolved_freq:
        if timestamp_column and timestamp_column in df.columns:
            inferred_f, f_warns = infer_series_frequency(df[timestamp_column])
            resolved_freq = inferred_f
            warnings.extend(f_warns)
        else:
            resolved_freq = ForecastFrequency.DAILY
    else:
        valid_freqs = {"H", "D", "W", "M", "Q"}
        if resolved_freq.upper() not in valid_freqs:
            errors.append(f"Frequency '{resolved_freq}' is not supported. Use one of {sorted(list(valid_freqs))}.")
        resolved_freq = resolved_freq.upper()

    # 6. Algorithm Validation
    algo = (algorithm or "").lower().strip()
    if algo not in ForecastAlgorithm.ALL_ALGORITHMS:
        errors.append(
            f"Algorithm '{algorithm}' is not supported. Supported: {sorted(list(ForecastAlgorithm.ALL_ALGORITHMS))}"
        )

    # 7. Explanatory Features Validation
    validated_exog: List[str] = []
    if explanatory_columns:
        for ex in explanatory_columns:
            if ex not in df.columns:
                errors.append(f"Explanatory feature '{ex}' not found in dataset.")
            elif ex == target_column or ex == timestamp_column:
                continue
            elif not pd.api.types.is_numeric_dtype(df[ex]):
                warnings.append(f"Explanatory feature '{ex}' is non-numeric; skipped.")
            else:
                validated_exog.append(ex)

    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "timestamp_column": timestamp_column,
        "target_column": target_column,
        "frequency": resolved_freq,
        "forecast_horizon": horizon,
        "explanatory_columns": validated_exog,
        "configuration": config,
    }

