from enum import Enum
from typing import Dict, Set
from fastapi import HTTPException, status
from app.db.models.membership import MembershipRole


class WorkspaceCapability(str, Enum):
    # Workspace management
    WORKSPACE_VIEW = "workspace:view"
    WORKSPACE_UPDATE = "workspace:update"
    WORKSPACE_DELETE = "workspace:delete"
    WORKSPACE_ARCHIVE = "workspace:archive"

    # Membership & Governance
    MEMBER_LIST = "member:list"
    MEMBER_UPDATE_ROLE = "member:update_role"
    MEMBER_REMOVE = "member:remove"
    OWNERSHIP_TRANSFER = "ownership:transfer"

    # Invitations
    INVITATION_CREATE = "invitation:create"
    INVITATION_LIST = "invitation:list"
    INVITATION_REVOKE = "invitation:revoke"

    # Analytics & Data operations
    ANALYTICS_RUN = "analytics:run"
    ANALYTICS_VIEW = "analytics:view"

    # Audit & Compliance
    AUDIT_VIEW = "audit:view"

    # Dataset & Lakehouse Operations (Phase 3)
    DATASET_CREATE = "dataset:create"
    DATASET_VIEW = "dataset:view"
    DATASET_UPDATE = "dataset:update"
    DATASET_DELETE = "dataset:delete"
    DATASET_DOWNLOAD = "dataset:download"
    DATASET_PROCESS = "dataset:process"

    # ETL & Transformation Pipeline Operations (Phase 5)
    PIPELINE_CREATE = "pipeline:create"
    PIPELINE_VIEW = "pipeline:view"
    PIPELINE_UPDATE = "pipeline:update"
    PIPELINE_DELETE = "pipeline:delete"
    PIPELINE_EXECUTE = "pipeline:execute"

    # Machine Learning & AutoML Operations (Phase 7)
    MODEL_TRAIN = "model:train"
    MODEL_VIEW = "model:view"
    MODEL_PREDICT = "model:predict"
    MODEL_DELETE = "model:delete"

    # Anomaly Detection & Time-Series Forecasting (Phase 8)
    ANOMALY_RUN = "anomaly:run"
    ANOMALY_VIEW = "anomaly:view"
    FORECAST_RUN = "forecast:run"
    FORECAST_VIEW = "forecast:view"

    # AI Insights & Ask Data (Phase 9)
    AI_INSIGHT_GENERATE = "ai:insight:generate"
    AI_INSIGHT_VIEW = "ai:insight:view"
    AI_CHAT = "ai:chat"
    AI_SUMMARY_GENERATE = "ai:summary:generate"
    AI_SUMMARY_VIEW = "ai:summary:view"

    # Reports, Exports & Scheduled Reporting (Phase 10)
    REPORT_VIEW = "report:view"
    REPORT_CREATE = "report:create"
    REPORT_GENERATE = "report:generate"
    REPORT_SCHEDULE = "report:schedule"
    REPORT_DELETE = "report:delete"
    DATASET_EXPORT = "dataset:export"

    # SaaS Subscriptions, Usage Metering & Billing (Phase 11)
    BILLING_VIEW = "billing:view"
    BILLING_MANAGE = "billing:manage"

    # Notifications & Production Hardening (Phase 12)
    NOTIFICATION_VIEW = "notification:view"


