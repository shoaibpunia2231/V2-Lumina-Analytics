"""
Runs the analytics workflow: order and dependencies of phases, status records, retries,
and the rule that a summary exists only when every phase passed or was explicitly skipped.
"""
import uuid
from datetime import timedelta
from functools import lru_cache
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

import pandas as pd
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import public_error
from app.core.logging import logger
from app.db.base import utc_now
from app.db.models.ai import AIExecutiveSummary
from app.db.models.dataset import Dataset
from app.db.models.workflow import (
    PhaseStatus,
    WorkflowExecution,
    WorkflowPhase,
    WorkflowPhaseExecution,
    WorkflowStatus,
)
from app.db.session import SessionLocal
from app.services.audit_service import log_audit_event
from app.services.forecasting.validator import infer_series_frequency, inspect_dataset_forecasting_schema
from app.services.ml.task_detector import inspect_dataset_ml_schema
from app.services.profiling_service import analysis_source, get_analysis_artifact
from app.services.storage import get_storage_service
from app.services.workflow.phases import (
    PHASE_FUNCTIONS,
    PhaseContext,
    PhaseOutcome,
    SkipPhase,
    clean_frame,
    cleaned_path,
    json_safe,
)
from app.services.workflow.summary import run_report

P = WorkflowPhase


class PhaseSpec(NamedTuple):
    phase: str
    label: str
    needs: Tuple[str, ...]


PHASES: Tuple[PhaseSpec, ...] = (
    PhaseSpec(P.INGESTION, "Data ingestion", ()),
    PhaseSpec(P.VALIDATION, "Data validation", (P.INGESTION,)),
    PhaseSpec(P.CLEANING, "Data cleaning", (P.VALIDATION,)),
    PhaseSpec(P.EDA, "Exploratory analysis", (P.CLEANING,)),
    PhaseSpec(P.STATISTICS, "Statistical analysis", (P.CLEANING,)),
    PhaseSpec(P.ANOMALY_DETECTION, "Anomaly detection", (P.CLEANING,)),
    PhaseSpec(P.FEATURE_ENGINEERING, "Feature engineering", (P.CLEANING,)),
    PhaseSpec(P.MACHINE_LEARNING, "Machine learning", (P.FEATURE_ENGINEERING,)),
    PhaseSpec(P.MODEL_EVALUATION, "Model evaluation", (P.MACHINE_LEARNING,)),
    PhaseSpec(P.FORECASTING, "Forecasting", (P.CLEANING,)),
    PhaseSpec(P.AI_INSIGHTS, "AI insights", (P.EDA, P.STATISTICS, P.ANOMALY_DETECTION, P.MODEL_EVALUATION, P.FORECASTING)),
    PhaseSpec(P.REPORT, "Report generation", (P.AI_INSIGHTS,)),
)
LABELS = {spec.phase: spec.label for spec in PHASES}
DONE = (PhaseStatus.PASSED, PhaseStatus.SKIPPED)
ACTIVE = (WorkflowStatus.QUEUED, WorkflowStatus.RUNNING)
FUNCTIONS = {**PHASE_FUNCTIONS, P.REPORT: run_report}


class WorkflowError(ValueError):
    """The request cannot be carried out in the current state; shown to the user."""


class WorkflowConflict(WorkflowError):
    """Another run is active, or the results are outdated."""


# --- State helpers --------------------------------------------------------------------------

@lru_cache(maxsize=256)
def _file_hash(storage_key: str, path: str, size: int, modified: int) -> str:
    """Size and modification time are part of the cache key, so a changed file is hashed again."""
    return get_storage_service().get_checksum(storage_key)


def dataset_fingerprint(dataset: Dataset) -> Optional[str]:
    """SHA-256 of the data file that the analyses read, or None when there is no such file."""
    artifact = get_analysis_artifact(dataset)
    if artifact is None:
        return None
    path = get_storage_service().get_local_path(artifact.storage_key)
    if not path.is_file():
        return None
    info = path.stat()
    return _file_hash(artifact.storage_key, str(path), info.st_size, info.st_mtime_ns)


def is_current(execution: WorkflowExecution, dataset: Dataset) -> bool:
    """Results count only for the dataset version and data they were calculated from."""
    return (
        not dataset.is_deleted
        and execution.dataset_id == dataset.id
        and execution.dataset_version == dataset.active_version
        and execution.dataset_fingerprint == dataset_fingerprint(dataset)
    )


def dependents(phase: str) -> List[str]:
    """Every phase that directly or indirectly uses the output of `phase`."""
    found = {phase}
    for spec in PHASES:  # PHASES is in dependency order
        if found & set(spec.needs):
            found.add(spec.phase)
    found.discard(phase)
    return [spec.phase for spec in PHASES if spec.phase in found]


