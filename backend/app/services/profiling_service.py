"""
Phase 4: Dataset Profiling Service

Analyzes dataset columns to produce structured, reproducible profiling metrics.
Uses the Silver Parquet artifacts from Phase 3 — does NOT duplicate file loading logic.

Profiling safeguards:
- Never assumes every column is numeric
- Division-by-zero and NaN/Inf handled explicitly
- Empty datasets and all-null columns handled safely
- Category lists are bounded by PROFILING_MAX_CATEGORIES
- Datasets larger than PROFILING_MAX_ROWS are sampled
- Sampled results are explicitly labelled
"""
import math
import time
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from app.core.config import settings
from app.core.logging import logger
from app.db.models.analysis import AnalysisResult, AnalysisStatus, AnalysisType
from app.db.models.dataset import Dataset, DatasetStatus
from app.db.models.lakehouse import LakehouseArtifact, LakehouseLayer
from app.services.dtypes import is_text
from app.services.storage import get_storage_service, BaseStorageService


def _safe_float(val: Any) -> Optional[float]:
    """Safely convert a value to float, returning None for NaN/Inf."""
    if val is None:
        return None
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, 6)
    except (TypeError, ValueError):
        return None


def _safe_int(val: Any) -> Optional[int]:
    """Safely convert a value to int, returning None for invalid."""
    if val is None:
        return None
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return int(f)
    except (TypeError, ValueError):
        return None


# While a workflow runs, its cleaned copy of one dataset replaces the stored Parquet file
# for every analysis started in the same context: (dataset id, path).
_analysis_source: ContextVar[Optional[Tuple[uuid.UUID, Path]]] = ContextVar("analysis_source", default=None)


@contextmanager
def analysis_source(dataset_id: uuid.UUID, path: Path) -> Iterator[None]:
    token = _analysis_source.set((dataset_id, path))
    try:
        yield
    finally:
        _analysis_source.reset(token)


def get_analysis_artifact(dataset: Dataset) -> Optional[LakehouseArtifact]:
    """The Parquet artifact analyses read: Silver, or Gold for ETL output datasets."""
    for layer in (LakehouseLayer.SILVER, LakehouseLayer.GOLD):
        for artifact in dataset.artifacts:
            if artifact.layer == layer and artifact.format == "parquet":
                return artifact
    return None


def _get_silver_parquet_path(
    dataset: Dataset,
    storage: Optional[BaseStorageService] = None,
) -> Optional[Path]:
    """
    Finds the Silver Parquet artifact for a dataset and returns its local path.
    Reuses the Phase 3 storage abstraction.
    """
    override = _analysis_source.get()
    if override and override[0] == dataset.id:
        return override[1] if override[1].is_file() else None

    storage = storage or get_storage_service()
    artifact = get_analysis_artifact(dataset)
    if not artifact:
        return None

    local_path = storage.get_local_path(artifact.storage_key)
    if not local_path.is_file():
        return None

    return local_path


def _load_dataframe(
    parquet_path: Path,
    columns: Optional[List[str]] = None,
) -> Tuple[pd.DataFrame, bool, Optional[int]]:
    """
    Loads a Parquet file into a Pandas DataFrame with sampling if needed.
    Returns: (df, is_sampled, sample_size)
    """
    # Read metadata first to check row count without loading data
    pf = pq.ParquetFile(str(parquet_path))
    total_rows = pf.metadata.num_rows

    is_sampled = False
    sample_size = None

    if total_rows > settings.PROFILING_MAX_ROWS:
        # Read all then sample (Parquet doesn't support random row-level sampling directly)
        df = pd.read_parquet(str(parquet_path), columns=columns)
        df = df.sample(n=settings.PROFILING_SAMPLE_SIZE, random_state=42)
        is_sampled = True
        sample_size = settings.PROFILING_SAMPLE_SIZE
        logger.info(
            "Profiling: sampled %d rows from %d total for dataset at %s",
            sample_size, total_rows, parquet_path,
        )
    else:
        df = pd.read_parquet(str(parquet_path), columns=columns)

    return df, is_sampled, sample_size


