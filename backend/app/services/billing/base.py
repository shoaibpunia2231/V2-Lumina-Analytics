"""
Phase 11: Base Billing Provider Interface

Decoupled provider interface ensuring the platform remains vendor-agnostic
(e.g., Stripe, mock local development, paddle, etc.).
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
import uuid


class BillingProviderError(Exception):
    """Base exception for billing provider operations."""
    pass


class BaseBillingProvider(ABC):
    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Name of the billing provider (e.g. 'mock', 'stripe')."""
        pass

    @abstractmethod
    def create_customer(
        self,
        workspace_id: uuid.UUID,
        email: str,
        name: str,
    ) -> str:
        """Creates a customer record with the provider, returning provider_customer_id."""
        pass

    @abstractmethod
    def create_checkout_session(
        self,
        customer_id: str,
        plan_slug: str,
        success_url: str,
        cancel_url: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Creates a hosted checkout session, returning session_id and url."""
        pass

    @abstractmethod
    def create_portal_session(
        self,
        customer_id: str,
        return_url: str,
    ) -> Dict[str, Any]:
        """Creates a hosted customer billing portal session, returning url."""
        pass

    @abstractmethod
    def get_subscription(
        self,
        subscription_id: str,
    ) -> Dict[str, Any]:
        """Retrieves subscription state from the provider."""
        pass

    @abstractmethod
    def cancel_subscription(
        self,
        subscription_id: str,
        at_period_end: bool = True,
    ) -> Dict[str, Any]:
        """Cancels a subscription with the provider."""
        pass

    @abstractmethod
    def change_subscription(
        self,
        subscription_id: str,
        new_plan_slug: str,
    ) -> Dict[str, Any]:
        """Upgrades or downgrades a subscription with the provider."""
        pass

    @abstractmethod
    def verify_webhook(
        self,
        payload: bytes,
        signature: Optional[str],
    ) -> Dict[str, Any]:
        """Verifies webhook signature and parses payload into standardized event format."""
        pass