def blocking_phases(execution: WorkflowExecution) -> List[Dict[str, Any]]:
    """The phases that keep the summary from being available, and what to do about each."""
    status = {p.phase: p.status for p in execution.phases}
    needs = {spec.phase: spec.needs for spec in PHASES}
    blocked = []
    for p in execution.phases:
        if p.status in DONE:
            continue
        if p.status == PhaseStatus.FAILED:
            message, action = p.error_message or "The phase failed.", "Correct the cause, then retry this phase."
        elif p.status == PhaseStatus.IN_PROGRESS:
            message, action = "This phase is running.", "Wait until it has finished."
        else:
            waiting = [LABELS[n] for n in needs[p.phase] if status.get(n) not in DONE]
            message = f"Waiting for: {', '.join(waiting)}." if waiting else "This phase has not started."
            action = "It starts by itself after the earlier phases pass."
        blocked.append({"phase": p.phase, "label": LABELS[p.phase], "status": p.status, "message": message, "action": action})
    return blocked


def recover_interrupted(db: Session, execution: WorkflowExecution) -> None:
    """A server restart leaves a run marked as active; after a quiet period it is marked as failed."""
    if execution.status not in ACTIVE:
        return
    moments = [execution.created_at, execution.started_at]
    moments += [t for p in execution.phases for t in (p.started_at, p.completed_at)]
    limit = timedelta(minutes=settings.WORKFLOW_STALE_MINUTES)
    if utc_now() - max(t for t in moments if t) < limit:
        return
    for p in execution.phases:
        if p.status == PhaseStatus.IN_PROGRESS:
            p.status, p.completed_at = PhaseStatus.FAILED, utc_now()
            p.error_message = "The run was interrupted before this phase finished."
    execution.status, execution.completed_at = WorkflowStatus.FAILED, utc_now()
    execution.error_message = "The run was interrupted. Retry the phase that did not finish."
    db.commit()


# --- Starting and retrying ------------------------------------------------------------------

def _cleaned_data(dataset: Dataset) -> pd.DataFrame:
    artifact = get_analysis_artifact(dataset)
    if artifact is None:
        raise WorkflowError("The dataset has no processed data file. Upload the file again.")
    return clean_frame(pd.read_parquet(get_storage_service().get_local_path(artifact.storage_key)))[0]


def workflow_options(dataset: Dataset, df: Optional[pd.DataFrame] = None) -> Dict[str, Any]:
    """Columns the user can choose from, read from the data as it looks after cleaning."""
    df = _cleaned_data(dataset) if df is None else df
    schema = inspect_dataset_ml_schema(df)
    forecast = inspect_dataset_forecasting_schema(df)
    return json_safe({
        "targets": [
            {"column": t["column_name"], "task_type": t["suggested_task"], "distinct": t["unique_values"]}
            for t in schema["potential_targets"]
            if not (t["suggested_task"] == "classification" and t["unique_values"] > 50)
        ],
        "date_columns": forecast["recommended_timestamps"],
        "value_columns": forecast["recommended_targets"],
        "frequencies": forecast["supported_frequencies"],
        "suggested_frequency": forecast["inferred_frequency"] if forecast["recommended_timestamps"] else None,
        "rows": len(df),
    })


def _resolve_config(dataset: Dataset, config: Dict[str, Any]) -> Dict[str, Any]:
    """Check the chosen columns now, so mistakes show up before anything runs."""
    df = _cleaned_data(dataset)
    options = workflow_options(dataset, df)
    config = {k: v for k, v in config.items() if v is not None}
    config.setdefault("cv_folds", 5)
    target = config.get("target_column")
    if target and target not in [t["column"] for t in options["targets"]]:
        raise WorkflowError(f"'{target}' cannot be used as the target column.")
    forecast = config.get("forecast")
    if forecast:
        if forecast["timestamp_column"] not in options["date_columns"]:
            raise WorkflowError(f"'{forecast['timestamp_column']}' cannot be used as the date column.")
        if forecast["target_column"] not in options["value_columns"]:
            raise WorkflowError(f"'{forecast['target_column']}' cannot be used as the value to forecast.")
        if not forecast.get("frequency"):
            forecast["frequency"], _ = infer_series_frequency(df[forecast["timestamp_column"]])
    return config


