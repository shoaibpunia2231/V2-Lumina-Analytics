"use client";

import * as React from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/dashboard/page-header";
import { LoadingState } from "@/components/dashboard/loading-state";
import { WorkspaceService } from "@/lib/workspace/workspace-service";
import { useWorkspace } from "@/lib/workspace/workspace-context";
import {
  analyticsApi,
  type BillingSummaryData,
  type NotificationPreferencesItem,
} from "@/lib/api/analytics-client";
import {
  Settings,
  User,
  Users,
  Bell,
  CreditCard,
  HardDrive,
  ExternalLink,
} from "lucide-react";

const wsService = new WorkspaceService();

function SettingsContent() {
  const searchParams = useSearchParams();
  const rawTab = searchParams.get("tab") || "workspace";
  const initialTab = rawTab === "ai" ? "workspace" : rawTab;
  const { activeWorkspace, activeWorkspaceId, activeRole, user, canManageMembers, refreshContext } =
    useWorkspace();

  const [activeTab, setActiveTab] = React.useState<string>(initialTab);
  const [wsName, setWsName] = React.useState("");
  const [wsDesc, setWsDesc] = React.useState("");
  const [savingWs, setSavingWs] = React.useState(false);
  const [wsMsg, setWsMsg] = React.useState<string | null>(null);

  const [billingData, setBillingData] = React.useState<BillingSummaryData | null>(null);
  const [notifPrefs, setNotifPrefs] = React.useState<NotificationPreferencesItem | null>(null);
  const [savingPrefs, setSavingPrefs] = React.useState(false);
  const [prefsMsg, setPrefsMsg] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (activeWorkspace) {
      setWsName(activeWorkspace.name || "");
      setWsDesc((activeWorkspace as any).description || "");
    }
  }, [activeWorkspace]);

  React.useEffect(() => {
    let active = true;
    async function loadSettingsData() {
      const [prefsRes, billRes] = await Promise.all([
        analyticsApi.getNotificationPreferences().catch(() => null),
        activeWorkspaceId
          ? analyticsApi.getWorkspaceBilling(activeWorkspaceId).catch(() => null)
          : Promise.resolve(null),
      ]);
      if (!active) return;
      if (prefsRes?.success && prefsRes.data) setNotifPrefs(prefsRes.data);
      if (billRes?.success && billRes.data) setBillingData(billRes.data);
    }
    void loadSettingsData();
    return () => {
      active = false;
    };
  }, [activeWorkspaceId]);

  const handleSaveWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspaceId || !wsName.trim()) return;
    setSavingWs(true);
    setWsMsg(null);
    try {
      await wsService.updateWorkspace(activeWorkspaceId, {
        name: wsName.trim(),
        description: wsDesc.trim(),
      });
      await refreshContext();
      setWsMsg("Workspace settings saved.");
    } catch (err: unknown) {
      setWsMsg(err instanceof Error ? err.message : "Failed to update workspace.");
    } finally {
      setSavingWs(false);
    }
  };

  const handleTogglePref = async (key: keyof NotificationPreferencesItem) => {
    if (!notifPrefs) return;
    const nextVal = !notifPrefs[key];
    setNotifPrefs({ ...notifPrefs, [key]: nextVal });
    setSavingPrefs(true);
    setPrefsMsg(null);
    try {
      const res = await analyticsApi.updateNotificationPreferences({ [key]: nextVal });
      if (res.success) setPrefsMsg("Preferences saved.");
    } finally {
      setSavingPrefs(false);
    }
  };

  const tabs = [
    { id: "workspace", label: "Workspace", icon: Settings },
    { id: "profile", label: "Profile", icon: User },
    { id: "notifications", label: "Notifications", icon: Bell },
    { id: "usage", label: "Usage & Billing", icon: CreditCard },
    { id: "storage", label: "Storage", icon: HardDrive },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Manage workspace configuration, profile, notifications, billing, and storage."
        breadcrumbs={[{ label: "Settings" }]}
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Settings Nav */}
        <div className="lg:col-span-3 rounded-xl border border-[#E7EAF0] bg-white p-2 space-y-0.5 dark:border-[#1F2937] dark:bg-[#111827]">
          {tabs.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`w-full flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium transition-colors ${
                  active
                    ? "bg-[#4F46E5]/10 text-[#4F46E5]"
                    : "text-[#667085] hover:bg-[#F7F8FC] hover:text-[#111827] dark:text-[#9CA3AF]"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{tab.label}</span>
              </button>
            );
          })}
          <div className="pt-2 mt-2 border-t border-[#E7EAF0] dark:border-[#1F2937]">
            <Link
              href="/dashboard/members"
              className="flex items-center justify-between rounded-lg px-3 py-2 text-xs font-medium text-[#667085] hover:bg-[#F7F8FC] hover:text-[#111827]"
            >
              <span className="flex items-center gap-2.5">
                <Users className="h-4 w-4" />
                Members &amp; Roles
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="rounded-full bg-[#4F46E5]/10 px-1.5 py-0.5 text-[9px] font-semibold uppercase text-[#4F46E5]">
                  Soon
                </span>
                <ExternalLink className="h-3 w-3" />
              </span>
            </Link>
          </div>
        </div>

        {/* Right Content */}
        <div className="lg:col-span-9 rounded-xl border border-[#E7EAF0] bg-white p-6 dark:border-[#1F2937] dark:bg-[#111827]">
          {activeTab === "workspace" && (
            <form onSubmit={handleSaveWorkspace} className="space-y-4 max-w-lg">
              <div>
                <h2 className="text-base font-semibold text-[#111827] dark:text-white">
                  Workspace Configuration
                </h2>
                <p className="text-xs text-[#667085] mt-0.5">
                  Your current role in this workspace is <span className="font-semibold">{activeRole}</span>.
                </p>
              </div>
              <div>
                <label className="block text-xs font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">Workspace Name</label>
                <input
                  type="text"
                  value={wsName}
                  onChange={(e) => setWsName(e.target.value)}
                  disabled={!canManageMembers}
                  className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-sm text-[#111827] placeholder:text-[#98A2B3] focus:border-[#4F46E5] focus:outline-none disabled:bg-[#F7F8FC] disabled:opacity-60 dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">Description</label>
                <input
                  type="text"
                  value={wsDesc}
                  onChange={(e) => setWsDesc(e.target.value)}
                  disabled={!canManageMembers}
                  placeholder="Workspace description"
                  className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-sm text-[#111827] placeholder:text-[#98A2B3] focus:border-[#4F46E5] focus:outline-none disabled:bg-[#F7F8FC] disabled:opacity-60 dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                />
              </div>
              {wsMsg && <p className="text-xs text-[#0EA5A4] font-medium">{wsMsg}</p>}
              {canManageMembers && (
                <button
                  type="submit"
                  disabled={savingWs}
                  className="rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-4 py-2 text-xs font-medium text-white disabled:opacity-50"
                >
                  {savingWs ? "Saving..." : "Save Workspace"}
                </button>
              )}
            </form>
          )}

          {activeTab === "profile" && (
            <div className="space-y-4 max-w-lg">
              <h2 className="text-base font-semibold text-[#111827] dark:text-white">Account Profile</h2>
              <div className="grid grid-cols-1 gap-3 text-xs">
                <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3.5 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                  <span className="text-[#667085]">Full Name</span>
                  <p className="mt-1 text-sm font-semibold text-[#111827] dark:text-white">
                    {user?.user?.full_name || "Authenticated User"}
                  </p>
                </div>
                <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3.5 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                  <span className="text-[#667085]">Email Address</span>
                  <p className="mt-1 text-sm font-semibold text-[#111827] dark:text-white">
                    {user?.user?.email || "—"}
                  </p>
                </div>
              </div>
            </div>
          )}

          {activeTab === "notifications" && (
            <div className="space-y-4 max-w-lg">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-[#111827] dark:text-white">
                  Notification Preferences
                </h2>
                {prefsMsg && <span className="text-xs text-[#16A34A]">{prefsMsg}</span>}
              </div>
              {notifPrefs ? (
                <div className="divide-y divide-[#E7EAF0] dark:divide-[#1F2937]">
                  {(
                    [
                      { key: "email_notifications", label: "Email Notifications" },
                      { key: "in_app_notifications", label: "In-App Notifications" },
                      { key: "job_notifications", label: "ETL & ML Job Completion Alerts" },
                      { key: "report_notifications", label: "Report Ready Alerts" },
                    ] as const
                  ).map((item) => (
                    <label
                      key={item.key}
                      className="flex items-center justify-between py-3 text-xs cursor-pointer"
                    >
                      <span className="font-medium text-[#111827] dark:text-white">{item.label}</span>
                      <input
                        type="checkbox"
                        disabled={savingPrefs}
                        checked={Boolean(notifPrefs[item.key])}
                        onChange={() => handleTogglePref(item.key)}
                        className="h-4 w-4 rounded border-[#D0D5DD] text-[#4F46E5]"
                      />
                    </label>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-[#667085]">
                  Sign in with an active backend session to configure notification preferences.
                </p>
              )}
            </div>
          )}

          {activeTab === "usage" && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <h2 className="text-base font-semibold text-[#111827] dark:text-white">
                    Usage &amp; Plan Upgrades
                  </h2>
                  <span className="rounded-full bg-[#4F46E5]/10 px-2 py-0.5 text-[10px] font-semibold text-[#4F46E5]">
                    Coming Soon · Future Plan
                  </span>
                </div>
                <Link
                  href="/dashboard/billing"
                  className="text-xs font-medium text-[#4F46E5] hover:underline"
                >
                  View Future Plan Details →
                </Link>
              </div>
              {billingData ? (
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                  <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-4">
                    <span className="text-[#667085]">Current Plan</span>
                    <p className="mt-1 text-base font-semibold text-[#4F46E5]">
                      {billingData.subscription?.plan_name || "Starter"}
                    </p>
                  </div>
                  <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-4">
                    <span className="text-[#667085]">Storage Used</span>
                    <p className="mt-1 text-base font-semibold text-[#111827]">
                      {billingData.usage?.storage?.used ?? 0} {billingData.usage?.storage?.unit || "MB"}
                    </p>
                  </div>
                  <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-4">
                    <span className="text-[#667085]">Status</span>
                    <p className="mt-1 text-base font-semibold text-[#16A34A] capitalize">
                      {billingData.subscription?.status || "active"}
                    </p>
                  </div>
                </div>
              ) : (
                <p className="text-xs text-[#667085]">Loading workspace billing summary...</p>
              )}
            </div>
          )}

          {activeTab === "storage" && (
            <div className="space-y-4">
              <h2 className="text-base font-semibold text-[#111827] dark:text-white">
                Lakehouse Storage Engine
              </h2>
              <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-4 text-xs space-y-2 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                <p className="font-medium text-[#111827] dark:text-white">
                  Medallion Lakehouse (Local Parquet / Delta Storage)
                </p>
                <p className="text-[#667085]">
                  Uploaded datasets are stored in isolated tenant directories by workspace ID and promoted through Bronze, Silver, and Gold layers.
                </p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default function SettingsPage() {
  return (
    <React.Suspense fallback={<LoadingState message="Loading Settings..." rows={4} />}>
      <SettingsContent />
    </React.Suspense>
  );
}
