"""
Phase 10: Reports, Exports, and Scheduled Reporting API Router.

Provides endpoints for creating reports, triggering background compilation,
streaming downloads, viewing version history, managing automation schedules,
and exporting raw/curated analytical datasets.
"""
import io
import tempfile
import uuid
import zipfile
from typing import Any, Dict, List, Optional, Tuple
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    status,
)
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc
from starlette.background import BackgroundTask

from app.core.downloads import attachment_headers
from app.core.errors import public_error
from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.core.permissions import (
    WorkspaceCapability,
    check_workspace_permission,
)
from app.db.models.dataset import Dataset
from app.db.models.membership import Membership
from app.db.models.report import (
    Report,
    ReportFormat,
    ReportSchedule,
    ReportStatus,
    ReportVersion,
)
from app.db.models.user import User
from app.schemas.report import (
    DatasetExportRequest,
    ReportCreateRequest,
    ReportGenerateRequest,
    ReportListResponse,
    ReportPreviewResponse,
    ReportResponse,
    ReportScheduleCreateRequest,
    ReportScheduleListResponse,
    ReportScheduleResponse,
    ReportScheduleUpdateRequest,
    ReportStatusResponse,
    ReportUpdateRequest,
    ReportVersionListResponse,
    ReportVersionResponse,
)
from app.services.reports.csv_generator import (
    export_anomaly_run_csv,
    export_dataset_csv,
    export_forecast_run_csv,
    export_ml_run_csv,
)
from app.services.reports.report_service import (
    create_report,
    delete_report,
    execute_report_generation_async,
    get_report,
    get_report_preview,
    list_reports,
    queue_report_generation,
    update_report,
)
from app.services.reports.schedule_service import (
    create_report_schedule,
    delete_report_schedule,
    list_report_schedules,
    trigger_scheduled_report,
    update_report_schedule,
)
from app.services.storage import get_storage_service
from app.services.workspace_service import get_workspace_and_membership_for_user

router = APIRouter(tags=["reports"])


def _verify_workspace_access(
    workspace_id: uuid.UUID,
    user: User,
    db: Session,
    capability: WorkspaceCapability,
) -> Membership:
    """Verifies user membership and capability within the workspace."""
    res = get_workspace_and_membership_for_user(db=db, workspace_id=workspace_id, user_id=user.id)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workspace '{workspace_id}' not found or access denied.",
        )
    _, membership = res
    check_workspace_permission(membership.role, capability)
    return membership


# -----------------------------------------------------------------------------
# Reports CRUD & Lifecycle Endpoints
# -----------------------------------------------------------------------------

