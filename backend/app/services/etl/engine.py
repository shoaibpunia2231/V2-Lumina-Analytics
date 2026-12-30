"""
Phase 5: Full Pipeline Execution Engine.

Executes validated transformation pipelines over full datasets.
Guarantees:
- Never mutates the original Bronze source
- Records step-level execution metrics and progress
- Atomic publication via temporary files (no partial artifacts visible)
- Medallion Lakehouse Silver / Gold registration with provenance lineage
- Safe cleanup of temporary artifacts on failure
"""
import os
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import pyarrow as pa
import pyarrow.parquet as pq
import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import public_error
from app.core.logging import logger
from app.db.models.dataset import Dataset, DatasetFormat, DatasetStatus
from app.db.models.etl import EtlPipeline, EtlPipelineRun, PipelineRunStatus
from app.db.models.lakehouse import LakehouseArtifact, LakehouseLayer
from app.services.profiling_service import _classify_column_type, _get_silver_parquet_path
from app.services.storage import LocalStorageService
from app.services.storage.base import BaseStorageService
from app.services.lakehouse.gold import register_gold_artifact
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


def _infer_arrow_schema_metadata(table: pa.Table) -> List[Dict[str, Any]]:
    """Generates standard column metadata from a PyArrow Table."""
    schema_metadata = []
    for field in table.schema:
        schema_metadata.append({
            "name": field.name,
            "type": str(field.type),
            "nullable": field.nullable,
        })
    return schema_metadata


