"""
Phase 11: Feature Access Service

Checks whether a workspace's current plan permits specific premium platform features
(e.g., advanced_ml, forecasting, scheduled_reports, pyspark_execution).
"""
import uuid
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.services.billing.entitlement_service import EntitlementService


class FeatureAccessService:
    @staticmethod
    def can_use_feature(
        db: Session,
        workspace_id: uuid.UUID,
        feature_key: str,
    ) -> bool:
        """Returns True if the workspace plan enables the given feature flag."""
        plan, _ = EntitlementService.get_workspace_plan(db, workspace_id)
        if not plan or not plan.features:
            return False
        return bool(plan.features.get(feature_key, False))

    @classmethod
    def require_feature(
        cls,
        db: Session,
        workspace_id: uuid.UUID,
        feature_key: str,
    ) -> None:
        """Asserts that the workspace has access to the feature, raising 403 if not."""
        if not cls.can_use_feature(db, workspace_id, feature_key):
            plan, _ = EntitlementService.get_workspace_plan(db, workspace_id)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "FEATURE_NOT_AVAILABLE",
                    "message": f"Feature '{feature_key}' is not available on your current plan ({plan.name}).",
                    "feature": feature_key,
                    "current_plan": plan.slug,
                },
            )

