"""
Phase 11 API & Integration Tests: SaaS Subscriptions, Usage Metering & Billing.

Verifies:
1. Rejection of unauthenticated requests across workspace billing routes (401).
2. Public plan listing with full entitlement metadata (200).
3. Strict multi-tenant workspace isolation (404 on cross-workspace billing queries).
4. Role-Based Access Control (OWNER can manage billing; VIEWER can only view usage, gets 403 on mutations).
5. Subscription lifecycle (change-plan, cancel-at-period-end).
6. AI quota limit enforcement (HTTP 429 when quota exceeded).
7. Member quota limit enforcement (HTTP 400 when inviting beyond plan member capacity).
8. Webhook processing and idempotency (prevents replay attacks).
"""
import json
import uuid
import pytest
from sqlalchemy.orm import Session

from app.db.models.billing import BillingEvent, Plan, SubscriptionStatus, WorkspaceSubscription
from app.db.models.membership import Membership, MembershipRole
from app.services.billing.entitlement_service import EntitlementService
from app.services.billing.usage_service import UsageMeteringService
from tests.test_datasets import register_user
from tests.test_profiling import _upload_test_dataset


# =====================================================================
# 1. Unauthenticated Request Rejection Tests
# =====================================================================

def test_billing_unauthenticated_rejected(client):
    fake_ws = uuid.uuid4()

    endpoints_get = [
        f"/api/v1/workspaces/{fake_ws}/billing",
        f"/api/v1/workspaces/{fake_ws}/billing/usage",
    ]
    for ep in endpoints_get:
        resp = client.get(ep)
        assert resp.status_code == 401, f"Expected 401 for {ep}, got {resp.status_code}"

    endpoints_post = [
        f"/api/v1/workspaces/{fake_ws}/billing/checkout",
        f"/api/v1/workspaces/{fake_ws}/billing/portal",
        f"/api/v1/workspaces/{fake_ws}/billing/change-plan",
        f"/api/v1/workspaces/{fake_ws}/billing/cancel",
        f"/api/v1/workspaces/{fake_ws}/billing/reconcile",
    ]
    for ep in endpoints_post:
        resp = client.post(ep, json={})
        assert resp.status_code == 401, f"Expected 401 for {ep}, got {resp.status_code}"


# =====================================================================
# 2. Public Plan Listing
# =====================================================================

def test_billing_plans_listing(client):
    resp = client.get("/api/v1/billing/plans")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert len(data["items"]) >= 3

    slugs = [p["slug"] for p in data["items"]]
    assert "starter" in slugs
    assert "professional" in slugs
    assert "enterprise" in slugs


# =====================================================================
# 3. Multi-Tenant Workspace Isolation Tests
# =====================================================================

def test_billing_tenant_isolation(client):
    user_a = register_user(client, "User Alpha", "alpha_bill@example.com", plan="starter")
    ws_a_id = user_a["workspace_id"]

    # Verify user A can access own billing
    resp_a = client.get(f"/api/v1/workspaces/{ws_a_id}/billing")
    assert resp_a.status_code == 200
    assert resp_a.json()["plan"]["slug"] == "starter"

    # Register user B (switches session cookie to user B)
    user_b = register_user(client, "User Beta", "beta_bill@example.com")
    ws_b_id = user_b["workspace_id"]

    # User B probing workspace A's billing must return 404 (not 403)
    resp_cross = client.get(f"/api/v1/workspaces/{ws_a_id}/billing")
    assert resp_cross.status_code == 404, f"Expected 404 for cross-workspace probe, got {resp_cross.status_code}"

    # User B probing workspace A's usage must return 404
    resp_usage_cross = client.get(f"/api/v1/workspaces/{ws_a_id}/billing/usage")
    assert resp_usage_cross.status_code == 404


# =====================================================================
# 4. Role-Based Access Control (RBAC) Tests
# =====================================================================

def test_billing_rbac_owner_vs_viewer(client, db_session: Session):
    owner = register_user(client, "Billing Owner", "b_owner@example.com")
    ws_id = owner["workspace_id"]
    headers = {"X-CSRF-Token": owner["csrf_token"]}

    # Owner can access billing summary
    resp_summary = client.get(f"/api/v1/workspaces/{ws_id}/billing")
    assert resp_summary.status_code == 200

    # Owner can create checkout session
    resp_checkout = client.post(
        f"/api/v1/workspaces/{ws_id}/billing/checkout",
        headers=headers,
        json={"plan_slug": "professional"},
    )
    assert resp_checkout.status_code == 200
    assert "url" in resp_checkout.json()

    # Owner can create portal session
    resp_portal = client.post(f"/api/v1/workspaces/{ws_id}/billing/portal", headers=headers, json={})
    assert resp_portal.status_code == 200
    assert "url" in resp_portal.json()

    # Now demote membership to VIEWER in database for RBAC verification
    membership = db_session.query(Membership).filter(
        Membership.workspace_id == uuid.UUID(ws_id),
        Membership.user_id == uuid.UUID(owner["user_id"]),
    ).first()
    assert membership is not None
    membership.role = MembershipRole.VIEWER
    db_session.commit()

    # Viewer CAN view billing and usage
    resp_viewer_view = client.get(f"/api/v1/workspaces/{ws_id}/billing")
    assert resp_viewer_view.status_code == 200

    resp_viewer_usage = client.get(f"/api/v1/workspaces/{ws_id}/billing/usage")
    assert resp_viewer_usage.status_code == 200

    # Viewer CANNOT change plan
    resp_viewer_change = client.post(
        f"/api/v1/workspaces/{ws_id}/billing/change-plan",
        headers=headers,
        json={"plan_slug": "professional"},
    )
    assert resp_viewer_change.status_code == 403

    # Viewer CANNOT checkout
    resp_viewer_checkout = client.post(
        f"/api/v1/workspaces/{ws_id}/billing/checkout",
        headers=headers,
        json={"plan_slug": "professional"},
    )
    assert resp_viewer_checkout.status_code == 403

    # Viewer CANNOT cancel
    resp_viewer_cancel = client.post(f"/api/v1/workspaces/{ws_id}/billing/cancel", headers=headers)
    assert resp_viewer_cancel.status_code == 403


