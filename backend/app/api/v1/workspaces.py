from datetime import datetime
from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, Query, status, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from app.api.deps import (
    get_db,
    get_current_user,
    get_workspace_context,
    get_request_metadata,
    require_capability,
    WorkspaceContext,
    RequestMetadata,
)
from app.core.csrf import validate_csrf
from app.core.permissions import WorkspaceCapability
from app.db.models.membership import Membership, MembershipRole
from app.db.models.user import User
from app.db.models.workspace import Workspace
from app.schemas.audit import AuditLogListResponse, AuditEventResponse
from app.schemas.common import MessageResponse
from app.schemas.workspace import (
    WorkspaceCreateRequest,
    WorkspaceUpdateRequest,
    WorkspaceTransferOwnershipRequest,
    MemberRoleUpdateRequest,
    WorkspaceDetailResponse,
    WorkspaceSummaryResponse,
    WorkspaceMemberResponse,
    AnalysisResourceCreateRequest,
    AnalysisResourceResponse,
)
from app.services.audit_service import query_workspace_audit_logs, log_audit_event
from app.services.workspace_service import (
    create_workspace_for_user,
    get_user_workspaces,
    update_workspace,
    archive_workspace,
    delete_workspace,
    transfer_workspace_ownership,
    get_workspace_members,
    update_member_role,
    remove_member,
    create_analysis_resource,
    get_workspace_resource_by_id,
    list_workspace_resources,
)

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


@router.get(
    "",
    response_model=List[WorkspaceSummaryResponse],
    status_code=status.HTTP_200_OK,
    summary="List available workspaces for the authenticated user",
)
def list_workspaces(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns all active workspaces the user belongs to, alongside their role."""
    workspaces = get_user_workspaces(db=db, user_id=user.id)
    return [WorkspaceSummaryResponse.model_validate(ws) for ws in workspaces]


@router.post(
    "",
    response_model=WorkspaceDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new workspace",
    dependencies=[Depends(validate_csrf)],
)
def create_workspace(
    payload: WorkspaceCreateRequest,
    user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
    db: Session = Depends(get_db),
):
    """
    Creates a new workspace with the authenticated user as OWNER.
    Workspace creation, OWNER membership, and audit log occur within a single transaction.
    """
    workspace = create_workspace_for_user(
        db=db,
        user=user,
        name=payload.name,
        description=payload.description,
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )
    db.commit()

    return WorkspaceDetailResponse(
        id=workspace.id,
        name=workspace.name,
        slug=workspace.slug,
        description=workspace.description,
        status=workspace.status,
        owner_id=workspace.owner_id,
        current_user_role=MembershipRole.OWNER,
        created_at=workspace.created_at,
        updated_at=workspace.updated_at,
        member_count=1,
    )


@router.get(
    "/{workspace_id}",
    response_model=WorkspaceDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get workspace details",
)
def get_workspace_details(
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.WORKSPACE_VIEW)),
    db: Session = Depends(get_db),
):
    """Returns workspace metadata and current user's membership role."""
    member_count = db.execute(
        select(func.count(Membership.id)).where(Membership.workspace_id == ctx.workspace.id)
    ).scalar() or 1

    return WorkspaceDetailResponse(
        id=ctx.workspace.id,
        name=ctx.workspace.name,
        slug=ctx.workspace.slug,
        description=ctx.workspace.description,
        status=ctx.workspace.status,
        owner_id=ctx.workspace.owner_id,
        current_user_role=ctx.membership.role,
        created_at=ctx.workspace.created_at,
        updated_at=ctx.workspace.updated_at,
        member_count=member_count,
    )


@router.patch(
    "/{workspace_id}",
    response_model=WorkspaceDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Update workspace parameters",
    dependencies=[Depends(validate_csrf)],
)
def update_workspace_details(
    payload: WorkspaceUpdateRequest,
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.WORKSPACE_UPDATE)),
    meta: RequestMetadata = Depends(get_request_metadata),
    db: Session = Depends(get_db),
):
    """Updates workspace name and description with RBAC check and audit logging."""
    updated_ws = update_workspace(
        db=db,
        workspace=ctx.workspace,
        name=payload.name,
        description=payload.description,
        actor_id=ctx.user.id,
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )
    db.commit()

    member_count = db.execute(
        select(func.count(Membership.id)).where(Membership.workspace_id == ctx.workspace.id)
    ).scalar() or 1

    return WorkspaceDetailResponse(
        id=updated_ws.id,
        name=updated_ws.name,
        slug=updated_ws.slug,
        description=updated_ws.description,
        status=updated_ws.status,
        owner_id=updated_ws.owner_id,
        current_user_role=ctx.membership.role,
        created_at=updated_ws.created_at,
        updated_at=updated_ws.updated_at,
        member_count=member_count,
    )