# Role-Based Permission Matrix
ROLE_PERMISSIONS: Dict[str, Set[WorkspaceCapability]] = {
    MembershipRole.OWNER: {
        WorkspaceCapability.WORKSPACE_VIEW,
        WorkspaceCapability.WORKSPACE_UPDATE,
        WorkspaceCapability.WORKSPACE_DELETE,
        WorkspaceCapability.WORKSPACE_ARCHIVE,
        WorkspaceCapability.MEMBER_LIST,
        WorkspaceCapability.MEMBER_UPDATE_ROLE,
        WorkspaceCapability.MEMBER_REMOVE,
        WorkspaceCapability.OWNERSHIP_TRANSFER,
        WorkspaceCapability.INVITATION_CREATE,
        WorkspaceCapability.INVITATION_LIST,
        WorkspaceCapability.INVITATION_REVOKE,
        WorkspaceCapability.ANALYTICS_RUN,
        WorkspaceCapability.ANALYTICS_VIEW,
        WorkspaceCapability.AUDIT_VIEW,
        WorkspaceCapability.DATASET_CREATE,
        WorkspaceCapability.DATASET_VIEW,
        WorkspaceCapability.DATASET_UPDATE,
        WorkspaceCapability.DATASET_DELETE,
        WorkspaceCapability.DATASET_DOWNLOAD,
        WorkspaceCapability.DATASET_PROCESS,
        WorkspaceCapability.PIPELINE_CREATE,
        WorkspaceCapability.PIPELINE_VIEW,
        WorkspaceCapability.PIPELINE_UPDATE,
        WorkspaceCapability.PIPELINE_DELETE,
        WorkspaceCapability.PIPELINE_EXECUTE,
        WorkspaceCapability.MODEL_TRAIN,
        WorkspaceCapability.MODEL_VIEW,
        WorkspaceCapability.MODEL_PREDICT,
        WorkspaceCapability.MODEL_DELETE,
        WorkspaceCapability.ANOMALY_RUN,
        WorkspaceCapability.ANOMALY_VIEW,
        WorkspaceCapability.FORECAST_RUN,
        WorkspaceCapability.FORECAST_VIEW,
        WorkspaceCapability.AI_INSIGHT_GENERATE,
        WorkspaceCapability.AI_INSIGHT_VIEW,
        WorkspaceCapability.AI_CHAT,
        WorkspaceCapability.AI_SUMMARY_GENERATE,
        WorkspaceCapability.AI_SUMMARY_VIEW,
        WorkspaceCapability.REPORT_VIEW,
        WorkspaceCapability.REPORT_CREATE,
        WorkspaceCapability.REPORT_GENERATE,
        WorkspaceCapability.REPORT_SCHEDULE,
        WorkspaceCapability.REPORT_DELETE,
        WorkspaceCapability.DATASET_EXPORT,
        WorkspaceCapability.BILLING_VIEW,
        WorkspaceCapability.BILLING_MANAGE,
        WorkspaceCapability.NOTIFICATION_VIEW,
    },
    MembershipRole.ADMIN: {
        WorkspaceCapability.WORKSPACE_VIEW,
        WorkspaceCapability.WORKSPACE_UPDATE,
        WorkspaceCapability.MEMBER_LIST,
        WorkspaceCapability.MEMBER_UPDATE_ROLE,
        WorkspaceCapability.MEMBER_REMOVE,
        WorkspaceCapability.INVITATION_CREATE,
        WorkspaceCapability.INVITATION_LIST,
        WorkspaceCapability.INVITATION_REVOKE,
        WorkspaceCapability.ANALYTICS_RUN,
        WorkspaceCapability.ANALYTICS_VIEW,
        WorkspaceCapability.AUDIT_VIEW,
        WorkspaceCapability.DATASET_CREATE,
        WorkspaceCapability.DATASET_VIEW,
        WorkspaceCapability.DATASET_UPDATE,
        WorkspaceCapability.DATASET_DELETE,
        WorkspaceCapability.DATASET_DOWNLOAD,
        WorkspaceCapability.DATASET_PROCESS,
        WorkspaceCapability.PIPELINE_CREATE,
        WorkspaceCapability.PIPELINE_VIEW,
        WorkspaceCapability.PIPELINE_UPDATE,
        WorkspaceCapability.PIPELINE_DELETE,
        WorkspaceCapability.PIPELINE_EXECUTE,
        WorkspaceCapability.MODEL_TRAIN,
        WorkspaceCapability.MODEL_VIEW,
        WorkspaceCapability.MODEL_PREDICT,
        WorkspaceCapability.MODEL_DELETE,
        WorkspaceCapability.ANOMALY_RUN,
        WorkspaceCapability.ANOMALY_VIEW,
        WorkspaceCapability.FORECAST_RUN,
        WorkspaceCapability.FORECAST_VIEW,
        WorkspaceCapability.AI_INSIGHT_GENERATE,
        WorkspaceCapability.AI_INSIGHT_VIEW,
        WorkspaceCapability.AI_CHAT,
        WorkspaceCapability.AI_SUMMARY_GENERATE,
        WorkspaceCapability.AI_SUMMARY_VIEW,
        WorkspaceCapability.REPORT_VIEW,
        WorkspaceCapability.REPORT_CREATE,
        WorkspaceCapability.REPORT_GENERATE,
        WorkspaceCapability.REPORT_SCHEDULE,
        WorkspaceCapability.REPORT_DELETE,
        WorkspaceCapability.DATASET_EXPORT,
        WorkspaceCapability.BILLING_VIEW,
        WorkspaceCapability.NOTIFICATION_VIEW,
        # Note: WORKSPACE_DELETE, WORKSPACE_ARCHIVE, OWNERSHIP_TRANSFER, and BILLING_MANAGE are OWNER only!
    },
    MembershipRole.MEMBER: {
        WorkspaceCapability.WORKSPACE_VIEW,
        WorkspaceCapability.MEMBER_LIST,
        WorkspaceCapability.ANALYTICS_RUN,
        WorkspaceCapability.ANALYTICS_VIEW,
        WorkspaceCapability.DATASET_CREATE,
        WorkspaceCapability.DATASET_VIEW,
        WorkspaceCapability.DATASET_UPDATE,
        WorkspaceCapability.DATASET_DOWNLOAD,
        WorkspaceCapability.DATASET_PROCESS,
        WorkspaceCapability.PIPELINE_CREATE,
        WorkspaceCapability.PIPELINE_VIEW,
        WorkspaceCapability.PIPELINE_UPDATE,
        WorkspaceCapability.PIPELINE_EXECUTE,
        WorkspaceCapability.MODEL_TRAIN,
        WorkspaceCapability.MODEL_VIEW,
        WorkspaceCapability.MODEL_PREDICT,
        WorkspaceCapability.MODEL_DELETE,
        WorkspaceCapability.ANOMALY_RUN,
        WorkspaceCapability.ANOMALY_VIEW,
        WorkspaceCapability.FORECAST_RUN,
        WorkspaceCapability.FORECAST_VIEW,
        WorkspaceCapability.AI_INSIGHT_GENERATE,
        WorkspaceCapability.AI_INSIGHT_VIEW,
        WorkspaceCapability.AI_CHAT,
        WorkspaceCapability.AI_SUMMARY_GENERATE,
        WorkspaceCapability.AI_SUMMARY_VIEW,
        WorkspaceCapability.REPORT_VIEW,
        WorkspaceCapability.REPORT_CREATE,
        WorkspaceCapability.REPORT_GENERATE,
        WorkspaceCapability.DATASET_EXPORT,
        WorkspaceCapability.BILLING_VIEW,
        WorkspaceCapability.NOTIFICATION_VIEW,
    },
    MembershipRole.VIEWER: {
        WorkspaceCapability.WORKSPACE_VIEW,
        WorkspaceCapability.MEMBER_LIST,
        WorkspaceCapability.ANALYTICS_VIEW,
        WorkspaceCapability.DATASET_VIEW,
        WorkspaceCapability.DATASET_DOWNLOAD,
        WorkspaceCapability.PIPELINE_VIEW,
        WorkspaceCapability.MODEL_VIEW,
        WorkspaceCapability.MODEL_PREDICT,
        WorkspaceCapability.ANOMALY_VIEW,
        WorkspaceCapability.FORECAST_VIEW,
        WorkspaceCapability.AI_INSIGHT_VIEW,
        WorkspaceCapability.AI_CHAT,
        WorkspaceCapability.AI_SUMMARY_VIEW,
        WorkspaceCapability.REPORT_VIEW,
        WorkspaceCapability.BILLING_VIEW,
        WorkspaceCapability.NOTIFICATION_VIEW,
        # Note: ANALYTICS_RUN, MODEL_TRAIN, MODEL_DELETE, ANOMALY_RUN, FORECAST_RUN, AI_INSIGHT_GENERATE, AI_SUMMARY_GENERATE, REPORT_GENERATE, REPORT_CREATE, REPORT_DELETE, BILLING_MANAGE prohibited for VIEWER
    },
}


