import io
import math
from pathlib import Path
from typing import Any, BinaryIO, Dict, List, Optional, Tuple
import uuid

from fastapi import HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import utc_now
from app.db.models.dataset import Dataset, DatasetFormat, DatasetStatus
from app.db.models.lakehouse import LakehouseArtifact, LakehouseLayer
from app.db.models.user import User
from app.services.audit_service import log_audit_event
from app.services.lakehouse.inspect import (
    DatasetValidationError,
    detect_file_format,
    sanitize_filename,
)
from app.services.lakehouse.preview import sanitize_preview_rows
from app.services.lakehouse.silver import process_to_silver
from app.services.storage import (
    BaseStorageService,
    StorageQuotaExceededError,
    StorageSecurityError,
    get_storage_service,
)
from app.services.billing.entitlement_service import EntitlementService
from app.services.billing.usage_service import UsageMeteringService


def get_workspace_storage_usage(db: Session, workspace_id: uuid.UUID) -> int:
    """
    Computes total storage bytes consumed by active (non-deleted) datasets
    and their lakehouse artifacts in this workspace.
    """
    datasets_size = db.scalar(
        select(func.coalesce(func.sum(Dataset.file_size_bytes), 0))
        .where(
            Dataset.workspace_id == workspace_id,
            Dataset.is_deleted.is_(False),
        )
    ) or 0

    artifacts_size = db.scalar(
        select(func.coalesce(func.sum(LakehouseArtifact.file_size_bytes), 0))
        .join(Dataset, LakehouseArtifact.dataset_id == Dataset.id)
        .where(
            LakehouseArtifact.workspace_id == workspace_id,
            Dataset.is_deleted.is_(False),
        )
    ) or 0

    return int(datasets_size + artifacts_size)


def get_workspace_storage_quota(workspace_id: uuid.UUID, db: Optional[Session] = None) -> int:
    """
    Returns the workspace storage quota in bytes.
    Queries entitlement system first, falling back to settings.DEFAULT_STORAGE_QUOTA_BYTES.
    """
    if db is not None:
        try:
            ent = EntitlementService.get_entitlement_limit(db, workspace_id, "storage_bytes")
            if ent > 0:
                return ent
        except Exception:
            pass
    return settings.DEFAULT_STORAGE_QUOTA_BYTES


def check_storage_quota_available(
    db: Session,
    workspace_id: uuid.UUID,
    incoming_bytes: int,
) -> None:
    """Checks if incoming file size and total workspace storage are within plan limits."""
    # 1. Enforce max single file upload limit per plan
    try:
        max_upload = EntitlementService.get_entitlement_limit(db, workspace_id, "max_upload_bytes")
        if max_upload > 0 and incoming_bytes > max_upload:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=(
                    f"The uploaded file ({incoming_bytes} bytes) exceeds your plan's maximum single file upload limit ({max_upload} bytes)."
                ),
            )
    except HTTPException:
        raise
    except Exception:
        pass

    # 2. Enforce total workspace storage quota
    current_usage = get_workspace_storage_usage(db=db, workspace_id=workspace_id)
    quota = get_workspace_storage_quota(workspace_id=workspace_id, db=db)

    if current_usage + incoming_bytes > quota:
        try:
            from app.db.models.notification import NotificationSeverity, NotificationType
            from app.services.notification_service import NotificationService

            NotificationService.notify_workspace(
                db=db,
                workspace_id=workspace_id,
                notification_type=NotificationType.STORAGE_QUOTA_EXCEEDED,
                title="Storage Quota Exceeded",
                message="Workspace storage limit reached. Upgrade your plan or remove unused datasets.",
                severity=NotificationSeverity.WARNING,
                link_url="/dashboard/billing",
                send_email=True,
                email_template="quota_warning",
                email_context={"metric": "storage", "percent": 100},
            )
        except Exception:
            pass
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                f"Storage quota exceeded. Workspace usage ({current_usage} bytes) + "
                f"incoming file ({incoming_bytes} bytes) exceeds quota limit ({quota} bytes)."
            ),
        )


