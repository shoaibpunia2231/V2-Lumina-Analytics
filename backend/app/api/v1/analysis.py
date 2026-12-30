"""
Phase 4: Data Profiling, Quality, and EDA Endpoints

All analysis routes are scoped to /api/v1/datasets/{dataset_id}/ and enforce:
- Multi-tenant isolation (returns 404 for non-members / cross-tenant probes)
- Role-based capabilities (ANALYTICS_RUN for mutations/executions, ANALYTICS_VIEW for reads)
- Dataset status validation (must be READY)
- Audit logging for all analysis executions
- Safe offloading to worker threads via asyncio.to_thread()
"""
import asyncio
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import public_error
from app.api.deps import (
    RequestMetadata,
    get_current_user,
    get_db,
    get_request_metadata,
)
from app.api.v1.datasets import _resolve_dataset_and_verify_access
from app.core.permissions import WorkspaceCapability
from app.db.models.analysis import AnalysisResult, AnalysisStatus, AnalysisType
from app.db.models.dataset import Dataset, DatasetStatus
from app.db.models.user import User
from app.schemas.analysis import (
    CorrelationRequest,
    DatasetProfileResult,
    DistributionRequest,
    EdaRequest,
    EdaResultResponse,
    ProfileRequest,
    QualityAssessmentResult,
    QualityCheckRequest,
    QualityCheckResult,
    RelationshipRequest,
)
from app.services.audit_service import log_audit_event
from app.services.eda_service import (
    compute_correlation,
    compute_distribution,
    compute_relationship,
    run_eda,
)
from app.services.profiling_service import profile_dataset
from app.services.quality_service import assess_data_quality

router = APIRouter(prefix="/datasets/{dataset_id}", tags=["Analysis"])


# ──────────────────────────────────────────────
# 1. Dataset Profiling
# ──────────────────────────────────────────────

@router.post(
    "/profile",
    response_model=DatasetProfileResult,
    summary="Run dataset profiling",
)
async def run_dataset_profiling(
    dataset_id: uuid.UUID,
    body: Optional[ProfileRequest] = None,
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
            detail=f"Dataset is not ready for profiling. Current status: '{dataset.status}'.",
        )

    columns = body.columns if body else None
    force_refresh = body.force_refresh if body else False

    # Check for valid cached profiling result
    if not force_refresh and not columns:
        stmt = (
            select(AnalysisResult)
            .where(
                AnalysisResult.dataset_id == dataset.id,
                AnalysisResult.analysis_type == AnalysisType.PROFILING,
                AnalysisResult.status == AnalysisStatus.COMPLETED,
                AnalysisResult.dataset_version == dataset.active_version,
            )
            .order_by(AnalysisResult.created_at.desc())
            .limit(1)
        )
        cached = db.execute(stmt).scalar_one_or_none()
        if cached and cached.result:
            return DatasetProfileResult(
                dataset_id=dataset.id,
                dataset_version=dataset.active_version,
                status="completed",
                profiled_at=cached.created_at,
                **cached.result,
            )

    # Execute profiling in worker thread
    try:
        metrics = await asyncio.to_thread(profile_dataset, dataset, columns)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=public_error(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Profiling failed: {public_error(e)}",
        )

    # Persist analysis result
    record = AnalysisResult(
        dataset_id=dataset.id,
        workspace_id=dataset.workspace_id,
        created_by_id=current_user.id,
        analysis_type=AnalysisType.PROFILING,
        status=AnalysisStatus.COMPLETED,
        dataset_version=dataset.active_version,
        config=body.model_dump(exclude_unset=True) if body else None,
        result=metrics,
        warnings=metrics.get("warnings"),
        is_sampled=metrics.get("is_sampled", False),
        sample_size=metrics.get("sample_size"),
        duration_seconds=metrics.get("duration_seconds"),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    log_audit_event(
        db=db,
        action="dataset:profile",
        resource_type="dataset",
        workspace_id=dataset.workspace_id,
        actor_id=current_user.id,
        resource_id=str(dataset.id),
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
        metadata={
            "columns_profiled": len(metrics.get("columns", [])),
            "is_sampled": metrics.get("is_sampled", False),
            "duration_seconds": metrics.get("duration_seconds"),
        },
    )
    db.commit()

    return DatasetProfileResult(
        dataset_id=dataset.id,
        dataset_version=dataset.active_version,
        status="completed",
        profiled_at=record.created_at,
        **metrics,
    )


@router.get(
    "/profile",
    response_model=DatasetProfileResult,
    summary="Get latest dataset profiling result",
)
def get_dataset_profiling(
    dataset_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=current_user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.ANALYTICS_VIEW,
    )

    stmt = (
        select(AnalysisResult)
        .where(
            AnalysisResult.dataset_id == dataset.id,
            AnalysisResult.analysis_type == AnalysisType.PROFILING,
            AnalysisResult.status == AnalysisStatus.COMPLETED,
        )
        .order_by(AnalysisResult.created_at.desc())
        .limit(1)
    )
    latest = db.execute(stmt).scalar_one_or_none()
    if not latest or not latest.result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No profiling results found for this dataset. Please run profiling first.",
        )

    return DatasetProfileResult(
        dataset_id=dataset.id,
        dataset_version=latest.dataset_version,
        status="completed",
        profiled_at=latest.created_at,
        **latest.result,
    )


