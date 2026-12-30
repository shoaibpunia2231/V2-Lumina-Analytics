import uuid
from datetime import datetime, timezone
from typing import Any, List, Optional, Tuple

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy.orm import Session

from app.core.errors import public_error
from app.api.deps import (
    RequestMetadata,
    get_current_user,
    get_db,
    get_request_metadata,
)
from app.api.v1.datasets import _resolve_dataset_and_verify_access
from app.core.permissions import (
    WorkspaceCapability,
    check_workspace_permission,
)
from app.db.models.dataset import Dataset, DatasetStatus
from app.db.models.etl import (
    EtlPipeline,
    EtlPipelineRun,
    PipelineRunStatus,
    PipelineStatus,
)
from app.db.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.etl import (
    PipelineCreateRequest,
    PipelineListResponse,
    PipelinePreviewRequest,
    PipelinePreviewResponse,
    PipelineResponse,
    PipelineRunListResponse,
    PipelineRunResponse,
    PipelineUpdateRequest,
    PipelineValidationResponse,
)
from app.services.audit_service import log_audit_event
from app.services.etl import (
    cancel_etl_run,
    execute_pipeline_preview,
    launch_etl_run_async,
    retry_etl_run,
    validate_pipeline_definition,
)
from app.services.workspace_service import get_workspace_and_membership_for_user
from app.services.billing.usage_service import UsageMeteringService

router = APIRouter(prefix="/etl", tags=["ETL & Transformation Pipelines"])


def _resolve_pipeline_and_verify_access(
    db: Session,
    user: User,
    pipeline_id: uuid.UUID,
    required_capability: WorkspaceCapability,
) -> Tuple[EtlPipeline, Any, Any]:
    pipeline = db.query(EtlPipeline).filter(
        EtlPipeline.id == pipeline_id,
        EtlPipeline.is_deleted == False,
    ).first()

    if not pipeline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pipeline not found or access denied.",
        )

    res = get_workspace_and_membership_for_user(
        db=db,
        workspace_id=pipeline.workspace_id,
        user_id=user.id,
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pipeline not found or access denied.",
        )

    workspace, membership = res
    check_workspace_permission(membership.role, required_capability)
    return pipeline, workspace, membership


def _resolve_run_and_verify_access(
    db: Session,
    user: User,
    run_id: uuid.UUID,
    required_capability: WorkspaceCapability,
):
    run = db.query(EtlPipelineRun).filter(EtlPipelineRun.id == run_id).first()
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pipeline run not found or access denied.",
        )

    res = get_workspace_and_membership_for_user(
        db=db,
        workspace_id=run.workspace_id,
        user_id=user.id,
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pipeline run not found or access denied.",
        )

    workspace, membership = res
    check_workspace_permission(membership.role, required_capability)
    return run, workspace, membership


# ──────────────────────────────────────────────
# 1. Pipeline CRUD Endpoints
# ──────────────────────────────────────────────

@router.post(
    "/pipelines",
    response_model=PipelineResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new ETL transformation pipeline",
)
def create_pipeline(
    body: PipelineCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
):
    # Check workspace membership & capability
    res = get_workspace_and_membership_for_user(
        db=db,
        workspace_id=body.workspace_id,
        user_id=current_user.id,
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found or access denied.",
        )
    workspace, membership = res
    check_workspace_permission(membership.role, WorkspaceCapability.PIPELINE_CREATE)

    # Verify source dataset
    source_ds = _resolve_dataset_and_verify_access(
        db=db,
        user=current_user,
        dataset_id=body.source_dataset_id,
        required_capability=WorkspaceCapability.DATASET_VIEW,
        explicit_workspace_id=body.workspace_id,
    )

    steps_dump = [s.model_dump() for s in body.steps]

    pipeline = EtlPipeline(
        workspace_id=body.workspace_id,
        created_by_id=current_user.id,
        source_dataset_id=source_ds.id,
        source_dataset_version=source_ds.active_version,
        name=body.name.strip(),
        description=body.description.strip() if body.description else None,
        destination_layer=body.destination_layer or "silver",
        output_dataset_name=body.output_dataset_name,
        steps=steps_dump,
        version=1,
        status=PipelineStatus.ACTIVE,
    )
    db.add(pipeline)
    db.commit()
    db.refresh(pipeline)

    log_audit_event(
        db=db,
        action="pipeline:create",
        resource_type="pipeline",
        workspace_id=pipeline.workspace_id,
        actor_id=current_user.id,
        resource_id=str(pipeline.id),
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
        metadata={"name": pipeline.name, "source_dataset_id": str(source_ds.id)},
    )

    return pipeline