def ingest_dataset_stream(
    db: Session,
    workspace_id: uuid.UUID,
    user: User,
    stream: BinaryIO,
    original_filename: str,
    correlation_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    storage: Optional[BaseStorageService] = None,
) -> Dataset:
    """
    Streaming Dataset Ingestion Workflow:
    1. Sanitizes filename and checks size limits.
    2. Streams file to Bronze layer storage without loading all bytes in memory.
    3. Validates file signature, format, and structure defensively.
    4. Computes SHA-256 and detects workspace-scoped duplicates.
    5. Creates Dataset record and Bronze LakehouseArtifact.
    6. Automatically standardizes tabular data into Silver Parquet artifact.
    7. Emits structured, sanitized audit log event.
    """
    storage = storage or get_storage_service()
    dataset_id = uuid.uuid4()
    clean_filename = sanitize_filename(original_filename)

    # Bronze layer storage key
    bronze_storage_key = f"workspaces/{workspace_id}/bronze/{dataset_id}/{clean_filename}"

    # 1. Stream file to Bronze storage with max file size limit
    try:
        file_size, checksum = storage.save_stream(
            stream=stream,
            storage_key=bronze_storage_key,
            max_size_bytes=settings.MAX_UPLOAD_SIZE_BYTES,
        )
    except StorageQuotaExceededError as e:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=str(e),
        )
    except StorageSecurityError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to write upload to storage backend.",
        )

    # 2. Check workspace storage quota
    try:
        check_storage_quota_available(db=db, workspace_id=workspace_id, incoming_bytes=file_size)
    except HTTPException:
        # Reclaim written storage file immediately if quota is breached
        storage.delete(bronze_storage_key)
        raise

    # 3. Content inspection & validation
    local_bronze_path = storage.get_local_path(bronze_storage_key)
    try:
        detected_format, mime_type = detect_file_format(
            file_path=local_bronze_path,
            declared_filename=clean_filename,
        )
    except DatasetValidationError as e:
        # Cleanup uploaded file on validation error
        storage.delete(bronze_storage_key)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )
    except Exception as e:
        storage.delete(bronze_storage_key)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Validation error inspecting file: {str(e)}",
        )

    # 4. Check for duplicate within the same workspace
    existing_dup = db.scalar(
        select(Dataset).where(
            Dataset.workspace_id == workspace_id,
            Dataset.checksum_sha256 == checksum,
            Dataset.is_deleted.is_(False),
        )
    )

    display_name = clean_filename
    if existing_dup:
        # Note duplicate in display name without rejecting
        stem = Path(clean_filename).stem
        ext = Path(clean_filename).suffix
        display_name = f"{stem} (copy){ext}"

    # 5. Create Dataset record
    dataset = Dataset(
        id=dataset_id,
        workspace_id=workspace_id,
        created_by_id=user.id,
        original_filename=clean_filename,
        display_name=display_name,
        file_format=detected_format,
        mime_type=mime_type,
        storage_key=bronze_storage_key,
        file_size_bytes=file_size,
        checksum_sha256=checksum,
        status=DatasetStatus.PROCESSING,
        active_version=1,
    )
    db.add(dataset)
    db.flush()

    # 6. Register Bronze Lakehouse Artifact
    bronze_artifact = LakehouseArtifact(
        dataset_id=dataset.id,
        workspace_id=workspace_id,
        layer=LakehouseLayer.BRONZE,
        storage_key=bronze_storage_key,
        format="raw",
        file_size_bytes=file_size,
        transformation_summary={"source": "direct_upload", "filename": clean_filename},
    )
    db.add(bronze_artifact)
    db.flush()

    # 7. Process to Silver Parquet layer
    try:
        silver_res = process_to_silver(
            bronze_path=local_bronze_path,
            file_format=detected_format,
            storage=storage,
            workspace_id=str(workspace_id),
            dataset_id=str(dataset.id),
        )

        dataset.row_count = silver_res.row_count
        dataset.column_count = silver_res.column_count
        dataset.schema_metadata = silver_res.schema_metadata
        dataset.preview_data = silver_res.preview_data
        dataset.data_quality_summary = silver_res.data_quality_summary
        dataset.status = DatasetStatus.READY

        # Register Silver Lakehouse Artifact
        silver_artifact = LakehouseArtifact(
            dataset_id=dataset.id,
            workspace_id=workspace_id,
            layer=LakehouseLayer.SILVER,
            storage_key=silver_res.silver_storage_key,
            format="parquet",
            file_size_bytes=silver_res.silver_size_bytes,
            row_count=silver_res.row_count,
            column_count=silver_res.column_count,
            schema_metadata=silver_res.schema_metadata,
            transformation_summary={
                "type": "standardization",
                "output_format": "parquet",
                "columns_normalized": True,
            },
            lineage_parent_artifact_id=bronze_artifact.id,
        )
        db.add(silver_artifact)

    except Exception as e:
        # Silver processing failure must not lose the Bronze raw data
        dataset.status = DatasetStatus.FAILED
        dataset.error_message = f"Silver standardization failed: {str(e)[:500]}"

    db.flush()
    try:
        UsageMeteringService.reconcile_storage_usage(db, workspace_id)
    except Exception:
        pass

    # 8. Log Audit Event
    log_audit_event(
        db=db,
        action="dataset:upload",
        resource_type="dataset",
        workspace_id=workspace_id,
        actor_id=user.id,
        resource_id=str(dataset.id),
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata={
            "filename": clean_filename,
            "format": detected_format,
            "file_size": file_size,
            "checksum": checksum,
            "status": dataset.status,
            "row_count": dataset.row_count,
            "column_count": dataset.column_count,
        },
    )

    try:
        from app.db.models.notification import NotificationSeverity, NotificationType
        from app.services.notification_service import NotificationService

        if dataset.status == DatasetStatus.READY:
            NotificationService.notify_user(
                db=db,
                workspace_id=workspace_id,
                user_id=user.id,
                notification_type=NotificationType.DATASET_PROCESSING_COMPLETED,
                title=f"Dataset Ready: {display_name}",
                message=f"Uploaded and standardized {dataset.row_count or 0} rows across {dataset.column_count or 0} columns.",
                severity=NotificationSeverity.SUCCESS,
                link_url=f"/dashboard/datasets/{dataset.id}",
                metadata={"dataset_id": str(dataset.id)},
            )
        else:
            NotificationService.notify_user(
                db=db,
                workspace_id=workspace_id,
                user_id=user.id,
                notification_type=NotificationType.DATASET_PROCESSING_FAILED,
                title=f"Dataset Processing Issue: {display_name}",
                message=dataset.error_message or "Standardization encountered an issue; raw file preserved.",
                severity=NotificationSeverity.WARNING,
                link_url=f"/dashboard/datasets/{dataset.id}",
                metadata={"dataset_id": str(dataset.id)},
            )

        quota = get_workspace_storage_quota(workspace_id=workspace_id, db=db)
        usage = get_workspace_storage_usage(db=db, workspace_id=workspace_id)
        if quota > 0 and (usage / quota) >= 0.80:
            pct = min(100, int(round((usage / quota) * 100)))
            NotificationService.notify_workspace(
                db=db,
                workspace_id=workspace_id,
                notification_type=NotificationType.STORAGE_QUOTA_WARNING,
                title=f"Storage Usage at {pct}%",
                message=f"Workspace storage usage has reached {pct}% of its plan quota.",
                severity=NotificationSeverity.WARNING,
                link_url="/dashboard/billing",
                send_email=True,
                email_template="quota_warning",
                email_context={"metric": "storage", "percent": pct},
            )
    except Exception:
        pass

    return dataset


