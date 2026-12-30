"""
Phase 5: Background ETL Job Executor and Lifecycle Manager.

Manages pipeline run scheduling, async execution, cancellation, and retry.
Compatible with background workers (Celery/RQ) while supporting FastAPI
in-process background thread workers without blocking request handlers.
"""
import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy.orm import Session

from app.db.models.etl import EtlPipeline, EtlPipelineRun, PipelineRunStatus
from app.db.session import SessionLocal
from app.services.etl.engine import execute_etl_run


def launch_etl_run_async(run_id: uuid.UUID, db: Optional[Session] = None, bind: Any = None) -> None:
    """
    Worker function executed in background thread or task.
    Uses provided session or creates a dedicated session from SessionLocal.
    """
    close_db = False
    if db is None:
        db = Session(bind=bind, expire_on_commit=False, join_transaction_mode="create_savepoint") if bind is not None else SessionLocal()
        close_db = True
    try:
        execute_etl_run(db, run_id)
    except Exception:
        # Errors are captured and recorded inside execute_etl_run
        pass
    finally:
        if close_db:
            db.close()


def cancel_etl_run(db: Session, run: EtlPipelineRun) -> EtlPipelineRun:
    """
    Marks a running or queued run as cancelled.
    """
    if run.status in (PipelineRunStatus.COMPLETED, PipelineRunStatus.FAILED):
        raise ValueError(f"Cannot cancel a run that is already '{run.status}'.")

    run.is_cancelled = True
    if run.status == PipelineRunStatus.QUEUED:
        run.status = PipelineRunStatus.CANCELLED
        run.error_message = "Execution cancelled before starting."
        run.completed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(run)
    return run


def retry_etl_run(db: Session, old_run: EtlPipelineRun, user_id: uuid.UUID) -> EtlPipelineRun:
    """
    Spawns a new pipeline run retrying a failed or cancelled run with the same configuration.
    """
    if old_run.status not in (PipelineRunStatus.FAILED, PipelineRunStatus.CANCELLED):
        raise ValueError(f"Only failed or cancelled runs can be retried. Current status: '{old_run.status}'.")

    new_run = EtlPipelineRun(
        pipeline_id=old_run.pipeline_id,
        workspace_id=old_run.workspace_id,
        created_by_id=user_id,
        status=PipelineRunStatus.QUEUED,
        pipeline_version=old_run.pipeline_version,
        source_dataset_version=old_run.source_dataset_version,
        steps_snapshot=old_run.steps_snapshot,
        step_results=[],
    )
    db.add(new_run)
    db.commit()
    db.refresh(new_run)
    return new_run
