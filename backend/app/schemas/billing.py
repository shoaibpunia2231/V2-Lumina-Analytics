"""
Phase 11: SaaS Subscriptions, Usage Metering & Billing Schemas
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field


class PlanEntitlementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    metric: str
    limit_value: int
    unit: str


class PlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: Optional[str] = None
    price_cents: int
    currency: str
    billing_interval: str
    is_active: bool
    features: Dict[str, Any] = Field(default_factory=dict)
    entitlements: List[PlanEntitlementResponse] = Field(default_factory=list)


class PlanListResponse(BaseModel):
    items: List[PlanResponse]


class SubscriptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    plan_id: uuid.UUID
    plan_slug: str
    plan_name: str
    status: str
    provider: str
    current_period_start: datetime
    current_period_end: datetime
    cancel_at_period_end: bool = False
    trial_start: Optional[datetime] = None
    trial_end: Optional[datetime] = None


class UsageMetricDetail(BaseModel):
    used: int
    limit: int
    remaining: int
    percentage: float
    unit: str


class WorkspaceUsageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    workspace_id: uuid.UUID
    period_start: datetime
    period_end: datetime
    storage: UsageMetricDetail
    max_upload: UsageMetricDetail
    ai_requests: UsageMetricDetail
    etl_jobs: UsageMetricDetail
    members: UsageMetricDetail


class BillingSummaryResponse(BaseModel):
    plan: PlanResponse
    subscription: SubscriptionResponse
    usage: WorkspaceUsageResponse
    provider: str


class CheckoutSessionRequest(BaseModel):
    plan_slug: str
    success_url: Optional[str] = None
    cancel_url: Optional[str] = None


class CheckoutSessionResponse(BaseModel):
    session_id: str
    url: str
    provider: str


class PortalSessionRequest(BaseModel):
    return_url: Optional[str] = None


class PortalSessionResponse(BaseModel):
    url: str


class ChangePlanRequest(BaseModel):
    plan_slug: str


class QuotaCheckResponse(BaseModel):
    allowed: bool
    metric: str
    current_usage: int
    limit: int
    remaining: int


class WebhookEventResponse(BaseModel):
    status: str
    event_id: str
    message: str