def get_workspace_dataset(
    db: Session,
    workspace_id: uuid.UUID,
    dataset_id: uuid.UUID,
) -> Optional[Dataset]:
    """
    Enforces strict tenant isolation:
    Returns the Dataset only if it belongs to workspace_id and is not soft-deleted.
    """
    return db.scalar(
        select(Dataset).where(
            Dataset.id == dataset_id,
            Dataset.workspace_id == workspace_id,
            Dataset.is_deleted.is_(False),
        )
    )


def list_workspace_datasets(
    db: Session,
    workspace_id: uuid.UUID,
    search: Optional[str] = None,
    file_format: Optional[str] = None,
    status_filter: Optional[str] = None,
    page: int = 1,
    size: int = 20,
) -> Tuple[List[Dataset], int, int]:
    """
    Lists paginated datasets for an authorized workspace with optional filters.
    Returns: (items, total_count, total_pages).
    """
    query = select(Dataset).where(
        Dataset.workspace_id == workspace_id,
        Dataset.is_deleted.is_(False),
    )

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(Dataset.display_name.ilike(term))

    if file_format and file_format.strip():
        query = query.where(Dataset.file_format == file_format.strip().lower())

    if status_filter and status_filter.strip():
        query = query.where(Dataset.status == status_filter.strip().lower())

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = db.scalar(count_query) or 0

    total_pages = math.ceil(total / size) if size > 0 else 1
    offset = (page - 1) * size

    items = db.scalars(
        query.order_by(desc(Dataset.created_at))
        .offset(offset)
        .limit(size)
    ).all()

    return list(items), total, total_pages


