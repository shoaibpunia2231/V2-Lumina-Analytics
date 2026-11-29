"""
Phase 11 Unit Tests: SaaS Subscriptions, Usage Metering & Entitlements
"""
import uuid
from datetime import datetime, timezone
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.billing import (
    EntitlementMetric,
    Plan,
    SubscriptionStatus,
    WorkspaceSubscription,
    WorkspaceUsage,
)
from app.db.models.membership import Membership, MembershipRole, MembershipStatus
from app.db.models.user import User
from app.db.models.workspace import Workspace
from app.services.billing.base import BaseBillingProvider
from app.services.billing.entitlement_service import EntitlementService
from app.services.billing.feature_access_service import FeatureAccessService
from app.services.billing.provider_factory import get_billing_provider
from app.services.billing.usage_service import QuotaExceededError, UsageMeteringService


def _create_test_workspace(db: Session) -> Workspace:
    """Helper to create a valid user and workspace with membership in db_session."""
    user = User(
        id=uuid.uuid4(),
        email=f"unit_{uuid.uuid4().hex[:6]}@example.com",
        hashed_password="fakehash123",
        full_name="Unit Tester",
    )
    db.add(user)
    db.flush()

    ws = Workspace(
        id=uuid.uuid4(),
        name="Unit Test Workspace",
        slug=f"unit-ws-{uuid.uuid4().hex[:8]}",
        owner_id=user.id,
    )
    db.add(ws)
    db.flush()

    mem = Membership(
        id=uuid.uuid4(),
        workspace_id=ws.id,
        user_id=user.id,
        role=MembershipRole.OWNER,
        status=MembershipStatus.ACTIVE,
    )
    db.add(mem)
    db.flush()
    return ws


def test_seed_plans_and_entitlements_structure(db_session: Session):
    """Verifies that starter, professional, and enterprise plans exist with correct quotas."""
    plans = EntitlementService.list_active_plans(db_session)
    assert len(plans) >= 3

    slug_map = {p.slug: p for p in plans}
    assert "starter" in slug_map
    assert "professional" in slug_map
    assert "enterprise" in slug_map

    # Check starter entitlements
    starter = slug_map["starter"]
    assert starter.price_cents == 0
    starter_ents = {e.metric: e.limit_value for e in starter.entitlements}
    assert starter_ents["storage_bytes"] == 104_857_600  # 100 MB
    assert starter_ents["max_upload_bytes"] == 52_428_800  # 50 MB
    assert starter_ents["ai_requests"] == 150
    assert starter_ents["etl_jobs"] == 50
    assert starter_ents["members"] == 1

    # Check professional entitlements
    pro = slug_map["professional"]
    assert pro.price_cents == 4900
    pro_ents = {e.metric: e.limit_value for e in pro.entitlements}
    assert pro_ents["storage_bytes"] == 5_368_709_120  # 5 GB
    assert pro_ents["max_upload_bytes"] == 524_288_000  # 500 MB
    assert pro_ents["ai_requests"] == 2000
    assert pro_ents["etl_jobs"] == 500
    assert pro_ents["members"] == 5

    # Check enterprise entitlements
    enterprise = slug_map["enterprise"]
    assert enterprise.price_cents == 19900
    ent_ents = {e.metric: e.limit_value for e in enterprise.entitlements}
    assert ent_ents["storage_bytes"] == 53_687_091_200  # 50 GB
    assert ent_ents["max_upload_bytes"] == 2_147_483_648  # 2 GB
    assert ent_ents["ai_requests"] == 10000
    assert ent_ents["etl_jobs"] == 5000
    assert ent_ents["members"] == 50


def test_workspace_subscription_auto_provisioning(db_session: Session):
    """Verifies that querying plan on a new workspace provisions a Starter subscription."""
    ws = _create_test_workspace(db_session)
    plan, sub = EntitlementService.get_workspace_plan(db_session, ws.id)

    assert plan.slug == "starter"
    assert sub.workspace_id == ws.id
    assert sub.status == SubscriptionStatus.ACTIVE.value
    assert sub.cancel_at_period_end is False
    assert sub.current_period_end > sub.current_period_start