# ──────────────────────────────────────────────
# 2. Data Quality Assessment
# ──────────────────────────────────────────────

@router.post(
    "/quality/checks",
    response_model=QualityAssessmentResult,
    summary="Run data quality assessment checks",
)
async def run_quality_assessment(
    dataset_id: uuid.UUID,
    body: Optional[QualityCheckRequest] = None,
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
            detail=f"Dataset is not ready for quality assessment. Current status: '{dataset.status}'.",
        )

    categories = body.categories if body else None
    force_refresh = body.force_refresh if body else False

    # Check for cached assessment
    if not force_refresh and not categories:
        stmt = (
            select(AnalysisResult)
            .where(
                AnalysisResult.dataset_id == dataset.id,
                AnalysisResult.analysis_type == AnalysisType.QUALITY,
                AnalysisResult.status == AnalysisStatus.COMPLETED,
                AnalysisResult.dataset_version == dataset.active_version,
            )
            .order_by(AnalysisResult.created_at.desc())
            .limit(1)
        )
        cached = db.execute(stmt).scalar_one_or_none()
        if cached and cached.result:
            return QualityAssessmentResult(
                dataset_id=dataset.id,
                dataset_version=dataset.active_version,
                status="completed",
                assessed_at=cached.created_at,
                **cached.result,
            )

    try:
        quality_res = await asyncio.to_thread(assess_data_quality, dataset, categories)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=public_error(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Quality assessment failed: {public_error(e)}",
        )

    record = AnalysisResult(
        dataset_id=dataset.id,
        workspace_id=dataset.workspace_id,
        created_by_id=current_user.id,
        analysis_type=AnalysisType.QUALITY,
        status=AnalysisStatus.COMPLETED,
        dataset_version=dataset.active_version,
        config=body.model_dump(exclude_unset=True) if body else None,
        result=quality_res,
        warnings=quality_res.get("analysis_warnings"),
        is_sampled=quality_res.get("is_sampled", False),
        sample_size=quality_res.get("sample_size"),
        duration_seconds=quality_res.get("duration_seconds"),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    log_audit_event(
        db=db,
        action="dataset:quality_assessment",
        resource_type="dataset",
        workspace_id=dataset.workspace_id,
        actor_id=current_user.id,
        resource_id=str(dataset.id),
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
        metadata={
            "total_checks": quality_res.get("total_checks", 0),
            "passed": quality_res.get("passed", 0),
            "warnings": quality_res.get("warnings", 0),
            "failed": quality_res.get("failed", 0),
        },
    )
    db.commit()

    return QualityAssessmentResult(
        dataset_id=dataset.id,
        dataset_version=dataset.active_version,
        status="completed",
        assessed_at=record.created_at,
        **quality_res,
    )


@router.get(
    "/quality",
    response_model=QualityAssessmentResult,
    summary="Get latest data quality assessment",
)
def get_quality_assessment(
    dataset_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=current_user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.ANALYTICS_VIEW,
    )

    stmt = (
        select(AnalysisResult)
        .where(
            AnalysisResult.dataset_id == dataset.id,
            AnalysisResult.analysis_type == AnalysisType.QUALITY,
            AnalysisResult.status == AnalysisStatus.COMPLETED,
        )
        .order_by(AnalysisResult.created_at.desc())
        .limit(1)
    )
    latest = db.execute(stmt).scalar_one_or_none()
    if not latest or not latest.result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No quality assessment results found for this dataset. Please run quality checks first.",
        )

    return QualityAssessmentResult(
        dataset_id=dataset.id,
        dataset_version=latest.dataset_version,
        status="completed",
        assessed_at=latest.created_at,
        **latest.result,
    )


