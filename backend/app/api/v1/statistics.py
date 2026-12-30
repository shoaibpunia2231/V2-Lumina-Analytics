"""
Phase 6: Statistical Analysis Endpoints

Provides REST API routes for statistical inference, hypothesis testing,
regression diagnostics, confidence intervals, group comparisons, and correlations.
All endpoints enforce:
- Multi-tenant workspace isolation (404 for cross-workspace/non-member access)
- RBAC permissions (ANALYTICS_RUN for mutations/executions, ANALYTICS_VIEW for reads)
- Dataset status validation (must be READY)
- Audit logging for all analysis actions
- Optional asynchronous offloading via BackgroundTasks
"""
from typing import List, Optional
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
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
from app.db.base import utc_now
from app.db.models.analysis import AnalysisResult, AnalysisStatus, AnalysisType
from app.db.models.dataset import Dataset, DatasetStatus
from app.db.models.user import User
from app.schemas.statistics import (
    ConfidenceIntervalsRequest,
    CorrelationAnalysisRequest,
    GeneralStatisticsRequest,
    GroupComparisonRequest,
    HypothesisTestRequest,
    RegressionAnalysisRequest,
    StatisticalAnalysisListResponse,
    StatisticalAnalysisResponse,
)
from app.services.audit_service import log_audit_event
from app.services.statistics.engine import (
    launch_statistical_analysis_async,
    run_statistical_analysis,
)
from app.services.workspace_service import get_workspace_and_membership_for_user

router = APIRouter(tags=["Statistics"])


def _handle_execution(
    dataset: Dataset,
    analysis_category: str,
    params: dict,
    async_execution: bool,
    background_tasks: BackgroundTasks,
    db: Session,
    current_user: User,
    meta: RequestMetadata,
    audit_action: str,
) -> AnalysisResult:
    """Helper to dispatch either synchronous execution or background queuing."""
    analysis_id = uuid.uuid4()

    if async_execution:
        # Create record in PENDING state
        record = AnalysisResult(
            id=analysis_id,
            dataset_id=dataset.id,
            workspace_id=dataset.workspace_id,
            created_by_id=current_user.id,
            analysis_type=AnalysisType.STATISTICAL,
            status=AnalysisStatus.PENDING,
            dataset_version=dataset.active_version,
            config={"analysis_category": analysis_category, **params},
            result=None,
            warnings=[],
            is_sampled=False,
            created_at=utc_now(),
        )
        db.add(record)
        db.commit()
        db.refresh(record)

        # Launch background task
        background_tasks.add_task(
            launch_statistical_analysis_async,
            analysis_id=analysis_id,
            dataset_id=dataset.id,
            analysis_category=analysis_category,
            params=params,
            user_id=current_user.id,
        )

        log_audit_event(
            db=db,
            action=audit_action,
            resource_type="analysis_result",
            workspace_id=dataset.workspace_id,
            actor_id=current_user.id,
            resource_id=str(analysis_id),
            correlation_id=meta.correlation_id,
            ip_address=meta.ip_address,
            user_agent=meta.user_agent,
            metadata={"status": "pending", "async": True, "category": analysis_category},
        )
        db.commit()
        return record

    # Synchronous execution
    try:
        record = run_statistical_analysis(
            dataset=dataset,
            analysis_category=analysis_category,
            params=params,
            db=db,
            user_id=current_user.id,
            record_id=analysis_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=public_error(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Statistical analysis failed: {public_error(e)}",
        )

    log_audit_event(
        db=db,
        action=audit_action,
        resource_type="analysis_result",
        workspace_id=dataset.workspace_id,
        actor_id=current_user.id,
        resource_id=str(record.id),
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
        metadata={"status": record.status, "duration": record.duration_seconds, "category": analysis_category},
    )
    db.commit()
    return record


# ──────────────────────────────────────────────
# 1. General Statistics & Retrieval
# ──────────────────────────────────────────────

@router.post(
    "/datasets/{dataset_id}/statistics",
    response_model=StatisticalAnalysisResponse,
    summary="Request general statistical analyses (descriptive or distribution fitting)",
)
def request_general_statistics(
    dataset_id: uuid.UUID,
    body: GeneralStatisticsRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
):
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=current_user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.ANALYTICS_RUN,
    )

    if dataset.status != DatasetStatus.READY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Dataset is not ready for statistical analysis. Current status: '{dataset.status}'.",
        )

    params = body.model_dump(exclude={"async_execution", "analysis_category"})
    return _handle_execution(
        dataset=dataset,
        analysis_category=body.analysis_category.value,
        params=params,
        async_execution=body.async_execution,
        background_tasks=background_tasks,
        db=db,
        current_user=current_user,
        meta=meta,
        audit_action=f"dataset:statistics_{body.analysis_category.value}",
    )


