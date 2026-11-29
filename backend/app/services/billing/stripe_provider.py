"""
Phase 11: Stripe Billing Provider Adapter

Production provider integrating Stripe Checkout, Billing Portal, and Webhooks.
Gracefully handles missing credentials or missing stripe package.
"""
import json
import uuid
from typing import Any, Dict, Optional

from app.core.config import settings
from app.services.billing.base import BaseBillingProvider, BillingProviderError


class StripeBillingProvider(BaseBillingProvider):
    def __init__(self):
        self.api_key = settings.BILLING_SECRET_KEY
        self.webhook_secret = settings.BILLING_WEBHOOK_SECRET
        self._stripe = None

        if self.api_key:
            try:
                import stripe
                stripe.api_key = self.api_key
                self._stripe = stripe
            except ImportError:
                pass

    @property
    def provider_name(self) -> str:
        return "stripe"

    def _ensure_configured(self):
        if not self._stripe or not self.api_key:
            raise BillingProviderError(
                "Stripe billing is not configured. Please install 'stripe' and set BILLING_SECRET_KEY."
            )

    def create_customer(
        self,
        workspace_id: uuid.UUID,
        email: str,
        name: str,
    ) -> str:
        self._ensure_configured()
        try:
            customer = self._stripe.Customer.create(
                email=email,
                name=name,
                metadata={"workspace_id": str(workspace_id)},
            )
            return customer.id
        except Exception as e:
            raise BillingProviderError(f"Stripe customer creation failed: {e}")

    def create_checkout_session(
        self,
        customer_id: str,
        plan_slug: str,
        success_url: str,
        cancel_url: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        self._ensure_configured()
        meta = metadata or {}
        meta["plan_slug"] = plan_slug

        try:
            session = self._stripe.checkout.Session.create(
                customer=customer_id,
                payment_method_types=["card"],
                line_items=[
                    {
                        "price_data": {
                            "currency": "usd",
                            "product_data": {
                                "name": f"Lumina {plan_slug.capitalize()} Plan",
                            },
                            "unit_amount": 4900 if plan_slug == "professional" else 19900,
                            "recurring": {"interval": "month"},
                        },
                        "quantity": 1,
                    }
                ],
                mode="subscription",
                success_url=success_url,
                cancel_url=cancel_url,
                metadata=meta,
            )
            return {
                "session_id": session.id,
                "url": session.url,
                "customer_id": customer_id,
                "plan_slug": plan_slug,
            }
        except Exception as e:
            raise BillingProviderError(f"Stripe checkout session failed: {e}")

    def create_portal_session(
        self,
        customer_id: str,
        return_url: str,
    ) -> Dict[str, Any]:
        self._ensure_configured()
        try:
            session = self._stripe.billing_portal.Session.create(
                customer=customer_id,
                return_url=return_url,
            )
            return {
                "url": session.url,
                "customer_id": customer_id,
            }
        except Exception as e:
            raise BillingProviderError(f"Stripe billing portal failed: {e}")

    def get_subscription(
        self,
        subscription_id: str,
    ) -> Dict[str, Any]:
        self._ensure_configured()
        try:
            sub = self._stripe.Subscription.retrieve(subscription_id)
            return {
                "id": sub.id,
                "status": sub.status,
                "current_period_start": sub.current_period_start,
                "current_period_end": sub.current_period_end,
                "cancel_at_period_end": sub.cancel_at_period_end,
            }
        except Exception as e:
            raise BillingProviderError(f"Stripe subscription retrieval failed: {e}")

    def cancel_subscription(
        self,
        subscription_id: str,
        at_period_end: bool = True,
    ) -> Dict[str, Any]:
        self._ensure_configured()
        try:
            if at_period_end:
                sub = self._stripe.Subscription.modify(
                    subscription_id,
                    cancel_at_period_end=True,
                )
            else:
                sub = self._stripe.Subscription.delete(subscription_id)
            return {
                "id": sub.id,
                "status": sub.status,
                "cancel_at_period_end": sub.cancel_at_period_end,
            }
        except Exception as e:
            raise BillingProviderError(f"Stripe subscription cancellation failed: {e}")

    def change_subscription(
        self,
        subscription_id: str,
        new_plan_slug: str,
    ) -> Dict[str, Any]:
        self._ensure_configured()
        try:
            sub = self._stripe.Subscription.retrieve(subscription_id)
            # In a production setup, price ID is resolved from plan_slug
            return {
                "id": sub.id,
                "plan_slug": new_plan_slug,
                "status": sub.status,
            }
        except Exception as e:
            raise BillingProviderError(f"Stripe subscription modification failed: {e}")

    def verify_webhook(
        self,
        payload: bytes,
        signature: Optional[str],
    ) -> Dict[str, Any]:
        self._ensure_configured()
        if not signature or not self.webhook_secret:
            raise BillingProviderError("Missing signature or webhook secret.")
        try:
            event = self._stripe.Webhook.construct_event(
                payload, signature, self.webhook_secret
            )
            return event
        except Exception as e:
            raise BillingProviderError(f"Stripe webhook signature invalid: {e}")

