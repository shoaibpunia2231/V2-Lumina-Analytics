"""
Phase 8: Anomaly Detection Pre-Execution Validator

Validates dataset dimensions, feature types, missing values, infinite values,
constant columns, timestamps, and algorithm-specific hyperparameters.
"""
from typing import Any, Dict, List, Optional, Set
import numpy as np
import pandas as pd

from app.db.models.anomaly import AnomalyAlgorithm


class AnomalyValidationError(Exception):
    """Raised when anomaly detection configuration or dataset fails validation."""
    def __init__(self, message: str, errors: Optional[List[str]] = None):
        super().__init__(message)
        self.errors = errors or [message]


def inspect_dataset_anomaly_schema(
    df: pd.DataFrame,
) -> Dict[str, Any]:
    """
    Inspects columns in DataFrame and categorizes them for anomaly detection eligibility:
    - Numeric columns eligible for statistical and ML anomaly detection.
    - Potential timestamp / datetime columns for time-aware rolling detection.
    - Categorical / identifier columns with high cardinality or non-numeric types.
    """
    total_rows = len(df)
    columns_info: List[Dict[str, Any]] = []
    recommended_features: List[str] = []
    recommended_timestamps: List[str] = []

    for col in df.columns:
        s = df[col]
        dtype_str = str(s.dtype)
        null_count = int(s.isna().sum())
        null_ratio = float(null_count / total_rows) if total_rows > 0 else 0.0
        n_unique = int(s.nunique(dropna=True))

        is_numeric = pd.api.types.is_numeric_dtype(s)
        is_datetime = pd.api.types.is_datetime64_any_dtype(s)

        # Check if object/string might be datetime
        if not is_datetime and (s.dtype == object or str(s.dtype) == "string"):
            sample = s.dropna().head(20)
            if not sample.empty:
                try:
                    pd.to_datetime(sample, errors="raise")
                    is_datetime = True
                except Exception:
                    pass

        # Identify constant columns
        is_constant = n_unique <= 1

        info: Dict[str, Any] = {
            "name": col,
            "data_type": dtype_str,
            "is_numeric": bool(is_numeric),
            "is_datetime": bool(is_datetime),
            "is_constant": bool(is_constant),
            "null_count": null_count,
            "null_percentage": round(null_ratio * 100, 2),
            "unique_count": n_unique,
        }

        if is_numeric and not is_constant:
            # Exclude obvious IDs if integer with near 100% uniqueness and sequential
            is_likely_id = (
                col.lower() in ("id", "index", "uuid", "pk")
                or col.lower().endswith("_id")
            )
            if not is_likely_id and null_ratio < 0.5:
                recommended_features.append(col)

        if is_datetime:
            recommended_timestamps.append(col)

        columns_info.append(info)

    return {
        "total_rows": total_rows,
        "total_columns": len(df.columns),
        "columns": columns_info,
        "recommended_features": recommended_features,
        "recommended_timestamps": recommended_timestamps,
        "supported_algorithms": sorted(list(AnomalyAlgorithm.ALL_ALGORITHMS)),
    }


