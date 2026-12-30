"""
Phase 11: Mock Billing Provider for Local Development & Testing

Implements BaseBillingProvider without external API network calls.
Allows deterministic testing of the complete subscription lifecycle,
hosted checkout simulation, customer portal simulation, and webhook processing.
"""
import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from app.core.config import settings
from app.services.billing.base import BaseBillingProvider, BillingProviderError


class MockBillingProvider(BaseBillingProvider):
    @property
    def provider_name(self) -> str:
        return "mock"

    def create_customer(
        self,
        workspace_id: uuid.UUID,
        email: str,
        name: str,
    ) -> str:
        return f"cus_mock_{workspace_id.hex[:12]}"

    def create_checkout_session(
        self,
        customer_id: str,
        plan_slug: str,
        success_url: str,
        cancel_url: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        session_id = f"cs_mock_{uuid.uuid4().hex[:16]}"
        separator = "&" if "?" in success_url else "?"
        url = f"{success_url}{separator}session_id={session_id}&plan={plan_slug}"
        return {
            "session_id": session_id,
            "url": url,
            "customer_id": customer_id,
            "plan_slug": plan_slug,
        }

    def create_portal_session(
        self,
        customer_id: str,
        return_url: str,
    ) -> Dict[str, Any]:
        separator = "&" if "?" in return_url else "?"
        url = f"{return_url}{separator}portal=active&customer_id={customer_id}"
        return {
            "url": url,
            "customer_id": customer_id,
        }

    def get_subscription(
        self,
        subscription_id: str,
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        return {
            "id": subscription_id,
            "status": "active",
            "current_period_start": now.isoformat(),
            "current_period_end": (now + timedelta(days=30)).isoformat(),
            "cancel_at_period_end": False,
        }

    def cancel_subscription(
        self,
        subscription_id: str,
        at_period_end: bool = True,
    ) -> Dict[str, Any]:
        return {
            "id": subscription_id,
            "status": "active" if at_period_end else "canceled",
            "cancel_at_period_end": at_period_end,
        }

    def change_subscription(
        self,
        subscription_id: str,
        new_plan_slug: str,
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        return {
            "id": subscription_id,
            "plan_slug": new_plan_slug,
            "status": "active",
            "current_period_start": now.isoformat(),
            "current_period_end": (now + timedelta(days=30)).isoformat(),
        }

    def verify_webhook(
        self,
        payload: bytes,
        signature: Optional[str],
    ) -> Dict[str, Any]:
        # Unsigned events are accepted only for local development without a secret.
        # Anywhere else they would let anyone change the plan of a workspace.
        secret = settings.BILLING_WEBHOOK_SECRET
        if not secret and settings.is_production:
            raise BillingProviderError("Webhooks are disabled: no webhook secret is configured.")
        if secret:
            expected = hmac.new(
                secret.encode("utf-8"),
                payload,
                hashlib.sha256,
            ).hexdigest()
            if not hmac.compare_digest((signature or "").encode("utf-8"), expected.encode("utf-8")):
                raise BillingProviderError("Invalid webhook signature.")

        try:
            return json.loads(payload.decode("utf-8"))
        except ValueError:
            raise BillingProviderError("Invalid JSON payload.")