@router.get(
    "/quality/checks",
    response_model=List[QualityCheckResult],
    summary="List individual quality check results with optional filtering",
)
def list_quality_checks(
    dataset_id: uuid.UUID,
    category: Optional[str] = Query(None, description="Filter by category (completeness, uniqueness, validity, consistency, outliers)"),
    check_status: Optional[str] = Query(None, alias="status", description="Filter by status (pass, warning, fail, not_applicable)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=current_user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.ANALYTICS_VIEW,
    )

    stmt = (
        select(AnalysisResult)
        .where(
            AnalysisResult.dataset_id == dataset.id,
            AnalysisResult.analysis_type == AnalysisType.QUALITY,
            AnalysisResult.status == AnalysisStatus.COMPLETED,
        )
        .order_by(AnalysisResult.created_at.desc())
        .limit(1)
    )
    latest = db.execute(stmt).scalar_one_or_none()
    if not latest or not latest.result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No quality assessment results found for this dataset. Please run quality checks first.",
        )

    checks = latest.result.get("checks", [])
    if category:
        checks = [c for c in checks if c.get("category") == category.lower()]
    if check_status:
        checks = [c for c in checks if c.get("status") == check_status.lower()]

    return checks


# ──────────────────────────────────────────────
# 3. Exploratory Data Analysis (EDA)
# ──────────────────────────────────────────────

