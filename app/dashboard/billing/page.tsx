"use client";

import * as React from "react";
import { PageHeader } from "@/components/dashboard/page-header";
import { LoadingState } from "@/components/dashboard/loading-state";
import {
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  HardDrive,
  Cpu,
  Users,
  Sparkles,
  ShieldCheck,
  ExternalLink,
  XCircle,
  Clock,
  Layers,
  ChevronRight,
} from "lucide-react";
import {
  analyticsApi,
  type BillingPlanItem,
  type BillingSummaryData,
} from "@/lib/api/analytics-client";
import { useWorkspace } from "@/lib/workspace/workspace-context";

function formatBytes(bytes: number): string {
  if (bytes <= 0) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

function formatDate(isoString?: string): string {
  if (!isoString) return "N/A";
  try {
    return new Date(isoString).toLocaleDateString("en-US", {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  } catch {
    return isoString;
  }
}

export default function BillingPage() {
  const { activeWorkspaceId, activeWorkspace } = useWorkspace();
  const [workspaceId, setWorkspaceId] = React.useState<string>("");
  const [workspaceName, setWorkspaceName] = React.useState<string>("");
  const [billingData, setBillingData] = React.useState<BillingSummaryData | null>(null);
  const [availablePlans, setAvailablePlans] = React.useState<BillingPlanItem[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [actionLoading, setActionLoading] = React.useState<string | null>(null);
  const [statusMessage, setStatusMessage] = React.useState<{ type: "success" | "error"; text: string } | null>(null);
  const [confirmCancel, setConfirmCancel] = React.useState(false);

  const fetchBilling = React.useCallback(async (wsId: string) => {
    try {
      const [billingRes, plansRes] = await Promise.all([
        analyticsApi.getWorkspaceBilling(wsId),
        analyticsApi.getBillingPlans(),
      ]);
      setBillingData(billingRes.success ? billingRes.data : null);
      if (!billingRes.success) setStatusMessage({ type: "error", text: billingRes.message || "The usage of this workspace could not be loaded." });
      if (plansRes.success && plansRes.data?.items) setAvailablePlans(plansRes.data.items);
    } catch (err) {
      console.error("Error loading billing details:", err);
    }
  }, []);

  React.useEffect(() => {
    async function init() {
      if (!activeWorkspaceId) {
        setLoading(false);
        return;
      }
      setLoading(true);
      try {
        setWorkspaceId(activeWorkspaceId);
        setWorkspaceName(activeWorkspace?.name || "Workspace");
        await fetchBilling(activeWorkspaceId);
      } finally {
        setLoading(false);
      }
    }
    void init();
  }, [activeWorkspaceId, activeWorkspace?.name, fetchBilling]);

  const handleReconcile = async () => {
    if (!workspaceId) return;
    setActionLoading("reconcile");
    setStatusMessage(null);
    try {
      const res = await analyticsApi.reconcileUsage(workspaceId);
      if (res.success) {
        setStatusMessage({ type: "success", text: "Usage meters reconciled against database & storage." });
        await fetchBilling(workspaceId);
      } else {
        setStatusMessage({ type: "error", text: res.message || "Failed to reconcile workspace usage." });
      }
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err.message || "Reconcile request failed." });
    } finally {
      setActionLoading(null);
    }
  };

  const handlePlanChange = async (targetSlug: string) => {
    if (!workspaceId) return;
    setActionLoading(`plan-${targetSlug}`);
    setStatusMessage(null);
    try {
      const res = await analyticsApi.changeSubscriptionPlan(workspaceId, targetSlug);
      if (res.success) {
        setStatusMessage({ type: "success", text: `Subscription updated to ${targetSlug.toUpperCase()} tier.` });
        await fetchBilling(workspaceId);
      } else if (res.status === 402) {
        const checkoutRes = await analyticsApi.createCheckoutSession(workspaceId, targetSlug);
        if (checkoutRes.success && checkoutRes.data?.url) {
          window.location.href = checkoutRes.data.url;
          return;
        }
        setStatusMessage({ type: "error", text: checkoutRes.message || "The checkout could not be opened." });
      } else {
        setStatusMessage({ type: "error", text: res.message || "Failed to change subscription plan." });
      }
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err.message || "Plan change request failed." });
    } finally {
      setActionLoading(null);
    }
  };

  const handleOpenPortal = async () => {
    if (!workspaceId) return;
    setActionLoading("portal");
    setStatusMessage(null);
    try {
      const res = await analyticsApi.createPortalSession(workspaceId);
      if (res.success && res.data?.url) {
        window.location.href = res.data.url;
      } else {
        setStatusMessage({ type: "error", text: res.message || "Customer portal is unavailable." });
      }
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err.message || "Customer portal request failed." });
    } finally {
      setActionLoading(null);
    }
  };

  const handleCancelSubscription = async () => {
    if (!workspaceId) return;
    setActionLoading("cancel");
    setStatusMessage(null);
    try {
      const res = await analyticsApi.cancelSubscription(workspaceId);
      if (res.success) {
        setStatusMessage({ type: "success", text: "Subscription marked for cancellation at period end." });
        setConfirmCancel(false);
        await fetchBilling(workspaceId);
      } else {
        setStatusMessage({ type: "error", text: res.message || "Failed to cancel subscription." });
      }
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err.message || "Cancellation failed." });
    } finally {
      setActionLoading(null);
    }
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Usage & Billing"
          description="Manage workspace subscription plans, usage quotas, and billing settings."
          breadcrumbs={[{ label: "Usage" }]}
        />
        <LoadingState message="Loading subscription metrics & plan entitlements..." rows={4} />
      </div>
    );
  }

  const currentPlan = billingData?.plan;
  const currentSub = billingData?.subscription;
  const usage = billingData?.usage;

  const quotaAlerts: Array<{ label: string; pct: number; detail: string }> = [];
  if (usage) {
    if (usage.storage.percentage >= 80) {
      quotaAlerts.push({
        label: "Lakehouse Storage",
        pct: usage.storage.percentage,
        detail: `${formatBytes(usage.storage.used)} of ${formatBytes(usage.storage.limit)} used`,
      });
    }
    if (usage.ai_requests.limit > 0 && usage.ai_requests.percentage >= 80) {
      quotaAlerts.push({
        label: "AI Requests",
        pct: usage.ai_requests.percentage,
        detail: `${usage.ai_requests.used} of ${usage.ai_requests.limit} requests consumed`,
      });
    }
    if (usage.etl_jobs.limit > 0 && usage.etl_jobs.percentage >= 80) {
      quotaAlerts.push({
        label: "ETL Pipeline Jobs",
        pct: usage.etl_jobs.percentage,
        detail: `${usage.etl_jobs.used} of ${usage.etl_jobs.limit} runs consumed`,
      });
    }
    if (usage.members.limit > 0 && usage.members.percentage >= 80) {
      quotaAlerts.push({
        label: "Workspace Seats",
        pct: usage.members.percentage,
        detail: `${usage.members.used} of ${usage.members.limit} team members`,
      });
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Usage &amp; Upgrades"
        description={`Workspace quotas, resource metering, and upcoming subscription upgrades for ${workspaceName || "your workspace"}.`}
        breadcrumbs={[{ label: "Usage" }]}
        actions={
          <div className="flex items-center gap-2.5">
            <span className="inline-flex items-center gap-1 rounded-full border border-[#4F46E5]/25 bg-[#4F46E5]/8 px-2.5 py-1 text-[11px] font-semibold text-[#4F46E5]">
              <Clock className="h-3 w-3" />
              Coming Soon · Future Plan
            </span>
            <button
              type="button"
              onClick={handleReconcile}
              disabled={actionLoading === "reconcile"}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white px-3 py-2 text-xs font-medium text-[#344054] hover:bg-[#F7F8FC] disabled:opacity-50 dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${actionLoading === "reconcile" ? "animate-spin text-[#4F46E5]" : ""}`} />
              Reconcile Meters
            </button>
            <button
              type="button"
              onClick={handleOpenPortal}
              disabled={actionLoading === "portal"}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-3.5 py-2 text-xs font-medium text-white disabled:opacity-50"
            >
              <ExternalLink className="h-3.5 w-3.5" />
              Upgrade Portal (Soon)
            </button>
          </div>
        }
      />

      <div className="rounded-xl border border-[#4F46E5]/20 bg-[#4F46E5]/5 px-4 py-3 text-xs text-[#344054] flex items-start gap-2.5 dark:bg-[#4F46E5]/10 dark:text-[#D1D5DB]">
        <Clock className="h-4 w-4 text-[#4F46E5] shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold text-[#111827] dark:text-white">Future Plan Feature: </span>
          Usage metering, quota enforcement, and paid plan upgrades (Professional &amp; Enterprise) are part of our upcoming release roadmap.
        </div>
      </div>

      {statusMessage && (
        <div
          className={`flex items-center justify-between rounded-xl border p-4 text-xs font-medium ${
            statusMessage.type === "success"
              ? "border-[#16A34A]/25 bg-[#16A34A]/8 text-[#16A34A]"
              : "border-[#DC2626]/25 bg-[#DC2626]/8 text-[#DC2626]"
          }`}
        >
          <div className="flex items-center gap-2">
            {statusMessage.type === "success" ? <CheckCircle2 className="h-4 w-4" /> : <XCircle className="h-4 w-4" />}
            <span>{statusMessage.text}</span>
          </div>
          <button type="button" onClick={() => setStatusMessage(null)} aria-label="Dismiss">✕</button>
        </div>
      )}

      {quotaAlerts.length > 0 && (
        <div className="rounded-xl border border-[#D97706]/30 bg-[#D97706]/8 p-4">
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-[#D97706]" />
            <div className="space-y-1">
              <h4 className="text-sm font-semibold text-[#111827] dark:text-white">
                Approaching Quota Threshold (≥80% utilized)
              </h4>
              <div className="mt-2 flex flex-wrap gap-2">
                {quotaAlerts.map((qa, i) => (
                  <span
                    key={i}
                    className="inline-flex items-center gap-1.5 rounded-md bg-white px-2.5 py-1 text-[11px] font-medium text-[#D97706] border border-[#D97706]/30"
                  >
                    <strong>{qa.label}:</strong> {qa.detail} ({qa.pct.toFixed(0)}%)
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {billingData && (<>
      {/* Active Subscription */}
      <div className="rounded-xl border border-[#E7EAF0] bg-white p-6 dark:border-[#1F2937] dark:bg-[#111827]">
        <div className="flex flex-col justify-between gap-6 md:flex-row md:items-center">
          <div className="space-y-2">
            <div className="flex items-center gap-2.5">
              <span className="text-xs font-semibold uppercase tracking-wider text-[#4F46E5]">
                Active Subscription
              </span>
              <span className="rounded-full bg-[#16A34A]/10 text-[#16A34A] px-2.5 py-0.5 text-[11px] font-semibold uppercase">
                {currentSub?.status || "ACTIVE"}
              </span>
            </div>
            <h2 className="text-2xl font-semibold text-[#111827] dark:text-white">
              {currentPlan?.name || "Starter"} Plan
            </h2>
            <p className="text-sm text-[#667085] max-w-xl">
              {currentPlan?.description || "Foundation tier for analytics and lakehouse ingestion."}
            </p>
            <div className="flex flex-wrap items-center gap-6 pt-2 text-xs text-[#667085]">
              <span className="flex items-center gap-1.5">
                <Clock className="h-3.5 w-3.5 text-[#0EA5A4]" />
                Cycle: {formatDate(currentSub?.current_period_start)} – {formatDate(currentSub?.current_period_end)}
              </span>
              <span className="flex items-center gap-1.5">
                <ShieldCheck className="h-3.5 w-3.5 text-[#0EA5A4]" />
                Provider: <span className="capitalize">{currentSub?.provider || billingData?.provider || "mock"}</span>
              </span>
            </div>
          </div>

          <div className="flex flex-col items-start md:items-end gap-2">
            <div className="text-3xl font-semibold font-mono text-[#111827] dark:text-white">
              ${((currentPlan?.price_cents ?? 0) / 100).toFixed(0)}
              <span className="text-sm font-normal text-[#667085]"> / month</span>
            </div>
            {currentSub?.status === "active" && !currentSub?.cancel_at_period_end && currentPlan?.slug !== "starter" && (
              <button
                type="button"
                onClick={() => setConfirmCancel(true)}
                className="rounded-lg border border-[#E7EAF0] px-3 py-1.5 text-xs font-medium text-[#DC2626] hover:bg-[#DC2626]/5"
              >
                Cancel Plan
              </button>
            )}
          </div>
        </div>

        {confirmCancel && (
          <div className="mt-5 rounded-xl border border-[#DC2626]/25 bg-[#DC2626]/5 p-4 flex items-center justify-between gap-4">
            <p className="text-xs text-[#111827] dark:text-white">
              Your plan remains active until {formatDate(currentSub?.current_period_end)}, then reverts to Starter.
            </p>
            <div className="flex gap-2 shrink-0">
              <button
                type="button"
                onClick={() => setConfirmCancel(false)}
                className="rounded-lg border border-[#E7EAF0] bg-white px-3 py-1.5 text-xs font-medium text-[#344054]"
              >
                Keep Plan
              </button>
              <button
                type="button"
                onClick={handleCancelSubscription}
                className="rounded-lg bg-[#DC2626] px-3 py-1.5 text-xs font-medium text-white"
              >
                Confirm Cancellation
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Usage Meters */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          {
            label: "Lakehouse Storage",
            icon: HardDrive,
            used: formatBytes(usage?.storage.used ?? 0),
            limit: usage?.storage.limit === -1 ? "Unlimited" : formatBytes(usage?.storage.limit ?? 0),
            pct: usage?.storage.percentage ?? 0,
          },
          {
            label: "AI Requests",
            icon: Sparkles,
            used: (usage?.ai_requests.used ?? 0).toLocaleString(),
            limit: usage?.ai_requests.limit === -1 ? "Unlimited" : `${(usage?.ai_requests.limit ?? 0).toLocaleString()}`,
            pct: usage?.ai_requests.percentage ?? 0,
          },
          {
            label: "ETL Jobs",
            icon: Cpu,
            used: (usage?.etl_jobs.used ?? 0).toLocaleString(),
            limit: usage?.etl_jobs.limit === -1 ? "Unlimited" : `${(usage?.etl_jobs.limit ?? 0).toLocaleString()}`,
            pct: usage?.etl_jobs.percentage ?? 0,
          },
          {
            label: "Team Seats",
            icon: Users,
            used: (usage?.members.used ?? 0).toLocaleString(),
            limit: usage?.members.limit === -1 ? "Unlimited" : `${(usage?.members.limit ?? 0).toLocaleString()}`,
            pct: usage?.members.percentage ?? 0,
          },
        ].map((meter) => {
          const Icon = meter.icon;
          return (
            <div
              key={meter.label}
              className="rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-3 dark:border-[#1F2937] dark:bg-[#111827]"
            >
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-[#667085] flex items-center gap-1.5">
                  <Icon className="h-4 w-4 text-[#0EA5A4]" />
                  {meter.label}
                </span>
                <span className="font-mono font-semibold text-[#4F46E5]">{meter.pct.toFixed(1)}%</span>
              </div>
              <div>
                <div className="text-xl font-semibold font-mono text-[#111827] dark:text-white">{meter.used}</div>
                <div className="text-[11px] text-[#667085]">Limit: {meter.limit}</div>
              </div>
              <div className="h-1.5 w-full rounded-full bg-[#F1F4F9] overflow-hidden dark:bg-[#1F2937]">
                <div
                  className="h-full rounded-full bg-[#0EA5A4]"
                  style={{ width: `${Math.min(100, meter.pct)}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>

      </>)}

      {/* Available Plans */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {availablePlans.map((plan) => {
          const isCurrent = currentPlan?.slug === plan.slug;
          const isPending = actionLoading === `plan-${plan.slug}`;
          const storageEnt = plan.entitlements.find((e) => e.metric === "storage_bytes")?.limit_value ?? 0;
          const uploadEnt = plan.entitlements.find((e) => e.metric === "max_upload_bytes")?.limit_value ?? 0;
          const aiEnt = plan.entitlements.find((e) => e.metric === "ai_requests")?.limit_value ?? 0;
          const etlEnt = plan.entitlements.find((e) => e.metric === "etl_jobs")?.limit_value ?? 0;
          const memEnt = plan.entitlements.find((e) => e.metric === "members")?.limit_value ?? 0;

          return (
            <div
              key={plan.id}
              className={`flex flex-col justify-between rounded-xl border p-6 dark:bg-[#111827] ${
                isCurrent ? "border-[#4F46E5] bg-white ring-1 ring-[#4F46E5]/20" : "border-[#E7EAF0] bg-white dark:border-[#1F2937]"
              }`}
            >
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h4 className="text-base font-semibold text-[#111827] dark:text-white">{plan.name}</h4>
                  {isCurrent ? (
                    <span className="rounded-full bg-[#4F46E5]/10 px-2.5 py-0.5 text-[11px] font-semibold text-[#4F46E5]">
                      Current Plan
                    </span>
                  ) : (
                    <span className="rounded-full bg-[#F1F4F9] px-2.5 py-0.5 text-[10px] font-semibold text-[#667085] dark:bg-[#1A2234] dark:text-[#9CA3AF]">
                      Future Upgrade
                    </span>
                  )}
                </div>
                <p className="text-xs text-[#667085]">{plan.description}</p>
                <div className="border-b border-[#E7EAF0] pb-4 dark:border-[#1F2937]">
                  <span className="text-3xl font-semibold font-mono text-[#111827] dark:text-white">
                    ${(plan.price_cents / 100).toFixed(0)}
                  </span>
                  <span className="text-xs text-[#667085]"> / month</span>
                </div>
                <div className="space-y-2 text-xs text-[#344054] dark:text-[#D1D5DB]">
                  <div className="flex items-center gap-2">
                    <HardDrive className="h-3.5 w-3.5 text-[#0EA5A4]" />
                    <span><strong>{formatBytes(storageEnt)}</strong> storage</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Layers className="h-3.5 w-3.5 text-[#0EA5A4]" />
                    <span><strong>{formatBytes(uploadEnt)}</strong> max upload</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Sparkles className="h-3.5 w-3.5 text-[#4F46E5]" />
                    <span><strong>{aiEnt.toLocaleString()}</strong> AI requests / mo</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Cpu className="h-3.5 w-3.5 text-[#16A34A]" />
                    <span><strong>{etlEnt.toLocaleString()}</strong> ETL jobs / mo</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Users className="h-3.5 w-3.5 text-[#4F46E5]" />
                    <span><strong>{memEnt}</strong> team members</span>
                  </div>
                </div>
              </div>

              <div className="pt-6">
                {isCurrent ? (
                  <button
                    type="button"
                    disabled
                    className="w-full rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] py-2 text-xs font-medium text-[#667085] cursor-not-allowed dark:border-[#374151] dark:bg-[#0B0F19]"
                  >
                    Active Plan
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => handlePlanChange(plan.slug)}
                    disabled={isPending || !!actionLoading}
                    className="w-full rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] py-2 text-xs font-medium text-white disabled:opacity-50 flex items-center justify-center gap-1.5"
                  >
                    {isPending ? "Updating..." : `Upgrade to ${plan.name} (Coming Soon)`}
                    <ChevronRight className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