def _classify_column_type(series: pd.Series) -> str:
    """
    Classifies a Pandas series into a profiling type category.
    Returns: 'numeric', 'categorical', 'datetime', 'boolean', 'mixed', or 'unknown'.
    """
    dtype = series.dtype

    if pd.api.types.is_bool_dtype(dtype):
        return "boolean"
    if pd.api.types.is_numeric_dtype(dtype):
        return "numeric"
    if pd.api.types.is_datetime64_any_dtype(dtype):
        return "datetime"

    # For object/string columns, try to detect the dominant type
    if dtype == object or pd.api.types.is_string_dtype(dtype):
        non_null = series.dropna()
        if len(non_null) == 0:
            return "unknown"

        # Check if it could be boolean
        unique_vals = set(non_null.astype(str).str.lower().unique())
        if unique_vals <= {"true", "false", "1", "0", "yes", "no"}:
            return "boolean"

        # Try numeric conversion
        numeric_converted = pd.to_numeric(non_null, errors="coerce")
        numeric_ratio = numeric_converted.notna().sum() / len(non_null) if len(non_null) > 0 else 0
        if numeric_ratio > 0.8:
            return "numeric"

        # Try datetime conversion (on a sample to avoid slowness)
        sample = non_null.head(100)
        try:
            dt_converted = pd.to_datetime(sample, errors="coerce")
            dt_ratio = dt_converted.notna().sum() / len(sample) if len(sample) > 0 else 0
            if dt_ratio > 0.8:
                return "datetime"
        except Exception:
            pass

        return "categorical"

    return "unknown"


def _profile_numeric_column(series: pd.Series) -> Dict[str, Any]:
    """Calculates numeric column statistics with safety for edge cases."""
    result: Dict[str, Any] = {}

    # Convert to numeric, coercing errors
    numeric_series = pd.to_numeric(series, errors="coerce")
    valid = numeric_series.dropna()

    if len(valid) == 0:
        result["warnings"] = ["All values are null or non-numeric after conversion"]
        return result

    # Replace inf with NaN for calculations
    valid = valid.replace([np.inf, -np.inf], np.nan).dropna()
    if len(valid) == 0:
        result["warnings"] = ["All non-null values are infinite"]
        return result

    result["mean"] = _safe_float(valid.mean())
    result["median"] = _safe_float(valid.median())
    result["std"] = _safe_float(valid.std())
    result["variance"] = _safe_float(valid.var())
    result["min_value"] = _safe_float(valid.min())
    result["max_value"] = _safe_float(valid.max())

    min_v = valid.min()
    max_v = valid.max()
    if min_v is not None and max_v is not None:
        result["range_value"] = _safe_float(max_v - min_v)

    # Quartiles
    try:
        q1 = float(valid.quantile(0.25))
        q3 = float(valid.quantile(0.75))
        result["q1"] = _safe_float(q1)
        result["q3"] = _safe_float(q3)
        result["iqr"] = _safe_float(q3 - q1)
    except Exception:
        result["q1"] = None
        result["q3"] = None
        result["iqr"] = None

    # Percentiles
    try:
        percentiles = {}
        for p in [5, 10, 25, 50, 75, 90, 95]:
            percentiles[f"p{p}"] = _safe_float(valid.quantile(p / 100.0))
        result["percentiles"] = percentiles
    except Exception:
        result["percentiles"] = None

    # Zeros
    zero_count = int((valid == 0).sum())
    result["zero_count"] = zero_count
    result["zero_percentage"] = _safe_float(zero_count / len(valid) * 100) if len(valid) > 0 else 0.0

    # Outliers (IQR method: below Q1 - 1.5*IQR or above Q3 + 1.5*IQR)
    q1_val = result.get("q1")
    q3_val = result.get("q3")
    iqr_val = result.get("iqr")
    if q1_val is not None and q3_val is not None and iqr_val is not None and iqr_val > 0:
        lower_bound = q1_val - 1.5 * iqr_val
        upper_bound = q3_val + 1.5 * iqr_val
        outlier_mask = (valid < lower_bound) | (valid > upper_bound)
        result["outlier_count"] = int(outlier_mask.sum())
        result["outlier_method"] = "IQR (1.5x)"
    else:
        result["outlier_count"] = None
        result["outlier_method"] = None

    return result