@router.get(
    "/datasets/{dataset_id}/statistics",
    response_model=StatisticalAnalysisListResponse,
    summary="Retrieve available saved statistical results for a dataset",
)
def get_dataset_statistics(
    dataset_id: uuid.UUID,
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status (pending, completed, failed)"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=current_user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.ANALYTICS_VIEW,
    )

    stmt = select(AnalysisResult).where(
        AnalysisResult.dataset_id == dataset.id,
        AnalysisResult.analysis_type == AnalysisType.STATISTICAL,
    )
    if status_filter:
        stmt = stmt.where(AnalysisResult.status == status_filter)

    total = db.query(AnalysisResult).filter(
        AnalysisResult.dataset_id == dataset.id,
        AnalysisResult.analysis_type == AnalysisType.STATISTICAL,
    ).count()

    stmt = stmt.order_by(desc(AnalysisResult.created_at)).offset(offset).limit(limit)
    items = db.execute(stmt).scalars().all()

    return StatisticalAnalysisListResponse(items=list(items), total=total)


@router.get(
    "/statistics/{analysis_id}",
    response_model=StatisticalAnalysisResponse,
    summary="Retrieve a particular analysis result by its ID",
)
def get_analysis_by_id(
    analysis_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = db.get(AnalysisResult, analysis_id)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Statistical analysis result not found.",
        )

    # Multi-tenancy verification: ensure user is a member of the result's workspace
    res = get_workspace_and_membership_for_user(
        db=db,
        workspace_id=record.workspace_id,
        user_id=current_user.id,
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Statistical analysis result not found.",
        )

    workspace, membership = res
    check_workspace_permission(membership.role, WorkspaceCapability.ANALYTICS_VIEW)

    return record


# ──────────────────────────────────────────────
# 2. Confidence Intervals
# ──────────────────────────────────────────────

@router.post(
    "/datasets/{dataset_id}/statistics/confidence-intervals",
    response_model=StatisticalAnalysisResponse,
    summary="Compute confidence intervals for means, proportions, differences, or bootstrap",
)
def compute_confidence_intervals(
    dataset_id: uuid.UUID,
    body: ConfidenceIntervalsRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
):
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=current_user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.ANALYTICS_RUN,
    )

    if dataset.status != DatasetStatus.READY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Dataset is not ready for analysis (status: '{dataset.status}').",
        )

    params = body.model_dump(exclude={"async_execution"})
    return _handle_execution(
        dataset=dataset,
        analysis_category="confidence_intervals",
        params=params,
        async_execution=body.async_execution,
        background_tasks=background_tasks,
        db=db,
        current_user=current_user,
        meta=meta,
        audit_action="dataset:statistics_confidence_interval",
    )


# ──────────────────────────────────────────────
# 3. Hypothesis Testing
# ──────────────────────────────────────────────

