"""Paid plans must not be reachable without a payment or a signed provider event."""
import hashlib
import hmac
import json
import uuid

import pytest

from app.core.config import settings
from app.db.models.billing import WorkspaceSubscription
from app.services.billing import billing_service
from app.services.billing.base import BillingProviderError
from app.services.billing.mock_provider import MockBillingProvider
from tests.test_phase11_api import register_user


class PaidProvider(MockBillingProvider):
    """Stands in for a provider that takes real payments."""

    provider_name = "stripe"

    def cancel_subscription(self, subscription_id, at_period_end=True):
        raise BillingProviderError("secret provider detail")


@pytest.fixture
def owner(client):
    user = register_user(client, "Billing Owner", f"billing_{uuid.uuid4().hex[:8]}@example.com", plan="starter")
    user["headers"] = {"X-CSRF-Token": user["csrf_token"]}
    user["base"] = f"/api/v1/workspaces/{user['workspace_id']}/billing"
    return user


@pytest.fixture
def paid_provider(monkeypatch):
    monkeypatch.setattr(billing_service, "get_billing_provider", PaidProvider)


def _plan(client, owner):
    return client.get(owner["base"]).json()["plan"]["slug"]


def _subscribe(db_session, owner):
    sub = db_session.query(WorkspaceSubscription).filter_by(workspace_id=uuid.UUID(owner["workspace_id"])).one()
    sub.provider_subscription_id = f"sub_{uuid.uuid4().hex}"
    db_session.commit()


def _event(owner):
    return json.dumps({
        "id": f"evt_{uuid.uuid4().hex}",
        "type": "checkout.session.completed",
        "data": {"object": {"session_id": f"cs_{uuid.uuid4().hex}", "metadata": {"workspace_id": owner["workspace_id"], "plan_slug": "professional"}}},
    }).encode()


def test_upgrade_needs_checkout_with_a_real_provider(client, owner, paid_provider):
    res = client.post(f"{owner['base']}/change-plan", headers=owner["headers"], json={"plan_slug": "professional"})
    assert res.status_code == 402
    assert _plan(client, owner) == "starter"
    # The way to pay stays open for a workspace on the free plan.
    assert client.post(f"{owner['base']}/checkout", headers=owner["headers"], json={"plan_slug": "professional"}).status_code == 200


def test_existing_paid_subscription_is_changed_at_the_provider_only(client, db_session, owner, paid_provider):
    _subscribe(db_session, owner)
    for action in ("change-plan", "checkout"):
        res = client.post(f"{owner['base']}/{action}", headers=owner["headers"], json={"plan_slug": "professional"})
        assert res.status_code == 409
    assert _plan(client, owner) == "starter"


def test_failed_cancellation_is_not_reported_as_cancelled(client, db_session, owner, paid_provider):
    _subscribe(db_session, owner)
    res = client.post(f"{owner['base']}/cancel", headers=owner["headers"])
    assert res.status_code == 502
    assert "secret provider detail" not in res.text
    assert client.get(owner["base"]).json()["subscription"]["cancel_at_period_end"] is False


def test_mock_provider_grants_no_paid_plan_in_production(client, owner, monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    res = client.post(f"{owner['base']}/change-plan", headers=owner["headers"], json={"plan_slug": "professional"})
    assert res.status_code == 409
    assert _plan(client, owner) == "starter"


def test_unsigned_webhook_is_refused_in_production(client, owner, monkeypatch):
    monkeypatch.setattr(settings, "BILLING_WEBHOOK_SECRET", None)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    assert client.post("/api/v1/billing/webhooks/mock", content=_event(owner)).status_code == 400
    assert _plan(client, owner) == "starter"


def test_webhook_signature_is_required_when_a_secret_is_set(client, owner, monkeypatch):
    monkeypatch.setattr(settings, "BILLING_WEBHOOK_SECRET", "test-webhook-secret")
    body = _event(owner)
    url = "/api/v1/billing/webhooks/mock"
    assert client.post(url, content=body).status_code == 400
    assert client.post(url, content=body, headers={"X-Signature": "wrong"}).status_code == 400
    assert _plan(client, owner) == "starter"
    signature = hmac.new(b"test-webhook-secret", body, hashlib.sha256).hexdigest()
    assert client.post(url, content=body, headers={"X-Signature": signature}).status_code == 200
    assert _plan(client, owner) == "professional"


def test_webhook_of_another_provider_is_refused(client, owner):
    assert client.post("/api/v1/billing/webhooks/stripe", content=_event(owner)).status_code == 404