def _profile_categorical_column(series: pd.Series) -> Dict[str, Any]:
    """Calculates categorical / text column statistics."""
    result: Dict[str, Any] = {}
    max_categories = settings.PROFILING_MAX_CATEGORIES

    # Convert to string for analysis
    str_series = series.dropna().astype(str)

    if len(str_series) == 0:
        return result

    # Top values (bounded)
    value_counts = str_series.value_counts()
    top_n = min(len(value_counts), max_categories)
    top_values = []
    for val, count in value_counts.head(top_n).items():
        top_values.append({
            "value": str(val)[:200],  # Truncate very long values
            "count": int(count),
            "percentage": _safe_float(count / len(str_series) * 100),
        })
    result["top_values"] = top_values

    # Empty strings and whitespace
    result["empty_string_count"] = int((str_series == "").sum())
    result["whitespace_only_count"] = int((str_series.str.strip() == "").sum())

    # Text length statistics
    lengths = str_series.str.len()
    result["min_length"] = _safe_int(lengths.min())
    result["max_length"] = _safe_int(lengths.max())
    result["mean_length"] = _safe_float(lengths.mean())

    # High cardinality indicator
    distinct_count = len(value_counts)
    total_count = len(str_series)
    result["is_high_cardinality"] = distinct_count > max_categories or (
        total_count > 100 and distinct_count / total_count > 0.5
    )

    return result


def _profile_datetime_column(series: pd.Series) -> Dict[str, Any]:
    """Calculates datetime column statistics."""
    result: Dict[str, Any] = {}

    # Attempt datetime conversion
    if not pd.api.types.is_datetime64_any_dtype(series):
        dt_series = pd.to_datetime(series, errors="coerce")
    else:
        dt_series = series

    valid = dt_series.dropna()
    if len(valid) == 0:
        return result

    min_dt = valid.min()
    max_dt = valid.max()

    result["min_datetime"] = str(min_dt) if pd.notna(min_dt) else None
    result["max_datetime"] = str(max_dt) if pd.notna(max_dt) else None

    if pd.notna(min_dt) and pd.notna(max_dt):
        delta = max_dt - min_dt
        result["datetime_range"] = str(delta)

    return result


def _profile_boolean_column(series: pd.Series) -> Dict[str, Any]:
    """Calculates boolean column statistics."""
    result: Dict[str, Any] = {}

    # Handle string booleans
    if is_text(series):
        mapped = series.dropna().astype(str).str.lower().map({
            "true": True, "false": False,
            "1": True, "0": False,
            "yes": True, "no": False,
        })
    else:
        mapped = series.dropna()

    if len(mapped) == 0:
        return result

    result["true_count"] = int(mapped.sum()) if mapped.dtype == bool else int((mapped == True).sum())
    result["false_count"] = int((~mapped).sum()) if mapped.dtype == bool else int((mapped == False).sum())

    return result