@router.post(
    "/datasets/{dataset_id}/statistics/hypothesis-tests",
    response_model=StatisticalAnalysisResponse,
    summary="Execute hypothesis test (t-test, ANOVA, chi-square, Wilcoxon, Mann-Whitney, etc.)",
)
def execute_hypothesis_test(
    dataset_id: uuid.UUID,
    body: HypothesisTestRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
):
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=current_user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.ANALYTICS_RUN,
    )

    if dataset.status != DatasetStatus.READY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Dataset is not ready for analysis (status: '{dataset.status}').",
        )

    params = body.model_dump(exclude={"async_execution"})
    params["alternative"] = body.alternative.value

    return _handle_execution(
        dataset=dataset,
        analysis_category="hypothesis_tests",
        params=params,
        async_execution=body.async_execution,
        background_tasks=background_tasks,
        db=db,
        current_user=current_user,
        meta=meta,
        audit_action=f"dataset:statistics_hypothesis_{body.test_type}",
    )


# ──────────────────────────────────────────────
# 4. Correlation Analysis
# ──────────────────────────────────────────────

@router.post(
    "/datasets/{dataset_id}/statistics/correlation",
    response_model=StatisticalAnalysisResponse,
    summary="Compute advanced correlation matrix with p-values, sample sizes, and CIs",
)
def execute_correlation_analysis(
    dataset_id: uuid.UUID,
    body: CorrelationAnalysisRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
):
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=current_user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.ANALYTICS_RUN,
    )

    if dataset.status != DatasetStatus.READY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Dataset is not ready for analysis (status: '{dataset.status}').",
        )

    params = body.model_dump(exclude={"async_execution"})
    params["method"] = body.method.value
    params["missing_policy"] = body.missing_policy.value

    return _handle_execution(
        dataset=dataset,
        analysis_category="correlation",
        params=params,
        async_execution=body.async_execution,
        background_tasks=background_tasks,
        db=db,
        current_user=current_user,
        meta=meta,
        audit_action=f"dataset:statistics_correlation_{body.method.value}",
    )


# ──────────────────────────────────────────────
# 5. Regression Diagnostics
# ──────────────────────────────────────────────

@router.post(
    "/datasets/{dataset_id}/statistics/regression",
    response_model=StatisticalAnalysisResponse,
    summary="Fit simple or multiple OLS linear regression with comprehensive diagnostics",
)
def execute_regression_analysis(
    dataset_id: uuid.UUID,
    body: RegressionAnalysisRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
):
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=current_user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.ANALYTICS_RUN,
    )

    if dataset.status != DatasetStatus.READY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Dataset is not ready for analysis (status: '{dataset.status}').",
        )

    params = body.model_dump(exclude={"async_execution"})

    return _handle_execution(
        dataset=dataset,
        analysis_category="regression",
        params=params,
        async_execution=body.async_execution,
        background_tasks=background_tasks,
        db=db,
        current_user=current_user,
        meta=meta,
        audit_action="dataset:statistics_regression",
    )


# ──────────────────────────────────────────────
# 6. Group Comparisons
# ──────────────────────────────────────────────

@router.post(
    "/datasets/{dataset_id}/statistics/group-comparisons",
    response_model=StatisticalAnalysisResponse,
    summary="Compare numerical measurements across groups (ANOVA / Kruskal-Wallis & post-hoc)",
)
def execute_group_comparisons(
    dataset_id: uuid.UUID,
    body: GroupComparisonRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
):
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=current_user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.ANALYTICS_RUN,
    )

    if dataset.status != DatasetStatus.READY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Dataset is not ready for analysis (status: '{dataset.status}').",
        )

    params = body.model_dump(exclude={"async_execution"})
    params["post_hoc_method"] = body.post_hoc_method.value

    return _handle_execution(
        dataset=dataset,
        analysis_category="group_comparisons",
        params=params,
        async_execution=body.async_execution,
        background_tasks=background_tasks,
        db=db,
        current_user=current_user,
        meta=meta,
        audit_action="dataset:statistics_group_comparison",
    )
