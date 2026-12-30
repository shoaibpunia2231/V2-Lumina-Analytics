from typing import List, Optional
import uuid

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.downloads import attachment_headers
from app.api.deps import (
    RequestMetadata,
    WorkspaceContext,
    get_current_user,
    get_db,
    get_request_metadata,
    get_workspace_context,
    require_capability,
)
from app.core.csrf import validate_csrf
from app.core.permissions import (
    WorkspaceCapability,
    check_workspace_permission,
    has_workspace_permission,
)
from app.db.models.dataset import Dataset
from app.db.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.dataset import (
    DatasetDetailResponse,
    DatasetLineageResponse,
    DatasetListResponse,
    DatasetPreviewResponse,
    DatasetResponse,
    DatasetSchemaResponse,
    DatasetStatusResponse,
    DatasetUpdateRequest,
    LakehouseArtifactResponse,
    StorageQuotaResponse,
)
from app.services.audit_service import log_audit_event
from app.services.dataset_service import (
    delete_dataset,
    get_dataset_preview,
    get_workspace_dataset,
    get_workspace_storage_quota,
    get_workspace_storage_usage,
    ingest_dataset_stream,
    list_workspace_datasets,
    update_dataset_metadata,
)
from app.services.latest_results import latest_quality_scores
from app.services.storage import get_storage_service
from app.services.workspace_service import get_workspace_and_membership_for_user, get_user_workspaces

router = APIRouter(tags=["Datasets"])


def _resolve_dataset_and_verify_access(
    db: Session,
    user: User,
    dataset_id: uuid.UUID,
    required_capability: WorkspaceCapability,
    explicit_workspace_id: Optional[uuid.UUID] = None,
) -> Dataset:
    """
    Core Tenant Isolation Helper:
    1. Looks up the dataset.
    2. Verifies the authenticated user is an active member of the dataset's workspace.
    3. If explicit_workspace_id is provided, verifies it matches.
    4. Enforces the required RBAC capability.
    Returns 404 on any mismatch or non-membership to prevent tenant ID-probing attacks.
    """
    dataset = db.get(Dataset, dataset_id)
    if not dataset or dataset.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found or access denied.",
        )

    if explicit_workspace_id and dataset.workspace_id != explicit_workspace_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found or access denied.",
        )

    res = get_workspace_and_membership_for_user(
        db=db,
        workspace_id=dataset.workspace_id,
        user_id=user.id,
    )
    if not res:
        # Cross-tenant attempt or non-member: return 404 to avoid leaking existence
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found or access denied.",
        )

    workspace, membership = res
    check_workspace_permission(membership.role, required_capability)
    return dataset


# --- Upload and Listing ---

@router.post(
    "/datasets",
    response_model=DatasetDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a new dataset to an authorized workspace",
)
@router.post(
    "/datasets/upload",
    response_model=DatasetDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a new dataset to an authorized workspace (alias)",
    include_in_schema=False,
)
def upload_dataset(
    workspace_id: Optional[uuid.UUID] = Form(None, description="Target workspace ID (defaults to primary user workspace)"),
    file: UploadFile = File(..., description="Tabular data file (CSV, XLSX, JSON, Parquet)"),
    tier: Optional[str] = Form("Bronze", description="Target Medallion tier"),
    user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
    db: Session = Depends(get_db),
):
    """
    Multipart streaming dataset upload with tenant verification,
    magic byte format inspection, storage quota check, and Bronze -> Silver Parquet transformation.
    """
    # 0. Resolve default workspace if omitted
    if workspace_id is None:
        user_ws = get_user_workspaces(db=db, user_id=user.id)
        if user_ws:
            workspace_id = user_ws[0]["id"]
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User has no active workspace to upload into.",
            )

    # 1. Authorize workspace membership and upload capability
    res = get_workspace_and_membership_for_user(
        db=db,
        workspace_id=workspace_id,
        user_id=user.id,
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found or access denied.",
        )
    _, membership = res
    check_workspace_permission(membership.role, WorkspaceCapability.DATASET_CREATE)

    # 2. Ingest stream
    dataset = ingest_dataset_stream(
        db=db,
        workspace_id=workspace_id,
        user=user,
        stream=file.file,
        original_filename=file.filename or "uploaded_file",
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )
    db.commit()

    return DatasetDetailResponse.model_validate(dataset)


