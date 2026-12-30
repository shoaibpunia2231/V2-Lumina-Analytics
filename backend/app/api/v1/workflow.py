"""Analytics workflow: start, follow and retry runs, and read or download their summary."""
import uuid
from typing import List, Literal, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.api.v1.datasets import _resolve_dataset_and_verify_access
from app.core.downloads import attachment_headers
from app.core.permissions import WorkspaceCapability
from app.db.models.dataset import Dataset
from app.db.models.user import User
from app.db.models.workflow import PhaseStatus, WorkflowExecution, WorkflowPhase, WorkflowStatus
from app.schemas.workflow import (
    WorkflowExecutionResponse,
    WorkflowOptionsResponse,
    WorkflowPhaseResponse,
    WorkflowStartRequest,
    WorkflowSummaryResponse,
)
from app.services.audit_service import log_audit_event
from app.services.storage import get_storage_service
from app.services.workflow.runner import (
    ACTIVE,
    DONE,
    LABELS,
    PHASES,
    WorkflowConflict,
    WorkflowError,
    blocking_phases,
    get_summary,
    is_current,
    recover_interrupted,
    reset_for_retry,
    run_execution,
    start_execution,
    workflow_options,
)

router = APIRouter(prefix="/datasets/{dataset_id}/workflow", tags=["Workflow"])

MEDIA_TYPES = {"pdf": "application/pdf", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}


def _http_error(exc: WorkflowError) -> HTTPException:
    code = status.HTTP_409_CONFLICT if isinstance(exc, WorkflowConflict) else status.HTTP_422_UNPROCESSABLE_CONTENT
    return HTTPException(status_code=code, detail=str(exc))


def _execution(db: Session, dataset: Dataset, execution_id: uuid.UUID) -> WorkflowExecution:
    """A run is only found through its own dataset, whose access was checked before."""
    execution = db.scalars(select(WorkflowExecution).where(
        WorkflowExecution.id == execution_id,
        WorkflowExecution.dataset_id == dataset.id,
        WorkflowExecution.workspace_id == dataset.workspace_id,
    )).first()
    if execution is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow run not found.")
    recover_interrupted(db, execution)
    return execution


def _response(execution: WorkflowExecution, dataset: Dataset) -> WorkflowExecutionResponse:
    current = is_current(execution, dataset)
    states = {p.phase: p.status for p in execution.phases}
    needs = {spec.phase: spec.needs for spec in PHASES}
    idle = current and execution.status not in ACTIVE
    return WorkflowExecutionResponse(
        id=execution.id, dataset_id=execution.dataset_id, dataset_version=execution.dataset_version, status=execution.status,
        is_current=current, config=execution.config, error_message=execution.error_message, created_at=execution.created_at,
        started_at=execution.started_at, completed_at=execution.completed_at,
        summary_available=current and execution.status == WorkflowStatus.COMPLETED,
        phases=[
            WorkflowPhaseResponse(
                phase=p.phase, label=LABELS[p.phase], position=p.position, required=p.required, status=p.status, attempt=p.attempt,
                started_at=p.started_at, completed_at=p.completed_at, checks=p.validation_results, error_message=p.error_message,
                skip_reason=p.skip_reason,
                can_retry=idle and p.status != PhaseStatus.NOT_STARTED and all(states[n] in DONE for n in needs[p.phase]),
            )
            for p in execution.phases
        ],
    )