def has_workspace_permission(role: str, capability: WorkspaceCapability) -> bool:
    """Checks whether the given role has the requested capability."""
    allowed_caps = ROLE_PERMISSIONS.get(role, set())
    return capability in allowed_caps


def check_workspace_permission(role: str, capability: WorkspaceCapability) -> None:
    """Raises HTTP 403 Forbidden if the role lacks the capability."""
    if not has_workspace_permission(role, capability):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Operation not permitted. Role '{role}' lacks '{capability.value}' capability.",
        )


def validate_role_mutation(
    actor_role: str,
    target_current_role: str,
    target_new_role: str,
    is_self: bool = False,
) -> None:
    """
    Enforces strict administrative safeguards for role mutations:
    - Only OWNER can transfer ownership (ADMIN cannot promote to OWNER).
    - ADMIN cannot modify the role of OWNER.
    - ADMIN cannot modify the role of another ADMIN.
    - OWNER cannot demote themselves directly without transferring ownership.
    """
    if target_new_role not in MembershipRole.ALL_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid target role: '{target_new_role}'.",
        )

    # Nobody can promote someone to OWNER via standard role update
    if target_new_role == MembershipRole.OWNER and target_current_role != MembershipRole.OWNER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot assign OWNER role via standard role update. Use the ownership transfer workflow.",
        )

    # Actor is OWNER
    if actor_role == MembershipRole.OWNER:
        if is_self and target_new_role != MembershipRole.OWNER:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Workspace OWNER cannot demote self without transferring ownership first.",
            )
        return

    # Actor is ADMIN
    if actor_role == MembershipRole.ADMIN:
        if is_self:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admins cannot modify their own role.",
            )
        if target_current_role == MembershipRole.OWNER:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admins cannot modify the role of the workspace OWNER.",
            )
        if target_current_role == MembershipRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admins cannot modify the role of other Admins.",
            )
        return

    # Other roles have no permission
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=f"Role '{actor_role}' is not authorized to change member roles.",
    )


def validate_member_removal(
    actor_role: str,
    target_role: str,
    is_self: bool = False,
) -> None:
    """
    Enforces strict administrative safeguards for member removal:
    - OWNER cannot be removed by anyone (must delete workspace or transfer ownership first).
    - Users can remove themselves (leave), unless they are OWNER.
    - ADMIN cannot remove OWNER or another ADMIN.
    """
    if target_role == MembershipRole.OWNER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Workspace OWNER cannot be removed from workspace.",
        )

    # Leaving workspace
    if is_self:
        return

    # Administrative removal
    if actor_role == MembershipRole.OWNER:
        return

    if actor_role == MembershipRole.ADMIN:
        if target_role == MembershipRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admins cannot remove other Admins from the workspace.",
            )
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=f"Role '{actor_role}' is not authorized to remove members.",
    )