@router.post(
    "/{workspace_id}/archive",
    response_model=WorkspaceDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Archive workspace",
    dependencies=[Depends(validate_csrf)],
)
def archive_workspace_endpoint(
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.WORKSPACE_ARCHIVE)),
    meta: RequestMetadata = Depends(get_request_metadata),
    db: Session = Depends(get_db),
):
    """Archives workspace (OWNER only)."""
    archived = archive_workspace(
        db=db,
        workspace=ctx.workspace,
        actor_id=ctx.user.id,
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )
    db.commit()

    return WorkspaceDetailResponse(
        id=archived.id,
        name=archived.name,
        slug=archived.slug,
        description=archived.description,
        status=archived.status,
        owner_id=archived.owner_id,
        current_user_role=ctx.membership.role,
        created_at=archived.created_at,
        updated_at=archived.updated_at,
    )


@router.delete(
    "/{workspace_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete workspace",
    dependencies=[Depends(validate_csrf)],
)
def delete_workspace_endpoint(
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.WORKSPACE_DELETE)),
    meta: RequestMetadata = Depends(get_request_metadata),
    db: Session = Depends(get_db),
):
    """Deletes workspace and all associated resources (OWNER only)."""
    delete_workspace(
        db=db,
        workspace=ctx.workspace,
        actor_id=ctx.user.id,
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )
    db.commit()
    return MessageResponse(message=f"Workspace '{ctx.workspace.name}' successfully deleted.")


@router.post(
    "/{workspace_id}/transfer-ownership",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Transfer workspace ownership",
    dependencies=[Depends(validate_csrf)],
)
def transfer_ownership_endpoint(
    payload: WorkspaceTransferOwnershipRequest,
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.OWNERSHIP_TRANSFER)),
    meta: RequestMetadata = Depends(get_request_metadata),
    db: Session = Depends(get_db),
):
    """
    Dedicated protected workflow to transfer OWNER status to another existing member.
    The former OWNER is automatically transitioned to ADMIN.
    """
    transfer_workspace_ownership(
        db=db,
        workspace=ctx.workspace,
        current_owner=ctx.user,
        new_owner_id=payload.target_user_id,
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )
    db.commit()
    return MessageResponse(message="Workspace ownership successfully transferred.")


# ==========================================
# Membership & RBAC Management
# ==========================================

@router.get(
    "/{workspace_id}/members",
    response_model=List[WorkspaceMemberResponse],
    status_code=status.HTTP_200_OK,
    summary="List workspace members",
)
def list_members(
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.MEMBER_LIST)),
    db: Session = Depends(get_db),
):
    """Retrieves all members of the workspace."""
    members = get_workspace_members(db=db, workspace_id=ctx.workspace.id)
    return [WorkspaceMemberResponse.model_validate(m) for m in members]


@router.patch(
    "/{workspace_id}/members/{user_id}",
    response_model=WorkspaceMemberResponse,
    status_code=status.HTTP_200_OK,
    summary="Update member's role",
    dependencies=[Depends(validate_csrf)],
)
def update_member_role_endpoint(
    user_id: uuid.UUID,
    payload: MemberRoleUpdateRequest,
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.MEMBER_UPDATE_ROLE)),
    meta: RequestMetadata = Depends(get_request_metadata),
    db: Session = Depends(get_db),
):
    """Updates a member's role according to centralized RBAC safeguards."""
    updated = update_member_role(
        db=db,
        workspace=ctx.workspace,
        actor_membership=ctx.membership,
        target_user_id=user_id,
        new_role=payload.role.strip().upper(),
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )
    db.commit()

    # Re-fetch for response
    members = get_workspace_members(db=db, workspace_id=ctx.workspace.id)
    for m in members:
        if m["user_id"] == user_id:
            return WorkspaceMemberResponse.model_validate(m)

    raise HTTPException(status_code=404, detail="Member record not found.")


@router.delete(
    "/{workspace_id}/members/{user_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Remove a member from the workspace",
    dependencies=[Depends(validate_csrf)],
)
def remove_member_endpoint(
    user_id: uuid.UUID,
    ctx: WorkspaceContext = Depends(get_workspace_context),
    meta: RequestMetadata = Depends(get_request_metadata),
    db: Session = Depends(get_db),
):
    """Removes a member from the workspace or allows a member to leave."""
    is_self = ctx.user.id == user_id
    if not is_self:
        # Administrative removal requires permission
        if ctx.membership.role not in [MembershipRole.OWNER, MembershipRole.ADMIN]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to remove other members.",
            )

    remove_member(
        db=db,
        workspace=ctx.workspace,
        actor_membership=ctx.membership,
        target_user_id=user_id,
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )
    db.commit()
    return MessageResponse(message="Member successfully removed from workspace.")


