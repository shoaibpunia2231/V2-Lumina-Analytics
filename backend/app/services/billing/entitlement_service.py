"""
Phase 11: Entitlement Service

Centralized plan and entitlement resolution.
Provides one authoritative source for plan limits and subscription states.
"""
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple
import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.base import utc_now
from app.db.models.billing import (
    EntitlementMetric,
    Plan,
    PlanEntitlement,
    SubscriptionStatus,
    WorkspaceSubscription,
)


class EntitlementService:
    @staticmethod
    def get_plan_by_slug(db: Session, slug: str) -> Optional[Plan]:
        """Retrieves an active plan by its unique slug, with entitlements eagerly loaded."""
        stmt = (
            select(Plan)
            .options(joinedload(Plan.entitlements))
            .where(Plan.slug == slug.lower().strip(), Plan.is_active.is_(True))
        )
        return db.execute(stmt).unique().scalar_one_or_none()

    @staticmethod
    def list_active_plans(db: Session) -> List[Plan]:
        """Lists all active plans ordered by price."""
        stmt = (
            select(Plan)
            .options(joinedload(Plan.entitlements))
            .where(Plan.is_active.is_(True))
            .order_by(Plan.price_cents.asc())
        )
        return list(db.execute(stmt).unique().scalars().all())

    @staticmethod
    def get_workspace_subscription(
        db: Session,
        workspace_id: uuid.UUID,
    ) -> Optional[WorkspaceSubscription]:
        """Retrieves existing workspace subscription."""
        stmt = (
            select(WorkspaceSubscription)
            .options(joinedload(WorkspaceSubscription.plan).joinedload(Plan.entitlements))
            .where(WorkspaceSubscription.workspace_id == workspace_id)
        )
        return db.execute(stmt).unique().scalar_one_or_none()

    @classmethod
    def get_or_create_workspace_subscription(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
        default_plan_slug: str = "starter",
    ) -> Tuple[Plan, WorkspaceSubscription]:
        """
        Retrieves active workspace subscription. If none exists (e.g. workspace from prior phases),
        creates a default Starter subscription ensuring seamless backward compatibility.
        """
        sub = cls.get_workspace_subscription(db, workspace_id)
        if sub:
            return sub.plan, sub

        # Provision default subscription (Starter plan)
        plan = cls.get_plan_by_slug(db, default_plan_slug)
        if not plan:
            # Fallback if seed not loaded yet: query any plan
            plan = db.execute(select(Plan).options(joinedload(Plan.entitlements))).unique().scalars().first()
            if not plan:
                raise RuntimeError("No plans configured in database. Run migration 0011.")

        now = datetime.now(timezone.utc)
        sub = WorkspaceSubscription(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            plan_id=plan.id,
            provider="mock",
            provider_subscription_id=f"sub_init_{workspace_id.hex[:12]}",
            status=SubscriptionStatus.ACTIVE.value,
            current_period_start=now,
            current_period_end=now + timedelta(days=30),
            cancel_at_period_end=False,
        )
        db.add(sub)
        db.commit()
        db.refresh(sub)
        return plan, sub

    @classmethod
    def get_workspace_plan(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
    ) -> Tuple[Plan, WorkspaceSubscription]:
        """Authoritative resolver for workspace plan and active subscription."""
        return cls.get_or_create_workspace_subscription(db, workspace_id)

    @classmethod
    def get_entitlement_limit(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
        metric: str,
    ) -> int:
        """
        Returns limit value for a specific entitlement metric on this workspace.
        Returns -1 if unlimited. If not explicitly found, returns 0.
        """
        plan, _ = cls.get_workspace_plan(db, workspace_id)
        for ent in plan.entitlements:
            if ent.metric == metric:
                return ent.limit_value
        return 0

    @classmethod
    def get_all_entitlements(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
    ) -> Dict[str, int]:
        """Returns map of all entitlement metric limits for the workspace."""
        plan, _ = cls.get_workspace_plan(db, workspace_id)
        return {ent.metric: ent.limit_value for ent in plan.entitlements}