def test_usage_metering_quota_boundaries(db_session: Session):
    """
    Tests quota boundary evaluation for:
    - limit - 1 (allowed)
    - limit (allowed)
    - limit + 1 (rejected)
    """
    ws = _create_test_workspace(db_session)
    ws_id = ws.id
    plan, sub = EntitlementService.get_workspace_plan(db_session, ws_id)
    limit = EntitlementService.get_entitlement_limit(db_session, ws_id, "ai_requests")
    assert limit == 150

    # Test limit - 1 (149)
    UsageMeteringService.set_usage(db_session, ws_id, "ai_requests", 149)
    allowed, current, lim = UsageMeteringService.check_quota(db_session, ws_id, "ai_requests", 1)
    assert allowed is True
    assert current == 149
    assert lim == 150

    # Advance to limit (150)
    UsageMeteringService.record_usage(db_session, ws_id, "ai_requests", 1)
    current = UsageMeteringService.get_usage(db_session, ws_id, "ai_requests")
    assert current == 150

    # At limit, requesting 1 more should be rejected
    allowed, current, lim = UsageMeteringService.check_quota(db_session, ws_id, "ai_requests", 1)
    assert allowed is False
    assert current == 150

    # require_quota should raise QuotaExceededError
    with pytest.raises(QuotaExceededError):
        UsageMeteringService.require_quota(db_session, ws_id, "ai_requests", 1)


def test_usage_summary_computation(db_session: Session):
    """Verifies that usage summary properly calculates percentages and remaining quotas."""
    ws = _create_test_workspace(db_session)
    ws_id = ws.id
    UsageMeteringService.set_usage(db_session, ws_id, "ai_requests", 75)
    UsageMeteringService.set_usage(db_session, ws_id, "etl_jobs", 10)

    summary = UsageMeteringService.get_workspace_usage_summary(db_session, ws_id)
    assert summary["ai_requests"]["used"] == 75
    assert summary["ai_requests"]["limit"] == 150
    assert summary["ai_requests"]["remaining"] == 75
    assert summary["ai_requests"]["percentage"] == 50.0

    assert summary["etl_jobs"]["used"] == 10
    assert summary["etl_jobs"]["limit"] == 50
    assert summary["etl_jobs"]["remaining"] == 40
    assert summary["etl_jobs"]["percentage"] == 20.0


def test_feature_access_flags(db_session: Session):
    """Verifies feature entitlement checks across starter and professional tiers."""
    ws = _create_test_workspace(db_session)
    ws_id = ws.id
    # Starter plan features
    assert FeatureAccessService.can_use_feature(db_session, ws_id, "forecasting") is True
    assert FeatureAccessService.can_use_feature(db_session, ws_id, "advanced_ml") is False
    assert FeatureAccessService.can_use_feature(db_session, ws_id, "scheduled_reports") is False

    # Upgrade to professional plan
    pro_plan = EntitlementService.get_plan_by_slug(db_session, "professional")
    _, sub = EntitlementService.get_workspace_plan(db_session, ws_id)
    sub.plan_id = pro_plan.id
    db_session.commit()
    db_session.refresh(sub)

    assert FeatureAccessService.can_use_feature(db_session, ws_id, "advanced_ml") is True
    assert FeatureAccessService.can_use_feature(db_session, ws_id, "scheduled_reports") is True


def test_mock_billing_provider_interface():
    """Verifies that mock billing provider satisfies all BaseBillingProvider contracts."""
    provider = get_billing_provider()
    assert isinstance(provider, BaseBillingProvider)
    assert provider.provider_name == "mock"

    ws_id = uuid.uuid4()
    customer_id = provider.create_customer(ws_id, "test@example.com", "Test User")
    assert customer_id.startswith("cus_mock_")

    checkout = provider.create_checkout_session(customer_id, "professional", "http://success", "http://cancel")
    assert "url" in checkout
    assert "session_id" in checkout

    portal = provider.create_portal_session(customer_id, "http://return")
    assert "url" in portal

    sub = provider.get_subscription("sub_123")
    assert sub["status"] == "active"
