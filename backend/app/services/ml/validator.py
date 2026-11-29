"""
Phase 7: ML Dataset & Configuration Validator

Validates target column, feature subset, data quality, class balance,
split ratios, and cross-validation parameters before model training.
"""
from typing import Any, Dict, List, Optional, Set, Tuple
import numpy as np
import pandas as pd

from app.db.models.ml import TaskType
from app.services.ml.task_detector import detect_task_type


class MLValidationError(Exception):
    """Raised when an ML configuration or dataset violates hard training constraints."""
    def __init__(self, message: str, errors: Optional[List[str]] = None):
        super().__init__(message)
        self.errors = errors or [message]


def validate_ml_training_request(
    df: pd.DataFrame,
    target_column: str,
    task_type: Optional[str] = None,
    included_features: Optional[List[str]] = None,
    excluded_features: Optional[List[str]] = None,
    test_size: float = 0.2,
    cv_folds: int = 5,
) -> Dict[str, Any]:
    """
    Performs comprehensive pre-training validation.
    Returns structured validation report containing errors, warnings,
    and the clean validated feature list.
    """
    errors: List[str] = []
    warnings: List[str] = []

    # 1. Dataset Shape Checks
    total_rows, total_cols = df.shape
    if total_rows < 10:
        errors.append(f"Dataset has only {total_rows} rows. AutoML training requires at least 10 rows.")

    # 2. Target Column Existence & Type
    if not target_column:
        errors.append("Target column must be specified.")
        return {"is_valid": False, "errors": errors, "warnings": warnings}

    if target_column not in df.columns:
        errors.append(f"Target column '{target_column}' does not exist in dataset.")
        return {"is_valid": False, "errors": errors, "warnings": warnings}

    target_series = df[target_column]
    non_null_target = target_series.dropna()

    if len(non_null_target) == 0:
        errors.append(f"Target column '{target_column}' contains only missing values.")
        return {"is_valid": False, "errors": errors, "warnings": warnings}

    target_null_count = int(target_series.isna().sum())
    if target_null_count > 0:
        warnings.append(
            f"Target column has {target_null_count} missing values ({round(target_null_count/total_rows*100, 1)}%). Rows with missing target will be dropped before training."
        )

    # 3. Task Type Validation
    inferred_task, task_warnings = detect_task_type(target_series, user_override=task_type)
    warnings.extend(task_warnings)
    resolved_task = task_type.lower().strip() if task_type else inferred_task

    if resolved_task not in TaskType.ALL_TYPES:
        errors.append(f"Unsupported task type '{resolved_task}'. Supported types: {list(TaskType.ALL_TYPES)}.")

    # 4. Target Classes / Distribution
    unique_targets = non_null_target.unique()
    n_unique_target = len(unique_targets)

    if n_unique_target < 2:
        errors.append(
            f"Target column '{target_column}' has only {n_unique_target} unique value. Supervised learning requires at least 2 distinct target values."
        )

    if resolved_task == TaskType.CLASSIFICATION:
        class_counts = non_null_target.value_counts()
        rare_classes = class_counts[class_counts < 2]
        if len(rare_classes) > 0:
            warnings.append(
                f"Classification target has {len(rare_classes)} rare class(es) with fewer than 2 samples: {dict(rare_classes)}. Stratified splitting may be disabled."
            )
        if n_unique_target > 50:
            warnings.append(
                f"Target has {n_unique_target} distinct classes. High-cardinality multiclass classification may lead to high memory consumption."
            )
    elif resolved_task == TaskType.REGRESSION:
        if not pd.api.types.is_numeric_dtype(non_null_target):
            errors.append(f"Regression task requires a numeric target, but '{target_column}' is of type {target_series.dtype}.")

    # 5. Feature Selection & Filtering
    all_candidate_features = [c for c in df.columns if str(c) != target_column]

    if included_features:
        # User specified explicit inclusions
        invalid_inclusions = [c for c in included_features if c not in df.columns]
        if invalid_inclusions:
            errors.append(f"Included features not found in dataset: {invalid_inclusions}")
        features_to_use = [c for c in included_features if c in df.columns and c != target_column]
    else:
        features_to_use = list(all_candidate_features)

    if excluded_features:
        features_to_use = [c for c in features_to_use if c not in excluded_features]

    if not features_to_use:
        errors.append("No valid feature columns remain for model training after exclusions.")

    # 6. Feature Characteristics & Leakage
    clean_features: List[str] = []
    dropped_constant: List[str] = []
    dropped_identifiers: List[str] = []
    dropped_high_cardinality: List[str] = []

    for col in features_to_use:
        f_series = df[col]
        nunique = int(f_series.nunique(dropna=True))

        # Check constant
        if nunique <= 1:
            dropped_constant.append(col)
            continue

        # Check datetime
        if pd.api.types.is_datetime64_any_dtype(f_series):
            warnings.append(f"Feature '{col}' is a timestamp. Excluded from tabular training features.")
            continue

        # Check identifier
        col_lower = str(col).lower()
        if (
            any(k in col_lower for k in ("id", "uuid", "guid", "token", "hash", "key", "index"))
            and nunique > total_rows * 0.8
        ):
            dropped_identifiers.append(col)
            continue

        # Check high cardinality text
        if (
            pd.api.types.is_object_dtype(f_series) or isinstance(f_series.dtype, pd.CategoricalDtype)
        ) and nunique > 100:
            dropped_high_cardinality.append(f"{col} ({nunique} unique)")
            continue

        # Check potential target leakage (identical or exact correlation with target)
        if pd.api.types.is_numeric_dtype(f_series) and pd.api.types.is_numeric_dtype(target_series):
            try:
                corr = abs(float(f_series.corr(target_series)))
                if corr > 0.999:
                    warnings.append(
                        f"Feature '{col}' has near-perfect correlation ({round(corr, 4)}) with target '{target_column}'. Potential data leakage detected."
                    )
            except Exception:
                pass

        clean_features.append(col)

    if dropped_constant:
        warnings.append(f"Excluded constant feature(s) with no variance: {dropped_constant}")
    if dropped_identifiers:
        warnings.append(f"Excluded high-cardinality identifier feature(s): {dropped_identifiers}")
    if dropped_high_cardinality:
        warnings.append(f"Excluded high-cardinality text feature(s) (>100 categories): {dropped_high_cardinality}")

    if not clean_features:
        errors.append("All proposed features were disqualified due to zero variance, identifier types, or invalid formats.")

    # 7. Split & CV Parameter Boundaries
    if test_size <= 0.0 or test_size >= 0.9:
        errors.append(f"test_size must be between 0.05 and 0.5 (received {test_size}).")

    if cv_folds < 2 or cv_folds > 20:
        errors.append(f"cv_folds must be between 2 and 20 (received {cv_folds}).")

    test_row_count = int(total_rows * test_size)
    train_row_count = total_rows - test_row_count
    if train_row_count < 5:
        errors.append(f"Training split would have only {train_row_count} rows, which is insufficient.")

    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "resolved_task_type": resolved_task,
        "validated_features": clean_features,
        "train_rows_estimate": train_row_count,
        "test_rows_estimate": test_row_count,
    }
