"""
Phase 7: ML Task Detector

Infers task type (binary classification, multiclass classification, regression),
detects target column validity, and categorizes candidate feature columns.
"""
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

from app.db.models.ml import TaskType


def detect_task_type(
    series: pd.Series,
    user_override: Optional[str] = None,
) -> Tuple[str, List[str]]:
    """
    Infers the likely machine learning task type from the target column.
    Returns (task_type, warnings).
    """
    warnings: List[str] = []

    if user_override and user_override.lower().strip() in TaskType.ALL_TYPES:
        return user_override.lower().strip(), warnings

    clean_series = series.dropna()
    total_valid = len(clean_series)

    if total_valid == 0:
        return TaskType.CLASSIFICATION, ["Target column contains no valid non-null values."]

    unique_vals = clean_series.unique()
    num_unique = len(unique_vals)

    # 1. Constant target check
    if num_unique <= 1:
        warnings.append(
            f"Target column '{series.name}' has only {num_unique} unique value. Model training requires at least 2 distinct target values."
        )
        return TaskType.CLASSIFICATION, warnings

    # 2. Boolean target -> Binary Classification
    if pd.api.types.is_bool_dtype(clean_series):
        return TaskType.CLASSIFICATION, warnings

    # 3. String / Object / Categorical -> Classification
    if pd.api.types.is_object_dtype(clean_series) or isinstance(clean_series.dtype, pd.CategoricalDtype):
        if num_unique > 50 and (num_unique / total_valid) > 0.5:
            warnings.append(
                f"Target column '{series.name}' appears to be a high-cardinality identifier ({num_unique} unique text values). Not suitable as an ML target."
            )
        return TaskType.CLASSIFICATION, warnings

    # 4. Numeric target
    if pd.api.types.is_numeric_dtype(clean_series):
        # Exactly 2 unique numeric values (e.g. 0 and 1) -> Binary Classification
        if num_unique == 2:
            return TaskType.CLASSIFICATION, warnings

        # Small number of integer classes relative to dataset size -> Multiclass Classification
        is_integer_like = False
        try:
            if (clean_series % 1 == 0).all():
                is_integer_like = True
        except Exception:
            pass

        if is_integer_like and num_unique <= 10 and (num_unique / total_valid) < 0.1:
            warnings.append(
                f"Target column '{series.name}' contains {num_unique} distinct integer values. Inferred as multiclass classification. Override to regression if continuous."
            )
            return TaskType.CLASSIFICATION, warnings

        # Continuous / floating point / high-cardinality numbers -> Regression
        return TaskType.REGRESSION, warnings

    # Fallback default
    return TaskType.CLASSIFICATION, warnings


def inspect_dataset_ml_schema(
    df: pd.DataFrame,
    target_column: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Examines dataset columns, categorizes feature types, detects eligible targets,
    and returns schema metadata suitable for the frontend AutoML workflow.
    """
    total_rows = len(df)
    columns_info: List[Dict[str, Any]] = []
    potential_targets: List[Dict[str, Any]] = []

    for col in df.columns:
        series = df[col]
        null_count = int(series.isna().sum())
        null_percentage = round((null_count / total_rows) * 100, 2) if total_rows > 0 else 0.0
        unique_count = int(series.nunique(dropna=True))

        dtype_str = str(series.dtype)
        is_numeric = bool(pd.api.types.is_numeric_dtype(series))
        is_bool = bool(pd.api.types.is_bool_dtype(series))
        is_datetime = bool(pd.api.types.is_datetime64_any_dtype(series))
        is_string = bool(pd.api.types.is_object_dtype(series) or isinstance(series.dtype, pd.CategoricalDtype))

        # Detect high-cardinality identifiers
        is_id = False
        col_lower = str(col).lower()
        if any(term in col_lower for term in ("id", "uuid", "guid", "token", "hash", "key", "index")):
            if unique_count > total_rows * 0.8:
                is_id = True
        elif is_string and unique_count > 500 and (unique_count / max(total_rows, 1)) > 0.95:
            is_id = True

        # Assign feature classification
        if is_id:
            feature_type = "identifier"
        elif is_bool:
            feature_type = "boolean"
        elif is_datetime:
            feature_type = "datetime"
        elif is_numeric:
            feature_type = "numeric"
        elif is_string:
            feature_type = "categorical"
        else:
            feature_type = "unknown"

        col_meta = {
            "name": str(col),
            "data_type": dtype_str,
            "feature_type": feature_type,
            "null_count": null_count,
            "null_percentage": null_percentage,
            "unique_count": unique_count,
            "is_constant": unique_count <= 1,
            "is_identifier": is_id,
            "eligible_feature": not is_id and unique_count > 1 and not is_datetime,
        }
        columns_info.append(col_meta)

        # Evaluate target suitability
        if not is_id and not is_datetime and unique_count >= 2 and null_percentage < 50.0:
            suggested_task, task_warn = detect_task_type(series)
            potential_targets.append({
                "column_name": str(col),
                "suggested_task": suggested_task,
                "unique_values": unique_count,
                "sample_values": [str(x) for x in series.dropna().unique()[:5]],
                "warnings": task_warn,
            })

    target_analysis = None
    if target_column and target_column in df.columns:
        task, warnings = detect_task_type(df[target_column])
        clean_target = df[target_column].dropna()
        target_analysis = {
            "target_column": target_column,
            "inferred_task_type": task,
            "unique_classes_count": int(clean_target.nunique()),
            "class_distribution": (
                {str(k): round(float(v), 4) for k, v in clean_target.value_counts(normalize=True).head(10).items()}
                if task == TaskType.CLASSIFICATION
                else None
            ),
            "warnings": warnings,
        }

    return {
        "total_rows": total_rows,
        "total_columns": len(df.columns),
        "columns": columns_info,
        "potential_targets": potential_targets,
        "selected_target_analysis": target_analysis,
    }
