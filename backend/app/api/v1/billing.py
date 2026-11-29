"""
Phase 11: SaaS Subscriptions, Usage Metering & Billing REST Endpoints
"""
import uuid
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.permissions import WorkspaceCapability, check_workspace_permission
from app.db.models.user import User
from app.db.models.workspace import Workspace
from app.schemas.billing import (
    BillingSummaryResponse,
    ChangePlanRequest,
    CheckoutSessionRequest,
    CheckoutSessionResponse,
    PlanListResponse,
    PlanResponse,
    PortalSessionRequest,
    PortalSessionResponse,
    SubscriptionResponse,
    WebhookEventResponse,
    WorkspaceUsageResponse,
)
from app.services.billing.billing_service import BillingService
from app.services.billing.entitlement_service import EntitlementService
from app.services.billing.usage_service import UsageMeteringService
from app.services.workspace_service import get_workspace_and_membership_for_user

router = APIRouter(tags=["billing"])


def _verify_workspace_billing_access(
    workspace_id: uuid.UUID,
    user: User,
    db: Session,
    capability: WorkspaceCapability,
) -> Workspace:
    """
    Verifies user membership in the workspace and enforces required capability.
    Returns HTTP 404 on access denial to prevent tenant resource enumeration.
    """
    res = get_workspace_and_membership_for_user(
        workspace_id=workspace_id,
        user_id=user.id,
        db=db,
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workspace '{workspace_id}' not found or access denied.",
        )
    workspace, membership = res
    check_workspace_permission(membership.role, capability)
    return workspace


# ─────────────────────────────────────────────────────────────
# 1. Plans & Entitlements
# ─────────────────────────────────────────────────────────────

@router.get(
    "/billing/plans",
    response_model=PlanListResponse,
    summary="List available subscription plans",
)
def list_plans(
    db: Session = Depends(get_db),
):
    """Returns active subscription plans with full entitlement definitions."""
    plans = EntitlementService.list_active_plans(db)
    return PlanListResponse(
        items=[
            PlanResponse(
                id=p.id,
                name=p.name,
                slug=p.slug,
                description=p.description,
                price_cents=p.price_cents,
                currency=p.currency,
                billing_interval=p.billing_interval,
                is_active=p.is_active,
                features=p.features or {},
                entitlements=[
                    {
                        "metric": ent.metric,
                        "limit_value": ent.limit_value,
                        "unit": ent.unit,
                    }
                    for ent in p.entitlements
                ],
            )
            for p in plans
        ]
    )


# ─────────────────────────────────────────────────────────────
# 2. Workspace Billing Summary & Usage
# ─────────────────────────────────────────────────────────────

