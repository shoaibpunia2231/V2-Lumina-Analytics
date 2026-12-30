"""
Phase 8: Time-Series Forecasting REST API Endpoints

Provides endpoints for schema inspection, frequency detection, validation,
forecast model fitting, progress polling, metrics, and chart visualization payloads.
Strictly enforces workspace isolation and RBAC.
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
from app.db.models.dataset import Dataset
from app.db.models.forecast import (
    ForecastResultRecord,
    ForecastRun,
    ForecastRunStatus,
)
from app.db.models.membership import Membership, MembershipStatus
from app.db.models.user import User
from app.schemas.forecast import (
    ForecastResultRecordResponse,
    ForecastResultsPageResponse,
    ForecastRunRequest,
    ForecastRunResponse,
    ForecastSchemaResponse,
    ForecastValidationRequest,
    ForecastValidationResponse,
    ForecastVisualizationResponse,
)
from app.services.forecasting.engine import (
    execute_forecasting,
    launch_forecasting_async,
)
from app.services.forecasting.validator import (
    ForecastValidationError,
    inspect_dataset_forecasting_schema,
    validate_forecasting_request,
)
from app.services.profiling_service import _get_silver_parquet_path, _load_dataframe
from app.services.workspace_service import get_workspace_and_membership_for_user


router = APIRouter(tags=["forecasting"])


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
) -> Tuple[ForecastRun, Membership]:
    """Retrieves forecast run and validates workspace membership and permissions."""
    run = db.query(ForecastRun).filter(ForecastRun.id == run_id).first()
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Forecast run '{run_id}' not found or access denied.",
        )

    res = get_workspace_and_membership_for_user(
        workspace_id=run.workspace_id,
        user_id=user.id,
        db=db,
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Forecast run '{run_id}' not found or access denied.",
        )

    _, membership = res
    check_workspace_permission(membership.role, capability)
    return run, membership


# ─── 1. Schema Inspection & Validation ────────────────────────────────────────

@router.get(
    "/datasets/{dataset_id}/forecasting/schema",
    response_model=ForecastSchemaResponse,
    summary="Inspect dataset columns, inferred frequencies, and eligible targets",
)
def get_dataset_forecasting_schema(
    dataset_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset, _ = _get_dataset_and_verify_access(
        dataset_id=dataset_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.FORECAST_VIEW,
    )

    parquet_path = _get_silver_parquet_path(dataset)
    if not parquet_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dataset has no processed Silver Parquet artifact. Ingest or profile first.",
        )

    df, _, _ = _load_dataframe(parquet_path)
    return inspect_dataset_forecasting_schema(df)


@router.post(
    "/datasets/{dataset_id}/forecasting/validate",
    response_model=ForecastValidationResponse,
    summary="Validate proposed time-series forecasting configuration",
)
def validate_dataset_forecasting_config(
    dataset_id: uuid.UUID,
    payload: ForecastValidationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset, _ = _get_dataset_and_verify_access(
        dataset_id=dataset_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.FORECAST_VIEW,
    )

    parquet_path = _get_silver_parquet_path(dataset)
    if not parquet_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dataset has no processed Silver Parquet artifact.",
        )

    df, _, _ = _load_dataframe(parquet_path)
    res = validate_forecasting_request(
        df=df,
        timestamp_column=payload.timestamp_column,
        target_column=payload.target_column,
        algorithm=payload.algorithm,
        frequency=payload.frequency,
        forecast_horizon=payload.forecast_horizon,
        explanatory_columns=payload.explanatory_columns,
        configuration=payload.configuration,
    )
    return res


# ─── 2. Execution & Runs ──────────────────────────────────────────────────────

@router.post(
    "/datasets/{dataset_id}/forecasting/run",
    response_model=ForecastRunResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Trigger time-series forecasting run (sync or async)",
)
def start_forecasting_run(
    dataset_id: uuid.UUID,
    payload: ForecastRunRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset, _ = _get_dataset_and_verify_access(
        dataset_id=dataset_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.FORECAST_RUN,
    )

    parquet_path = _get_silver_parquet_path(dataset)
    if not parquet_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dataset has no processed Silver Parquet artifact.",
        )

    run = ForecastRun(
        workspace_id=dataset.workspace_id,
        dataset_id=dataset.id,
        dataset_version=dataset.active_version,
        created_by_id=current_user.id,
        timestamp_column=payload.timestamp_column,
        target_column=payload.target_column,
        explanatory_columns=payload.explanatory_columns or [],
        algorithm=payload.algorithm,
        frequency=payload.frequency or "D",
        forecast_horizon=payload.forecast_horizon,
        configuration=payload.configuration or {},
        status=ForecastRunStatus.QUEUED,
        progress=0.0,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    if payload.run_async:
        background_tasks.add_task(
            launch_forecasting_async,
            run_id=run.id,
            dataset_id=dataset.id,
            user_id=current_user.id,
        )
    else:
        try:
            execute_forecasting(
                db=db,
                run=run,
                dataset=dataset,
                user_id=current_user.id,
            )
            db.refresh(run)
        except ForecastValidationError as val_err:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"message": str(val_err), "errors": val_err.errors},
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Forecasting execution failed: {public_error(exc)}",
            )

    return run


@router.get(
    "/forecasting/runs",
    response_model=List[ForecastRunResponse],
    summary="List forecasting runs for workspace or dataset",
)
def list_forecasting_runs(
    workspace_id: Optional[uuid.UUID] = Query(None, description="Optional workspace filter"),
    dataset_id: Optional[uuid.UUID] = Query(None, description="Optional dataset filter"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(ForecastRun)
    if dataset_id:
        dataset, _ = _get_dataset_and_verify_access(
            dataset_id=dataset_id,
            user=current_user,
            db=db,
            capability=WorkspaceCapability.FORECAST_VIEW,
        )
        query = query.filter(ForecastRun.dataset_id == dataset.id)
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
        check_workspace_permission(membership.role, WorkspaceCapability.FORECAST_VIEW)
        query = query.filter(ForecastRun.workspace_id == workspace_id)
    else:
        from app.db.models.membership import Membership, MembershipStatus
        user_workspace_ids = [
            m.workspace_id
            for m in db.query(Membership.workspace_id).filter(
                Membership.user_id == current_user.id,
                Membership.status == MembershipStatus.ACTIVE,
            ).all()
        ]
        query = query.filter(ForecastRun.workspace_id.in_(user_workspace_ids))

    runs = query.order_by(ForecastRun.created_at.desc()).limit(100).all()
    return runs


@router.get(
    "/forecasting/runs/{run_id}",
    response_model=ForecastRunResponse,
    summary="Get status and metadata of a forecasting run",
)
def get_forecasting_run(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run, _ = _get_run_and_verify_access(
        run_id=run_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.FORECAST_VIEW,
    )
    return run


# ─── 3. Results, Metrics & Visualization ──────────────────────────────────────

@router.get(
    "/forecasting/runs/{run_id}/results",
    response_model=ForecastResultsPageResponse,
    summary="Get points of historical actuals and future predictions",
)
def get_forecasting_results(
    run_id: uuid.UUID,
    point_type: Optional[str] = Query(None, description="Filter: 'historical' or 'forecast'"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(100, ge=1, le=500, description="Page size"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run, _ = _get_run_and_verify_access(
        run_id=run_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.FORECAST_VIEW,
    )

    query = db.query(ForecastResultRecord).filter(ForecastResultRecord.run_id == run.id)
    if point_type:
        query = query.filter(ForecastResultRecord.point_type == point_type.lower().strip())

    total_points = query.count()
    offset = (page - 1) * page_size
    records = query.order_by(ForecastResultRecord.timestamp.asc()).offset(offset).limit(page_size).all()

    return ForecastResultsPageResponse(
        run_id=run.id,
        total_points=total_points,
        page=page,
        page_size=page_size,
        results=[ForecastResultRecordResponse.model_validate(r) for r in records],
    )


@router.get(
    "/forecasting/runs/{run_id}/metrics",
    response_model=Dict[str, Any],
    summary="Retrieve validation and test evaluation metrics",
)
def get_forecasting_metrics(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run, _ = _get_run_and_verify_access(
        run_id=run_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.FORECAST_VIEW,
    )
    return {
        "run_id": run.id,
        "algorithm": run.algorithm,
        "target_column": run.target_column,
        "evaluation_metrics": run.evaluation_metrics,
        "model_metadata": run.model_metadata,
    }


@router.get(
    "/forecasting/runs/{run_id}/visualization-data",
    response_model=ForecastVisualizationResponse,
    summary="Get chart series for historical data, forecast line, and prediction intervals",
)
def get_forecasting_visualization_data(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run, _ = _get_run_and_verify_access(
        run_id=run_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.FORECAST_VIEW,
    )

    records = db.query(ForecastResultRecord).filter(
        ForecastResultRecord.run_id == run.id
    ).order_by(ForecastResultRecord.timestamp.asc()).all()

    historical_series = []
    forecast_series = []

    for r in records:
        ts_str = r.timestamp.isoformat()
        if r.point_type == "historical":
            historical_series.append({
                "timestamp": ts_str,
                "actual": r.actual_value,
            })
        else:
            forecast_series.append({
                "timestamp": ts_str,
                "predicted": r.predicted_value,
                "lower_bound": r.lower_bound,
                "upper_bound": r.upper_bound,
            })

    return ForecastVisualizationResponse(
        run_id=run.id,
        algorithm=run.algorithm,
        frequency=run.frequency,
        forecast_horizon=run.forecast_horizon,
        evaluation_metrics=run.evaluation_metrics,
        historical_series=historical_series,
        forecast_series=forecast_series,
        model_metadata=run.model_metadata,
    )

