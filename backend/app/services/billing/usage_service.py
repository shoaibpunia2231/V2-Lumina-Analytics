"""
Phase 11: Usage Metering Service

Provides safe, workspace-scoped, concurrent-safe tracking for:
- storage_bytes
- ai_requests
- etl_jobs
- members

Guarantees transactional consistency, row-level locking, and period rollover.
"""
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple
import uuid
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db.base import utc_now
from app.db.models.billing import (
    EntitlementMetric,
    Plan,
    SubscriptionStatus,
    WorkspaceSubscription,
    WorkspaceUsage,
)
from app.db.models.dataset import Dataset
from app.db.models.lakehouse import LakehouseArtifact
from app.db.models.membership import Membership, MembershipStatus
from app.services.billing.entitlement_service import EntitlementService


class QuotaExceededError(Exception):
    """Raised when an operation would exceed the workspace's plan quota."""
    def __init__(self, metric: str, current_usage: int, limit: int, requested: int):
        self.metric = metric
        self.current_usage = current_usage
        self.limit = limit
        self.requested = requested
        super().__init__(
            f"Quota exceeded for metric '{metric}'. Current usage: {current_usage}, "
            f"Limit: {limit}, Requested: {requested}."
        )


class UsageMeteringService:
    @classmethod
    def get_billing_period(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
    ) -> Tuple[datetime, datetime]:
        """
        Determines current active billing period for the workspace.
        Rolls over period if current wall-clock time exceeds period_end.
        """
        _, sub = EntitlementService.get_workspace_plan(db, workspace_id)
        now = datetime.now(timezone.utc)

        # Check if subscription period needs rollover
        if now >= sub.current_period_end:
            # Advance period in 30-day cycles (or matching interval)
            while now >= sub.current_period_end:
                sub.current_period_start = sub.current_period_end
                sub.current_period_end = sub.current_period_start + timedelta(days=30)
            db.commit()
            db.refresh(sub)

        return sub.current_period_start, sub.current_period_end

    @classmethod
    def get_or_create_usage_record(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
        metric: str,
        for_update: bool = False,
    ) -> WorkspaceUsage:
        """
        Retrieves or initializes the WorkspaceUsage record for the active period.
        Supports row-level locking (FOR UPDATE) for safe concurrent increments.
        """
        period_start, period_end = cls.get_billing_period(db, workspace_id)

        stmt = select(WorkspaceUsage).where(
            WorkspaceUsage.workspace_id == workspace_id,
            WorkspaceUsage.metric == metric,
            WorkspaceUsage.period_start == period_start,
            WorkspaceUsage.period_end == period_end,
        )
        if for_update:
            stmt = stmt.with_for_update()

        record = db.execute(stmt).scalar_one_or_none()
        if not record:
            # Check if this metric needs initial auto-reconciliation
            initial_val = 0
            if metric == EntitlementMetric.STORAGE_BYTES.value:
                initial_val = cls._calculate_actual_storage_bytes(db, workspace_id)
            elif metric == EntitlementMetric.MEMBERS.value:
                initial_val = cls._calculate_actual_members(db, workspace_id)

            record = WorkspaceUsage(
                id=uuid.uuid4(),
                workspace_id=workspace_id,
                metric=metric,
                period_start=period_start,
                period_end=period_end,
                usage_value=initial_val,
            )
            db.add(record)
            try:
                db.flush()
            except Exception:
                # Race condition handled: rollback to savepoint and re-query
                db.rollback()
                record = db.execute(stmt).scalar_one_or_none()
                if not record:
                    raise

        return record

    @classmethod
    def get_usage(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
        metric: str,
    ) -> int:
        """Returns the current usage amount for the specified metric in the current billing period."""
        # For storage and members, always check against fresh actual counts if no record exists
        record = cls.get_or_create_usage_record(db, workspace_id, metric, for_update=False)
        return int(record.usage_value)

    @classmethod
    def record_usage(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
        metric: str,
        amount: int = 1,
    ) -> int:
        """
        Atomically increments usage for the given metric.
        Uses row-level locking to prevent race conditions during concurrent requests.
        """
        record = cls.get_or_create_usage_record(db, workspace_id, metric, for_update=True)
        record.usage_value = max(0, record.usage_value + amount)
        db.commit()
        db.refresh(record)
        return int(record.usage_value)

    @classmethod
    def set_usage(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
        metric: str,
        exact_value: int,
    ) -> int:
        """Directly sets the usage value (used for reconciliations)."""
        record = cls.get_or_create_usage_record(db, workspace_id, metric, for_update=True)
        record.usage_value = max(0, exact_value)
        db.commit()
        db.refresh(record)
        return int(record.usage_value)

    @classmethod
    def check_quota(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
        metric: str,
        requested_amount: int = 1,
    ) -> Tuple[bool, int, int]:
        """
        Checks whether the requested amount is within the plan entitlement.
        Returns: (allowed: bool, current_usage: int, limit: int)
        limit of -1 indicates unlimited.
        """
        limit = EntitlementService.get_entitlement_limit(db, workspace_id, metric)
        if limit == -1:
            # Unlimited
            current = cls.get_usage(db, workspace_id, metric)
            return True, current, -1

        current = cls.get_usage(db, workspace_id, metric)
        allowed = (current + requested_amount) <= limit
        return allowed, current, limit

    @classmethod
    def require_quota(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
        metric: str,
        requested_amount: int = 1,
    ) -> None:
        """Asserts that quota is available, raising QuotaExceededError if not."""
        allowed, current, limit = cls.check_quota(db, workspace_id, metric, requested_amount)
        if not allowed:
            raise QuotaExceededError(metric, current, limit, requested_amount)

    @classmethod
    def get_remaining_quota(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
        metric: str,
    ) -> int:
        """Returns remaining available units for metric. -1 if unlimited."""
        limit = EntitlementService.get_entitlement_limit(db, workspace_id, metric)
        if limit == -1:
            return -1
        current = cls.get_usage(db, workspace_id, metric)
        return max(0, limit - current)

    @classmethod
    def get_workspace_usage_summary(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
    ) -> Dict[str, Any]:
        """
        Generates a comprehensive usage summary including used amounts, limits,
        remaining quotas, and usage percentages for all tracked metrics.
        """
        period_start, period_end = cls.get_billing_period(db, workspace_id)
        entitlements = EntitlementService.get_all_entitlements(db, workspace_id)

        metrics = [
            ("storage", EntitlementMetric.STORAGE_BYTES.value, "bytes"),
            ("max_upload", EntitlementMetric.MAX_UPLOAD_BYTES.value, "bytes"),
            ("ai_requests", EntitlementMetric.AI_REQUESTS.value, "count"),
            ("etl_jobs", EntitlementMetric.ETL_JOBS.value, "count"),
            ("members", EntitlementMetric.MEMBERS.value, "count"),
        ]

        summary = {
            "workspace_id": str(workspace_id),
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
        }

        for key, metric_name, unit in metrics:
            limit = entitlements.get(metric_name, 0)
            if key == "max_upload":
                # Max upload is a per-file threshold, not a consumption counter
                used = limit
                remaining = limit
                pct = 100.0 if limit > 0 else 0.0
            else:
                used = cls.get_usage(db, workspace_id, metric_name)
                remaining = -1 if limit == -1 else max(0, limit - used)
                pct = 0.0 if limit <= 0 else min(100.0, round((used / limit) * 100.0, 1))

            summary[key] = {
                "used": used,
                "limit": limit,
                "remaining": remaining,
                "percentage": pct,
                "unit": unit,
            }

        return summary

    @classmethod
    def _calculate_actual_storage_bytes(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
    ) -> int:
        """Calculates actual on-disk/DB storage consumed by non-deleted datasets and artifacts."""
        datasets_size = db.scalar(
            select(func.coalesce(func.sum(Dataset.file_size_bytes), 0))
            .where(
                Dataset.workspace_id == workspace_id,
                Dataset.is_deleted.is_(False),
            )
        ) or 0

        artifacts_size = db.scalar(
            select(func.coalesce(func.sum(LakehouseArtifact.file_size_bytes), 0))
            .join(Dataset, LakehouseArtifact.dataset_id == Dataset.id)
            .where(
                LakehouseArtifact.workspace_id == workspace_id,
                Dataset.is_deleted.is_(False),
            )
        ) or 0

        return int(datasets_size + artifacts_size)

    @classmethod
    def _calculate_actual_members(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
    ) -> int:
        """Counts active members in the workspace."""
        count = db.scalar(
            select(func.count(Membership.id)).where(
                Membership.workspace_id == workspace_id,
                Membership.status == MembershipStatus.ACTIVE,
            )
        ) or 0
        return int(count)

    @classmethod
    def reconcile_storage_usage(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
    ) -> int:
        """Forces reconciliation of storage_bytes usage against actual Lakehouse records."""
        actual = cls._calculate_actual_storage_bytes(db, workspace_id)
        return cls.set_usage(db, workspace_id, EntitlementMetric.STORAGE_BYTES.value, actual)

    @classmethod
    def reconcile_member_usage(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
    ) -> int:
        """Forces reconciliation of member count usage against active memberships."""
        actual = cls._calculate_actual_members(db, workspace_id)
        return cls.set_usage(db, workspace_id, EntitlementMetric.MEMBERS.value, actual)

