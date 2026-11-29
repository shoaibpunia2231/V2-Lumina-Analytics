from typing import List
import uuid
from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_db,
    get_current_user,
    get_workspace_context,
    get_request_metadata,
    require_capability,
    WorkspaceContext,
    RequestMetadata,
)
from app.core.config import settings
from app.core.csrf import validate_csrf
from app.core.permissions import WorkspaceCapability
from app.db.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.invitation import (
    InvitationCreateRequest,
    InvitationCreateResponse,
    InvitationResponse,
    InvitationAcceptPreviewResponse,
    InvitationAcceptResponse,
)
from app.services.invitation_service import (
    create_workspace_invitation,
    list_workspace_invitations,
    revoke_workspace_invitation,
    get_invitation_preview_by_token,
    accept_workspace_invitation,
)

# Router for workspace-scoped invitations (/api/v1/workspaces/{workspace_id}/invitations)
workspace_invitations_router = APIRouter(
    prefix="/workspaces/{workspace_id}/invitations",
    tags=["Workspace Invitations"],
)

# Router for public/invitee invitation endpoints (/api/v1/invitations)
invitations_router = APIRouter(
    prefix="/invitations",
    tags=["Invitations"],
)


@workspace_invitations_router.post(
    "",
    response_model=InvitationCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new workspace invitation",
    dependencies=[Depends(validate_csrf)],
)
def create_invitation_endpoint(
    payload: InvitationCreateRequest,
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.INVITATION_CREATE)),
    meta: RequestMetadata = Depends(get_request_metadata),
    db: Session = Depends(get_db),
):
    """
    Creates an invitation for an email address to join the workspace with a specific role.
    In development mode, returns the invitation token and preview link with a clear security notice.
    """
    invitation, raw_token = create_workspace_invitation(
        db=db,
        workspace=ctx.workspace,
        inviter=ctx.user,
        email=payload.email,
        role=payload.role,
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )
    db.commit()

    inv_resp = InvitationResponse.model_validate(invitation)

    # In development mode, provide token for testing and local workflows
    dev_token = None
    dev_link = None
    dev_notice = None
    if settings.ENVIRONMENT == "development" or settings.DEBUG:
        dev_token = raw_token
        dev_link = f"http://localhost:3000/invite/{raw_token}"
        dev_notice = (
            "NOTICE: Invitation token is exposed in this response ONLY because ENVIRONMENT=development. "
            "In production, tokens are dispatched exclusively via verified TLS email."
        )

    return InvitationCreateResponse(
        invitation=inv_resp,
        dev_invitation_token=dev_token,
        dev_invitation_link=dev_link,
        dev_notice=dev_notice,
    )


@workspace_invitations_router.get(
    "",
    response_model=List[InvitationResponse],
    status_code=status.HTTP_200_OK,
    summary="List workspace invitations",
)
def list_workspace_invitations_endpoint(
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.INVITATION_LIST)),
    db: Session = Depends(get_db),
):
    """Lists all active and historic invitations for this workspace."""
    invitations = list_workspace_invitations(db=db, workspace_id=ctx.workspace.id)
    return [InvitationResponse.model_validate(inv) for inv in invitations]


@workspace_invitations_router.delete(
    "/{invitation_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke an invitation",
    dependencies=[Depends(validate_csrf)],
)
def revoke_invitation_endpoint(
    invitation_id: uuid.UUID,
    ctx: WorkspaceContext = Depends(require_capability(WorkspaceCapability.INVITATION_REVOKE)),
    meta: RequestMetadata = Depends(get_request_metadata),
    db: Session = Depends(get_db),
):
    """Revokes a pending invitation."""
    revoke_workspace_invitation(
        db=db,
        workspace_id=ctx.workspace.id,
        invitation_id=invitation_id,
        actor_id=ctx.user.id,
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )
    db.commit()
    return MessageResponse(message="Invitation successfully revoked.")


# ==========================================
# Invitee Actions (/api/v1/invitations)
# ==========================================

@invitations_router.get(
    "/{token}",
    response_model=InvitationAcceptPreviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Inspect invitation details by token",
)
def preview_invitation(
    token: str,
    db: Session = Depends(get_db),
):
    """Inspects invitation details for user preview before acceptance."""
    preview = get_invitation_preview_by_token(db=db, raw_token=token)
    return InvitationAcceptPreviewResponse.model_validate(preview)


@invitations_router.post(
    "/{token}/accept",
    response_model=InvitationAcceptResponse,
    status_code=status.HTTP_200_OK,
    summary="Accept workspace invitation",
    dependencies=[Depends(validate_csrf)],
)
def accept_invitation_endpoint(
    token: str,
    user: User = Depends(get_current_user),
    meta: RequestMetadata = Depends(get_request_metadata),
    db: Session = Depends(get_db),
):
    """
    Accepts an invitation:
    - User must be authenticated.
    - User's account email must match the invited email.
    - Transactionally creates membership and updates invitation status.
    """
    membership, workspace = accept_workspace_invitation(
        db=db,
        raw_token=token,
        user=user,
        correlation_id=meta.correlation_id,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )
    db.commit()

    return InvitationAcceptResponse(
        message=f"Successfully joined workspace '{workspace.name}'.",
        workspace_id=workspace.id,
        workspace_name=workspace.name,
        role=membership.role,
    )