def run_profiling(
    dataset: Dataset,
    columns: Optional[List[str]] = None,
    storage: Optional[BaseStorageService] = None,
) -> Dict[str, Any]:
    """
    Main profiling entry point. Reads the Silver Parquet artifact,
    calculates dataset-level and column-level metrics, and returns
    a structured result dictionary.

    This function does NOT persist results — the caller (API layer) handles that.

    Raises ValueError if the dataset cannot be profiled.
    """
    start_time = time.time()
    warnings_list: List[str] = []

    # Locate Silver Parquet file
    parquet_path = _get_silver_parquet_path(dataset, storage)
    if parquet_path is None:
        raise ValueError(
            f"No Silver Parquet artifact found for dataset {dataset.id}. "
            f"Dataset status: {dataset.status}. Profiling requires a successfully processed dataset."
        )

    # Load DataFrame
    df, is_sampled, sample_size = _load_dataframe(parquet_path, columns)

    if is_sampled:
        warnings_list.append(
            f"Results are based on a random sample of {sample_size} rows "
            f"from {dataset.row_count} total rows. Statistics are approximate."
        )

    row_count = len(df)
    column_count = len(df.columns)

    if row_count == 0:
        return {
            "row_count": dataset.row_count or 0,
            "column_count": column_count,
            "total_missing_cells": 0,
            "missing_percentage": 0.0,
            "duplicate_row_count": 0,
            "estimated_memory_bytes": 0,
            "type_distribution": {},
            "columns": [],
            "is_sampled": False,
            "sample_size": None,
            "warnings": ["Dataset is empty (0 rows)."],
        }

    # Dataset-level metrics
    total_missing = int(df.isnull().sum().sum())
    total_cells = row_count * column_count
    missing_pct = _safe_float(total_missing / total_cells * 100) if total_cells > 0 else 0.0

    # Duplicate row count — may be expensive, use hash-based approach for large frames
    try:
        if row_count <= 500_000:
            dup_count = int(df.duplicated().sum())
        else:
            # For very large frames, use a sample-based estimate
            dup_sample = df.sample(min(100_000, row_count), random_state=42)
            dup_ratio = dup_sample.duplicated().sum() / len(dup_sample)
            dup_count = int(dup_ratio * row_count)
            warnings_list.append(
                f"Duplicate row count is estimated from a sample of {min(100_000, row_count)} rows."
            )
    except Exception as e:
        dup_count = 0
        warnings_list.append(f"Could not compute duplicate row count: {str(e)[:200]}")

    memory_bytes = _safe_int(df.memory_usage(deep=True).sum())

    # Type distribution
    type_dist: Dict[str, int] = {}
    column_profiles: List[Dict[str, Any]] = []

    for col_name in df.columns:
        col_series = df[col_name]
        col_type = _classify_column_type(col_series)
        type_dist[col_type] = type_dist.get(col_type, 0) + 1

        # Base column metrics
        total_count = len(col_series)
        null_count = int(col_series.isnull().sum())
        non_null_count = total_count - null_count
        null_pct = _safe_float(null_count / total_count * 100) if total_count > 0 else 0.0

        try:
            distinct_count = int(col_series.nunique(dropna=True))
        except Exception:
            distinct_count = 0

        # Find original name from dataset schema_metadata
        original_name = col_name
        if dataset.schema_metadata:
            for sm in dataset.schema_metadata:
                if sm.get("name") == col_name:
                    original_name = sm.get("original_name", col_name)
                    break

        col_profile: Dict[str, Any] = {
            "name": col_name,
            "original_name": original_name,
            "inferred_type": col_type,
            "total_count": total_count,
            "non_null_count": non_null_count,
            "null_count": null_count,
            "null_percentage": null_pct,
            "distinct_count": distinct_count,
        }

        # Type-specific profiling
        col_warnings: List[str] = []
        try:
            if col_type == "numeric":
                col_profile.update(_profile_numeric_column(col_series))
            elif col_type == "categorical":
                col_profile.update(_profile_categorical_column(col_series))
            elif col_type == "datetime":
                col_profile.update(_profile_datetime_column(col_series))
            elif col_type == "boolean":
                col_profile.update(_profile_boolean_column(col_series))
            elif col_type == "mixed":
                col_warnings.append("Column contains mixed types. Statistics may be unreliable.")
                # Try numeric first, fall back to categorical
                col_profile.update(_profile_categorical_column(col_series))
            elif col_type == "unknown":
                if null_count == total_count:
                    col_warnings.append("Column is entirely null. No statistics available.")
                else:
                    col_warnings.append("Could not determine column type.")
        except Exception as e:
            col_warnings.append(f"Error profiling column: {str(e)[:200]}")

        if col_warnings:
            col_profile["warnings"] = col_warnings

        column_profiles.append(col_profile)

    duration = round(time.time() - start_time, 3)

    return {
        "row_count": dataset.row_count or row_count,
        "column_count": column_count,
        "total_missing_cells": total_missing,
        "missing_percentage": missing_pct,
        "duplicate_row_count": dup_count,
        "estimated_memory_bytes": memory_bytes,
        "type_distribution": type_dist,
        "columns": column_profiles,
        "is_sampled": is_sampled,
        "sample_size": sample_size,
        "duration_seconds": duration,
        "warnings": warnings_list,
    }


# Alias for backward/forward compatibility
profile_dataset = run_profiling