@router.get(
    "/workspaces/{workspace_id}/billing",
    response_model=BillingSummaryResponse,
    summary="Get workspace billing summary, current subscription, and usage meters",
)
def get_workspace_billing(
    workspace_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves current plan, active subscription, and live usage counters."""
    _verify_workspace_billing_access(
        workspace_id=workspace_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.BILLING_VIEW,
    )
    summary = BillingService.get_billing_summary(db, workspace_id)
    return summary


@router.get(
    "/workspaces/{workspace_id}/billing/usage",
    response_model=WorkspaceUsageResponse,
    summary="Get detailed workspace usage metrics",
)
def get_workspace_usage(
    workspace_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns usage breakdown across storage, upload limits, AI requests, ETL jobs, and members."""
    _verify_workspace_billing_access(
        workspace_id=workspace_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.BILLING_VIEW,
    )
    usage = UsageMeteringService.get_workspace_usage_summary(db, workspace_id)
    return usage


# ─────────────────────────────────────────────────────────────
# 3. Checkout, Portal & Plan Management (Owner Only)
# ─────────────────────────────────────────────────────────────

@router.post(
    "/workspaces/{workspace_id}/billing/checkout",
    response_model=CheckoutSessionResponse,
    summary="Create checkout session for subscription upgrade",
)
def create_checkout_session(
    workspace_id: uuid.UUID,
    body: CheckoutSessionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generates hosted checkout session with billing provider. Requires BILLING_MANAGE (OWNER)."""
    workspace = _verify_workspace_billing_access(
        workspace_id=workspace_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.BILLING_MANAGE,
    )
    session_data = BillingService.create_checkout_session(
        db=db,
        workspace=workspace,
        user=current_user,
        plan_slug=body.plan_slug,
        success_url=body.success_url,
        cancel_url=body.cancel_url,
    )
    return CheckoutSessionResponse(
        session_id=session_data["session_id"],
        url=session_data["url"],
        provider=session_data.get("provider", "mock"),
    )


@router.post(
    "/workspaces/{workspace_id}/billing/portal",
    response_model=PortalSessionResponse,
    summary="Create customer portal session",
)
def create_portal_session(
    workspace_id: uuid.UUID,
    body: Optional[PortalSessionRequest] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generates customer billing portal session URL. Requires BILLING_MANAGE (OWNER)."""
    workspace = _verify_workspace_billing_access(
        workspace_id=workspace_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.BILLING_MANAGE,
    )
    return_url = body.return_url if body else None
    portal_data = BillingService.create_portal_session(
        db=db,
        workspace=workspace,
        user=current_user,
        return_url=return_url,
    )
    return PortalSessionResponse(url=portal_data["url"])


@router.post(
    "/workspaces/{workspace_id}/billing/change-plan",
    response_model=SubscriptionResponse,
    summary="Change workspace subscription plan directly",
)
def change_plan(
    workspace_id: uuid.UUID,
    body: ChangePlanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Upgrades or downgrades plan. Requires BILLING_MANAGE (OWNER)."""
    workspace = _verify_workspace_billing_access(
        workspace_id=workspace_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.BILLING_MANAGE,
    )
    sub = BillingService.change_plan(
        db=db,
        workspace=workspace,
        user=current_user,
        new_plan_slug=body.plan_slug,
    )
    return SubscriptionResponse(
        id=sub.id,
        workspace_id=sub.workspace_id,
        plan_id=sub.plan_id,
        plan_slug=sub.plan.slug,
        plan_name=sub.plan.name,
        status=sub.status,
        provider=sub.provider,
        current_period_start=sub.current_period_start,
        current_period_end=sub.current_period_end,
        cancel_at_period_end=sub.cancel_at_period_end,
        trial_start=sub.trial_start,
        trial_end=sub.trial_end,
    )


@router.post(
    "/workspaces/{workspace_id}/billing/cancel",
    response_model=SubscriptionResponse,
    summary="Cancel subscription at period end",
)
def cancel_subscription(
    workspace_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Flags subscription to cancel at end of billing cycle. Requires BILLING_MANAGE (OWNER)."""
    workspace = _verify_workspace_billing_access(
        workspace_id=workspace_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.BILLING_MANAGE,
    )
    sub = BillingService.cancel_subscription(
        db=db,
        workspace=workspace,
        user=current_user,
    )
    return SubscriptionResponse(
        id=sub.id,
        workspace_id=sub.workspace_id,
        plan_id=sub.plan_id,
        plan_slug=sub.plan.slug,
        plan_name=sub.plan.name,
        status=sub.status,
        provider=sub.provider,
        current_period_start=sub.current_period_start,
        current_period_end=sub.current_period_end,
        cancel_at_period_end=sub.cancel_at_period_end,
        trial_start=sub.trial_start,
        trial_end=sub.trial_end,
    )


@router.post(
    "/workspaces/{workspace_id}/billing/reconcile",
    response_model=WorkspaceUsageResponse,
    summary="Reconcile usage counters against actual database and lakehouse records",
)
def reconcile_usage(
    workspace_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Forces synchronization between stored usage counters and actual assets. Requires BILLING_MANAGE (OWNER)."""
    _verify_workspace_billing_access(
        workspace_id=workspace_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.BILLING_MANAGE,
    )
    UsageMeteringService.reconcile_storage_usage(db, workspace_id)
    UsageMeteringService.reconcile_member_usage(db, workspace_id)
    usage = UsageMeteringService.get_workspace_usage_summary(db, workspace_id)
    return usage


# ─────────────────────────────────────────────────────────────
# 4. Webhooks
# ─────────────────────────────────────────────────────────────

@router.post(
    "/billing/webhooks/{provider}",
    response_model=WebhookEventResponse,
    summary="Process incoming billing provider webhook events",
)
async def process_webhook(
    provider: str,
    request: Request,
    db: Session = Depends(get_db),
    stripe_signature: Optional[str] = Header(None, alias="Stripe-Signature"),
    x_signature: Optional[str] = Header(None, alias="X-Signature"),
):
    """
    Public webhook receiver.
    Verifies cryptographic signatures, prevents replay attacks via provider_event_id,
    and synchronizes subscription states.
    """
    payload_bytes = await request.body()
    signature = stripe_signature or x_signature

    event = BillingService.process_webhook_event(
        db=db,
        provider_name=provider,
        payload_bytes=payload_bytes,
        signature=signature,
    )

    return WebhookEventResponse(
        status=event.status,
        event_id=event.provider_event_id,
        message="Event processed successfully.",
    )