@router.get(
    "/pipelines",
    response_model=PipelineListResponse,
    summary="List ETL pipelines in workspace",
)
def list_pipelines(
    workspace_id: uuid.UUID = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = get_workspace_and_membership_for_user(
        db=db,
        workspace_id=workspace_id,
        user_id=current_user.id,
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found or access denied.",
        )
    workspace, membership = res
    check_workspace_permission(membership.role, WorkspaceCapability.PIPELINE_VIEW)

    pipelines = (
        db.query(EtlPipeline)
        .filter(
            EtlPipeline.workspace_id == workspace_id,
            EtlPipeline.is_deleted == False,
        )
        .order_by(EtlPipeline.created_at.desc())
        .all()
    )

    return PipelineListResponse(
        pipelines=pipelines,
        total=len(pipelines),
    )


@router.get(
    "/pipelines/{pipeline_id}",
    response_model=PipelineResponse,
    summary="Get pipeline details by ID",
)
def get_pipeline(
    pipeline_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pipeline, _, _ = _resolve_pipeline_and_verify_access(
        db=db,
        user=current_user,
        pipeline_id=pipeline_id,
        required_capability=WorkspaceCapability.PIPELINE_VIEW,
    )
    return pipeline


@router.patch(
    "/pipelines/{pipeline_id}",
    response_model=PipelineResponse,
    summary="Update pipeline metadata or transformation steps",
)
def update_pipeline(
    pipeline_id: uuid.UUID,
    body: PipelineUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
):
    pipeline, _, _ = _resolve_pipeline_and_verify_access(
        db=db,
        user=current_user,
        pipeline_id=pipeline_id,
        required_capability=WorkspaceCapability.PIPELINE_UPDATE,
    )

    if body.name is not None:
        pipeline.name = body.name.strip()
    if body.description is not None:
        pipeline.description = body.description.strip()
    if body.destination_layer is not None:
        pipeline.destination_layer = body.destination_layer
    if body.output_dataset_name is not None:
        pipeline.output_dataset_name = body.output_dataset_name
    if body.status is not None:
        if body.status not in PipelineStatus.ALL_STATUSES:
            raise HTTPException(status_code=400, detail=f"Invalid status: {body.status}")
        pipeline.status = body.status
    if body.steps is not None:
        pipeline.steps = [s.model_dump() for s in body.steps]
        pipeline.version += 1

    db.commit()
    db.refresh(pipeline)

    log_audit_event(
        db=db,
        action="pipeline:update",
        resource_type="pipeline",
        workspace_id=pipeline.workspace_id,
        actor_id=current_user.id,
        resource_id=str(pipeline.id),
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
        metadata={"version": pipeline.version},
    )

    return pipeline


@router.delete(
    "/pipelines/{pipeline_id}",
    response_model=MessageResponse,
    summary="Archive or soft-delete a pipeline",
)
def delete_pipeline(
    pipeline_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
):
    pipeline, _, _ = _resolve_pipeline_and_verify_access(
        db=db,
        user=current_user,
        pipeline_id=pipeline_id,
        required_capability=WorkspaceCapability.PIPELINE_DELETE,
    )

    pipeline.is_deleted = True
    pipeline.deleted_at = datetime.now(timezone.utc)
    pipeline.status = PipelineStatus.ARCHIVED
    db.commit()

    log_audit_event(
        db=db,
        action="pipeline:delete",
        resource_type="pipeline",
        workspace_id=pipeline.workspace_id,
        actor_id=current_user.id,
        resource_id=str(pipeline.id),
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )

    return MessageResponse(message=f"Pipeline '{pipeline.name}' successfully deleted.")


# ──────────────────────────────────────────────
# 2. Validation & Preview Endpoints
# ──────────────────────────────────────────────

@router.post(
    "/pipelines/{pipeline_id}/validate",
    response_model=PipelineValidationResponse,
    summary="Validate pipeline steps against source dataset schema",
)
def validate_pipeline(
    pipeline_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pipeline, _, _ = _resolve_pipeline_and_verify_access(
        db=db,
        user=current_user,
        pipeline_id=pipeline_id,
        required_capability=WorkspaceCapability.PIPELINE_VIEW,
    )

    source_ds = db.query(Dataset).filter(Dataset.id == pipeline.source_dataset_id).first()
    if not source_ds:
        raise HTTPException(status_code=404, detail="Source dataset not found.")

    return validate_pipeline_definition(
        db=db,
        workspace_id=pipeline.workspace_id,
        source_dataset=source_ds,
        steps=pipeline.steps,
    )


@router.post(
    "/pipelines/{pipeline_id}/preview",
    response_model=PipelinePreviewResponse,
    summary="Run pipeline steps against an in-memory sample without persisting",
)
def preview_pipeline(
    pipeline_id: uuid.UUID,
    body: Optional[PipelinePreviewRequest] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pipeline, _, _ = _resolve_pipeline_and_verify_access(
        db=db,
        user=current_user,
        pipeline_id=pipeline_id,
        required_capability=WorkspaceCapability.PIPELINE_VIEW,
    )

    source_ds = db.query(Dataset).filter(Dataset.id == pipeline.source_dataset_id).first()
    if not source_ds or source_ds.is_deleted:
        raise HTTPException(status_code=404, detail="Source dataset not found.")

    sample_size = body.sample_size if body and body.sample_size else 100
    steps = [s.model_dump() for s in body.steps_override] if (body and body.steps_override) else pipeline.steps

    try:
        preview_res = execute_pipeline_preview(
            db=db,
            dataset=source_ds,
            steps=steps,
            sample_size=sample_size,
        )
        return preview_res
    except ValueError as e:
        raise HTTPException(status_code=400, detail=public_error(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pipeline preview execution failed: {public_error(e)}")


# ──────────────────────────────────────────────
# 3. Execution & Run Management Endpoints
# ──────────────────────────────────────────────

@router.post(
    "/pipelines/{pipeline_id}/runs",
    response_model=PipelineRunResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Initiate an asynchronous pipeline execution run",
)
def start_pipeline_run(
    pipeline_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
):
    pipeline, _, _ = _resolve_pipeline_and_verify_access(
        db=db,
        user=current_user,
        pipeline_id=pipeline_id,
        required_capability=WorkspaceCapability.PIPELINE_EXECUTE,
    )

    allowed, current_usage, limit = UsageMeteringService.check_quota(db, pipeline.workspace_id, "etl_jobs", 1)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Monthly ETL job quota exceeded ({current_usage}/{limit}). Please upgrade your subscription plan.",
        )

    source_ds = db.query(Dataset).filter(Dataset.id == pipeline.source_dataset_id).first()
    if not source_ds or source_ds.is_deleted:
        raise HTTPException(status_code=404, detail="Source dataset not found.")
    if source_ds.status != DatasetStatus.READY:
        raise HTTPException(
            status_code=400,
            detail=f"Source dataset is not READY for ETL execution (status: '{source_ds.status}').",
        )

    # Validate pipeline before launching
    val_res = validate_pipeline_definition(
        db=db,
        workspace_id=pipeline.workspace_id,
        source_dataset=source_ds,
        steps=pipeline.steps,
    )
    if not val_res.is_valid:
        error_msgs = [e.message for e in val_res.errors]
        raise HTTPException(
            status_code=400,
            detail=f"Pipeline validation failed: {'; '.join(error_msgs)}",
        )

    # Create run record in QUEUED status
    run = EtlPipelineRun(
        pipeline_id=pipeline.id,
        workspace_id=pipeline.workspace_id,
        created_by_id=current_user.id,
        status=PipelineRunStatus.QUEUED,
        pipeline_version=pipeline.version,
        source_dataset_version=source_ds.active_version,
        steps_snapshot=pipeline.steps,
        step_results=[],
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    try:
        UsageMeteringService.record_usage(db, pipeline.workspace_id, "etl_jobs", 1)
    except Exception:
        pass

    # Launch background worker
    background_tasks.add_task(launch_etl_run_async, run.id, None, db.get_bind())

    log_audit_event(
        db=db,
        action="pipeline:run_started",
        resource_type="pipeline_run",
        workspace_id=pipeline.workspace_id,
        actor_id=current_user.id,
        resource_id=str(run.id),
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
        metadata={"pipeline_id": str(pipeline.id), "pipeline_version": pipeline.version},
    )

    return run


@router.get(
    "/pipelines/{pipeline_id}/runs",
    response_model=PipelineRunListResponse,
    summary="List execution runs for a pipeline",
)
def list_pipeline_runs(
    pipeline_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pipeline, _, _ = _resolve_pipeline_and_verify_access(
        db=db,
        user=current_user,
        pipeline_id=pipeline_id,
        required_capability=WorkspaceCapability.PIPELINE_VIEW,
    )

    runs = (
        db.query(EtlPipelineRun)
        .filter(EtlPipelineRun.pipeline_id == pipeline_id)
        .order_by(EtlPipelineRun.created_at.desc())
        .all()
    )

    return PipelineRunListResponse(
        runs=runs,
        total=len(runs),
    )


@router.get(
    "/runs/{run_id}",
    response_model=PipelineRunResponse,
    summary="Get execution status and results for a run",
)
def get_run_status(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    run, _, _ = _resolve_run_and_verify_access(
        db=db,
        user=current_user,
        run_id=run_id,
        required_capability=WorkspaceCapability.PIPELINE_VIEW,
    )
    return run


@router.post(
    "/runs/{run_id}/cancel",
    response_model=PipelineRunResponse,
    summary="Cancel a queued or running pipeline execution",
)
def cancel_run(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
):
    run, _, _ = _resolve_run_and_verify_access(
        db=db,
        user=current_user,
        run_id=run_id,
        required_capability=WorkspaceCapability.PIPELINE_EXECUTE,
    )

    try:
        updated_run = cancel_etl_run(db, run)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=public_error(e))

    log_audit_event(
        db=db,
        action="pipeline:run_cancelled",
        resource_type="pipeline_run",
        workspace_id=run.workspace_id,
        actor_id=current_user.id,
        resource_id=str(run.id),
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )

    return updated_run


@router.post(
    "/runs/{run_id}/retry",
    response_model=PipelineRunResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Retry a failed or cancelled pipeline execution run",
)
def retry_run(
    run_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
):
    old_run, _, _ = _resolve_run_and_verify_access(
        db=db,
        user=current_user,
        run_id=run_id,
        required_capability=WorkspaceCapability.PIPELINE_EXECUTE,
    )

    try:
        new_run = retry_etl_run(db, old_run, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=public_error(e))

    background_tasks.add_task(launch_etl_run_async, new_run.id, None, db.get_bind())

    log_audit_event(
        db=db,
        action="pipeline:run_retried",
        resource_type="pipeline_run",
        workspace_id=new_run.workspace_id,
        actor_id=current_user.id,
        resource_id=str(new_run.id),
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
        metadata={"previous_run_id": str(old_run.id)},
    )

    return new_run
