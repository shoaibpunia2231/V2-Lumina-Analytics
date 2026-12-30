"""
Phase 8: Anomaly Detection REST API Endpoints

Provides endpoints for schema inspection, pre-execution validation,
detection run execution, run status polling, paginated results, summaries,
and visualization payloads. Strictly enforces workspace isolation and RBAC.
"""
import uuid
from typing import Any, Dict, List, Optional, Tuple
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.errors import public_error
from app.api.deps import get_current_user, get_db
from app.core.logging import logger
from app.core.permissions import WorkspaceCapability, check_workspace_permission
from app.db.base import utc_now
from app.db.models.anomaly import (
    AnomalyDetectionRun,
    AnomalyResultRecord,
    AnomalyRunStatus,
)
from app.db.models.dataset import Dataset
from app.db.models.membership import Membership
from app.db.models.user import User
from app.schemas.anomaly import (
    AnomalyDetectionRunResponse,
    AnomalyResultRecordResponse,
    AnomalyResultsPageResponse,
    AnomalyRunRequest,
    AnomalySchemaResponse,
    AnomalyValidationRequest,
    AnomalyValidationResponse,
    AnomalyVisualizationResponse,
)
from app.services.anomaly.engine import (
    execute_anomaly_detection,
    launch_anomaly_detection_async,
)
from app.services.anomaly.validator import (
    AnomalyValidationError,
    inspect_dataset_anomaly_schema,
    validate_anomaly_detection_request,
)
from app.services.profiling_service import _get_silver_parquet_path, _load_dataframe
from app.services.workspace_service import get_workspace_and_membership_for_user


router = APIRouter(tags=["anomaly-detection"])


def _get_dataset_and_verify_access(
    dataset_id: uuid.UUID,
    user: User,
    db: Session,
    capability: WorkspaceCapability,
) -> Tuple[Dataset, Membership]:
    """Retrieves dataset and validates workspace membership and permissions."""
    dataset = db.query(Dataset).filter(
        Dataset.id == dataset_id,
        Dataset.is_deleted.is_(False),
    ).first()

    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found or access denied.",
        )

    res = get_workspace_and_membership_for_user(
        workspace_id=dataset.workspace_id,
        user_id=user.id,
        db=db,
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found or access denied.",
        )

    _, membership = res
    check_workspace_permission(membership.role, capability)
    return dataset, membership


def _get_run_and_verify_access(
    run_id: uuid.UUID,
    user: User,
    db: Session,
    capability: WorkspaceCapability,
) -> Tuple[AnomalyDetectionRun, Membership]:
    """Retrieves anomaly run and validates workspace membership and permissions."""
    run = db.query(AnomalyDetectionRun).filter(AnomalyDetectionRun.id == run_id).first()
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Anomaly detection run '{run_id}' not found or access denied.",
        )

    res = get_workspace_and_membership_for_user(
        workspace_id=run.workspace_id,
        user_id=user.id,
        db=db,
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Anomaly detection run '{run_id}' not found or access denied.",
        )

    _, membership = res
    check_workspace_permission(membership.role, capability)
    return run, membership


# ─── 1. Schema Inspection & Validation ────────────────────────────────────────

@router.get(
    "/datasets/{dataset_id}/anomaly-detection/schema",
    response_model=AnomalySchemaResponse,
    summary="Inspect dataset columns and eligible features for anomaly detection",
)
def get_dataset_anomaly_schema(
    dataset_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset, _ = _get_dataset_and_verify_access(
        dataset_id=dataset_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.ANOMALY_VIEW,
    )

    parquet_path = _get_silver_parquet_path(dataset)
    if not parquet_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dataset has no processed Silver Parquet artifact. Ingest or profile first.",
        )

    df, _, _ = _load_dataframe(parquet_path)
    return inspect_dataset_anomaly_schema(df)


@router.post(
    "/datasets/{dataset_id}/anomaly-detection/validate",
    response_model=AnomalyValidationResponse,
    summary="Validate proposed anomaly detection configuration",
)
def validate_dataset_anomaly_config(
    dataset_id: uuid.UUID,
    payload: AnomalyValidationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset, _ = _get_dataset_and_verify_access(
        dataset_id=dataset_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.ANOMALY_VIEW,
    )

    parquet_path = _get_silver_parquet_path(dataset)
    if not parquet_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dataset has no processed Silver Parquet artifact.",
        )

    df, _, _ = _load_dataframe(parquet_path)
    res = validate_anomaly_detection_request(
        df=df,
        algorithm=payload.algorithm,
        selected_features=payload.selected_features,
        timestamp_column=payload.timestamp_column,
        configuration=payload.configuration,
    )
    return res


# ─── 2. Execution & Runs ──────────────────────────────────────────────────────

@router.post(
    "/datasets/{dataset_id}/anomaly-detection/run",
    response_model=AnomalyDetectionRunResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Trigger anomaly detection run (sync or async)",
)
def start_anomaly_detection_run(
    dataset_id: uuid.UUID,
    payload: AnomalyRunRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset, _ = _get_dataset_and_verify_access(
        dataset_id=dataset_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.ANOMALY_RUN,
    )

    parquet_path = _get_silver_parquet_path(dataset)
    if not parquet_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dataset has no processed Silver Parquet artifact.",
        )

    run = AnomalyDetectionRun(
        workspace_id=dataset.workspace_id,
        dataset_id=dataset.id,
        dataset_version=dataset.active_version,
        created_by_id=current_user.id,
        algorithm=payload.algorithm,
        selected_features=payload.selected_features or [],
        timestamp_column=payload.timestamp_column,
        configuration=payload.configuration or {},
        status=AnomalyRunStatus.QUEUED,
        progress=0.0,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    if payload.run_async:
        background_tasks.add_task(
            launch_anomaly_detection_async,
            run_id=run.id,
            dataset_id=dataset.id,
            user_id=current_user.id,
        )
    else:
        try:
            execute_anomaly_detection(
                db=db,
                run=run,
                dataset=dataset,
                user_id=current_user.id,
            )
            db.refresh(run)
        except AnomalyValidationError as val_err:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"message": str(val_err), "errors": val_err.errors},
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Anomaly detection execution failed: {public_error(exc)}",
            )

    return run


