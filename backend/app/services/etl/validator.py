"""
Phase 5: Pipeline Validator & Schema Simulator.

Validates pipeline steps against source dataset schema and operational limits.
Simulates schema transitions step-by-step so schema mismatches and missing columns
are caught before any production execution begins.
"""
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models.dataset import Dataset, DatasetStatus
from app.schemas.etl import PipelineStep, PipelineValidationResponse, ValidationErrorItem
from app.services.etl.evaluator import SafeExpressionEvaluator, ExpressionSecurityError


def validate_pipeline_definition(
    db: Session,
    workspace_id: uuid.UUID,
    source_dataset: Dataset,
    steps: List[Dict[str, Any]],
) -> PipelineValidationResponse:
    """
    Validates pipeline steps against source dataset schema, simulating
    transformations through each step to determine output columns and types.
    """
    errors: List[ValidationErrorItem] = []
    warnings: List[ValidationErrorItem] = []

    # 1. Operational safeguards
    if len(steps) > settings.ETL_MAX_STEPS:
        errors.append(ValidationErrorItem(
            severity="error",
            message=f"Pipeline exceeds maximum step limit of {settings.ETL_MAX_STEPS} (has {len(steps)} steps).",
        ))

    # 2. Source Dataset Verification
    if source_dataset.status != DatasetStatus.READY:
        errors.append(ValidationErrorItem(
            severity="error",
            message=f"Source dataset '{source_dataset.display_name}' is not in READY state (status: '{source_dataset.status}').",
        ))

    if source_dataset.workspace_id != workspace_id:
        errors.append(ValidationErrorItem(
            severity="error",
            message="Source dataset does not belong to the current workspace.",
        ))

    # Initial schema columns from source dataset
    initial_schema = source_dataset.schema_metadata or []
    current_columns: Set[str] = set()
    column_type_map: Dict[str, str] = {}

    for col_info in initial_schema:
        name = col_info.get("name")
        c_type = col_info.get("type", "string")
        if name:
            current_columns.add(name)
            column_type_map[name] = c_type

    # 3. Step-by-Step Simulation
    for idx, step in enumerate(steps):
        s_type = step.get("type", "").strip()
        params = step.get("parameters", {})

        if not s_type:
            errors.append(ValidationErrorItem(
                step_index=idx,
                severity="error",
                message="Step definition is missing 'type'.",
            ))
            continue

        # Column operations
        if s_type == "select_columns":
            cols = params.get("columns", [])
            if not cols:
                errors.append(ValidationErrorItem(
                    step_index=idx, step_type=s_type, severity="error",
                    message="select_columns requires non-empty 'columns' parameter.",
                ))
            else:
                for c in cols:
                    if c not in current_columns:
                        errors.append(ValidationErrorItem(
                            step_index=idx, step_type=s_type, column=c, severity="error",
                            message=f"Column '{c}' does not exist at this step.",
                        ))
                current_columns = set(cols)

        elif s_type == "rename_columns":
            mapping = params.get("mapping", {})
            if not mapping:
                warnings.append(ValidationErrorItem(
                    step_index=idx, step_type=s_type, severity="warning",
                    message="rename_columns has empty 'mapping'.",
                ))
            else:
                for old_c, new_c in mapping.items():
                    if old_c not in current_columns:
                        errors.append(ValidationErrorItem(
                            step_index=idx, step_type=s_type, column=old_c, severity="error",
                            message=f"Column '{old_c}' to rename does not exist.",
                        ))
                    else:
                        current_columns.remove(old_c)
                        c_type = column_type_map.pop(old_c, "string")
                        current_columns.add(new_c)
                        column_type_map[new_c] = c_type

        elif s_type == "drop_columns":
            cols = params.get("columns", [])
            if not cols:
                warnings.append(ValidationErrorItem(
                    step_index=idx, step_type=s_type, severity="warning",
                    message="drop_columns has empty 'columns' list.",
                ))
            else:
                for c in cols:
                    if c not in current_columns:
                        errors.append(ValidationErrorItem(
                            step_index=idx, step_type=s_type, column=c, severity="error",
                            message=f"Column '{c}' to drop does not exist.",
                        ))
                    else:
                        current_columns.remove(c)
                        column_type_map.pop(c, None)
                if not current_columns:
                    errors.append(ValidationErrorItem(
                        step_index=idx, step_type=s_type, severity="error",
                        message="Cannot drop all columns in dataset.",
                    ))

        elif s_type == "reorder_columns":
            cols = params.get("columns", [])
            if set(cols) != current_columns:
                errors.append(ValidationErrorItem(
                    step_index=idx, step_type=s_type, severity="error",
                    message="reorder_columns must specify exactly all existing columns.",
                ))

        elif s_type == "derived_column":
            new_col = params.get("new_column")
            expr = params.get("expression")
            if not new_col or not new_col.strip():
                errors.append(ValidationErrorItem(
                    step_index=idx, step_type=s_type, severity="error",
                    message="derived_column requires non-empty 'new_column'.",
                ))
            if not expr or not expr.strip():
                errors.append(ValidationErrorItem(
                    step_index=idx, step_type=s_type, severity="error",
                    message="derived_column requires non-empty 'expression'.",
                ))
            else:
                try:
                    evaluator = SafeExpressionEvaluator(df=None, max_depth=10)
                    ref_cols = evaluator.validate_and_extract_columns(expr)
                    for c in ref_cols:
                        if c not in current_columns:
                            errors.append(ValidationErrorItem(
                                step_index=idx, step_type=s_type, column=c, severity="error",
                                message=f"Expression references non-existent column '{c}'.",
                            ))
                except ExpressionSecurityError as e:
                    errors.append(ValidationErrorItem(
                        step_index=idx, step_type=s_type, severity="error",
                        message=f"Expression security error: {str(e)}",
                    ))
                except Exception as e:
                    errors.append(ValidationErrorItem(
                        step_index=idx, step_type=s_type, severity="error",
                        message=f"Invalid expression syntax: {str(e)}",
                    ))

            if new_col:
                current_columns.add(new_col)
                column_type_map[new_col] = "numeric"

        elif s_type == "handle_missing":
            strat = params.get("strategy")
            cols = params.get("columns")
            if not strat:
                errors.append(ValidationErrorItem(
                    step_index=idx, step_type=s_type, severity="error",
                    message="handle_missing requires 'strategy' parameter.",
                ))
            if cols:
                for c in cols:
                    if c not in current_columns:
                        errors.append(ValidationErrorItem(
                            step_index=idx, step_type=s_type, column=c, severity="error",
                            message=f"Column '{c}' does not exist.",
                        ))

        elif s_type == "cast_types":
            casts = params.get("casts", {})
            if not casts:
                warnings.append(ValidationErrorItem(
                    step_index=idx, step_type=s_type, severity="warning",
                    message="cast_types has empty 'casts' dict.",
                ))
            for c, target_t in casts.items():
                if c not in current_columns:
                    errors.append(ValidationErrorItem(
                        step_index=idx, step_type=s_type, column=c, severity="error",
                        message=f"Column '{c}' to cast does not exist.",
                    ))
                else:
                    column_type_map[c] = target_t.lower()

        elif s_type == "deduplicate":
            subset = params.get("subset")
            if subset:
                for c in subset:
                    if c not in current_columns:
                        errors.append(ValidationErrorItem(
                            step_index=idx, step_type=s_type, column=c, severity="error",
                            message=f"Deduplication key '{c}' does not exist.",
                        ))

        elif s_type == "normalize_strings":
            cols = params.get("columns", [])
            for c in cols:
                if c not in current_columns:
                    errors.append(ValidationErrorItem(
                        step_index=idx, step_type=s_type, column=c, severity="error",
                        message=f"String normalization column '{c}' does not exist.",
                    ))

        elif s_type == "transform_numeric":
            col = params.get("column")
            op = params.get("operation")
            if not col or col not in current_columns:
                errors.append(ValidationErrorItem(
                    step_index=idx, step_type=s_type, column=col, severity="error",
                    message=f"Numeric transform column '{col}' does not exist.",
                ))
            if not op:
                errors.append(ValidationErrorItem(
                    step_index=idx, step_type=s_type, severity="error",
                    message="transform_numeric requires 'operation' parameter.",
                ))
            if op == "bin" and col:
                current_columns.add(f"{col}_binned")
                column_type_map[f"{col}_binned"] = "string"

        elif s_type == "filter_rows":
            conds = params.get("conditions", [])
            for cond in conds:
                col = cond.get("column")
                if not col or col not in current_columns:
                    errors.append(ValidationErrorItem(
                        step_index=idx, step_type=s_type, column=col, severity="error",
                        message=f"Filter column '{col}' does not exist.",
                    ))

        elif s_type == "sort_rows":
            sorts = params.get("sorts", [])
            for s in sorts:
                col = s.get("column")
                if not col or col not in current_columns:
                    errors.append(ValidationErrorItem(
                        step_index=idx, step_type=s_type, column=col, severity="error",
                        message=f"Sort column '{col}' does not exist.",
                    ))

        elif s_type == "aggregate":
            grp = params.get("group_by", [])
            aggs = params.get("aggregations", [])
            if not grp:
                errors.append(ValidationErrorItem(
                    step_index=idx, step_type=s_type, severity="error",
                    message="aggregate requires at least one 'group_by' column.",
                ))
            for c in grp:
                if c not in current_columns:
                    errors.append(ValidationErrorItem(
                        step_index=idx, step_type=s_type, column=c, severity="error",
                        message=f"Aggregation group_by column '{c}' does not exist.",
                    ))
            if not aggs:
                errors.append(ValidationErrorItem(
                    step_index=idx, step_type=s_type, severity="error",
                    message="aggregate requires at least one aggregation spec in 'aggregations'.",
                ))
            new_agg_cols = set(grp)
            for spec in aggs:
                col = spec.get("column")
                fn = spec.get("agg", "count")
                out_name = spec.get("output_name") or f"{col}_{fn}"
                if col not in current_columns:
                    errors.append(ValidationErrorItem(
                        step_index=idx, step_type=s_type, column=col, severity="error",
                        message=f"Aggregated column '{col}' does not exist.",
                    ))
                new_agg_cols.add(out_name)
                column_type_map[out_name] = "numeric" if fn != "count" else "integer"
            current_columns = new_agg_cols

        elif s_type == "join_datasets":
            right_ds_id = params.get("right_dataset_id")
            left_on = params.get("left_on", [])
            right_on = params.get("right_on", [])
            if not right_ds_id:
                errors.append(ValidationErrorItem(
                    step_index=idx, step_type=s_type, severity="error",
                    message="join_datasets requires 'right_dataset_id'.",
                ))
            else:
                try:
                    r_uuid = uuid.UUID(str(right_ds_id))
                    right_ds = db.query(Dataset).filter(Dataset.id == r_uuid, Dataset.is_deleted == False).first()
                    if not right_ds:
                        errors.append(ValidationErrorItem(
                            step_index=idx, step_type=s_type, severity="error",
                            message=f"Right dataset '{right_ds_id}' not found.",
                        ))
                    elif right_ds.workspace_id != workspace_id:
                        errors.append(ValidationErrorItem(
                            step_index=idx, step_type=s_type, severity="error",
                            message="Cross-workspace joins are strictly prohibited.",
                        ))
                    elif right_ds.status != DatasetStatus.READY:
                        errors.append(ValidationErrorItem(
                            step_index=idx, step_type=s_type, severity="error",
                            message=f"Right dataset is not READY (status: '{right_ds.status}').",
                        ))
                    else:
                        r_cols = {c.get("name") for c in (right_ds.schema_metadata or []) if c.get("name")}
                        for rk in right_on:
                            if rk not in r_cols:
                                errors.append(ValidationErrorItem(
                                    step_index=idx, step_type=s_type, column=rk, severity="error",
                                    message=f"Right join key '{rk}' not found in right dataset.",
                                ))
                        # Add right columns with suffix if conflicting
                        for rc in r_cols:
                            if rc in current_columns:
                                current_columns.add(f"{rc}_right")
                            else:
                                current_columns.add(rc)
                except ValueError:
                    errors.append(ValidationErrorItem(
                        step_index=idx, step_type=s_type, severity="error",
                        message=f"Invalid UUID for right_dataset_id: '{right_ds_id}'.",
                    ))

            for lk in left_on:
                if lk not in current_columns:
                    errors.append(ValidationErrorItem(
                        step_index=idx, step_type=s_type, column=lk, severity="error",
                        message=f"Left join key '{lk}' does not exist in left dataset at this step.",
                    ))

        else:
            errors.append(ValidationErrorItem(
                step_index=idx, step_type=s_type, severity="error",
                message=f"Unknown transformation step type: '{s_type}'.",
            ))

    inferred_schema = [
        {"name": c, "type": column_type_map.get(c, "unknown")}
        for c in sorted(current_columns)
    ]

    return PipelineValidationResponse(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        inferred_schema=inferred_schema if len(errors) == 0 else None,
    )