def execute_etl_run(
    db: Session,
    run_id: uuid.UUID,
    storage: Optional[BaseStorageService] = None,
) -> EtlPipelineRun:
    """
    Executes an ETL pipeline run from queued/running state to completion or failure.
    """
    storage = storage or LocalStorageService(settings.storage_root_path)
    run = db.query(EtlPipelineRun).filter(EtlPipelineRun.id == run_id).first()
    if not run:
        raise ValueError(f"Pipeline run {run_id} not found.")

    pipeline = db.query(EtlPipeline).filter(EtlPipeline.id == run.pipeline_id).first()
    if not pipeline:
        raise ValueError(f"Pipeline {run.pipeline_id} not found.")

    source_dataset = db.query(Dataset).filter(Dataset.id == pipeline.source_dataset_id).first()
    if not source_dataset:
        raise ValueError(f"Source dataset {pipeline.source_dataset_id} not found.")

    # Mark run as running
    run.status = PipelineRunStatus.RUNNING
    run.started_at = datetime.now(timezone.utc)
    db.commit()

    start_time = time.time()
    step_results: List[Dict[str, Any]] = []
    temp_output_path: Optional[str] = None

    try:
        # 1. Load source Silver Parquet
        parquet_path = _get_silver_parquet_path(source_dataset, storage)
        if not parquet_path or not os.path.exists(parquet_path):
            raise ValueError(f"Source Silver Parquet file not found for dataset {source_dataset.id}.")

        # Read PyArrow table into pandas
        source_table = pq.read_table(parquet_path)
        df = source_table.to_pandas()
        total_rows_in = len(df)
        run.total_rows_in = total_rows_in

        # 2. Find parent artifact for lineage
        parent_artifact = (
            db.query(LakehouseArtifact)
            .filter(
                LakehouseArtifact.dataset_id == source_dataset.id,
                LakehouseArtifact.layer == LakehouseLayer.SILVER,
            )
            .order_by(LakehouseArtifact.created_at.desc())
            .first()
        )

        steps = run.steps_snapshot or pipeline.steps or []

        # 3. Execute Steps Sequentially
        for idx, step in enumerate(steps):
            # Check cancellation
            db.refresh(run)
            if run.is_cancelled:
                run.status = PipelineRunStatus.CANCELLED
                run.error_message = "Execution cancelled by user."
                run.completed_at = datetime.now(timezone.utc)
                run.duration_seconds = round(time.time() - start_time, 3)
                db.commit()
                return run

            s_type = step.get("type", "").strip()
            params = step.get("parameters", {})
            step_start = time.time()
            rows_before = len(df)

            try:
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
                    df = apply_cast_types(df, casts=params.get("casts", {}), on_error=params.get("on_error", "fail"))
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
                    if right_ds.workspace_id != pipeline.workspace_id:
                        raise ValueError("Cross-workspace joins are strictly prohibited.")
                    right_parquet = _get_silver_parquet_path(right_ds, storage)
                    if not right_parquet or not os.path.exists(right_parquet):
                        raise ValueError(f"Right Silver Parquet file not found for dataset {right_id}.")
                    right_table = pq.read_table(right_parquet)
                    right_df = right_table.to_pandas()
                    df = apply_join_datasets(
                        df,
                        right_df,
                        join_type=params.get("join_type", "inner"),
                        left_on=params.get("left_on", []),
                        right_on=params.get("right_on", []),
                        suffixes=tuple(params.get("suffixes", ("_left", "_right"))),
                        max_expansion_ratio=settings.ETL_MAX_JOIN_EXPANSION_RATIO,
                    )
                else:
                    raise ValueError(f"Unsupported step type: '{s_type}'.")

                step_duration_ms = int((time.time() - step_start) * 1000)
                step_results.append({
                    "step_index": idx,
                    "step_type": s_type,
                    "status": "completed",
                    "rows_in": rows_before,
                    "rows_out": len(df),
                    "duration_ms": step_duration_ms,
                })

            except Exception as step_err:
                step_duration_ms = int((time.time() - step_start) * 1000)
                step_results.append({
                    "step_index": idx,
                    "step_type": s_type,
                    "status": "failed",
                    "rows_in": rows_before,
                    "rows_out": 0,
                    "duration_ms": step_duration_ms,
                    "error": str(step_err),
                })
                raise ValueError(f"Step {idx} ({s_type}) failed: {str(step_err)}")

        total_rows_out = len(df)
        run.total_rows_out = total_rows_out
        run.step_results = step_results

        # 4. Convert to PyArrow Table
        output_table = pa.Table.from_pandas(df, preserve_index=False)
        schema_metadata = _infer_arrow_schema_metadata(output_table)

        # 5. Persist output Parquet atomically
        target_layer = pipeline.destination_layer.lower().strip()
        layer_enum = LakehouseLayer.GOLD if target_layer == "gold" else LakehouseLayer.SILVER

        # Write to temporary file first
        with tempfile.NamedTemporaryFile(delete=False, suffix=".parquet") as tmp:
            temp_output_path = tmp.name
            pq.write_table(output_table, tmp.name, compression="snappy")

        file_size_bytes = os.path.getsize(temp_output_path)

        # Generate unique storage key
        artifact_id = uuid.uuid4()
        storage_rel_key = f"{pipeline.workspace_id}/lakehouse/{layer_enum}/{pipeline.id}_{artifact_id}.parquet"
        dest_abs_path = storage.get_local_path(storage_rel_key)
        dest_abs_path.parent.mkdir(parents=True, exist_ok=True)

        # Atomic replacement / move
        import shutil
        shutil.move(temp_output_path, str(dest_abs_path))
        temp_output_path = None

        # 6. Create Destination Dataset or register artifact
        output_dataset_name = pipeline.output_dataset_name or f"{pipeline.name} Output"
        output_ds = Dataset(
            workspace_id=pipeline.workspace_id,
            created_by_id=pipeline.created_by_id,
            original_filename=f"{output_dataset_name}.parquet",
            display_name=output_dataset_name,
            file_format=DatasetFormat.PARQUET,
            mime_type="application/vnd.apache.parquet",
            storage_key=storage_rel_key,
            file_size_bytes=file_size_bytes,
            checksum_sha256=storage.get_checksum(storage_rel_key),
            status=DatasetStatus.READY,
            row_count=total_rows_out,
            column_count=len(df.columns),
            schema_metadata=schema_metadata,
            active_version=1,
        )
        db.add(output_ds)
        db.flush()  # generates output_ds.id

        # 7. Register Lakehouse Artifact with parent lineage
        artifact = LakehouseArtifact(
            id=artifact_id,
            dataset_id=output_ds.id,
            workspace_id=pipeline.workspace_id,
            layer=layer_enum,
            storage_key=storage_rel_key,
            format="parquet",
            file_size_bytes=file_size_bytes,
            row_count=total_rows_out,
            column_count=len(df.columns),
            schema_metadata=schema_metadata,
            transformation_summary={
                "pipeline_id": str(pipeline.id),
                "pipeline_version": pipeline.version,
                "steps_count": len(steps),
                "source_dataset_id": str(source_dataset.id),
                "source_dataset_version": source_dataset.active_version,
            },
            lineage_parent_artifact_id=parent_artifact.id if parent_artifact else None,
        )
        db.add(artifact)

        # 8. Mark Run Completed
        run.status = PipelineRunStatus.COMPLETED
        run.output_dataset_id = output_ds.id
        run.output_artifact_id = artifact.id
        run.output_layer = layer_enum
        run.completed_at = datetime.now(timezone.utc)
        run.duration_seconds = round(time.time() - start_time, 3)
        run.error_message = None
        db.commit()
        db.refresh(run)

        logger.info(
            f"ETL pipeline '{pipeline.name}' (Run {run.id}) completed successfully: "
            f"{total_rows_in} -> {total_rows_out} rows in {run.duration_seconds}s."
        )
        try:
            from app.db.models.notification import NotificationSeverity, NotificationType
            from app.services.notification_service import NotificationService

            NotificationService.notify_workspace(
                db=db,
                workspace_id=pipeline.workspace_id,
                notification_type=NotificationType.ETL_COMPLETED,
                title=f"ETL Pipeline Completed: {pipeline.name}",
                message=f"Processed {total_rows_in} -> {total_rows_out} rows in {run.duration_seconds}s.",
                severity=NotificationSeverity.SUCCESS,
                link_url="/dashboard/etl",
                metadata={"pipeline_id": str(pipeline.id), "run_id": str(run.id)},
            )
        except Exception:
            pass
        return run

    except Exception as e:
        # Clean up temp file
        if temp_output_path and os.path.exists(temp_output_path):
            try:
                os.remove(temp_output_path)
            except Exception:
                pass

        run.status = PipelineRunStatus.FAILED
        run.error_message = public_error(e)
        run.step_results = step_results
        run.completed_at = datetime.now(timezone.utc)
        run.duration_seconds = round(time.time() - start_time, 3)
        db.commit()
        db.refresh(run)

        logger.error(f"ETL pipeline '{pipeline.name}' (Run {run.id}) failed: {str(e)}")
        try:
            from app.db.models.notification import NotificationSeverity, NotificationType
            from app.services.notification_service import NotificationService

            NotificationService.notify_workspace(
                db=db,
                workspace_id=pipeline.workspace_id,
                notification_type=NotificationType.ETL_FAILED,
                title=f"ETL Pipeline Failed: {pipeline.name}",
                message=f"Run failed during execution: {type(e).__name__}.",
                severity=NotificationSeverity.ERROR,
                link_url="/dashboard/etl",
                send_email=True,
                email_template="job_failed",
                email_context={"job_type": "ETL Pipeline", "title": pipeline.name, "message": f"Execution failed ({type(e).__name__})."},
                metadata={"pipeline_id": str(pipeline.id), "run_id": str(run.id)},
            )
        except Exception:
            pass
        return run