@router.get("/options", response_model=WorkflowOptionsResponse)
def get_options(dataset_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Columns that can be chosen as model target or for the forecast."""
    dataset = _resolve_dataset_and_verify_access(db, current_user, dataset_id, WorkspaceCapability.ANALYTICS_VIEW)
    try:
        return workflow_options(dataset)
    except WorkflowError as exc:
        raise _http_error(exc)


@router.post("/executions", response_model=WorkflowExecutionResponse, status_code=status.HTTP_202_ACCEPTED)
def start_workflow(
    dataset_id: uuid.UUID,
    payload: WorkflowStartRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = _resolve_dataset_and_verify_access(db, current_user, dataset_id, WorkspaceCapability.ANALYTICS_RUN)
    try:
        execution = start_execution(db, dataset, current_user.id, payload.model_dump(exclude_none=True))
    except WorkflowError as exc:
        raise _http_error(exc)
    background_tasks.add_task(run_execution, execution.id, db.get_bind())
    return _response(execution, dataset)


@router.get("/executions", response_model=List[WorkflowExecutionResponse])
def list_executions(dataset_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The latest 20 runs, newest first."""
    dataset = _resolve_dataset_and_verify_access(db, current_user, dataset_id, WorkspaceCapability.ANALYTICS_VIEW)
    executions = db.scalars(
        select(WorkflowExecution).where(WorkflowExecution.dataset_id == dataset.id, WorkflowExecution.workspace_id == dataset.workspace_id)
        .order_by(WorkflowExecution.created_at.desc()).limit(20)
    ).all()
    for execution in executions:
        recover_interrupted(db, execution)
    return [_response(e, dataset) for e in executions]


@router.get("/executions/{execution_id}", response_model=WorkflowExecutionResponse)
def get_execution(
    dataset_id: uuid.UUID, execution_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    dataset = _resolve_dataset_and_verify_access(db, current_user, dataset_id, WorkspaceCapability.ANALYTICS_VIEW)
    return _response(_execution(db, dataset, execution_id), dataset)


@router.post(
    "/executions/{execution_id}/phases/{phase}/retry", response_model=WorkflowExecutionResponse, status_code=status.HTTP_202_ACCEPTED
)
def retry_phase(
    dataset_id: uuid.UUID,
    execution_id: uuid.UUID,
    phase: str,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Run one phase again, together with the phases that use its output."""
    dataset = _resolve_dataset_and_verify_access(db, current_user, dataset_id, WorkspaceCapability.ANALYTICS_RUN)
    execution = _execution(db, dataset, execution_id)
    if phase not in LABELS:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown workflow phase.")
    try:
        reset_for_retry(db, execution, dataset, phase, current_user.id)
    except WorkflowError as exc:
        db.rollback()
        raise _http_error(exc)
    background_tasks.add_task(run_execution, execution.id, db.get_bind())
    return _response(execution, dataset)


@router.get("/executions/{execution_id}/summary", response_model=WorkflowSummaryResponse)
def read_summary(
    dataset_id: uuid.UUID, execution_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """The executive summary, or the phases that keep it from being available."""
    dataset = _resolve_dataset_and_verify_access(db, current_user, dataset_id, WorkspaceCapability.AI_SUMMARY_VIEW)
    execution = _execution(db, dataset, execution_id)
    summary, reason = get_summary(db, execution, dataset)
    if summary is None:
        return WorkflowSummaryResponse(available=False, reason=reason, blocking=blocking_phases(execution))
    return WorkflowSummaryResponse(available=True, summary=summary.payload)


@router.get("/executions/{execution_id}/summary/export")
def export_summary(
    dataset_id: uuid.UUID,
    execution_id: uuid.UUID,
    format: Literal["pdf", "xlsx"] = "pdf",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = _resolve_dataset_and_verify_access(db, current_user, dataset_id, WorkspaceCapability.REPORT_VIEW)
    execution = _execution(db, dataset, execution_id)
    summary, reason = get_summary(db, execution, dataset)
    if summary is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=reason)
    report = next(p for p in execution.phases if p.phase == WorkflowPhase.REPORT)
    file: Optional[dict] = report.output_refs["refs"]["files"].get(format)
    storage = get_storage_service()
    if not file or not storage.exists(file["storage_key"]) or storage.get_checksum(file["storage_key"]) != file["checksum"]:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The report file is missing or damaged. Retry the report phase.")
    log_audit_event(
        db, action="workflow.summary_exported", resource_type="workflow_execution", workspace_id=dataset.workspace_id,
        actor_id=current_user.id, resource_id=str(execution.id), metadata={"format": format},
    )
    db.commit()
    return Response(
        content=storage.get_bytes(file["storage_key"]), media_type=MEDIA_TYPES[format],
        headers={**attachment_headers(f"{dataset.display_name} executive summary.{format}"), "Cache-Control": "private, no-store"},
    )