def validate_anomaly_detection_request(
    df: pd.DataFrame,
    algorithm: str,
    selected_features: Optional[List[str]] = None,
    timestamp_column: Optional[str] = None,
    configuration: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Validates algorithm, feature selection, data quality, and hyperparameters.
    Returns:
    {
        "is_valid": bool,
        "errors": List[str],
        "warnings": List[str],
        "validated_features": List[str],
        "timestamp_column": Optional[str],
        "configuration": Dict[str, Any],
    }
    """
    errors: List[str] = []
    warnings: List[str] = []
    config = dict(configuration or {})

    # 1. Dataset Shape Checks
    total_rows, total_cols = df.shape
    if total_rows < 5:
        errors.append(f"Dataset has only {total_rows} rows. Anomaly detection requires at least 5 observations.")
        return {
            "is_valid": False,
            "errors": errors,
            "warnings": warnings,
            "validated_features": [],
            "timestamp_column": timestamp_column,
            "configuration": config,
        }

    # 2. Algorithm Verification
    algo = (algorithm or "").lower().strip()
    if algo not in AnomalyAlgorithm.ALL_ALGORITHMS:
        errors.append(
            f"Algorithm '{algorithm}' is not supported. Supported: {sorted(list(AnomalyAlgorithm.ALL_ALGORITHMS))}"
        )
        return {
            "is_valid": False,
            "errors": errors,
            "warnings": warnings,
            "validated_features": [],
            "timestamp_column": timestamp_column,
            "configuration": config,
        }

    # 3. Feature Selection & Validation
    features_to_check: List[str] = []
    if selected_features and len(selected_features) > 0:
        for f in selected_features:
            if f not in df.columns:
                errors.append(f"Selected feature '{f}' not found in dataset columns.")
            else:
                features_to_check.append(f)
    else:
        # Auto-select numeric features
        features_to_check = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
        if not features_to_check:
            errors.append("No numeric features found or selected for anomaly detection.")
        else:
            warnings.append(f"Auto-selected {len(features_to_check)} numeric features for detection.")

    validated_features: List[str] = []
    for f in features_to_check:
        s = df[f]
        if not pd.api.types.is_numeric_dtype(s):
            errors.append(f"Feature '{f}' has non-numeric dtype '{s.dtype}'. Anomaly detection requires numeric data.")
            continue

        n_unique = s.nunique(dropna=True)
        if n_unique <= 1:
            warnings.append(f"Feature '{f}' is constant (standard deviation is 0). It will not contribute to outlier scoring.")

        null_cnt = int(s.isna().sum())
        if null_cnt > 0:
            null_pct = round((null_cnt / total_rows) * 100, 1)
            if null_pct > 50.0:
                warnings.append(f"Feature '{f}' contains {null_pct}% missing values; median imputation will be applied.")
            else:
                warnings.append(f"Feature '{f}' contains {null_cnt} missing values ({null_pct}%); median imputation will be used.")

        # Check for infinities
        inf_cnt = int(np.isinf(s.to_numpy(dtype=float, na_value=np.nan)).sum())
        if inf_cnt > 0:
            warnings.append(f"Feature '{f}' contains {inf_cnt} infinite values; they will be clipped to extreme bounds.")

        validated_features.append(f)

    if not validated_features and not errors:
        errors.append("No valid numeric features available for anomaly detection.")

    # 4. Timestamp Column (if provided or required)
    clean_timestamp_col: Optional[str] = None
    if timestamp_column:
        if timestamp_column not in df.columns:
            errors.append(f"Timestamp column '{timestamp_column}' does not exist in dataset.")
        else:
            try:
                parsed_ts = pd.to_datetime(df[timestamp_column], errors="coerce")
                na_ts_count = int(parsed_ts.isna().sum())
                if na_ts_count == total_rows:
                    errors.append(f"Timestamp column '{timestamp_column}' could not be parsed as valid datetime.")
                else:
                    if na_ts_count > 0:
                        warnings.append(f"Timestamp column '{timestamp_column}' has {na_ts_count} unparseable values.")
                    clean_timestamp_col = timestamp_column
                    # Check for duplicates or irregular timestamps
                    dup_ts = int(parsed_ts.duplicated().sum())
                    if dup_ts > 0:
                        warnings.append(f"Timestamp column contains {dup_ts} duplicate timestamps.")
            except Exception as e:
                errors.append(f"Failed to parse timestamp column '{timestamp_column}': {str(e)}")

    if algo == AnomalyAlgorithm.ROLLING_STATISTICS:
        if not clean_timestamp_col:
            warnings.append("Rolling statistics works best with a chronological timestamp column; index sequence will be used.")

    # 5. Algorithm-Specific Parameter Validation
    contamination = config.get("contamination", 0.05)
    if contamination is not None and not isinstance(contamination, str):
        try:
            contamination = float(contamination)
            if not (0.0 < contamination <= 0.5):
                errors.append(f"Contamination must be between 0.0 and 0.5; got {contamination}.")
            config["contamination"] = contamination
        except (ValueError, TypeError):
            errors.append(f"Invalid contamination value: {contamination}")

    # Statistical thresholds
    if algo == AnomalyAlgorithm.Z_SCORE:
        threshold = config.get("threshold", 3.0)
        try:
            threshold = float(threshold)
            if threshold <= 0:
                errors.append(f"Z-Score threshold must be > 0; got {threshold}.")
            config["threshold"] = threshold
        except (ValueError, TypeError):
            errors.append(f"Invalid Z-score threshold: {threshold}")

    elif algo == AnomalyAlgorithm.MODIFIED_Z_SCORE:
        threshold = config.get("threshold", 3.5)
        try:
            threshold = float(threshold)
            if threshold <= 0:
                errors.append(f"Modified Z-Score threshold must be > 0; got {threshold}.")
            config["threshold"] = threshold
        except (ValueError, TypeError):
            errors.append(f"Invalid Modified Z-score threshold: {threshold}")

    elif algo == AnomalyAlgorithm.IQR:
        multiplier = config.get("iqr_multiplier", config.get("threshold", 1.5))
        try:
            multiplier = float(multiplier)
            if multiplier <= 0:
                errors.append(f"IQR multiplier must be > 0; got {multiplier}.")
            config["iqr_multiplier"] = multiplier
        except (ValueError, TypeError):
            errors.append(f"Invalid IQR multiplier: {multiplier}")

    elif algo == AnomalyAlgorithm.ROLLING_STATISTICS:
        window_size = config.get("window_size", 7)
        try:
            window_size = int(window_size)
            if window_size < 3:
                errors.append(f"Rolling window size must be at least 3; got {window_size}.")
            if window_size >= total_rows:
                errors.append(f"Rolling window size ({window_size}) cannot exceed total dataset rows ({total_rows}).")
            config["window_size"] = window_size
        except (ValueError, TypeError):
            errors.append(f"Invalid rolling window size: {window_size}")

    # Computational warnings for large datasets
    if algo in (AnomalyAlgorithm.LOCAL_OUTLIER_FACTOR, AnomalyAlgorithm.ONE_CLASS_SVM, AnomalyAlgorithm.DBSCAN):
        if total_rows > 30_000:
            warnings.append(
                f"Algorithm '{algo}' exhibits quadratic O(N²) computational complexity. "
                f"With {total_rows} records, execution may be slower; consider Isolation Forest or sampling for faster processing."
            )

    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "validated_features": validated_features,
        "timestamp_column": clean_timestamp_col,
        "configuration": config,
    }