# =====================================================================
# 5. Plan Change and Cancellation Lifecycle
# =====================================================================

def test_billing_plan_change_and_cancel_lifecycle(client):
    owner = register_user(client, "Lifecycle User", "lifecycle@example.com", plan="starter")
    ws_id = owner["workspace_id"]
    headers = {"X-CSRF-Token": owner["csrf_token"]}

    # Initial plan is starter
    resp_initial = client.get(f"/api/v1/workspaces/{ws_id}/billing")
    assert resp_initial.json()["plan"]["slug"] == "starter"

    # Upgrade to professional
    resp_change = client.post(
        f"/api/v1/workspaces/{ws_id}/billing/change-plan",
        headers=headers,
        json={"plan_slug": "professional"},
    )
    assert resp_change.status_code == 200
    assert resp_change.json()["plan_slug"] == "professional"

    # Verify billing summary reflects updated plan
    resp_after = client.get(f"/api/v1/workspaces/{ws_id}/billing")
    assert resp_after.json()["plan"]["slug"] == "professional"
    assert resp_after.json()["usage"]["ai_requests"]["limit"] == 2000

    # Cancel subscription
    resp_cancel = client.post(f"/api/v1/workspaces/{ws_id}/billing/cancel", headers=headers)
    assert resp_cancel.status_code == 200
    assert resp_cancel.json()["cancel_at_period_end"] is True
    assert resp_cancel.json()["status"] == SubscriptionStatus.ACTIVE.value


# =====================================================================
# 6. AI Quota Limit Enforcement
# =====================================================================

def test_ai_quota_enforcement_api(client, db_session: Session):
    owner = register_user(client, "AI Quota User", "ai_quota@example.com", plan="starter")
    ws_id = uuid.UUID(owner["workspace_id"])
    headers = {"X-CSRF-Token": owner["csrf_token"]}

    # Upload test dataset
    ds_id = _upload_test_dataset(client, owner)

    # Set AI usage to limit (150 on Starter)
    UsageMeteringService.set_usage(db_session, ws_id, "ai_requests", 150)

    # Attempt AI request -> should return 429
    resp_ask = client.post(
        f"/api/v1/datasets/{ds_id}/ask",
        headers=headers,
        json={"question": "What is the average sales?"},
    )
    assert resp_ask.status_code == 429
    assert "quota exceeded" in resp_ask.json()["detail"].lower()


# =====================================================================
# 7. Member Limit Enforcement
# =====================================================================

def test_member_limit_enforcement_api(client, db_session: Session):
    owner = register_user(client, "Member Quota Owner", "member_quota@example.com", plan="starter")
    ws_id = owner["workspace_id"]
    headers = {"X-CSRF-Token": owner["csrf_token"]}

    # Starter plan allows 1 member (Owner already occupies it).
    # Attempting to invite a 2nd member should be rejected with 400 MEMBER_LIMIT_EXCEEDED.
    resp_inv = client.post(
        f"/api/v1/workspaces/{ws_id}/invitations",
        headers=headers,
        json={"email": "teammate@example.com", "role": "MEMBER"},
    )
    assert resp_inv.status_code == 400
    assert "member limit reached" in resp_inv.json()["detail"].lower()


# =====================================================================
# 8. Webhook Processing and Idempotency
# =====================================================================

def test_webhook_idempotency_and_processing(client, db_session: Session):
    event_id = f"evt_test_{uuid.uuid4().hex[:12]}"
    payload = {
        "id": event_id,
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "session_id": "cs_test_123",
                "plan_slug": "professional",
            }
        },
    }
    payload_bytes = json.dumps(payload).encode("utf-8")

    # Send first webhook request
    resp1 = client.post(
        "/api/v1/billing/webhooks/mock",
        content=payload_bytes,
        headers={"Content-Type": "application/json"},
    )
    assert resp1.status_code == 200
    assert resp1.json()["event_id"] == event_id

    # Verify event stored in DB
    ev = db_session.query(BillingEvent).filter(BillingEvent.provider_event_id == event_id).first()
    assert ev is not None
    assert ev.status == "processed"

    # Send duplicate webhook request (idempotency check)
    resp2 = client.post(
        "/api/v1/billing/webhooks/mock",
        content=payload_bytes,
        headers={"Content-Type": "application/json"},
    )
    assert resp2.status_code == 200
    assert resp2.json()["event_id"] == event_id

    # Verify no duplicate row was created
    count = db_session.query(BillingEvent).filter(BillingEvent.provider_event_id == event_id).count()
    assert count == 1