@router.get(
    "/datasets",
    response_model=DatasetListResponse,
    status_code=status.HTTP_200_OK,
    summary="List datasets for an authorized workspace",
)
def list_datasets(
    workspace_id: Optional[uuid.UUID] = Query(None, description="Workspace ID to query (defaults to primary user workspace)"),
    search: Optional[str] = Query(None, description="Search by display name"),
    format: Optional[str] = Query(None, description="Filter by format (csv, xlsx, json, parquet)"),
    status: Optional[str] = Query(None, description="Filter by status (ready, processing, failed)"),
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(20, ge=1, le=100, description="Items per page"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lists datasets with search, filtering, and bounded pagination.
    Guarantees strict tenant isolation.
    """
    if workspace_id is None:
        user_ws = get_user_workspaces(db=db, user_id=user.id)
        if user_ws:
            workspace_id = user_ws[0]["id"]
        else:
            return DatasetListResponse(items=[], total=0, page=page, size=size, total_pages=0)

    res = get_workspace_and_membership_for_user(
        db=db,
        workspace_id=workspace_id,
        user_id=user.id,
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found or access denied.",
        )
    _, membership = res
    check_workspace_permission(membership.role, WorkspaceCapability.DATASET_VIEW)

    items, total, total_pages = list_workspace_datasets(
        db=db,
        workspace_id=workspace_id,
        search=search,
        file_format=format,
        status_filter=status,
        page=page,
        size=size,
    )

    scores = latest_quality_scores(db, items)
    return DatasetListResponse(
        items=[DatasetResponse.model_validate(it).model_copy(update={"quality_score": scores.get(it.id)}) for it in items],
        total=total,
        page=page,
        size=size,
        total_pages=total_pages,
    )


# --- Dataset Operations ---

@router.get(
    "/datasets/{dataset_id}",
    response_model=DatasetDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve dataset details, schema metadata, and quality summary",
)
def get_dataset(
    dataset_id: uuid.UUID,
    workspace_id: Optional[uuid.UUID] = Query(None, description="Optional explicit workspace ID"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieves dataset metadata. Returns 404 if not found or unauthorized."""
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.DATASET_VIEW,
        explicit_workspace_id=workspace_id,
    )
    score = latest_quality_scores(db, [dataset]).get(dataset.id)
    return DatasetDetailResponse.model_validate(dataset).model_copy(update={"quality_score": score})


@router.patch(
    "/datasets/{dataset_id}",
    response_model=DatasetResponse,
    status_code=status.HTTP_200_OK,
    summary="Update dataset display name",
    dependencies=[Depends(validate_csrf)],
)
def update_dataset(
    dataset_id: uuid.UUID,
    payload: DatasetUpdateRequest,
    workspace_id: Optional[uuid.UUID] = Query(None, description="Optional explicit workspace ID"),
    user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
    db: Session = Depends(get_db),
):
    """Renames a dataset with RBAC check and audit logging."""
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.DATASET_UPDATE,
        explicit_workspace_id=workspace_id,
    )

    updated = update_dataset_metadata(
        db=db,
        dataset=dataset,
        display_name=payload.display_name,
        actor_id=user.id,
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )
    db.commit()
    return DatasetResponse.model_validate(updated)


@router.delete(
    "/datasets/{dataset_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete or archive a dataset",
    dependencies=[Depends(validate_csrf)],
)
def remove_dataset(
    dataset_id: uuid.UUID,
    workspace_id: Optional[uuid.UUID] = Query(None, description="Optional explicit workspace ID"),
    user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
    db: Session = Depends(get_db),
):
    """Deletes dataset and removes its physical files from storage."""
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.DATASET_DELETE,
        explicit_workspace_id=workspace_id,
    )

    delete_dataset(
        db=db,
        dataset=dataset,
        actor_id=user.id,
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )
    db.commit()
    return MessageResponse(message="Dataset deleted successfully.")


