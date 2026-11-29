import re
import secrets
import uuid
from typing import List, Optional, Tuple, Dict, Any
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.core.permissions import (
    validate_role_mutation,
    validate_member_removal,
)
from app.db.models.workspace import Workspace, WorkspaceStatus
from app.db.models.membership import Membership, MembershipRole, MembershipStatus
from app.db.models.user import User
from app.db.models.resource import AnalysisResource
from app.services.audit_service import log_audit_event


def generate_unique_slug(db: Session, base_name: str) -> str:
    """Generate a clean, url-friendly slug ensuring uniqueness."""
    slug_base = re.sub(r"[^a-z0-9]+", "-", base_name.lower()).strip("-")
    if not slug_base:
        slug_base = "workspace"

    slug = slug_base
    while True:
        existing = db.execute(select(Workspace).where(Workspace.slug == slug)).scalar_one_or_none()
        if not existing:
            return slug
        slug = f"{slug_base}-{secrets.token_hex(3)}"


def create_workspace_for_user(
    db: Session,
    user: User,
    name: Optional[str] = None,
    description: Optional[str] = None,
    correlation_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> Workspace:
    """
    Creates a workspace, assigns user as initial OWNER, and records audit event.
    Executed in a single database transaction.
    """
    ws_name = name.strip() if name and name.strip() else f"{user.full_name}'s Workspace"
    slug = generate_unique_slug(db, ws_name)

    workspace = Workspace(
        id=uuid.uuid4(),
        name=ws_name,
        slug=slug,
        description=description,
        status=WorkspaceStatus.ACTIVE,
        owner_id=user.id,
    )
    db.add(workspace)
    db.flush()

    membership = Membership(
        id=uuid.uuid4(),
        user_id=user.id,
        workspace_id=workspace.id,
        role=MembershipRole.OWNER,
        status=MembershipStatus.ACTIVE,
    )
    db.add(membership)
    db.flush()

    # Audit logging
    log_audit_event(
        db=db,
        action="WORKSPACE_CREATED",
        resource_type="workspace",
        resource_id=str(workspace.id),
        workspace_id=workspace.id,
        actor_id=user.id,
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata={"name": ws_name, "slug": slug},
    )

    return workspace


def get_user_workspaces(db: Session, user_id: uuid.UUID) -> List[dict]:
    """Retrieve all workspaces the user has an active membership in, alongside their role."""
    results = db.execute(
        select(Workspace, Membership.role)
        .join(Membership, Membership.workspace_id == Workspace.id)
        .where(
            Membership.user_id == user_id,
            Membership.status == MembershipStatus.ACTIVE,
        )
        .order_by(Workspace.created_at.asc())
    ).all()

    workspaces = []
    for ws, role in results:
        workspaces.append({
            "id": ws.id,
            "name": ws.name,
            "slug": ws.slug,
            "description": ws.description,
            "status": ws.status,
            "owner_id": ws.owner_id,
            "role": role,
            "created_at": ws.created_at,
        })
    return workspaces


def get_workspace_and_membership_for_user(
    db: Session,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Optional[Tuple[Workspace, Membership]]:
    """
    Core Tenant Isolation helper: Returns Workspace and Membership ONLY IF the user
    has an active membership in this workspace. Returns None if unauthorized or not found.
    """
    stmt = (
        select(Workspace, Membership)
        .join(Membership, Membership.workspace_id == Workspace.id)
        .where(
            Workspace.id == workspace_id,
            Membership.user_id == user_id,
            Membership.status == MembershipStatus.ACTIVE,
        )
    )
    result = db.execute(stmt).first()
    if not result:
        return None
    return result[0], result[1]


def update_workspace(
    db: Session,
    workspace: Workspace,
    name: Optional[str] = None,
    description: Optional[str] = None,
    actor_id: Optional[uuid.UUID] = None,
    correlation_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> Workspace:
    """Updates workspace metadata with audit trail."""
    changes = {}
    if name is not None and name.strip() != workspace.name:
        changes["old_name"] = workspace.name
        workspace.name = name.strip()
        changes["new_name"] = workspace.name

    if description is not None and description != workspace.description:
        changes["old_description"] = workspace.description
        workspace.description = description
        changes["new_description"] = workspace.description

    db.flush()

    if changes:
        log_audit_event(
            db=db,
            action="WORKSPACE_UPDATED",
            resource_type="workspace",
            resource_id=str(workspace.id),
            workspace_id=workspace.id,
            actor_id=actor_id,
            correlation_id=correlation_id,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata=changes,
        )

    return workspace


def archive_workspace(
    db: Session,
    workspace: Workspace,
    actor_id: Optional[uuid.UUID] = None,
    correlation_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> Workspace:
    """Archives workspace with audit trail."""
    workspace.status = WorkspaceStatus.ARCHIVED
    db.flush()

    log_audit_event(
        db=db,
        action="WORKSPACE_ARCHIVED",
        resource_type="workspace",
        resource_id=str(workspace.id),
        workspace_id=workspace.id,
        actor_id=actor_id,
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return workspace


def delete_workspace(
    db: Session,
    workspace: Workspace,
    actor_id: Optional[uuid.UUID] = None,
    correlation_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> None:
    """
    Safeguarded workspace deletion:
    Logs audit event and deletes workspace, cascading through memberships and invitations.
    """
    log_audit_event(
        db=db,
        action="WORKSPACE_DELETED",
        resource_type="workspace",
        resource_id=str(workspace.id),
        workspace_id=workspace.id,
        actor_id=actor_id,
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata={"name": workspace.name, "slug": workspace.slug},
    )

    db.delete(workspace)
    db.flush()


def transfer_workspace_ownership(
    db: Session,
    workspace: Workspace,
    current_owner: User,
    new_owner_id: uuid.UUID,
    correlation_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> Tuple[Membership, Membership]:
    """
    Executes protected ownership transfer:
    1. Validates current user is OWNER.
    2. Validates new owner is an active member in this workspace.
    3. New owner role becomes OWNER.
    4. Former owner role becomes ADMIN.
    5. Updates workspace.owner_id.
    6. Logs audit trail.
    All inside one atomic transaction.
    """
    if workspace.owner_id != current_owner.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the current workspace OWNER can transfer ownership.",
        )

    if current_owner.id == new_owner_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot transfer ownership to yourself.",
        )

    # Fetch target member
    target_membership = db.execute(
        select(Membership).where(
            Membership.workspace_id == workspace.id,
            Membership.user_id == new_owner_id,
            Membership.status == MembershipStatus.ACTIVE,
        )
    ).scalar_one_or_none()

    if not target_membership:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target user is not an active member of this workspace.",
        )

    # Fetch current owner's membership
    current_membership = db.execute(
        select(Membership).where(
            Membership.workspace_id == workspace.id,
            Membership.user_id == current_owner.id,
        )
    ).scalar_one_or_none()

    # Atomic swap
    target_membership.role = MembershipRole.OWNER
    if current_membership:
        current_membership.role = MembershipRole.ADMIN
    workspace.owner_id = new_owner_id

    db.flush()

    log_audit_event(
        db=db,
        action="OWNERSHIP_TRANSFERRED",
        resource_type="workspace",
        resource_id=str(workspace.id),
        workspace_id=workspace.id,
        actor_id=current_owner.id,
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata={
            "former_owner_id": str(current_owner.id),
            "new_owner_id": str(new_owner_id),
        },
    )

    return target_membership, current_membership


def get_workspace_members(db: Session, workspace_id: uuid.UUID) -> List[Dict[str, Any]]:
    """Returns all members of a workspace with user details."""
    stmt = (
        select(Membership, User.email, User.full_name)
        .join(User, Membership.user_id == User.id)
        .where(Membership.workspace_id == workspace_id)
        .order_by(Membership.created_at.asc())
    )
    results = db.execute(stmt).all()

    members = []
    for membership, email, full_name in results:
        members.append({
            "id": membership.id,
            "user_id": membership.user_id,
            "workspace_id": membership.workspace_id,
            "email": email,
            "full_name": full_name,
            "role": membership.role,
            "status": membership.status,
            "joined_at": membership.created_at,
        })
    return members


def update_member_role(
    db: Session,
    workspace: Workspace,
    actor_membership: Membership,
    target_user_id: uuid.UUID,
    new_role: str,
    correlation_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> Membership:
    """Updates a member's role with RBAC safeguards and audit log."""
    target_membership = db.execute(
        select(Membership).where(
            Membership.workspace_id == workspace.id,
            Membership.user_id == target_user_id,
        )
    ).scalar_one_or_none()

    if not target_membership:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found in this workspace.",
        )

    is_self = actor_membership.user_id == target_user_id
    validate_role_mutation(
        actor_role=actor_membership.role,
        target_current_role=target_membership.role,
        target_new_role=new_role,
        is_self=is_self,
    )

    old_role = target_membership.role
    target_membership.role = new_role
    db.flush()

    log_audit_event(
        db=db,
        action="MEMBERSHIP_ROLE_UPDATED",
        resource_type="membership",
        resource_id=str(target_membership.id),
        workspace_id=workspace.id,
        actor_id=actor_membership.user_id,
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata={
            "target_user_id": str(target_user_id),
            "old_role": old_role,
            "new_role": new_role,
        },
    )

    return target_membership


def remove_member(
    db: Session,
    workspace: Workspace,
    actor_membership: Membership,
    target_user_id: uuid.UUID,
    correlation_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> None:
    """Removes a member from a workspace with safeguards and audit log."""
    target_membership = db.execute(
        select(Membership).where(
            Membership.workspace_id == workspace.id,
            Membership.user_id == target_user_id,
        )
    ).scalar_one_or_none()

    if not target_membership:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found in this workspace.",
        )

    is_self = actor_membership.user_id == target_user_id
    validate_member_removal(
        actor_role=actor_membership.role,
        target_role=target_membership.role,
        is_self=is_self,
    )

    target_id = target_membership.id
    target_role = target_membership.role
    db.delete(target_membership)
    db.flush()

    log_audit_event(
        db=db,
        action="MEMBER_REMOVED",
        resource_type="membership",
        resource_id=str(target_id),
        workspace_id=workspace.id,
        actor_id=actor_membership.user_id,
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata={
            "target_user_id": str(target_user_id),
            "target_role": target_role,
            "was_self_removal": is_self,
        },
    )


# Tenant-Scoped Resource Operations (for testing and general tenant isolation verification)
def create_analysis_resource(
    db: Session,
    workspace_id: uuid.UUID,
    name: str,
    resource_type: str = "analysis",
    config: Optional[Dict[str, Any]] = None,
    created_by_id: Optional[uuid.UUID] = None,
) -> AnalysisResource:
    """Creates a resource strictly scoped to a workspace."""
    resource = AnalysisResource(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        name=name,
        resource_type=resource_type,
        config=config,
        created_by_id=created_by_id,
    )
    db.add(resource)
    db.flush()
    return resource


def get_workspace_resource_by_id(
    db: Session,
    workspace_id: uuid.UUID,
    resource_id: uuid.UUID,
) -> Optional[AnalysisResource]:
    """Retrieves a resource ensuring it belongs to the authorized workspace."""
    stmt = select(AnalysisResource).where(
        AnalysisResource.id == resource_id,
        AnalysisResource.workspace_id == workspace_id,
    )
    return db.execute(stmt).scalar_one_or_none()


def list_workspace_resources(
    db: Session,
    workspace_id: uuid.UUID,
) -> List[AnalysisResource]:
    """Lists all resources belonging to a workspace."""
    stmt = select(AnalysisResource).where(
        AnalysisResource.workspace_id == workspace_id
    ).order_by(AnalysisResource.created_at.desc())
    return list(db.execute(stmt).scalars().all())
