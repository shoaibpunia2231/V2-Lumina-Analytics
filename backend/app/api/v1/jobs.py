"""Recent background runs of all modules in a workspace. Reads the modules' own run tables."""
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.permissions import WorkspaceCapability, check_workspace_permission
from app.db.models.anomaly import AnomalyDetectionRun
from app.db.models.dataset import Dataset
from app.db.models.etl import EtlPipeline, EtlPipelineRun
from app.db.models.forecast import ForecastRun
from app.db.models.ml import ModelTrainingRun
from app.db.models.report import Report, ReportStatus
from app.db.models.user import User
from app.db.models.workflow import WorkflowExecution
from app.schemas.job import JobListResponse, JobResponse
from app.services.workspace_service import get_user_workspaces, get_workspace_and_membership_for_user

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.get("", response_model=JobListResponse, summary="List recent background runs of a workspace")
def list_jobs(
    workspace_id: Optional[uuid.UUID] = Query(None, description="Defaults to the user's first workspace"),
    limit: int = Query(50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if workspace_id is None:
        own = get_user_workspaces(db=db, user_id=user.id)
        if not own:
            return JobListResponse(items=[])
        workspace_id = own[0]["id"]
    found = get_workspace_and_membership_for_user(db=db, workspace_id=workspace_id, user_id=user.id)
    if not found:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found or access denied.")
    check_workspace_permission(found[1].role, WorkspaceCapability.ANALYTICS_VIEW)

    # model, dataset column, name, error column
    sources = {
        "workflow": (WorkflowExecution, WorkflowExecution.dataset_id, lambda r: "Analytics workflow", WorkflowExecution.error_message),
        "machine_learning": (ModelTrainingRun, ModelTrainingRun.dataset_id, lambda r: f"Model training: {r.target_column}", ModelTrainingRun.error_summary),
        "anomaly_detection": (AnomalyDetectionRun, AnomalyDetectionRun.dataset_id, lambda r: f"Anomaly scan: {r.algorithm}", AnomalyDetectionRun.error_summary),
        "forecasting": (ForecastRun, ForecastRun.dataset_id, lambda r: f"Forecast: {r.target_column}", ForecastRun.error_summary),
        "report": (Report, Report.dataset_id, lambda r: r.title, Report.error_message),
    }
    jobs = []

    def add(run, kind, name, dataset_id, dataset_name, error):
        duration = (run.completed_at - run.started_at).total_seconds() if run.started_at and run.completed_at else None
        jobs.append(JobResponse(
            id=run.id, kind=kind, name=name, status=run.status, dataset_id=dataset_id, dataset_name=dataset_name, error=error,
            created_at=run.created_at, started_at=run.started_at, completed_at=run.completed_at, duration_seconds=duration,
        ))

    for kind, (model, dataset_column, name, error_column) in sources.items():
        stmt = (
            select(model, Dataset.display_name, error_column)
            .outerjoin(Dataset, Dataset.id == dataset_column)
            .where(model.workspace_id == workspace_id)
            .order_by(model.created_at.desc()).limit(limit)
        )
        if model is Report:  # a draft has never run
            stmt = stmt.where(Report.status != ReportStatus.DRAFT)
        for run, dataset_name, error in db.execute(stmt):
            add(run, kind, name(run), run.dataset_id, dataset_name, error)

    for run, pipeline, dataset_name in db.execute(
        select(EtlPipelineRun, EtlPipeline, Dataset.display_name)
        .join(EtlPipeline, EtlPipeline.id == EtlPipelineRun.pipeline_id)
        .outerjoin(Dataset, Dataset.id == EtlPipeline.source_dataset_id)
        .where(EtlPipelineRun.workspace_id == workspace_id)
        .order_by(EtlPipelineRun.created_at.desc()).limit(limit)
    ):
        add(run, "etl", pipeline.name, pipeline.source_dataset_id, dataset_name, run.error_message)

    jobs.sort(key=lambda j: j.created_at, reverse=True)
    return JobListResponse(items=jobs[:limit])
