"""
Phase 5: Bounded Pipeline Preview Engine.

Executes transformation steps against a bounded in-memory sample of the dataset.
Guarantees:
- Never persists artifacts or mutates database state
- Nan/Inf/Date sanitization for JSON transport
- Enforces sample bounds (default 100, max 500)
"""
import math
import time
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models.dataset import Dataset, DatasetStatus
from app.schemas.etl import PipelinePreviewResponse
from app.services.profiling_service import _get_silver_parquet_path, _load_dataframe
from app.services.storage.base import BaseStorageService
from app.services.etl.operations import (
    apply_select_columns,
    apply_rename_columns,
    apply_drop_columns,
    apply_reorder_columns,
    apply_derived_column,
    apply_handle_missing,
    apply_cast_types,
    apply_deduplicate,
    apply_normalize_strings,
    apply_transform_numeric,
    apply_filter_rows,
    apply_sort_rows,
    apply_aggregate,
    apply_join_datasets,
)


def _sanitize_for_preview(val: Any) -> Any:
    """Converts numpy / pandas NaNs, Infs, and timestamps into JSON-serializable primitives."""
    if val is None:
        return None
    if isinstance(val, float):
        if math.isnan(val) or math.isinf(val):
            return None
        return round(val, 6)
    if isinstance(val, (np.floating, np.float32, np.float64)):
        f = float(val)
        return None if math.isnan(f) or math.isinf(f) else round(f, 6)
    if isinstance(val, (np.integer, np.int64, np.int32)):
        return int(val)
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    if isinstance(val, (pd.Timestamp, np.datetime64)):
        return str(val)
    if pd.isna(val):
        return None
    return val


def execute_pipeline_preview(
    db: Session,
    dataset: Dataset,
    steps: List[Dict[str, Any]],
    sample_size: int = 100,
    storage: Optional[BaseStorageService] = None,
) -> PipelinePreviewResponse:
    """
    Executes transformation steps sequentially over a sampled slice of the Silver dataset.
    """
    start_time = time.time()
    bounded_sample = max(1, min(sample_size, 500))

    parquet_path = _get_silver_parquet_path(dataset, storage)
    if not parquet_path:
        raise ValueError(f"No Silver Parquet artifact found for source dataset {dataset.id}.")

    # Load bounded sample
    df, _, _ = _load_dataframe(parquet_path)
    if len(df) > bounded_sample:
        df = df.head(bounded_sample).copy()

    steps_applied = 0

    for idx, step in enumerate(steps):
        s_type = step.get("type", "").strip()
        params = step.get("parameters", {})

        if s_type == "select_columns":
            df = apply_select_columns(df, params.get("columns", []))
        elif s_type == "rename_columns":
            df = apply_rename_columns(df, params.get("mapping", {}))
        elif s_type == "drop_columns":
            df = apply_drop_columns(df, params.get("columns", []))
        elif s_type == "reorder_columns":
            df = apply_reorder_columns(df, params.get("columns", []))
        elif s_type == "derived_column":
            df = apply_derived_column(df, params.get("new_column"), params.get("expression"))
        elif s_type == "handle_missing":
            df = apply_handle_missing(
                df,
                strategy=params.get("strategy"),
                columns=params.get("columns"),
                fill_value=params.get("fill_value"),
                drop_criteria=params.get("drop_criteria", "any"),
            )
        elif s_type == "cast_types":
            df = apply_cast_types(df, casts=params.get("casts", {}), on_error=params.get("on_error", "coerce"))
        elif s_type == "deduplicate":
            df, _ = apply_deduplicate(df, subset=params.get("subset"), keep=params.get("keep", "first"))
        elif s_type == "normalize_strings":
            df = apply_normalize_strings(
                df,
                columns=params.get("columns", []),
                trim=params.get("trim", True),
                case=params.get("case"),
                replace=params.get("replace"),
                empty_to_null=params.get("empty_to_null", True),
            )
        elif s_type == "transform_numeric":
            df = apply_transform_numeric(
                df,
                column=params.get("column"),
                operation=params.get("operation"),
                decimals=params.get("decimals", 2),
                clip_min=params.get("clip_min"),
                clip_max=params.get("clip_max"),
                bins=params.get("bins"),
                bin_labels=params.get("bin_labels"),
            )
        elif s_type == "filter_rows":
            df = apply_filter_rows(df, conditions=params.get("conditions", []), logic=params.get("logic", "and"))
        elif s_type == "sort_rows":
            df = apply_sort_rows(df, sorts=params.get("sorts", []))
        elif s_type == "aggregate":
            df = apply_aggregate(
                df,
                group_by=params.get("group_by", []),
                aggregations=params.get("aggregations", []),
                max_cardinality=settings.ETL_MAX_GROUPING_CARDINALITY,
            )
        elif s_type == "join_datasets":
            right_id = params.get("right_dataset_id")
            right_ds = db.query(Dataset).filter(Dataset.id == right_id, Dataset.is_deleted == False).first()
            if not right_ds:
                raise ValueError(f"Right dataset {right_id} not found.")
            right_parquet = _get_silver_parquet_path(right_ds, storage)
            if not right_parquet:
                raise ValueError(f"No Silver Parquet found for right dataset {right_id}.")
            right_df, _, _ = _load_dataframe(right_parquet)
            if len(right_df) > bounded_sample:
                right_df = right_df.head(bounded_sample).copy()
            df = apply_join_datasets(
                df,
                right_df,
                join_type=params.get("join_type", "inner"),
                left_on=params.get("left_on", []),
                right_on=params.get("right_on", []),
                suffixes=tuple(params.get("suffixes", ("_left", "_right"))),
                max_expansion_ratio=settings.ETL_MAX_JOIN_EXPANSION_RATIO,
            )

        steps_applied += 1

    # Format output preview rows
    columns_list = list(df.columns)
    preview_slice = df.head(bounded_sample)
    raw_records = preview_slice.to_dict(orient="records")

    sanitized_records = [
        {col: _sanitize_for_preview(row.get(col)) for col in columns_list}
        for row in raw_records
    ]

    duration = round(time.time() - start_time, 3)

    return PipelinePreviewResponse(
        preview_rows=sanitized_records,
        column_names=columns_list,
        row_count=len(sanitized_records),
        is_sampled=True,
        sample_size=len(sanitized_records),
        steps_applied_count=steps_applied,
        duration_seconds=duration,
    )