@router.post(
    "/eda",
    response_model=EdaResultResponse,
    summary="Run exploratory data analysis suite",
)
async def run_exploratory_analysis(
    dataset_id: uuid.UUID,
    body: EdaRequest,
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
            detail=f"Dataset is not ready for EDA. Current status: '{dataset.status}'.",
        )

    try:
        eda_res = await asyncio.to_thread(
            run_eda, dataset, body.analysis_type, body.columns, body.config
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=public_error(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"EDA execution failed: {public_error(e)}",
        )

    record = AnalysisResult(
        dataset_id=dataset.id,
        workspace_id=dataset.workspace_id,
        created_by_id=current_user.id,
        analysis_type=AnalysisType.EDA,
        status=AnalysisStatus.COMPLETED,
        dataset_version=dataset.active_version,
        config=body.model_dump(exclude_unset=True),
        result=eda_res,
        warnings=eda_res.get("warnings"),
        is_sampled=eda_res.get("is_sampled", False),
        sample_size=eda_res.get("sample_size"),
        duration_seconds=eda_res.get("duration_seconds"),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    log_audit_event(
        db=db,
        action="dataset:eda",
        resource_type="dataset",
        workspace_id=dataset.workspace_id,
        actor_id=current_user.id,
        resource_id=str(dataset.id),
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
        metadata={
            "analysis_type": body.analysis_type,
            "charts_count": len(eda_res.get("charts", [])),
            "duration_seconds": eda_res.get("duration_seconds"),
        },
    )
    db.commit()

    return EdaResultResponse(
        dataset_id=dataset.id,
        dataset_version=dataset.active_version,
        analysis_type=body.analysis_type,
        status="completed",
        charts=eda_res.get("charts", []),
        summary=eda_res.get("summary"),
        is_sampled=eda_res.get("is_sampled", False),
        sample_size=eda_res.get("sample_size"),
        created_at=record.created_at,
        duration_seconds=eda_res.get("duration_seconds"),
        warnings=eda_res.get("warnings", []),
    )


@router.get(
    "/eda",
    response_model=EdaResultResponse,
    summary="Get latest EDA analysis result",
)
def get_eda_analysis(
    dataset_id: uuid.UUID,
    analysis_type: Optional[str] = Query(None, description="Optional filter by analysis_type (summary, univariate, bivariate, correlation)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=current_user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.ANALYTICS_VIEW,
    )

    stmt = (
        select(AnalysisResult)
        .where(
            AnalysisResult.dataset_id == dataset.id,
            AnalysisResult.analysis_type == AnalysisType.EDA,
            AnalysisResult.status == AnalysisStatus.COMPLETED,
        )
    )
    if analysis_type:
        stmt = stmt.where(AnalysisResult.config["analysis_type"].astext == analysis_type)

    stmt = stmt.order_by(AnalysisResult.created_at.desc()).limit(1)
    latest = db.execute(stmt).scalar_one_or_none()

    if not latest or not latest.result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No EDA results found for this dataset.",
        )

    res_data = latest.result
    return EdaResultResponse(
        dataset_id=dataset.id,
        dataset_version=latest.dataset_version,
        analysis_type=res_data.get("analysis_type", "eda"),
        status="completed",
        charts=res_data.get("charts", []),
        summary=res_data.get("summary"),
        is_sampled=latest.is_sampled,
        sample_size=latest.sample_size,
        created_at=latest.created_at,
        duration_seconds=latest.duration_seconds,
        warnings=latest.warnings or [],
    )


@router.post(
    "/eda/correlation",
    response_model=EdaResultResponse,
    summary="Run correlation analysis (Pearson / Spearman)",
)
async def run_correlation_analysis(
    dataset_id: uuid.UUID,
    body: Optional[CorrelationRequest] = None,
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
            detail=f"Dataset is not ready for correlation analysis. Current status: '{dataset.status}'.",
        )

    cols = body.columns if body else None
    method = body.method if body else "pearson"

    try:
        corr_res = await asyncio.to_thread(compute_correlation, dataset, cols, method)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=public_error(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Correlation analysis failed: {public_error(e)}",
        )

    record = AnalysisResult(
        dataset_id=dataset.id,
        workspace_id=dataset.workspace_id,
        created_by_id=current_user.id,
        analysis_type=AnalysisType.EDA,
        status=AnalysisStatus.COMPLETED,
        dataset_version=dataset.active_version,
        config={"analysis_type": "correlation", "columns": cols, "method": method},
        result=corr_res,
        warnings=corr_res.get("warnings"),
        is_sampled=corr_res.get("is_sampled", False),
        sample_size=corr_res.get("sample_size"),
        duration_seconds=corr_res.get("duration_seconds"),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    log_audit_event(
        db=db,
        action="dataset:eda_correlation",
        resource_type="dataset",
        workspace_id=dataset.workspace_id,
        actor_id=current_user.id,
        resource_id=str(dataset.id),
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
        metadata={"method": method, "columns_count": corr_res.get("summary", {}).get("column_count")},
    )
    db.commit()

    return EdaResultResponse(
        dataset_id=dataset.id,
        dataset_version=dataset.active_version,
        analysis_type="correlation",
        status="completed",
        charts=corr_res.get("charts", []),
        summary=corr_res.get("summary"),
        is_sampled=corr_res.get("is_sampled", False),
        sample_size=corr_res.get("sample_size"),
        created_at=record.created_at,
        duration_seconds=corr_res.get("duration_seconds"),
        warnings=corr_res.get("warnings", []),
    )


@router.post(
    "/eda/distribution",
    response_model=EdaResultResponse,
    summary="Run column distribution analysis (histogram / boxplot / bar)",
)
async def run_distribution_analysis(
    dataset_id: uuid.UUID,
    body: DistributionRequest,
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
            detail=f"Dataset is not ready for distribution analysis. Current status: '{dataset.status}'.",
        )

    try:
        dist_res = await asyncio.to_thread(
            compute_distribution, dataset, body.column, body.bins, body.top_n
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=public_error(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Distribution analysis failed: {public_error(e)}",
        )

    record = AnalysisResult(
        dataset_id=dataset.id,
        workspace_id=dataset.workspace_id,
        created_by_id=current_user.id,
        analysis_type=AnalysisType.EDA,
        status=AnalysisStatus.COMPLETED,
        dataset_version=dataset.active_version,
        config={"analysis_type": "distribution", **body.model_dump()},
        result=dist_res,
        warnings=dist_res.get("warnings"),
        is_sampled=dist_res.get("is_sampled", False),
        sample_size=dist_res.get("sample_size"),
        duration_seconds=dist_res.get("duration_seconds"),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    log_audit_event(
        db=db,
        action="dataset:eda_distribution",
        resource_type="dataset",
        workspace_id=dataset.workspace_id,
        actor_id=current_user.id,
        resource_id=str(dataset.id),
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
        metadata={"column": body.column},
    )
    db.commit()

    return EdaResultResponse(
        dataset_id=dataset.id,
        dataset_version=dataset.active_version,
        analysis_type="distribution",
        status="completed",
        charts=dist_res.get("charts", []),
        summary=dist_res.get("summary"),
        is_sampled=dist_res.get("is_sampled", False),
        sample_size=dist_res.get("sample_size"),
        created_at=record.created_at,
        duration_seconds=dist_res.get("duration_seconds"),
        warnings=dist_res.get("warnings", []),
    )


@router.post(
    "/eda/relationship",
    response_model=EdaResultResponse,
    summary="Run bivariate relationship analysis (scatter / boxplot / crosstab / timeseries)",
)
async def run_relationship_analysis(
    dataset_id: uuid.UUID,
    body: RelationshipRequest,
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
            detail=f"Dataset is not ready for relationship analysis. Current status: '{dataset.status}'.",
        )

    try:
        rel_res = await asyncio.to_thread(
            compute_relationship, dataset, body.column_x, body.column_y, body.sample_size
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=public_error(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Relationship analysis failed: {public_error(e)}",
        )

    record = AnalysisResult(
        dataset_id=dataset.id,
        workspace_id=dataset.workspace_id,
        created_by_id=current_user.id,
        analysis_type=AnalysisType.EDA,
        status=AnalysisStatus.COMPLETED,
        dataset_version=dataset.active_version,
        config={"analysis_type": "relationship", **body.model_dump()},
        result=rel_res,
        warnings=rel_res.get("warnings"),
        is_sampled=rel_res.get("is_sampled", False),
        sample_size=rel_res.get("sample_size"),
        duration_seconds=rel_res.get("duration_seconds"),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    log_audit_event(
        db=db,
        action="dataset:eda_relationship",
        resource_type="dataset",
        workspace_id=dataset.workspace_id,
        actor_id=current_user.id,
        resource_id=str(dataset.id),
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
        metadata={"column_x": body.column_x, "column_y": body.column_y},
    )
    db.commit()

    return EdaResultResponse(
        dataset_id=dataset.id,
        dataset_version=dataset.active_version,
        analysis_type="relationship",
        status="completed",
        charts=rel_res.get("charts", []),
        summary=rel_res.get("summary"),
        is_sampled=rel_res.get("is_sampled", False),
        sample_size=rel_res.get("sample_size"),
        created_at=record.created_at,
        duration_seconds=rel_res.get("duration_seconds"),
        warnings=rel_res.get("warnings", []),
    )