@router.post("/workspaces/{workspace_id}/reports", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
def create_report_endpoint(
    workspace_id: uuid.UUID,
    payload: ReportCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Creates a new report configuration."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_CREATE)

    # Validate dataset existence if provided
    if payload.dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.workspace_id == workspace_id).first()
        if not ds:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referenced dataset not found.")

    report = create_report(db, workspace_id, current_user.id, payload)
    return report


@router.get("/workspaces/{workspace_id}/reports", response_model=ReportListResponse)
def list_reports_endpoint(
    workspace_id: uuid.UUID,
    report_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lists all reports configured in the workspace."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_VIEW)
    items, total = list_reports(db, workspace_id, report_type, status, page, page_size)
    return ReportListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/workspaces/{workspace_id}/reports/archive")
def download_reports_archive_endpoint(
    workspace_id: uuid.UUID,
    ids: List[uuid.UUID] = Query(..., min_length=1, max_length=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Several finished reports in one ZIP file."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_VIEW)
    storage = get_storage_service()
    reports = []
    for report_id in dict.fromkeys(ids):
        report = get_report(db, workspace_id, report_id)
        if not report:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
        if report.status != ReportStatus.COMPLETED or not report.artifact_location:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"'{report.title}' is not finished yet.")
        if not storage.exists(report.artifact_location):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"The file of '{report.title}' is missing. Generate it again.")
        reports.append(report)

    # Large archives move to a temporary file, which is deleted when it is closed.
    archive = tempfile.SpooledTemporaryFile(max_size=16 * 1024 * 1024)
    used = set()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for report in reports:
            title = "".join(c if c.isalnum() or c in "-_" else "_" for c in report.title).strip("_")[:100] or "report"
            stem, number = f"{title}-v{report.current_version}", 1
            name = f"{stem}.{report.artifact_format or 'pdf'}"
            while name.lower() in used:
                number += 1
                name = f"{stem}_{number}.{report.artifact_format or 'pdf'}"
            used.add(name.lower())
            with bundle.open(name, "w") as target:
                for chunk in storage.read_stream(report.artifact_location):
                    target.write(chunk)
    archive.seek(0)
    return StreamingResponse(
        iter(lambda: archive.read(64 * 1024), b""),
        media_type="application/zip",
        headers=attachment_headers("lumina-reports.zip"),
        background=BackgroundTask(archive.close),
    )


@router.get("/workspaces/{workspace_id}/reports/{report_id}", response_model=ReportResponse)
def get_report_endpoint(
    workspace_id: uuid.UUID,
    report_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieves metadata and generation status for a single report."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_VIEW)
    report = get_report(db, workspace_id, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    return report


@router.patch("/workspaces/{workspace_id}/reports/{report_id}", response_model=ReportResponse)
def update_report_endpoint(
    workspace_id: uuid.UUID,
    report_id: uuid.UUID,
    payload: ReportUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Updates report configuration or title."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_CREATE)
    report = get_report(db, workspace_id, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    try:
        updated = update_report(db, report, payload)
        return updated
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=public_error(e))


@router.delete("/workspaces/{workspace_id}/reports/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report_endpoint(
    workspace_id: uuid.UUID,
    report_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Deletes a report, all version snapshots, and stored artifacts."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_DELETE)
    report = get_report(db, workspace_id, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    delete_report(db, report)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/workspaces/{workspace_id}/reports/{report_id}/generate", response_model=ReportStatusResponse)
def generate_report_endpoint(
    workspace_id: uuid.UUID,
    report_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    payload: Optional[ReportGenerateRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Queues asynchronous report generation using BackgroundTasks."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_GENERATE)
    report = get_report(db, workspace_id, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    fmt = payload.output_format if payload else None
    try:
        queued_report = queue_report_generation(db, report, output_format=fmt)
        background_tasks.add_task(execute_report_generation_async, queued_report.id, None, db.get_bind())
        return ReportStatusResponse(
            id=queued_report.id,
            status=queued_report.status,
            progress_stage=queued_report.progress_stage,
            progress_percent=queued_report.progress_percent,
            artifact_format=queued_report.artifact_format,
            file_size_bytes=queued_report.file_size_bytes,
            completed_at=queued_report.completed_at,
            error_message=queued_report.error_message,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=public_error(e))


@router.get("/workspaces/{workspace_id}/reports/{report_id}/status", response_model=ReportStatusResponse)
def get_report_status_endpoint(
    workspace_id: uuid.UUID,
    report_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Polls real-time progress stage and percentage for report compilation."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_VIEW)
    report = get_report(db, workspace_id, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    return ReportStatusResponse(
        id=report.id,
        status=report.status,
        progress_stage=report.progress_stage,
        progress_percent=report.progress_percent,
        artifact_format=report.artifact_format,
        file_size_bytes=report.file_size_bytes,
        completed_at=report.completed_at,
        error_message=report.error_message,
    )


@router.get("/workspaces/{workspace_id}/reports/{report_id}/preview", response_model=ReportPreviewResponse)
def preview_report_endpoint(
    workspace_id: uuid.UUID,
    report_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generates a lightweight preview of report sections and lineage."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_VIEW)
    report = get_report(db, workspace_id, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    preview = get_report_preview(db, report)
    return preview


@router.get("/workspaces/{workspace_id}/reports/{report_id}/download")
def download_report_endpoint(
    workspace_id: uuid.UUID,
    report_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Streams the generated report artifact with secure headers."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_VIEW)
    report = get_report(db, workspace_id, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    if report.status != ReportStatus.COMPLETED or not report.artifact_location:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Report artifact is not ready for download.")

    storage = get_storage_service()
    if not storage.exists(report.artifact_location):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report artifact not found in storage.")

    media_map = {
        "pdf": "application/pdf",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "csv": "text/csv; charset=utf-8",
    }
    ext = report.artifact_format or "pdf"
    media_type = media_map.get(ext.lower(), "application/octet-stream")
    safe_title = "".join(c for c in report.title if c.isalnum() or c in ("-", "_")).strip() or "report"
    filename = f"{safe_title}-v{report.current_version}.{ext}"

    return StreamingResponse(
        storage.read_stream(report.artifact_location),
        media_type=media_type,
        headers=attachment_headers(filename),
    )


@router.get("/workspaces/{workspace_id}/reports/{report_id}/versions", response_model=ReportVersionListResponse)
def list_report_versions_endpoint(
    workspace_id: uuid.UUID,
    report_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lists historical versions of a report."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_VIEW)
    report = get_report(db, workspace_id, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    versions = (
        db.query(ReportVersion)
        .filter(ReportVersion.report_id == report.id, ReportVersion.workspace_id == workspace_id)
        .order_by(desc(ReportVersion.version))
        .all()
    )
    return ReportVersionListResponse(items=versions, total=len(versions))


@router.get("/workspaces/{workspace_id}/reports/{report_id}/versions/{version}/download")
def download_report_version_endpoint(
    workspace_id: uuid.UUID,
    report_id: uuid.UUID,
    version: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Downloads a specific historical version of a report artifact."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_VIEW)
    ver = (
        db.query(ReportVersion)
        .filter(
            ReportVersion.report_id == report_id,
            ReportVersion.workspace_id == workspace_id,
            ReportVersion.version == version,
        )
        .first()
    )
    if not ver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report version not found.")

    storage = get_storage_service()
    if not storage.exists(ver.artifact_location):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Artifact file missing from storage.")

    media_map = {
        "pdf": "application/pdf",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "csv": "text/csv; charset=utf-8",
    }
    media_type = media_map.get(ver.artifact_format.lower(), "application/octet-stream")
    safe_title = "".join(c for c in ver.title if c.isalnum() or c in ("-", "_")).strip() or "report"
    filename = f"{safe_title}-v{ver.version}.{ver.artifact_format}"

    return StreamingResponse(
        storage.read_stream(ver.artifact_location),
        media_type=media_type,
        headers=attachment_headers(filename),
    )


# -----------------------------------------------------------------------------
# Scheduled Reporting Endpoints
# -----------------------------------------------------------------------------

@router.post("/workspaces/{workspace_id}/reports/{report_id}/schedules", response_model=ReportScheduleResponse, status_code=status.HTTP_201_CREATED)
def create_schedule_endpoint(
    workspace_id: uuid.UUID,
    report_id: uuid.UUID,
    payload: ReportScheduleCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Creates an automated recurring schedule for report generation."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_SCHEDULE)
    report = get_report(db, workspace_id, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    schedule = create_report_schedule(db, workspace_id, report, current_user.id, payload)
    return schedule


@router.get("/workspaces/{workspace_id}/reports/{report_id}/schedules", response_model=ReportScheduleListResponse)
def list_report_schedules_endpoint(
    workspace_id: uuid.UUID,
    report_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lists schedules attached to a specific report."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_VIEW)
    report = get_report(db, workspace_id, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    schedules = list_report_schedules(db, workspace_id, report_id)
    return ReportScheduleListResponse(items=schedules, total=len(schedules))


@router.patch("/workspaces/{workspace_id}/schedules/{schedule_id}", response_model=ReportScheduleResponse)
def update_schedule_endpoint(
    workspace_id: uuid.UUID,
    schedule_id: uuid.UUID,
    payload: ReportScheduleUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Updates schedule configuration, active state, or timezone."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_SCHEDULE)
    sched = db.query(ReportSchedule).filter(ReportSchedule.id == schedule_id, ReportSchedule.workspace_id == workspace_id).first()
    if not sched:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found.")

    updated = update_report_schedule(db, sched, payload)
    return updated


@router.delete("/workspaces/{workspace_id}/schedules/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_schedule_endpoint(
    workspace_id: uuid.UUID,
    schedule_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Deletes a report automation schedule."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_SCHEDULE)
    sched = db.query(ReportSchedule).filter(ReportSchedule.id == schedule_id, ReportSchedule.workspace_id == workspace_id).first()
    if not sched:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found.")

    delete_report_schedule(db, sched)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/workspaces/{workspace_id}/schedules/{schedule_id}/trigger", response_model=ReportStatusResponse)
def trigger_schedule_endpoint(
    workspace_id: uuid.UUID,
    schedule_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Manually triggers a scheduled report run."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.REPORT_SCHEDULE)
    sched = db.query(ReportSchedule).filter(ReportSchedule.id == schedule_id, ReportSchedule.workspace_id == workspace_id).first()
    if not sched:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found.")

    try:
        report = trigger_scheduled_report(db, sched)
        background_tasks.add_task(execute_report_generation_async, report.id, None, db.get_bind())
        return ReportStatusResponse(
            id=report.id,
            status=report.status,
            progress_stage=report.progress_stage,
            progress_percent=report.progress_percent,
            artifact_format=report.artifact_format,
            file_size_bytes=report.file_size_bytes,
            completed_at=report.completed_at,
            error_message=report.error_message,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=public_error(e))


# -----------------------------------------------------------------------------
# Direct Export Endpoints
# -----------------------------------------------------------------------------

@router.post("/workspaces/{workspace_id}/datasets/{dataset_id}/export/csv")
def export_dataset_csv_endpoint(
    workspace_id: uuid.UUID,
    dataset_id: uuid.UUID,
    payload: Optional[DatasetExportRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Exports raw or column-selected dataset to downloadable CSV."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.DATASET_EXPORT)
    ds = db.query(Dataset).filter(
        Dataset.id == dataset_id, Dataset.workspace_id == workspace_id, Dataset.is_deleted.is_(False)
    ).first()
    if not ds:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    cols = payload.columns if payload else None
    limit = payload.limit if payload else None
    try:
        csv_bytes = export_dataset_csv(db, workspace_id, dataset_id, ds.active_version, columns=cols, limit=limit)
        filename = f"{ds.display_name}_v{ds.active_version}.csv"
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers=attachment_headers(filename),
        )
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=public_error(e))


@router.post("/workspaces/{workspace_id}/anomaly/runs/{run_id}/export")
def export_anomaly_run_csv_endpoint(
    workspace_id: uuid.UUID,
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Exports flagged anomaly records for a detection run to CSV."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.ANOMALY_VIEW)
    from app.db.models.anomaly import AnomalyDetectionRun
    run = db.query(AnomalyDetectionRun).filter(AnomalyDetectionRun.id == run_id, AnomalyDetectionRun.workspace_id == workspace_id).first()
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Anomaly run not found.")

    csv_bytes = export_anomaly_run_csv(db, run_id)
    filename = f"anomalies_run_{str(run_id)[:8]}.csv"
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers=attachment_headers(filename),
    )


@router.post("/workspaces/{workspace_id}/forecasting/runs/{run_id}/export")
def export_forecast_run_csv_endpoint(
    workspace_id: uuid.UUID,
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Exports forecast prediction records and intervals to CSV."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.FORECAST_VIEW)
    from app.db.models.forecast import ForecastRun
    run = db.query(ForecastRun).filter(ForecastRun.id == run_id, ForecastRun.workspace_id == workspace_id).first()
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Forecast run not found.")

    csv_bytes = export_forecast_run_csv(db, run_id)
    filename = f"forecast_run_{str(run_id)[:8]}.csv"
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers=attachment_headers(filename),
    )


@router.post("/workspaces/{workspace_id}/ml/runs/{run_id}/export")
def export_ml_run_csv_endpoint(
    workspace_id: uuid.UUID,
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Exports AutoML candidate model leaderboard to CSV."""
    _verify_workspace_access(workspace_id, current_user, db, WorkspaceCapability.MODEL_VIEW)
    from app.db.models.ml import ModelTrainingRun
    run = db.query(ModelTrainingRun).filter(ModelTrainingRun.id == run_id, ModelTrainingRun.workspace_id == workspace_id).first()
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ML run not found.")

    csv_bytes = export_ml_run_csv(db, run_id)
    filename = f"ml_leaderboard_run_{str(run_id)[:8]}.csv"
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers=attachment_headers(filename),
    )