@router.get(
    "/anomaly-detection/runs",
    response_model=List[AnomalyDetectionRunResponse],
    summary="List anomaly detection runs for workspace or dataset",
)
def list_anomaly_runs(
    workspace_id: Optional[uuid.UUID] = Query(None, description="Optional workspace filter"),
    dataset_id: Optional[uuid.UUID] = Query(None, description="Optional dataset filter"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(AnomalyDetectionRun)
    if dataset_id:
        dataset, _ = _get_dataset_and_verify_access(
            dataset_id=dataset_id,
            user=current_user,
            db=db,
            capability=WorkspaceCapability.ANOMALY_VIEW,
        )
        query = query.filter(AnomalyDetectionRun.dataset_id == dataset.id)
    elif workspace_id:
        res = get_workspace_and_membership_for_user(
            workspace_id=workspace_id,
            user_id=current_user.id,
            db=db,
        )
        if not res:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Workspace not found or access denied.",
            )
        _, membership = res
        check_workspace_permission(membership.role, WorkspaceCapability.ANOMALY_VIEW)
        query = query.filter(AnomalyDetectionRun.workspace_id == workspace_id)
    else:
        # Default: user workspaces
        from app.db.models.membership import Membership, MembershipStatus
        user_workspace_ids = [
            m.workspace_id
            for m in db.query(Membership.workspace_id).filter(
                Membership.user_id == current_user.id,
                Membership.status == MembershipStatus.ACTIVE,
            ).all()
        ]
        query = query.filter(AnomalyDetectionRun.workspace_id.in_(user_workspace_ids))

    runs = query.order_by(AnomalyDetectionRun.created_at.desc()).limit(100).all()
    return runs


@router.get(
    "/anomaly-detection/runs/{run_id}",
    response_model=AnomalyDetectionRunResponse,
    summary="Get status and details of an anomaly detection run",
)
def get_anomaly_run(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run, _ = _get_run_and_verify_access(
        run_id=run_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.ANOMALY_VIEW,
    )
    return run


# ─── 3. Results, Summary & Visualizations ──────────────────────────────────────

@router.get(
    "/anomaly-detection/runs/{run_id}/results",
    response_model=AnomalyResultsPageResponse,
    summary="Get paginated anomaly records with optional severity filtering",
)
def get_anomaly_results(
    run_id: uuid.UUID,
    severity: Optional[str] = Query(None, description="Optional severity filter ('high', 'medium', 'low')"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=200, description="Page size"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run, _ = _get_run_and_verify_access(
        run_id=run_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.ANOMALY_VIEW,
    )

    query = db.query(AnomalyResultRecord).filter(AnomalyResultRecord.run_id == run.id)
    if severity:
        query = query.filter(AnomalyResultRecord.severity == severity.lower().strip())

    total_records = query.count()
    offset = (page - 1) * page_size
    records = query.order_by(AnomalyResultRecord.anomaly_score.desc()).offset(offset).limit(page_size).all()

    return AnomalyResultsPageResponse(
        run_id=run.id,
        total_records=total_records,
        page=page,
        page_size=page_size,
        results=[AnomalyResultRecordResponse.model_validate(r) for r in records],
    )


@router.get(
    "/anomaly-detection/runs/{run_id}/summary",
    response_model=Dict[str, Any],
    summary="Get aggregated anomaly summary statistics and feature breakdown",
)
def get_anomaly_summary(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run, _ = _get_run_and_verify_access(
        run_id=run_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.ANOMALY_VIEW,
    )
    return {
        "run_id": run.id,
        "algorithm": run.algorithm,
        "status": run.status,
        "total_observations": run.total_observations,
        "anomaly_count": run.anomaly_count,
        "anomaly_percentage": run.anomaly_percentage,
        "summary": run.summary,
    }


@router.get(
    "/anomaly-detection/runs/{run_id}/visualization-data",
    response_model=AnomalyVisualizationResponse,
    summary="Get chart-ready anomaly distributions and top records",
)
def get_anomaly_visualization_data(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run, _ = _get_run_and_verify_access(
        run_id=run_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.ANOMALY_VIEW,
    )

    top_records = db.query(AnomalyResultRecord).filter(
        AnomalyResultRecord.run_id == run.id
    ).order_by(AnomalyResultRecord.anomaly_score.desc()).limit(20).all()

    summary = run.summary or {}
    severity_counts = summary.get("severity_counts", {"high": 0, "medium": 0, "low": 0})
    score_histogram = summary.get("score_histogram", [])
    feature_summaries = summary.get("feature_summaries", [])
    time_series_summary = summary.get("time_series_summary")
    warnings = summary.get("warnings", [])

    return AnomalyVisualizationResponse(
        run_id=run.id,
        total_observations=run.total_observations,
        anomaly_count=run.anomaly_count,
        normal_count=run.total_observations - run.anomaly_count,
        anomaly_percentage=run.anomaly_percentage,
        severity_counts=severity_counts,
        score_histogram=score_histogram,
        feature_summaries=feature_summaries,
        time_series_summary=time_series_summary,
        top_flagged_records=[AnomalyResultRecordResponse.model_validate(r) for r in top_records],
        warnings=warnings,
    )