@router.get(
    "/datasets/{dataset_id}/preview",
    response_model=DatasetPreviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Get safe bounded preview data",
)
def get_preview(
    dataset_id: uuid.UUID,
    offset: int = Query(0, ge=0, description="Row offset"),
    limit: int = Query(20, ge=1, le=100, description="Row limit (max 100)"),
    workspace_id: Optional[uuid.UUID] = Query(None, description="Optional explicit workspace ID"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns bounded preview data safely serialized for the Lumina Analytics dashboard.
    Handles NaNs, Infinities, and date serialization without crashing.
    """
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.DATASET_VIEW,
        explicit_workspace_id=workspace_id,
    )

    preview_res = get_dataset_preview(dataset=dataset, offset=offset, limit=limit)
    return DatasetPreviewResponse(**preview_res)


@router.get(
    "/datasets/{dataset_id}/schema",
    response_model=DatasetSchemaResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve dataset schema and inferred column types",
)
def get_schema(
    dataset_id: uuid.UUID,
    workspace_id: Optional[uuid.UUID] = Query(None, description="Optional explicit workspace ID"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns column names, types, nullability, and counts."""
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.DATASET_VIEW,
        explicit_workspace_id=workspace_id,
    )

    return DatasetSchemaResponse(
        dataset_id=dataset.id,
        row_count=dataset.row_count,
        column_count=dataset.column_count,
        columns=dataset.schema_metadata or [],
    )


@router.get(
    "/datasets/{dataset_id}/status",
    response_model=DatasetStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Check dataset ingestion and processing status",
)
def get_status(
    dataset_id: uuid.UUID,
    workspace_id: Optional[uuid.UUID] = Query(None, description="Optional explicit workspace ID"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns processing status, error messages if any, and active version."""
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.DATASET_VIEW,
        explicit_workspace_id=workspace_id,
    )

    return DatasetStatusResponse(
        dataset_id=dataset.id,
        status=dataset.status,
        error_message=dataset.error_message,
        active_version=dataset.active_version,
        created_at=dataset.created_at,
        updated_at=dataset.updated_at,
    )


@router.get(
    "/datasets/{dataset_id}/lineage",
    response_model=DatasetLineageResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve Medallion Lakehouse artifacts and lineage",
)
def get_lineage(
    dataset_id: uuid.UUID,
    workspace_id: Optional[uuid.UUID] = Query(None, description="Optional explicit workspace ID"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns Bronze, Silver, and Gold artifacts with provenance links."""
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.DATASET_VIEW,
        explicit_workspace_id=workspace_id,
    )

    return DatasetLineageResponse(
        dataset_id=dataset.id,
        artifacts=[LakehouseArtifactResponse.model_validate(art) for art in dataset.artifacts],
    )


@router.get(
    "/datasets/{dataset_id}/download",
    status_code=status.HTTP_200_OK,
    summary="Securely download original Bronze source file",
)
def download_dataset(
    dataset_id: uuid.UUID,
    workspace_id: Optional[uuid.UUID] = Query(None, description="Optional explicit workspace ID"),
    user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
    db: Session = Depends(get_db),
):
    """
    Streams the raw Bronze file to authorized users with Content-Disposition headers.
    Audit log is written to record data export.
    """
    dataset = _resolve_dataset_and_verify_access(
        db=db,
        user=user,
        dataset_id=dataset_id,
        required_capability=WorkspaceCapability.DATASET_DOWNLOAD,
        explicit_workspace_id=workspace_id,
    )

    storage = get_storage_service()
    if not storage.exists(dataset.storage_key):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source file is missing from storage backend.",
        )

    # Log audit event for download
    log_audit_event(
        db=db,
        action="dataset:download",
        resource_type="dataset",
        workspace_id=dataset.workspace_id,
        actor_id=user.id,
        resource_id=str(dataset.id),
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
        metadata={"filename": dataset.original_filename, "file_size": dataset.file_size_bytes},
    )
    db.commit()

    media_type = dataset.mime_type or "application/octet-stream"

    return StreamingResponse(
        storage.read_stream(dataset.storage_key),
        media_type=media_type,
        headers={
            **attachment_headers(dataset.original_filename),
            "Content-Length": str(dataset.file_size_bytes),
        },
    )


# --- Workspace-scoped Quota Endpoint ---

@router.get(
    "/workspaces/{workspace_id}/storage-quota",
    response_model=StorageQuotaResponse,
    status_code=status.HTTP_200_OK,
    summary="Inspect workspace storage quota and usage",
)
def get_storage_quota(
    workspace_id: uuid.UUID,
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.WORKSPACE_VIEW)),
    db: Session = Depends(get_db),
):
    """Returns storage usage statistics and plan quota."""
    used = get_workspace_storage_usage(db=db, workspace_id=ctx.workspace.id)
    quota = get_workspace_storage_quota(workspace_id=ctx.workspace.id)
    pct = round((used / quota * 100), 2) if quota > 0 else 0.0

    return StorageQuotaResponse(
        workspace_id=ctx.workspace.id,
        used_bytes=used,
        quota_bytes=quota,
        usage_percentage=pct,
        remaining_bytes=max(0, quota - used),
        is_exceeded=used > quota,
    )
