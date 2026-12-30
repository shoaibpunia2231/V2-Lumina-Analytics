"""
Phase 11: Billing Service

High-level orchestrator for customer registration, checkout sessions,
customer portals, subscription mutations, and idempotent webhook processing.
"""
import hashlib
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import utc_now
from app.db.models.billing import (
    BillingCustomer,
    BillingEvent,
    Plan,
    SubscriptionStatus,
    WorkspaceSubscription,
)
from app.db.models.user import User
from app.db.models.workspace import Workspace
from app.services.audit_service import log_audit_event
from app.services.billing.base import BillingProviderError
from app.services.billing.entitlement_service import EntitlementService
from app.services.billing.provider_factory import get_billing_provider
from app.services.billing.usage_service import UsageMeteringService

logger = logging.getLogger("lumina")


# Ids that this application gives to free subscriptions; the payment provider does not know them.
_LOCAL_SUBSCRIPTION_PREFIXES = ("sub_reg_", "sub_init_")


class BillingService:
    @staticmethod
    def _has_provider_subscription(sub: WorkspaceSubscription) -> bool:
        ref = sub.provider_subscription_id
        return bool(ref) and not ref.startswith(_LOCAL_SUBSCRIPTION_PREFIXES)

    @staticmethod
    def _provider_unavailable(exc: BillingProviderError) -> HTTPException:
        logger.error("Billing provider request failed: %s", exc)
        return HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The payment provider did not accept the request. Nothing was changed. Please try again later.",
        )

    @classmethod
    def get_or_create_customer(
        cls,
        db: Session,
        workspace: Workspace,
        user: User,
    ) -> BillingCustomer:
        """Retrieves or provisions provider customer mapping for the workspace."""
        customer = db.execute(
            select(BillingCustomer).where(BillingCustomer.workspace_id == workspace.id)
        ).scalar_one_or_none()

        if customer:
            return customer

        provider = get_billing_provider()
        provider_customer_id = provider.create_customer(
            workspace_id=workspace.id,
            email=user.email,
            name=user.full_name or workspace.name,
        )

        customer = BillingCustomer(
            id=uuid.uuid4(),
            workspace_id=workspace.id,
            provider=provider.provider_name,
            provider_customer_id=provider_customer_id,
        )
        db.add(customer)
        db.commit()
        db.refresh(customer)
        return customer

    @classmethod
    def get_billing_summary(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
    ) -> Dict[str, Any]:
        """Returns plan details, active subscription status, and usage summary."""
        plan, sub = EntitlementService.get_workspace_plan(db, workspace_id)
        usage = UsageMeteringService.get_workspace_usage_summary(db, workspace_id)
        provider = get_billing_provider()

        plan_dict = {
            "id": plan.id,
            "name": plan.name,
            "slug": plan.slug,
            "description": plan.description,
            "price_cents": plan.price_cents,
            "currency": plan.currency,
            "billing_interval": plan.billing_interval,
            "is_active": plan.is_active,
            "features": plan.features or {},
            "entitlements": [
                {
                    "metric": ent.metric,
                    "limit_value": ent.limit_value,
                    "unit": ent.unit,
                }
                for ent in plan.entitlements
            ],
        }

        sub_dict = {
            "id": sub.id,
            "workspace_id": sub.workspace_id,
            "plan_id": sub.plan_id,
            "plan_slug": plan.slug,
            "plan_name": plan.name,
            "status": sub.status,
            "provider": sub.provider,
            "current_period_start": sub.current_period_start,
            "current_period_end": sub.current_period_end,
            "cancel_at_period_end": sub.cancel_at_period_end,
            "trial_start": sub.trial_start,
            "trial_end": sub.trial_end,
        }

        return {
            "plan": plan_dict,
            "subscription": sub_dict,
            "usage": usage,
            "provider": provider.provider_name,
        }

    @classmethod
    def create_checkout_session(
        cls,
        db: Session,
        workspace: Workspace,
        user: User,
        plan_slug: str,
        success_url: Optional[str] = None,
        cancel_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Creates hosted checkout session with the configured billing provider."""
        plan = EntitlementService.get_plan_by_slug(db, plan_slug)
        if not plan:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Subscription plan '{plan_slug}' not found.",
            )

        provider = get_billing_provider()
        _, sub = EntitlementService.get_workspace_plan(db, workspace.id)
        if (
            provider.provider_name != "mock"
            and cls._has_provider_subscription(sub)
            and sub.status != SubscriptionStatus.CANCELED.value
        ):
            # A second checkout would create a second subscription and charge twice.
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This workspace already has a paid subscription. Change it in the billing portal.",
            )

        s_url = success_url or settings.BILLING_SUCCESS_URL
        c_url = cancel_url or settings.BILLING_CANCEL_URL

        try:
            customer = cls.get_or_create_customer(db, workspace, user)
            session_data = provider.create_checkout_session(
                customer_id=customer.provider_customer_id,
                plan_slug=plan.slug,
                success_url=s_url,
                cancel_url=c_url,
                metadata={"workspace_id": str(workspace.id), "user_id": str(user.id)},
            )
        except BillingProviderError as e:
            raise cls._provider_unavailable(e)

        log_audit_event(
            db=db,
            action="billing:checkout_started",
            resource_type="subscription",
            workspace_id=workspace.id,
            actor_id=user.id,
            resource_id=plan.slug,
            metadata={"plan": plan.slug, "provider": provider.provider_name},
        )

        return session_data

    @classmethod
    def create_portal_session(
        cls,
        db: Session,
        workspace: Workspace,
        user: User,
        return_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Creates customer portal session with the configured billing provider."""
        provider = get_billing_provider()
        r_url = return_url or settings.BILLING_SUCCESS_URL

        try:
            customer = cls.get_or_create_customer(db, workspace, user)
            portal_data = provider.create_portal_session(
                customer_id=customer.provider_customer_id,
                return_url=r_url,
            )
        except BillingProviderError as e:
            raise cls._provider_unavailable(e)

        log_audit_event(
            db=db,
            action="billing:portal_opened",
            resource_type="subscription",
            workspace_id=workspace.id,
            actor_id=user.id,
            resource_id=customer.provider_customer_id,
            metadata={"provider": provider.provider_name},
        )

        return portal_data

    @classmethod
    def change_plan(
        cls,
        db: Session,
        workspace: Workspace,
        user: User,
        new_plan_slug: str,
    ) -> WorkspaceSubscription:
        """
        Directly switches workspace subscription plan.
        Syncs with billing provider and records audit event.
        """
        new_plan = EntitlementService.get_plan_by_slug(db, new_plan_slug)
        if not new_plan:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Target plan '{new_plan_slug}' does not exist.",
            )

        old_plan, sub = EntitlementService.get_workspace_plan(db, workspace.id)
        if old_plan.slug == new_plan.slug:
            return sub

        provider = get_billing_provider()
        is_upgrade = new_plan.price_cents > old_plan.price_cents
        if provider.provider_name == "mock":
            # The mock provider takes no payment, so it may only grant paid plans outside production.
            if is_upgrade and settings.is_production:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Paid plans are not available yet.",
                )
        elif cls._has_provider_subscription(sub):
            # The price is set at the provider; changing only our record would bill the wrong plan.
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This workspace already has a paid subscription. Change it in the billing portal.",
            )
        elif is_upgrade:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="This plan needs a completed checkout.",
            )

        # Update local subscription
        sub.plan_id = new_plan.id
        sub.status = SubscriptionStatus.ACTIVE.value
        sub.cancel_at_period_end = False
        db.commit()
        db.refresh(sub)

        action = (
            "billing:subscription_upgraded"
            if new_plan.price_cents > old_plan.price_cents
            else "billing:subscription_downgraded"
        )
        log_audit_event(
            db=db,
            action=action,
            resource_type="subscription",
            workspace_id=workspace.id,
            actor_id=user.id,
            resource_id=str(sub.id),
            metadata={"old_plan": old_plan.slug, "new_plan": new_plan.slug},
        )
        try:
            from app.db.models.notification import NotificationSeverity, NotificationType
            from app.services.notification_service import NotificationService

            NotificationService.notify_workspace(
                db=db,
                workspace_id=workspace.id,
                notification_type=NotificationType.SUBSCRIPTION_CHANGED,
                title=f"Subscription Plan Changed to {new_plan.name}",
                message=f"Workspace plan updated from {old_plan.name} to {new_plan.name}.",
                severity=NotificationSeverity.INFO,
                link_url="/dashboard/billing",
                metadata={"old_plan": old_plan.slug, "new_plan": new_plan.slug},
            )
        except Exception:
            pass

        return sub

    @classmethod
    def cancel_subscription(
        cls,
        db: Session,
        workspace: Workspace,
        user: User,
    ) -> WorkspaceSubscription:
        """
        Flags subscription to cancel at period end.
        Retains active access until current_period_end.
        """
        _, sub = EntitlementService.get_workspace_plan(db, workspace.id)

        provider = get_billing_provider()
        if cls._has_provider_subscription(sub):
            try:
                provider.cancel_subscription(sub.provider_subscription_id, at_period_end=True)
            except BillingProviderError as e:
                # Never report a cancellation that the provider did not accept.
                raise cls._provider_unavailable(e)

        sub.cancel_at_period_end = True
        db.commit()
        db.refresh(sub)

        log_audit_event(
            db=db,
            action="billing:subscription_canceled",
            resource_type="subscription",
            workspace_id=workspace.id,
            actor_id=user.id,
            resource_id=str(sub.id),
            metadata={"cancel_at_period_end": True},
        )

        return sub

    @classmethod
    def process_webhook_event(
        cls,
        db: Session,
        provider_name: str,
        payload_bytes: bytes,
        signature: Optional[str],
    ) -> BillingEvent:
        """
        Validates webhook signature, checks idempotency via provider_event_id,
        processes subscription events, and records the immutable event log.
        """
        provider = get_billing_provider()
        if provider_name != provider.provider_name:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown billing provider.")
        payload_hash = hashlib.sha256(payload_bytes).hexdigest()

        try:
            event_data = provider.verify_webhook(payload_bytes, signature)
        except BillingProviderError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Webhook verification failed: {e}",
            )

        event_id = str(event_data.get("id") or f"evt_mock_{uuid.uuid4().hex[:12]}")
        event_type = str(event_data.get("type") or "unknown")

        # Idempotency check: verify whether this event was already processed
        existing = db.execute(
            select(BillingEvent).where(BillingEvent.provider_event_id == event_id)
        ).scalar_one_or_none()
        if existing:
            return existing

        billing_event = BillingEvent(
            id=uuid.uuid4(),
            provider=provider_name,
            provider_event_id=event_id,
            event_type=event_type,
            status="processed",
            payload_hash=payload_hash,
            processed_at=datetime.now(timezone.utc),
        )
        db.add(billing_event)

        # Handle specific webhook event types
        try:
            if event_type in ("checkout.session.completed", "mock.checkout.completed"):
                cls._handle_checkout_completed(db, event_data)
            elif event_type in ("customer.subscription.updated", "mock.subscription.updated"):
                cls._handle_subscription_updated(db, event_data)
            elif event_type in ("customer.subscription.deleted", "mock.subscription.deleted"):
                cls._handle_subscription_deleted(db, event_data)
            elif event_type in ("invoice.payment_failed", "mock.payment.failed"):
                cls._handle_payment_failed(db, event_data)
        except Exception as e:
            billing_event.status = "failed"
            billing_event.error_message = str(e)[:1000]

        db.commit()
        db.refresh(billing_event)
        return billing_event

    @classmethod
    def _handle_checkout_completed(cls, db: Session, event_data: Dict[str, Any]):
        data = event_data.get("data", {}).get("object", {}) if "data" in event_data else event_data
        metadata = data.get("metadata", {})
        ws_id_str = metadata.get("workspace_id")
        plan_slug = metadata.get("plan_slug") or data.get("plan_slug")

        if ws_id_str and plan_slug:
            ws_id = uuid.UUID(ws_id_str)
            plan = EntitlementService.get_plan_by_slug(db, plan_slug)
            if plan:
                _, sub = EntitlementService.get_workspace_plan(db, ws_id)
                sub.plan_id = plan.id
                sub.status = SubscriptionStatus.ACTIVE.value
                sub.cancel_at_period_end = False
                sub.provider_subscription_id = data.get("subscription") or data.get("session_id")
                db.flush()

    @classmethod
    def _handle_subscription_updated(cls, db: Session, event_data: Dict[str, Any]):
        data = event_data.get("data", {}).get("object", {}) if "data" in event_data else event_data
        sub_id = data.get("id")
        if sub_id:
            sub = db.execute(
                select(WorkspaceSubscription).where(
                    WorkspaceSubscription.provider_subscription_id == sub_id
                )
            ).scalar_one_or_none()
            if sub:
                status_val = data.get("status")
                if status_val:
                    sub.status = status_val
                sub.cancel_at_period_end = bool(data.get("cancel_at_period_end", False))
                db.flush()

    @classmethod
    def _handle_subscription_deleted(cls, db: Session, event_data: Dict[str, Any]):
        data = event_data.get("data", {}).get("object", {}) if "data" in event_data else event_data
        sub_id = data.get("id")
        if sub_id:
            sub = db.execute(
                select(WorkspaceSubscription).where(
                    WorkspaceSubscription.provider_subscription_id == sub_id
                )
            ).scalar_one_or_none()
            if sub:
                # Downgrade to starter on deleted subscription
                starter_plan = EntitlementService.get_plan_by_slug(db, "starter")
                if starter_plan:
                    sub.plan_id = starter_plan.id
                sub.status = SubscriptionStatus.CANCELED.value
                db.flush()

    @classmethod
    def _handle_payment_failed(cls, db: Session, event_data: Dict[str, Any]):
        data = event_data.get("data", {}).get("object", {}) if "data" in event_data else event_data
        metadata = data.get("metadata", {})
        ws_id_str = metadata.get("workspace_id")
        sub_id = data.get("subscription") or data.get("id")
        ws_id: Optional[uuid.UUID] = None
        if ws_id_str:
            try:
                ws_id = uuid.UUID(ws_id_str)
            except ValueError:
                ws_id = None
        if ws_id is None and sub_id:
            sub = db.execute(
                select(WorkspaceSubscription).where(
                    WorkspaceSubscription.provider_subscription_id == sub_id
                )
            ).scalar_one_or_none()
            if sub:
                ws_id = sub.workspace_id
                sub.status = SubscriptionStatus.PAST_DUE.value
                db.flush()
        if ws_id is not None:
            try:
                from app.db.models.notification import NotificationSeverity, NotificationType
                from app.services.notification_service import NotificationService

                NotificationService.notify_workspace(
                    db=db,
                    workspace_id=ws_id,
                    notification_type=NotificationType.PAYMENT_FAILED,
                    title="Subscription Payment Failed",
                    message="We could not process your latest subscription invoice. Update your payment method.",
                    severity=NotificationSeverity.ERROR,
                    link_url="/dashboard/billing",
                    send_email=True,
                    email_template="payment_failed",
                    email_context={"message": "Invoice payment authorization failed."},
                )
            except Exception:
                pass