def start_execution(db: Session, dataset: Dataset, user_id: uuid.UUID, config: Dict[str, Any]) -> WorkflowExecution:
    fingerprint = dataset_fingerprint(dataset)
    if fingerprint is None:
        raise WorkflowError("The dataset has no processed data file. Upload the file again.")
    config = _resolve_config(dataset, config)
    # Locking the dataset row makes two simultaneous starts wait for each other.
    db.execute(select(Dataset.id).where(Dataset.id == dataset.id).with_for_update())
    active = db.scalars(select(WorkflowExecution).where(
        WorkflowExecution.dataset_id == dataset.id, WorkflowExecution.status.in_(ACTIVE)
    )).all()
    for other in active:
        recover_interrupted(db, other)
        if other.status in ACTIVE:
            db.rollback()
            raise WorkflowConflict("The workflow is already running for this dataset.")

    optional = set()
    if not config.get("target_column"):
        optional |= {P.FEATURE_ENGINEERING, P.MACHINE_LEARNING, P.MODEL_EVALUATION}
    if not config.get("forecast"):
        optional.add(P.FORECASTING)
    execution = WorkflowExecution(
        workspace_id=dataset.workspace_id, dataset_id=dataset.id, created_by=user_id, dataset_version=dataset.active_version,
        dataset_fingerprint=fingerprint, status=WorkflowStatus.QUEUED, config=config,
        phases=[
            WorkflowPhaseExecution(
                workspace_id=dataset.workspace_id, dataset_id=dataset.id, user_id=user_id, phase=spec.phase,
                position=position, required=spec.phase not in optional, status=PhaseStatus.NOT_STARTED,
                attempt=0, validation_results=[], output_refs={},
            )
            for position, spec in enumerate(PHASES, 1)
        ],
    )
    db.add(execution)
    db.flush()
    log_audit_event(
        db, action="workflow.started", resource_type="workflow_execution", workspace_id=dataset.workspace_id,
        actor_id=user_id, resource_id=str(execution.id), metadata={"dataset_id": str(dataset.id)},
    )
    db.commit()
    return execution


def reset_for_retry(db: Session, execution: WorkflowExecution, dataset: Dataset, phase: str, user_id: uuid.UUID) -> None:
    """Reset one phase and everything built on it. Other passed phases keep their results."""
    db.execute(select(WorkflowExecution.id).where(WorkflowExecution.id == execution.id).with_for_update())
    db.refresh(execution)
    recover_interrupted(db, execution)
    if execution.status in ACTIVE:
        raise WorkflowConflict("The workflow is still running.")
    if not is_current(execution, dataset):
        raise WorkflowConflict("The dataset has changed since this run. Start a new run.")
    rows = {p.phase: p for p in execution.phases}
    if rows[phase].status == PhaseStatus.NOT_STARTED:
        raise WorkflowError("This phase has not run yet. Retry the phase that failed.")
    needs = next(spec.needs for spec in PHASES if spec.phase == phase)
    if any(rows[n].status not in DONE for n in needs):
        raise WorkflowError("An earlier phase has to pass first.")

    for name in [phase, *dependents(phase)]:
        row = rows[name]
        row.status, row.started_at, row.completed_at = PhaseStatus.NOT_STARTED, None, None
        row.validation_results, row.output_refs = [], {}
        row.error_message = row.skip_reason = None
        row.user_id = user_id
    db.execute(delete(AIExecutiveSummary).where(AIExecutiveSummary.execution_id == execution.id))
    execution.status, execution.completed_at, execution.error_message = WorkflowStatus.QUEUED, None, None
    execution.started_at = utc_now()
    log_audit_event(
        db, action="workflow.phase_retried", resource_type="workflow_execution", workspace_id=execution.workspace_id,
        actor_id=user_id, resource_id=str(execution.id), metadata={"phase": phase},
    )
    db.commit()


# --- Running --------------------------------------------------------------------------------

def run_execution(execution_id: uuid.UUID, bind: Any = None) -> None:
    """Background task: run every phase that has not passed yet, in its own database session."""
    db = Session(bind=bind, expire_on_commit=False, join_transaction_mode="create_savepoint") if bind is not None else SessionLocal()
    try:
        execution = db.scalars(
            select(WorkflowExecution).where(WorkflowExecution.id == execution_id).with_for_update()
        ).first()
        if execution is None or execution.status != WorkflowStatus.QUEUED:
            db.rollback()
            return
        execution.status = WorkflowStatus.RUNNING
        execution.started_at = execution.started_at or utc_now()
        db.commit()
        _run_phases(db, execution_id)
    except Exception as exc:
        logger.error("Workflow %s stopped: %s", execution_id, exc, exc_info=True)
        db.rollback()
        execution = db.get(WorkflowExecution, execution_id, populate_existing=True)
        if execution is not None:
            for p in execution.phases:
                if p.status == PhaseStatus.IN_PROGRESS:
                    p.status, p.error_message, p.completed_at = PhaseStatus.FAILED, public_error(exc), utc_now()
            execution.status, execution.completed_at = WorkflowStatus.FAILED, utc_now()
            execution.error_message = public_error(exc)
            db.commit()
    finally:
        db.close()