def update_dataset_metadata(
    db: Session,
    dataset: Dataset,
    display_name: str,
    actor_id: Optional[uuid.UUID] = None,
    correlation_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> Dataset:
    """Updates mutable metadata (display name) and writes audit log."""
    old_name = dataset.display_name
    dataset.display_name = display_name.strip()
    dataset.updated_at = utc_now()
    db.flush()
    try:
        UsageMeteringService.reconcile_storage_usage(db, dataset.workspace_id)
    except Exception:
        pass

    log_audit_event(
        db=db,
        action="dataset:update",
        resource_type="dataset",
        workspace_id=dataset.workspace_id,
        actor_id=actor_id,
        resource_id=str(dataset.id),
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata={"old_display_name": old_name, "new_display_name": dataset.display_name},
    )

    return dataset


def delete_dataset(
    db: Session,
    dataset: Dataset,
    actor_id: Optional[uuid.UUID] = None,
    correlation_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    storage: Optional[BaseStorageService] = None,
) -> None:
    """
    Safely marks dataset as deleted and cleans up underlying files in storage.
    """
    storage = storage or get_storage_service()

    # Soft-delete record
    dataset.is_deleted = True
    dataset.deleted_at = utc_now()
    dataset.status = DatasetStatus.ARCHIVED

    # Clean up files from storage backend
    if dataset.storage_key and storage.exists(dataset.storage_key):
        try:
            storage.delete(dataset.storage_key)
        except Exception:
            pass

    for artifact in dataset.artifacts:
        if artifact.storage_key and storage.exists(artifact.storage_key):
            try:
                storage.delete(artifact.storage_key)
            except Exception:
                pass

    db.flush()
    try:
        UsageMeteringService.reconcile_storage_usage(db, dataset.workspace_id)
    except Exception:
        pass

    log_audit_event(
        db=db,
        action="dataset:delete",
        resource_type="dataset",
        workspace_id=dataset.workspace_id,
        actor_id=actor_id,
        resource_id=str(dataset.id),
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata={"display_name": dataset.display_name, "file_size": dataset.file_size_bytes},
    )


def get_dataset_preview(
    dataset: Dataset,
    offset: int = 0,
    limit: int = 20,
) -> Dict[str, Any]:
    """
    Returns bounded preview data.
    Default limit = 20, maximum limit = 100.
    """
    bounded_limit = min(max(1, limit), 100)
    bounded_offset = max(0, offset)

    all_rows = dataset.preview_data or []
    total_preview_available = len(all_rows)

    sliced = all_rows[bounded_offset : bounded_offset + bounded_limit]
    columns = dataset.schema_metadata or []

    return {
        "dataset_id": dataset.id,
        "columns": columns,
        "rows": sliced,
        "total_rows": dataset.row_count or total_preview_available,
        "preview_rows": len(sliced),
        "offset": bounded_offset,
        "limit": bounded_limit,
        "is_truncated": (dataset.row_count or 0) > len(sliced),
    }
