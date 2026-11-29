"""
Phase 11: Billing Provider Factory
"""
from app.core.config import settings
from app.services.billing.base import BaseBillingProvider
from app.services.billing.mock_provider import MockBillingProvider
from app.services.billing.stripe_provider import StripeBillingProvider


def get_billing_provider() -> BaseBillingProvider:
    provider_name = (settings.BILLING_PROVIDER or "mock").lower().strip()
    if provider_name == "stripe":
        return StripeBillingProvider()
    # Default to mock provider for local development, tests, and offline mode
    return MockBillingProvider()