def _run_phases(db: Session, execution_id: uuid.UUID) -> None:
    execution = db.get(WorkflowExecution, execution_id)
    frame = None
    for spec in PHASES:
        # Reload both rows: the dataset may have been replaced or deleted during a long phase.
        db.refresh(execution)
        dataset = db.get(Dataset, execution.dataset_id, populate_existing=True)
        if dataset is None or not is_current(execution, dataset):
            execution.status, execution.completed_at = WorkflowStatus.FAILED, utc_now()
            execution.error_message = "The dataset changed or was deleted during the run. Start a new run."
            db.commit()
            return
        rows = {p.phase: p for p in execution.phases}
        row = rows[spec.phase]
        if row.status in DONE or any(rows[n].status not in DONE for n in spec.needs):
            continue

        passed = {name: r.output_refs for name, r in rows.items() if r.status == PhaseStatus.PASSED}
        ctx = PhaseContext(
            db=db, execution=execution, dataset=dataset, user_id=row.user_id,
            refs={name: refs.get("refs", {}) for name, refs in passed.items()},
            sections={name: refs.get("section", {}) for name, refs in passed.items()},
        )
        ctx._frame = frame
        row.status, row.started_at, row.attempt = PhaseStatus.IN_PROGRESS, utc_now(), row.attempt + 1
        db.commit()
        row_id = row.id
        _run_phase(ctx, spec.phase, row_id)
        frame = ctx._frame

    db.refresh(execution)
    blocked = blocking_phases(execution)
    failed = [b["label"] for b in blocked if b["status"] == PhaseStatus.FAILED]
    execution.status = WorkflowStatus.FAILED if blocked else WorkflowStatus.COMPLETED
    execution.completed_at = utc_now()
    execution.error_message = f"Failed: {', '.join(failed)}." if failed else None
    log_audit_event(
        db, action=f"workflow.{execution.status}", resource_type="workflow_execution", workspace_id=execution.workspace_id,
        actor_id=execution.created_by, resource_id=str(execution.id), metadata={"failed_phases": failed},
    )
    db.commit()


def _run_phase(ctx: PhaseContext, phase: str, row_id: uuid.UUID) -> None:
    db = ctx.db
    outcome, status, error, skipped = PhaseOutcome(), PhaseStatus.PASSED, None, None
    try:
        if P.CLEANING in ctx.refs:
            with analysis_source(ctx.dataset.id, cleaned_path(ctx.refs)):
                outcome = FUNCTIONS[phase](ctx)
        else:
            outcome = FUNCTIONS[phase](ctx)
        failed = [c for c in outcome.checks if c["blocking"] and not c["passed"]]
        if failed or not outcome.checks:
            status = PhaseStatus.FAILED
            error = " ".join(f"{c['name']}: {c['detail']}" for c in failed) or "The phase produced nothing that could be checked."
    except SkipPhase as reason:
        status, skipped = PhaseStatus.SKIPPED, str(reason)
    except Exception as exc:
        logger.warning("Workflow phase %s failed: %s", phase, exc, exc_info=True)
        db.rollback()
        status, error = PhaseStatus.FAILED, public_error(exc)

    # A failed phase must not leave a summary behind.
    if status != PhaseStatus.PASSED and phase == P.REPORT:
        db.execute(delete(AIExecutiveSummary).where(AIExecutiveSummary.execution_id == ctx.execution.id))
    row = db.get(WorkflowPhaseExecution, row_id, populate_existing=True)
    row.status, row.completed_at = status, utc_now()
    row.validation_results = json_safe(outcome.checks)
    row.error_message, row.skip_reason = error, skipped
    row.output_refs = (
        json_safe({"refs": outcome.refs, "section": outcome.section}) if status == PhaseStatus.PASSED else {}
    )
    db.commit()


# --- Reading the summary --------------------------------------------------------------------

def get_summary(db: Session, execution: WorkflowExecution, dataset: Dataset) -> Tuple[Optional[AIExecutiveSummary], str]:
    """The summary of this run, or None and the reason why there is none to show."""
    if not is_current(execution, dataset):
        return None, "The dataset has changed since this run, so its results are outdated. Start a new run."
    blocked = blocking_phases(execution)
    if execution.status != WorkflowStatus.COMPLETED or blocked:
        if execution.status in ACTIVE:
            return None, "The workflow is still running. The summary appears when every phase has finished."
        return None, "The summary is created only when every required phase has passed."
    summary = db.scalars(select(AIExecutiveSummary).where(
        AIExecutiveSummary.execution_id == execution.id,
        AIExecutiveSummary.workspace_id == execution.workspace_id,
        AIExecutiveSummary.dataset_id == dataset.id,
        AIExecutiveSummary.dataset_version == dataset.active_version,
    )).first()
    if summary is None or not summary.payload:
        return None, "The summary is missing. Retry the report phase."
    return summary, ""