# ==========================================
# Audit Logging Queries
# ==========================================

@router.get(
    "/{workspace_id}/audit-logs",
    response_model=AuditLogListResponse,
    status_code=status.HTTP_200_OK,
    summary="Query workspace audit logs",
)
def get_audit_logs(
    action: Optional[str] = Query(None, description="Filter by action"),
    resource_type: Optional[str] = Query(None, description="Filter by resource type"),
    start_date: Optional[datetime] = Query(None, description="Start timestamp"),
    end_date: Optional[datetime] = Query(None, description="End timestamp"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Page size"),
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.AUDIT_VIEW)),
    db: Session = Depends(get_db),
):
    """Queries audit events scoped to the authorized workspace (OWNER/ADMIN only)."""
    items, total = query_workspace_audit_logs(
        db=db,
        workspace_id=ctx.workspace.id,
        action=action,
        resource_type=resource_type,
        start_date=start_date,
        end_date=end_date,
        page=page,
        page_size=page_size,
    )
    return AuditLogListResponse(
        items=[AuditEventResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


# ==========================================
# Tenant-Scoped Analytics & Resource Endpoints
# ==========================================

@router.post(
    "/{workspace_id}/analytics/run",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Execute state-changing analytics operation",
    dependencies=[Depends(validate_csrf)],
)
def run_analytics_operation(
    operation_name: str = Query("medallion_etl_sync", description="Analytics operation identifier"),
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.ANALYTICS_RUN)),
    meta: RequestMetadata = Depends(get_request_metadata),
    db: Session = Depends(get_db),
):
    """
    Executes a permitted state-changing analytics operation.
    VIEWER roles are strictly rejected with HTTP 403 Forbidden.
    """
    log_audit_event(
        db=db,
        action="ANALYTICS_OPERATION_RUN",
        resource_type="analytics",
        resource_id=operation_name,
        workspace_id=ctx.workspace.id,
        actor_id=ctx.user.id,
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
        metadata={"operation": operation_name, "role": ctx.membership.role},
    )
    db.commit()

    return MessageResponse(
        message=f"Analytics operation '{operation_name}' successfully executed.",
        detail=f"Scoped to workspace '{ctx.workspace.id}' by actor role '{ctx.membership.role}'."
    )


@router.post(
    "/{workspace_id}/resources",
    response_model=AnalysisResourceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a tenant-isolated resource",
    dependencies=[Depends(validate_csrf)],
)
def create_resource(
    payload: AnalysisResourceCreateRequest,
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.ANALYTICS_RUN)),
    db: Session = Depends(get_db),
):
    """Creates an analytics resource strictly scoped to this workspace."""
    resource = create_analysis_resource(
        db=db,
        workspace_id=ctx.workspace.id,
        name=payload.name,
        resource_type=payload.resource_type,
        config=payload.config,
        created_by_id=ctx.user.id,
    )
    db.commit()
    return AnalysisResourceResponse.model_validate(resource)


@router.get(
    "/{workspace_id}/resources",
    response_model=List[AnalysisResourceResponse],
    status_code=status.HTTP_200_OK,
    summary="List tenant resources",
)
def list_resources(
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.ANALYTICS_VIEW)),
    db: Session = Depends(get_db),
):
    """Returns all resources scoped to the authorized workspace."""
    resources = list_workspace_resources(db=db, workspace_id=ctx.workspace.id)
    return [AnalysisResourceResponse.model_validate(r) for r in resources]


@router.get(
    "/{workspace_id}/resources/{resource_id}",
    response_model=AnalysisResourceResponse,
    status_code=status.HTTP_200_OK,
    summary="Get tenant resource by ID",
)
def get_resource(
    resource_id: uuid.UUID,
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.ANALYTICS_VIEW)),
    db: Session = Depends(get_db),
):
    """
    Enforces strict tenant isolation:
    Returns 404 if the resource does not belong to this workspace, even if it exists in another workspace.
    """
    resource = get_workspace_resource_by_id(
        db=db,
        workspace_id=ctx.workspace.id,
        resource_id=resource_id,
    )
    if not resource:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found in this workspace.",
        )
    return AnalysisResourceResponse.model_validate(resource)
