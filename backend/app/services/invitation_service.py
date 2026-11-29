import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.db.base import utc_now
from app.db.models.invitation import Invitation, InvitationStatus
from app.db.models.membership import Membership, MembershipRole, MembershipStatus
from app.db.models.workspace import Workspace
from app.db.models.user import User
from app.services.audit_service import log_audit_event
from app.services.billing.entitlement_service import EntitlementService
from app.services.billing.usage_service import UsageMeteringService

INVITATION_EXPIRATION_DAYS = 7


def hash_invitation_token(raw_token: str) -> str:
    """Computes SHA-256 hash of opaque invitation token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_workspace_invitation(
    db: Session,
    workspace: Workspace,
    inviter: User,
    email: str,
    role: str,
    correlation_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> Tuple[Invitation, str]:
    """
    Creates a secure workspace invitation.
    - Validates assigned role (cannot invite as OWNER).
    - Checks that user is not already an active member of this workspace.
    - Generates cryptographically secure token; only stores its SHA-256 hash.
    - Records audit log without storing the raw token.
    """
    normalized_email = email.strip().lower()

    if role == MembershipRole.OWNER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot invite a user as OWNER. Use ownership transfer workflow.",
        )

    if role not in MembershipRole.INVITABLE_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Role '{role}' is not a valid invitable role.",
        )

    # Check workspace plan member limit
    active_member_count = db.scalar(
        select(func.count(Membership.id)).where(
            Membership.workspace_id == workspace.id,
            Membership.status == MembershipStatus.ACTIVE,
        )
    ) or 0
    try:
        member_limit = EntitlementService.get_entitlement_limit(db, workspace.id, "members")
        if member_limit != -1 and active_member_count >= member_limit:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Workspace member limit reached ({active_member_count}/{member_limit}). Please upgrade your subscription plan to add more members.",
            )
    except HTTPException:
        raise
    except Exception:
        pass

    # Check if a user with this email is already an active member of this workspace
    existing_member = db.execute(
        select(Membership)
        .join(User, Membership.user_id == User.id)
        .where(
            Membership.workspace_id == workspace.id,
            User.email == normalized_email,
            Membership.status == MembershipStatus.ACTIVE,
        )
    ).scalar_one_or_none()

    if existing_member:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"User with email '{normalized_email}' is already an active member of this workspace.",
        )

    # Revoke any prior pending invitation for the same email in this workspace
    prior_invitations = db.execute(
        select(Invitation).where(
            Invitation.workspace_id == workspace.id,
            Invitation.email == normalized_email,
            Invitation.status == InvitationStatus.PENDING,
        )
    ).scalars().all()
    for prior in prior_invitations:
        prior.status = InvitationStatus.REVOKED

    # Generate token and store hash
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_invitation_token(raw_token)
    expires_at = utc_now() + timedelta(days=INVITATION_EXPIRATION_DAYS)

    invitation = Invitation(
        id=uuid.uuid4(),
        workspace_id=workspace.id,
        inviter_id=inviter.id,
        email=normalized_email,
        role=role,
        token_hash=token_hash,
        expires_at=expires_at,
        status=InvitationStatus.PENDING,
    )
    db.add(invitation)
    db.flush()

    # Log audit event (NEVER include raw_token or token_hash!)
    log_audit_event(
        db=db,
        action="INVITATION_CREATED",
        resource_type="invitation",
        resource_id=str(invitation.id),
        workspace_id=workspace.id,
        actor_id=inviter.id,
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata={
            "invited_email": normalized_email,
            "assigned_role": role,
            "expires_at": expires_at.isoformat(),
        },
    )

    return invitation, raw_token


def list_workspace_invitations(
    db: Session,
    workspace_id: uuid.UUID,
) -> List[Invitation]:
    """Retrieves all invitations for the specified workspace."""
    stmt = (
        select(Invitation)
        .where(Invitation.workspace_id == workspace_id)
        .order_by(Invitation.created_at.desc())
    )
    return list(db.execute(stmt).scalars().all())


def revoke_workspace_invitation(
    db: Session,
    workspace_id: uuid.UUID,
    invitation_id: uuid.UUID,
    actor_id: uuid.UUID,
    correlation_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> Invitation:
    """Revokes an active invitation."""
    invitation = db.execute(
        select(Invitation).where(
            Invitation.id == invitation_id,
            Invitation.workspace_id == workspace_id,
        )
    ).scalar_one_or_none()

    if not invitation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation not found.",
        )

    if invitation.status != InvitationStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot revoke invitation with status '{invitation.status}'.",
        )

    invitation.status = InvitationStatus.REVOKED
    db.flush()

    log_audit_event(
        db=db,
        action="INVITATION_REVOKED",
        resource_type="invitation",
        resource_id=str(invitation.id),
        workspace_id=workspace_id,
        actor_id=actor_id,
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata={"invited_email": invitation.email},
    )

    return invitation


def get_invitation_preview_by_token(
    db: Session,
    raw_token: str,
) -> dict:
    """
    Inspects invitation details by raw token for acceptance preview.
    Safe for prospective invitees to view context before confirming.
    """
    token_hash = hash_invitation_token(raw_token)
    stmt = (
        select(Invitation, Workspace.name, Workspace.slug, User.full_name)
        .join(Workspace, Invitation.workspace_id == Workspace.id)
        .join(User, Invitation.inviter_id == User.id)
        .where(Invitation.token_hash == token_hash)
    )
    result = db.execute(stmt).first()
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid invitation token or invitation not found.",
        )

    invitation, ws_name, ws_slug, inviter_name = result
    now = utc_now()
    is_expired = now > invitation.expires_at

    return {
        "workspace_id": invitation.workspace_id,
        "workspace_name": ws_name,
        "workspace_slug": ws_slug,
        "inviter_name": inviter_name,
        "invited_email": invitation.email,
        "role": invitation.role,
        "status": invitation.status,
        "expires_at": invitation.expires_at,
        "is_expired": is_expired,
    }


def accept_workspace_invitation(
    db: Session,
    raw_token: str,
    user: User,
    correlation_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> Tuple[Membership, Workspace]:
    """
    Accepts an invitation and creates workspace membership:
    1. Looks up token hash.
    2. Validates invitation is pending and unexpired.
    3. Validates current authenticated user's email matches the invited email.
    4. Transactionally creates Membership, updates Invitation to 'accepted', and audits event.
    5. Prevents duplicate memberships.
    """
    token_hash = hash_invitation_token(raw_token)
    invitation = db.execute(
        select(Invitation)
        .where(Invitation.token_hash == token_hash)
        .with_for_update()  # Lock record to prevent concurrent double-acceptance race
    ).scalar_one_or_none()

    if not invitation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid invitation token or invitation not found.",
        )

    if invitation.status == InvitationStatus.ACCEPTED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invitation has already been accepted.",
        )

    if invitation.status == InvitationStatus.REVOKED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invitation has been revoked.",
        )

    if utc_now() > invitation.expires_at or invitation.status == InvitationStatus.EXPIRED:
        invitation.status = InvitationStatus.EXPIRED
        db.flush()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invitation has expired.",
        )

    # Email match validation
    if user.email.strip().lower() != invitation.email.strip().lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"This invitation was addressed to '{invitation.email}', but you are signed in as '{user.email}'.",
        )

    # Check for existing membership (idempotency / duplicate check)
    existing_membership = db.execute(
        select(Membership).where(
            Membership.workspace_id == invitation.workspace_id,
            Membership.user_id == user.id,
        )
    ).scalar_one_or_none()

    if existing_membership:
        invitation.status = InvitationStatus.ACCEPTED
        db.flush()
        workspace = db.get(Workspace, invitation.workspace_id)
        return existing_membership, workspace

    # Fetch workspace
    workspace = db.get(Workspace, invitation.workspace_id)
    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found or has been deleted.",
        )

    # Create membership
    active_member_count = db.scalar(
        select(func.count(Membership.id)).where(
            Membership.workspace_id == invitation.workspace_id,
            Membership.status == MembershipStatus.ACTIVE,
        )
    ) or 0
    try:
        member_limit = EntitlementService.get_entitlement_limit(db, invitation.workspace_id, "members")
        if member_limit != -1 and active_member_count >= member_limit:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Workspace member limit reached ({active_member_count}/{member_limit}). The workspace owner must upgrade the subscription plan to add more members.",
            )
    except HTTPException:
        raise
    except Exception:
        pass

    membership = Membership(
        id=uuid.uuid4(),
        user_id=user.id,
        workspace_id=invitation.workspace_id,
        role=invitation.role,
        status=MembershipStatus.ACTIVE,
    )
    db.add(membership)

    # Mark invitation accepted
    invitation.status = InvitationStatus.ACCEPTED
    db.flush()
    try:
        UsageMeteringService.reconcile_member_usage(db, invitation.workspace_id)
    except Exception:
        pass

    # Log audit event
    log_audit_event(
        db=db,
        action="INVITATION_ACCEPTED",
        resource_type="invitation",
        resource_id=str(invitation.id),
        workspace_id=workspace.id,
        actor_id=user.id,
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata={
            "user_id": str(user.id),
            "role": invitation.role,
        },
    )

    return membership, workspace
