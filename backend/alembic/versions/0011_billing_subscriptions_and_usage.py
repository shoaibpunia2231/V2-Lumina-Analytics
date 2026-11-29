"""Phase 11: SaaS Subscriptions, Usage Metering & Billing models

Revision ID: 0011_billing_subscriptions
Revises: 0010_reports_exports_schedule
Create Date: 2026-11-09 13:30:00.000000

"""
import json
import uuid
from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0011_billing_subscriptions"
down_revision: Union[str, None] = "0010_reports_exports_schedule"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. plans table
    plans_table = op.create_table(
        "plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("slug", sa.String(50), nullable=False),
        sa.Column("description", sa.String(500), nullable=True),
        sa.Column("price_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
        sa.Column("billing_interval", sa.String(20), nullable=False, server_default="month"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("features", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_plans_slug", "plans", ["slug"], unique=True)

    # 2. plan_entitlements table
    plan_entitlements_table = op.create_table(
        "plan_entitlements",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "plan_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("plans.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("metric", sa.String(50), nullable=False),
        sa.Column("limit_value", sa.BigInteger(), nullable=False),
        sa.Column("unit", sa.String(20), nullable=False, server_default="count"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("plan_id", "metric", name="uq_plan_entitlements_plan_metric"),
    )
    op.create_index("ix_plan_entitlements_plan_id", "plan_entitlements", ["plan_id"])
    op.create_index("ix_plan_entitlements_metric", "plan_entitlements", ["metric"])

    # 3. billing_customers table
    op.create_table(
        "billing_customers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("provider", sa.String(50), nullable=False, server_default="mock"),
        sa.Column("provider_customer_id", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_billing_customers_workspace_id", "billing_customers", ["workspace_id"], unique=True)
    op.create_index("ix_billing_customers_provider_customer_id", "billing_customers", ["provider_customer_id"])

    # 4. workspace_subscriptions table
    op.create_table(
        "workspace_subscriptions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "plan_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("plans.id"),
            nullable=False,
        ),
        sa.Column("provider", sa.String(50), nullable=False, server_default="mock"),
        sa.Column("provider_subscription_id", sa.String(255), nullable=True),
        sa.Column("status", sa.String(50), nullable=False, server_default="active"),
        sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cancel_at_period_end", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("trial_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("trial_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_workspace_subscriptions_workspace_id", "workspace_subscriptions", ["workspace_id"], unique=True)
    op.create_index("ix_workspace_subscriptions_plan_id", "workspace_subscriptions", ["plan_id"])
    op.create_index("ix_workspace_subscriptions_provider_sub_id", "workspace_subscriptions", ["provider_subscription_id"])
    op.create_index("ix_workspace_subscriptions_status", "workspace_subscriptions", ["status"])

    # 5. workspace_usage table
    op.create_table(
        "workspace_usage",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("metric", sa.String(50), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("usage_value", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint(
            "workspace_id",
            "metric",
            "period_start",
            "period_end",
            name="uq_workspace_usage_period_metric",
        ),
    )
    op.create_index("ix_workspace_usage_workspace_id", "workspace_usage", ["workspace_id"])
    op.create_index("ix_workspace_usage_metric", "workspace_usage", ["metric"])
    op.create_index("ix_workspace_usage_period", "workspace_usage", ["period_start", "period_end"])

    # 6. billing_events table (Webhooks & Audit)
    op.create_table(
        "billing_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("provider_event_id", sa.String(255), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("status", sa.String(50), nullable=False, server_default="processed"),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_billing_events_provider_event_id", "billing_events", ["provider_event_id"], unique=True)
    op.create_index("ix_billing_events_event_type", "billing_events", ["event_type"])

    # 7. Seed Initial Standard Subscription Plans
    now = datetime.now(timezone.utc)
    starter_id = uuid.uuid4()
    pro_id = uuid.uuid4()
    enterprise_id = uuid.uuid4()

    op.bulk_insert(
        plans_table,
        [
            {
                "id": starter_id,
                "name": "Starter",
                "slug": "starter",
                "description": "Ideal for individual data practitioners exploring local analytics and automated profiling.",
                "price_cents": 0,
                "currency": "USD",
                "billing_interval": "month",
                "is_active": True,
                "features": {
                    "advanced_ml": False,
                    "forecasting": True,
                    "scheduled_reports": False,
                    "pyspark_execution": False,
                    "priority_support": False,
                },
                "created_at": now,
                "updated_at": now,
            },
            {
                "id": pro_id,
                "name": "Professional",
                "slug": "professional",
                "description": "For analysts and small teams needing higher processing quotas and team collaboration.",
                "price_cents": 4900,
                "currency": "USD",
                "billing_interval": "month",
                "is_active": True,
                "features": {
                    "advanced_ml": True,
                    "forecasting": True,
                    "scheduled_reports": True,
                    "pyspark_execution": False,
                    "priority_support": False,
                },
                "created_at": now,
                "updated_at": now,
            },
            {
                "id": enterprise_id,
                "name": "Business / Enterprise",
                "slug": "enterprise",
                "description": "For organizations demanding large-scale lakehouse processing and centralized governance.",
                "price_cents": 19900,
                "currency": "USD",
                "billing_interval": "month",
                "is_active": True,
                "features": {
                    "advanced_ml": True,
                    "forecasting": True,
                    "scheduled_reports": True,
                    "pyspark_execution": True,
                    "priority_support": True,
                },
                "created_at": now,
                "updated_at": now,
            },
        ],
    )

    # Seed Plan Entitlements
    entitlements_data = [
        # Starter
        {"id": uuid.uuid4(), "plan_id": starter_id, "metric": "storage_bytes", "limit_value": 104_857_600, "unit": "bytes", "created_at": now, "updated_at": now},
        {"id": uuid.uuid4(), "plan_id": starter_id, "metric": "max_upload_bytes", "limit_value": 52_428_800, "unit": "bytes", "created_at": now, "updated_at": now},
        {"id": uuid.uuid4(), "plan_id": starter_id, "metric": "ai_requests", "limit_value": 150, "unit": "count", "created_at": now, "updated_at": now},
        {"id": uuid.uuid4(), "plan_id": starter_id, "metric": "etl_jobs", "limit_value": 50, "unit": "count", "created_at": now, "updated_at": now},
        {"id": uuid.uuid4(), "plan_id": starter_id, "metric": "members", "limit_value": 1, "unit": "count", "created_at": now, "updated_at": now},

        # Professional
        {"id": uuid.uuid4(), "plan_id": pro_id, "metric": "storage_bytes", "limit_value": 5_368_709_120, "unit": "bytes", "created_at": now, "updated_at": now},
        {"id": uuid.uuid4(), "plan_id": pro_id, "metric": "max_upload_bytes", "limit_value": 524_288_000, "unit": "bytes", "created_at": now, "updated_at": now},
        {"id": uuid.uuid4(), "plan_id": pro_id, "metric": "ai_requests", "limit_value": 2000, "unit": "count", "created_at": now, "updated_at": now},
        {"id": uuid.uuid4(), "plan_id": pro_id, "metric": "etl_jobs", "limit_value": 500, "unit": "count", "created_at": now, "updated_at": now},
        {"id": uuid.uuid4(), "plan_id": pro_id, "metric": "members", "limit_value": 5, "unit": "count", "created_at": now, "updated_at": now},

        # Enterprise
        {"id": uuid.uuid4(), "plan_id": enterprise_id, "metric": "storage_bytes", "limit_value": 53_687_091_200, "unit": "bytes", "created_at": now, "updated_at": now},
        {"id": uuid.uuid4(), "plan_id": enterprise_id, "metric": "max_upload_bytes", "limit_value": 2_147_483_648, "unit": "bytes", "created_at": now, "updated_at": now},
        {"id": uuid.uuid4(), "plan_id": enterprise_id, "metric": "ai_requests", "limit_value": 10000, "unit": "count", "created_at": now, "updated_at": now},
        {"id": uuid.uuid4(), "plan_id": enterprise_id, "metric": "etl_jobs", "limit_value": 5000, "unit": "count", "created_at": now, "updated_at": now},
        {"id": uuid.uuid4(), "plan_id": enterprise_id, "metric": "members", "limit_value": 50, "unit": "count", "created_at": now, "updated_at": now},
    ]
    op.bulk_insert(plan_entitlements_table, entitlements_data)


def downgrade() -> None:
    op.drop_table("billing_events")
    op.drop_table("workspace_usage")
    op.drop_table("workspace_subscriptions")
    op.drop_table("billing_customers")
    op.drop_table("plan_entitlements")
    op.drop_table("plans")

