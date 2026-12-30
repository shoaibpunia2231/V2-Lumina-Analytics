"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { cn } from "@/lib/utils";
import { BrandLogo } from "@/components/layout/brand-logo";
import { DASHBOARD_NAV, type NavItem, type NavGroup } from "@/lib/constants/dashboard-nav";
import { ErrorState } from "@/components/dashboard/error-state";
import { LoadingState } from "@/components/dashboard/loading-state";
import {
  API_REACHABLE_EVENT,
  SESSION_EXPIRED_EVENT,
  analyticsApi,
  type NotificationItem,
} from "@/lib/api/analytics-client";
import { WorkspaceProvider, useWorkspace } from "@/lib/workspace/workspace-context";
import { CommandCenter } from "@/components/dashboard/command-center";
import { useTheme } from "@/components/providers/theme-provider";
import {
  LayoutDashboard,
  Database,
  ShieldCheck,
  GitBranch,
  Search,
  BarChart3,
  Brain,
  AlertTriangle,
  TrendingUp,
  Sparkles,
  MessageSquare,
  FileText,
  Activity,
  CreditCard,
  Settings,
  Users,
  FileCheck,
  ClipboardList,
  PanelLeftClose,
  PanelLeftOpen,
  Bell,
  LogOut,
  ChevronDown,
  CheckCheck,
  CheckCircle2,
  Info,
  XCircle,
  Sun,
  Moon,
  Monitor,
  Plus,
  Check,
  Building2,
  type LucideIcon,
} from "lucide-react";

const ICON_MAP: Record<string, LucideIcon> = {
  LayoutDashboard,
  Database,
  ShieldCheck,
  GitBranch,
  Search,
  BarChart3,
  Brain,
  AlertTriangle,
  TrendingUp,
  Sparkles,
  MessageSquare,
  FileText,
  Activity,
  CreditCard,
  Settings,
  Users,
  FileCheck,
  ClipboardList,
};

function SidebarNavItem({
  item,
  isActive,
  isCollapsed,
}: {
  item: NavItem;
  isActive: boolean;
  isCollapsed: boolean;
}) {
  const Icon = ICON_MAP[item.icon] || LayoutDashboard;

  return (
    <Link
      href={item.href}
      title={isCollapsed ? item.label : undefined}
      aria-label={isCollapsed ? item.label : undefined}
      aria-current={isActive ? "page" : undefined}
      className={cn(
        "group relative flex items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-[13px] font-medium transition-all duration-150",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5]",
        isCollapsed && "justify-center px-2",
        isActive
          ? "bg-[#4F46E5]/8 text-[#4F46E5] dark:bg-[#4F46E5]/20 dark:text-[#818CF8]"
          : "text-[#667085] hover:text-[#111827] hover:bg-[#F1F4F9] dark:text-[#9CA3AF] dark:hover:text-[#F9FAFB] dark:hover:bg-[#1A2234]"
      )}
    >
      {isActive && (
        <span
          className="absolute left-0 top-1/2 -translate-y-1/2 w-[3px] h-4 rounded-r-full bg-[#4F46E5]"
          aria-hidden="true"
        />
      )}
      <Icon
        className={cn(
          "h-4 w-4 shrink-0 transition-colors",
          isActive
            ? "text-[#4F46E5] dark:text-[#818CF8]"
            : "text-[#98A2B3] group-hover:text-[#475467] dark:text-[#6B7280] dark:group-hover:text-[#D1D5DB]"
        )}
      />
      {!isCollapsed && <span className="truncate flex-1">{item.label}</span>}
      {!isCollapsed && item.badge && (
        <span className="ml-auto shrink-0 rounded-full bg-[#4F46E5]/10 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wide text-[#4F46E5] dark:bg-[#4F46E5]/20 dark:text-[#818CF8]">
          {item.badge}
        </span>
      )}
    </Link>
  );
}

function SidebarNavGroup({
  group,
  pathname,
  isCollapsed,
}: {
  group: NavGroup;
  pathname: string;
  isCollapsed: boolean;
}) {
  return (
    <div className="space-y-0.5">
      {!isCollapsed && (
        <p className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-[#98A2B3] dark:text-[#6B7280] select-none">
          {group.label}
        </p>
      )}
      {isCollapsed && (
        <div className="my-2 mx-auto w-5 border-t border-[#E7EAF0] dark:border-[#1F2937]" aria-hidden="true" />
      )}
      {group.items.map((item) => (
        <SidebarNavItem
          key={item.href}
          item={item}
          isActive={
            item.href === "/dashboard"
              ? pathname === "/dashboard"
              : pathname.startsWith(item.href)
          }
          isCollapsed={isCollapsed}
        />
      ))}
    </div>
  );
}

function DashboardHeader({
  onToggleSidebar,
  isSidebarCollapsed,
  onOpenCommandCenter,
}: {
  onToggleSidebar: () => void;
  isSidebarCollapsed: boolean;
  onOpenCommandCenter: () => void;
}) {
  const router = useRouter();
  const {
    workspaces,
    activeWorkspace,
    activeRole,
    user,
    switchWorkspace,
    createWorkspace,
  } = useWorkspace();
  const { theme, setTheme } = useTheme();

  const [wsMenuOpen, setWsMenuOpen] = React.useState(false);
  const [createWsOpen, setCreateWsOpen] = React.useState(false);
  const [newWsName, setNewWsName] = React.useState("");
  const [newWsDesc, setNewWsDesc] = React.useState("");
  const [creatingWs, setCreatingWs] = React.useState(false);
  const [createWsError, setCreateWsError] = React.useState<string | null>(null);

  const [themeMenuOpen, setThemeMenuOpen] = React.useState(false);
  const [userMenuOpen, setUserMenuOpen] = React.useState(false);
  const [notifOpen, setNotifOpen] = React.useState(false);
  const [notifications, setNotifications] = React.useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = React.useState(0);
  const [loadingNotifs, setLoadingNotifs] = React.useState(false);
  const [signOutError, setSignOutError] = React.useState<string | null>(null);
  const [signingOut, setSigningOut] = React.useState(false);
  const [isMac, setIsMac] = React.useState(false);

  const wsRef = React.useRef<HTMLDivElement>(null);
  const themeRef = React.useRef<HTMLDivElement>(null);
  const menuRef = React.useRef<HTMLDivElement>(null);
  const notifRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    setIsMac(typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform));
  }, []);

  const fetchNotifications = React.useCallback(async () => {
    setLoadingNotifs(true);
    try {
      const res = await analyticsApi.getNotifications({ page: 1, pageSize: 12 });
      if (res.success && res.data) {
        setNotifications(res.data.items || []);
        setUnreadCount(res.data.unread_count || 0);
      }
    } finally {
      setLoadingNotifs(false);
    }
  }, []);

  React.useEffect(() => {
    let active = true;
    analyticsApi.getUnreadNotificationCount().then((res) => {
      if (active && res.success && res.data) {
        setUnreadCount(res.data.unread_count || 0);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  React.useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (wsRef.current && !wsRef.current.contains(e.target as Node)) setWsMenuOpen(false);
      if (themeRef.current && !themeRef.current.contains(e.target as Node)) setThemeMenuOpen(false);
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setUserMenuOpen(false);
      if (notifRef.current && !notifRef.current.contains(e.target as Node)) setNotifOpen(false);
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const handleToggleNotifPopover = () => {
    const next = !notifOpen;
    setNotifOpen(next);
    if (next) void fetchNotifications();
  };

  const handleMarkRead = async (item: NotificationItem) => {
    if (!item.is_read) {
      const res = await analyticsApi.markNotificationRead(item.id, item.workspace_id);
      if (res.success) {
        setNotifications((prev) =>
          prev.map((n) => (n.id === item.id ? { ...n, is_read: true } : n))
        );
        setUnreadCount((c) => Math.max(0, c - 1));
      }
    }
    if (item.link_url) {
      setNotifOpen(false);
      router.push(item.link_url);
    }
  };

  const handleMarkAllRead = async () => {
    const res = await analyticsApi.markAllNotificationsRead();
    if (res.success) {
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
    }
  };

  const handleSignOut = async () => {
    setSigningOut(true);
    setSignOutError(null);
    try {
      const res = await analyticsApi.logout();
      // 401 means the session had already ended.
      if (!res.success && res.status !== 401) {
        setSignOutError("Signing out failed. You are still signed in.");
        return;
      }
      // A full page load clears everything the previous user had in memory.
      window.location.replace("/sign-in");
    } finally {
      setSigningOut(false);
    }
  };

  const handleCreateWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newWsName.trim()) return;
    setCreatingWs(true);
    setCreateWsError(null);
    try {
      await createWorkspace(newWsName.trim(), newWsDesc.trim() || undefined);
      setNewWsName("");
      setNewWsDesc("");
      setCreateWsOpen(false);
      setWsMenuOpen(false);
    } catch (err: unknown) {
      setCreateWsError(err instanceof Error ? err.message : "Failed to create workspace");
    } finally {
      setCreatingWs(false);
    }
  };

  const renderSeverityIcon = (severity: string) => {
    const sev = severity.toLowerCase();
    if (sev === "success") return <CheckCircle2 className="h-4 w-4 text-[#16A34A] shrink-0 mt-0.5" />;
    if (sev === "warning") return <AlertTriangle className="h-4 w-4 text-[#D97706] shrink-0 mt-0.5" />;
    if (sev === "error") return <XCircle className="h-4 w-4 text-[#DC2626] shrink-0 mt-0.5" />;
    return <Info className="h-4 w-4 text-[#0EA5A4] shrink-0 mt-0.5" />;
  };

  const displayName = user?.user?.full_name || "Workspace User";
  const displayEmail = user?.user?.email || "Active Session";
  const initials =
    displayName
      .split(" ")
      .filter(Boolean)
      .slice(0, 2)
      .map((p) => p[0]?.toUpperCase())
      .join("") || "U";

  return (
    <>
      <header className="sticky top-0 z-40 flex h-14 items-center gap-2 border-b sm:gap-3 border-[#E7EAF0] bg-white px-4 lg:px-6 dark:border-[#1F2937] dark:bg-[#111827]">
        {/* Sidebar toggle */}
        <button
          type="button"
          onClick={onToggleSidebar}
          className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-[#667085] hover:text-[#111827] hover:bg-[#F1F4F9] dark:text-[#9CA3AF] dark:hover:text-white dark:hover:bg-[#1A2234] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5]"
          aria-label={isSidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          title={isSidebarCollapsed ? "Expand navigation" : "Collapse navigation"}
        >
          {isSidebarCollapsed ? (
            <PanelLeftOpen className="h-4 w-4" />
          ) : (
            <PanelLeftClose className="h-4 w-4" />
          )}
        </button>

        {/* Global Search / Command Center */}
        <button
          type="button"
          onClick={onOpenCommandCenter}
          className="flex min-w-0 flex-1 max-w-md items-center justify-between gap-3 rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3 py-1.5 text-sm text-[#667085] hover:border-[#D0D5DD] hover:text-[#111827] transition-colors dark:border-[#374151] dark:bg-[#0B0F19] dark:text-[#9CA3AF] dark:hover:text-white"
          aria-label="Open Command Center search"
        >
          <span className="flex items-center gap-2 truncate">
            <Search className="h-3.5 w-3.5 shrink-0 text-[#98A2B3]" />
            <span className="truncate text-xs">Search datasets, reports, jobs, pages...</span>
          </span>
          <kbd className="hidden sm:inline-flex items-center gap-0.5 rounded border border-[#E7EAF0] bg-white px-1.5 py-0.5 text-[10px] font-medium text-[#667085] dark:border-[#374151] dark:bg-[#111827] dark:text-[#9CA3AF]">
            {isMac ? "⌘K" : "Ctrl+K"}
          </kbd>
        </button>

        <div className="hidden flex-1 sm:block" />

        {/* Right Controls */}
        <div className="flex shrink-0 items-center gap-1 sm:gap-1.5">
          {/* Workspace Switcher */}
          <div className="relative" ref={wsRef}>
            <button
              type="button"
              onClick={() => setWsMenuOpen(!wsMenuOpen)}
              className="inline-flex items-center gap-2 rounded-lg border border-[#E7EAF0] bg-white px-2.5 py-1.5 text-xs font-medium text-[#111827] hover:bg-[#F7F8FC] transition-colors dark:border-[#374151] dark:bg-[#111827] dark:text-[#F9FAFB] dark:hover:bg-[#1A2234]"
              aria-expanded={wsMenuOpen}
              aria-haspopup="true"
              title="Switch active workspace"
              aria-label={`Workspace: ${activeWorkspace?.name || "none"}`}
            >
              <Building2 className="h-3.5 w-3.5 text-[#4F46E5]" />
              <span className="hidden max-w-[130px] truncate sm:inline">
                {activeWorkspace?.name || "Workspace"}
              </span>
              <span className="hidden md:inline-flex rounded bg-[#F1F4F9] px-1.5 py-0.5 text-[10px] font-semibold text-[#667085] dark:bg-[#1A2234] dark:text-[#9CA3AF]">
                {activeRole}
              </span>
              <ChevronDown className="h-3 w-3 text-[#667085]" />
            </button>

            {wsMenuOpen && (
              <div className="fixed inset-x-3 top-14 mt-1.5 rounded-xl sm:absolute sm:inset-x-auto sm:right-0 sm:top-full sm:w-64 border border-[#E7EAF0] bg-white shadow-lg py-1.5 z-50 dark:border-[#374151] dark:bg-[#111827]">
                <div className="px-3 py-1.5 text-[10px] font-semibold uppercase tracking-wider text-[#98A2B3]">
                  Workspaces ({workspaces.length})
                </div>
                <div className="max-h-56 overflow-y-auto">
                  {workspaces.length === 0 ? (
                    <div className="px-3 py-2 text-xs text-[#667085]">No workspaces loaded</div>
                  ) : (
                    workspaces.map((ws) => {
                      const selected = ws.id === activeWorkspace?.id;
                      return (
                        <button
                          key={ws.id}
                          type="button"
                          onClick={() => {
                            switchWorkspace(ws.id);
                            setWsMenuOpen(false);
                          }}
                          className="w-full flex items-center justify-between px-3 py-2 text-left text-xs hover:bg-[#F7F8FC] dark:hover:bg-[#1A2234] transition-colors"
                        >
                          <div className="min-w-0">
                            <p className="font-medium text-[#111827] dark:text-white truncate">
                              {ws.name}
                            </p>
                            <p className="text-[11px] text-[#667085]">{ws.role}</p>
                          </div>
                          {selected && <Check className="h-3.5 w-3.5 text-[#4F46E5] shrink-0" />}
                        </button>
                      );
                    })
                  )}
                </div>
                <div className="mt-1 pt-1 border-t border-[#E7EAF0] dark:border-[#1F2937] px-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      setWsMenuOpen(false);
                      setCreateWsOpen(true);
                    }}
                    className="w-full flex items-center gap-2 rounded-lg px-2.5 py-1.5 text-xs font-medium text-[#4F46E5] hover:bg-[#4F46E5]/8 transition-colors"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    New Workspace
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Theme Switcher (Light / Dark / System) */}
          <div className="relative" ref={themeRef}>
            <button
              type="button"
              onClick={() => setThemeMenuOpen(!themeMenuOpen)}
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-[#667085] hover:text-[#111827] hover:bg-[#F1F4F9] dark:text-[#9CA3AF] dark:hover:text-white dark:hover:bg-[#1A2234] transition-colors"
              aria-label="Theme preference"
              title="Theme: Light / Dark / System"
            >
              {theme === "dark" ? (
                <Moon className="h-4 w-4" />
              ) : theme === "system" ? (
                <Monitor className="h-4 w-4" />
              ) : (
                <Sun className="h-4 w-4" />
              )}
            </button>

            {themeMenuOpen && (
              <div className="absolute right-0 top-full mt-1.5 w-36 rounded-xl border border-[#E7EAF0] bg-white shadow-lg py-1 z-50 dark:border-[#374151] dark:bg-[#111827]">
                {(["light", "dark", "system"] as const).map((mode) => (
                  <button
                    key={mode}
                    type="button"
                    onClick={() => {
                      setTheme(mode);
                      setThemeMenuOpen(false);
                    }}
                    className="w-full flex items-center justify-between px-3 py-1.5 text-xs capitalize text-[#344054] hover:bg-[#F7F8FC] dark:text-[#D1D5DB] dark:hover:bg-[#1A2234]"
                  >
                    <span className="flex items-center gap-2">
                      {mode === "light" && <Sun className="h-3.5 w-3.5" />}
                      {mode === "dark" && <Moon className="h-3.5 w-3.5" />}
                      {mode === "system" && <Monitor className="h-3.5 w-3.5" />}
                      {mode}
                    </span>
                    {theme === mode && <Check className="h-3.5 w-3.5 text-[#4F46E5]" />}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Notifications */}
          <div className="relative" ref={notifRef}>
            <button
              type="button"
              onClick={handleToggleNotifPopover}
              className="relative inline-flex h-8 w-8 items-center justify-center rounded-lg text-[#667085] hover:text-[#111827] hover:bg-[#F1F4F9] dark:text-[#9CA3AF] dark:hover:text-white dark:hover:bg-[#1A2234] transition-colors"
              aria-label="Notifications"
              title="Notifications"
              aria-expanded={notifOpen}
            >
              <Bell className="h-4 w-4" />
              {unreadCount > 0 && (
                <span className="absolute -top-0.5 -right-0.5 min-w-[16px] h-[16px] px-1 rounded-full bg-[#4F46E5] text-[10px] font-semibold text-white flex items-center justify-center ring-2 ring-white dark:ring-[#111827]">
                  {unreadCount > 99 ? "99+" : unreadCount}
                </span>
              )}
            </button>

            {notifOpen && (
              <div className="fixed inset-x-3 top-14 mt-1.5 rounded-xl sm:absolute sm:inset-x-auto sm:right-0 sm:top-full sm:w-96 border border-[#E7EAF0] bg-white shadow-xl z-50 overflow-hidden dark:border-[#374151] dark:bg-[#111827]">
                <div className="flex items-center justify-between px-4 py-3 border-b border-[#E7EAF0] dark:border-[#1F2937]">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-[#111827] dark:text-white">
                      Notifications
                    </span>
                    {unreadCount > 0 && (
                      <span className="rounded-full bg-[#4F46E5]/10 px-2 py-0.5 text-[10px] font-semibold text-[#4F46E5]">
                        {unreadCount} unread
                      </span>
                    )}
                  </div>
                  {unreadCount > 0 && (
                    <button
                      type="button"
                      onClick={handleMarkAllRead}
                      className="inline-flex items-center gap-1 text-xs font-medium text-[#4F46E5] hover:text-[#4338CA]"
                    >
                      <CheckCheck className="h-3.5 w-3.5" />
                      Mark all read
                    </button>
                  )}
                </div>

                <div className="max-h-80 overflow-y-auto divide-y divide-[#E7EAF0] dark:divide-[#1F2937]">
                  {loadingNotifs ? (
                    <div className="px-4 py-8 text-center text-xs text-[#667085]">
                      Loading notifications...
                    </div>
                  ) : notifications.length === 0 ? (
                    <div className="px-4 py-8 text-center text-xs text-[#667085]">
                      You are all caught up. No notifications yet.
                    </div>
                  ) : (
                    notifications.map((item) => (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => handleMarkRead(item)}
                        className={cn(
                          "w-full text-left px-4 py-3 flex items-start gap-3 transition-colors hover:bg-[#F7F8FC] dark:hover:bg-[#1A2234]",
                          !item.is_read && "bg-[#4F46E5]/[0.03]"
                        )}
                      >
                        {renderSeverityIcon(item.severity)}
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center justify-between gap-2">
                            <p className="text-xs font-semibold text-[#111827] dark:text-white truncate">
                              {item.title}
                            </p>
                            {!item.is_read && (
                              <span className="h-2 w-2 rounded-full bg-[#4F46E5] shrink-0" />
                            )}
                          </div>
                          <p className="text-xs text-[#667085] dark:text-[#9CA3AF] line-clamp-2 mt-0.5">
                            {item.message}
                          </p>
                          <p className="text-[10px] text-[#98A2B3] mt-1">
                            {new Date(item.created_at).toLocaleString()}
                          </p>
                        </div>
                      </button>
                    ))
                  )}
                </div>

                <div className="px-4 py-2.5 border-t border-[#E7EAF0] bg-[#F7F8FC] dark:border-[#1F2937] dark:bg-[#0B0F19]">
                  <Link
                    href="/dashboard/settings?tab=notifications"
                    onClick={() => setNotifOpen(false)}
                    className="text-xs font-medium text-[#667085] hover:text-[#4F46E5] transition-colors"
                  >
                    Notification preferences →
                  </Link>
                </div>
              </div>
            )}
          </div>

          {/* User Menu */}
          <div className="relative" ref={menuRef}>
            <button
              type="button"
              onClick={() => setUserMenuOpen(!userMenuOpen)}
              className="inline-flex items-center gap-2 rounded-lg px-1.5 py-1 text-sm text-[#344054] hover:bg-[#F1F4F9] dark:text-[#D1D5DB] dark:hover:bg-[#1A2234] transition-colors"
              aria-expanded={userMenuOpen}
              aria-label="User menu"
            >
              <div className="h-7 w-7 rounded-full bg-[#4F46E5] flex items-center justify-center text-[11px] font-semibold text-white">
                {initials}
              </div>
              <ChevronDown className={cn("h-3.5 w-3.5 text-[#667085] transition-transform", userMenuOpen && "rotate-180")} />
            </button>

            {userMenuOpen && (
              <div className="absolute right-0 top-full mt-1.5 w-56 rounded-xl border border-[#E7EAF0] bg-white shadow-xl py-1.5 z-50 dark:border-[#374151] dark:bg-[#111827]">
                <div className="px-3 py-2 border-b border-[#E7EAF0] dark:border-[#1F2937]">
                  <p className="text-sm font-semibold text-[#111827] dark:text-white truncate">
                    {displayName}
                  </p>
                  <p className="text-xs text-[#667085] truncate">{displayEmail}</p>
                </div>
                <Link
                  href="/dashboard/settings"
                  className="flex items-center gap-2.5 px-3 py-2 text-xs font-medium text-[#344054] hover:bg-[#F7F8FC] dark:text-[#D1D5DB] dark:hover:bg-[#1A2234]"
                  onClick={() => setUserMenuOpen(false)}
                >
                  <Settings className="h-4 w-4 text-[#667085]" />
                  Settings
                </Link>
                <button
                  type="button"
                  disabled={signingOut}
                  onClick={handleSignOut}
                  className="flex w-full items-center gap-2.5 px-3 py-2 text-xs font-medium text-[#DC2626] hover:bg-[#DC2626]/5 disabled:opacity-50"
                >
                  <LogOut className="h-4 w-4" />
                  {signingOut ? "Signing out..." : "Sign out"}
                </button>
                {signOutError && <p role="alert" className="px-3 pb-2 text-xs text-[#DC2626]">{signOutError}</p>}
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Create Workspace Modal */}
      {createWsOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#111827]/30 backdrop-blur-[2px]"
          onClick={() => setCreateWsOpen(false)}
        >
          <div
            className="w-full max-w-md rounded-xl border border-[#E7EAF0] bg-white p-6 shadow-xl space-y-4 dark:border-[#374151] dark:bg-[#111827]"
            onClick={(e) => e.stopPropagation()}
          >
            <div>
              <h3 className="text-base font-semibold text-[#111827] dark:text-white">
                Create Workspace
              </h3>
              <p className="text-xs text-[#667085] mt-0.5">
                Create an isolated multi-tenant workspace for your datasets and team.
              </p>
            </div>
            <form onSubmit={handleCreateWorkspace} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">
                  Workspace Name *
                </label>
                <input
                  type="text"
                  required
                  value={newWsName}
                  onChange={(e) => setNewWsName(e.target.value)}
                  placeholder="e.g., Enterprise Finance Analytics"
                  className="w-full rounded-lg border border-[#E7EAF0] bg-white px-3 py-2 text-sm text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">
                  Description
                </label>
                <input
                  type="text"
                  value={newWsDesc}
                  onChange={(e) => setNewWsDesc(e.target.value)}
                  placeholder="Optional description"
                  className="w-full rounded-lg border border-[#E7EAF0] bg-white px-3 py-2 text-sm text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                />
              </div>
              {createWsError && (
                <p className="text-xs text-[#DC2626]">{createWsError}</p>
              )}
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setCreateWsOpen(false)}
                  className="rounded-lg border border-[#E7EAF0] px-3.5 py-2 text-xs font-medium text-[#344054] hover:bg-[#F7F8FC] dark:border-[#374151] dark:text-[#D1D5DB]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creatingWs || !newWsName.trim()}
                  className="rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-4 py-2 text-xs font-medium text-white disabled:opacity-50"
                >
                  {creatingWs ? "Creating..." : "Create Workspace"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}

function MobileSidebarOverlay({
  isOpen,
  onClose,
  pathname,
}: {
  isOpen: boolean;
  onClose: () => void;
  pathname: string;
}) {
  React.useEffect(() => {
    function handleEscape(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    if (isOpen) {
      document.addEventListener("keydown", handleEscape);
      document.body.style.overflow = "hidden";
    }
    return () => {
      document.removeEventListener("keydown", handleEscape);
      document.body.style.overflow = "";
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 lg:hidden">
      <div
        className="absolute inset-0 bg-[#111827]/30 backdrop-blur-[2px]"
        onClick={onClose}
        aria-hidden="true"
      />
      <aside className="absolute left-0 top-0 h-full w-64 bg-white border-r border-[#E7EAF0] shadow-xl overflow-y-auto dark:bg-[#111827] dark:border-[#1F2937]">
        <div className="flex items-center justify-between h-14 px-4 border-b border-[#E7EAF0] dark:border-[#1F2937]">
          <BrandLogo size="sm" showText href="/dashboard" />
          <button
            type="button"
            onClick={onClose}
            className="h-8 w-8 inline-flex items-center justify-center rounded-lg text-[#667085] hover:bg-[#F1F4F9]"
            aria-label="Close sidebar"
          >
            <PanelLeftClose className="h-4 w-4" />
          </button>
        </div>
        <nav className="p-3 space-y-4" aria-label="Dashboard navigation">
          {DASHBOARD_NAV.map((group) => (
            <SidebarNavGroup
              key={group.label}
              group={group}
              pathname={pathname}
              isCollapsed={false}
            />
          ))}
        </nav>
      </aside>
    </div>
  );
}

function ShellInner({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { activeWorkspaceId, activeWorkspace, user, loading, loadError, refreshContext } = useWorkspace();
  const [reachable, setReachable] = React.useState(true);
  const [collapsed, setCollapsed] = React.useState(false);
  const [mobileOpen, setMobileOpen] = React.useState(false);
  const [commandOpen, setCommandOpen] = React.useState(false);

  React.useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  // The API decides whether a session is valid. When it says no, go to sign-in and come back afterwards.
  React.useEffect(() => {
    const onExpired = () => {
      const here = window.location.pathname + window.location.search;
      window.location.replace(`/sign-in?expired=1&next=${encodeURIComponent(here)}`);
    };
    const onReachable = (event: Event) => setReachable((event as CustomEvent<boolean>).detail);
    // A page restored by the Back button after signing out must check the session again.
    const onPageShow = (event: PageTransitionEvent) => {
      if (event.persisted) window.location.reload();
    };
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired);
    window.addEventListener(API_REACHABLE_EVENT, onReachable);
    window.addEventListener("pageshow", onPageShow);
    return () => {
      window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired);
      window.removeEventListener(API_REACHABLE_EVENT, onReachable);
      window.removeEventListener("pageshow", onPageShow);
    };
  }, []);

  // Global Cmd+K / Ctrl+K shortcut
  React.useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCommandOpen((prev) => !prev);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  // Nothing of the dashboard is shown before the server has confirmed the session.
  if (!user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F7F8FC] p-6 dark:bg-[#0B0F19]">
        <div className="w-full max-w-lg">
          {loadError && !loading ? (
            <ErrorState title="The dashboard could not be opened" message={loadError} onRetry={() => void refreshContext()} />
          ) : (
            <LoadingState message="Checking your session..." rows={3} />
          )}
        </div>
      </div>
    );
  }

  return (
    <div data-shell className="flex h-screen overflow-hidden bg-[#F7F8FC] dark:bg-[#0B0F19]">
      {/* Compact Left Navigation Rail */}
      <aside
        className={cn(
          "hidden lg:flex flex-col shrink-0 border-r border-[#E7EAF0] bg-white transition-all duration-200 overflow-hidden dark:border-[#1F2937] dark:bg-[#111827]",
          collapsed ? "w-[64px]" : "w-[228px]"
        )}
      >
        <div
          className={cn(
            "flex items-center h-14 border-b border-[#E7EAF0] shrink-0 dark:border-[#1F2937]",
            collapsed ? "justify-center px-2" : "px-3.5"
          )}
        >
          <BrandLogo size="sm" showText={!collapsed} href="/dashboard" />
        </div>

        <nav
          className="flex-1 overflow-y-auto p-2.5 space-y-4"
          aria-label="Dashboard navigation"
        >
          {DASHBOARD_NAV.map((group) => (
            <SidebarNavGroup
              key={group.label}
              group={group}
              pathname={pathname}
              isCollapsed={collapsed}
            />
          ))}
        </nav>

        {!collapsed && activeWorkspace && (
          <div className="p-2.5 border-t border-[#E7EAF0] shrink-0 dark:border-[#1F2937]">
            <Link
              href="/dashboard/billing"
              className="flex items-center gap-2.5 rounded-lg bg-[#F7F8FC] px-2.5 py-2 border border-[#E7EAF0] hover:border-[#D0D5DD] transition-colors dark:bg-[#0B0F19] dark:border-[#1F2937]"
            >
              <div className="h-6 w-6 rounded-md bg-[#0EA5A4]/15 text-[#0EA5A4] flex items-center justify-center text-[11px] font-bold shrink-0">
                {activeWorkspace.name.charAt(0).toUpperCase()}
              </div>
              <div className="min-w-0">
                <p className="text-xs font-medium text-[#111827] dark:text-white truncate">
                  {activeWorkspace.name}
                </p>
                <p className="text-[10px] text-[#667085] uppercase tracking-wide">
                  {activeWorkspace.role}
                </p>
              </div>
            </Link>
          </div>
        )}
      </aside>

      <MobileSidebarOverlay
        isOpen={mobileOpen}
        onClose={() => setMobileOpen(false)}
        pathname={pathname}
      />

      {/* Main Workspace */}
      <div className="flex flex-1 flex-col min-w-0 overflow-hidden">
        <DashboardHeader
          onToggleSidebar={() => {
            if (window.innerWidth < 1024) {
              setMobileOpen(true);
            } else {
              setCollapsed(!collapsed);
            }
          }}
          isSidebarCollapsed={collapsed}
          onOpenCommandCenter={() => setCommandOpen(true)}
        />

        {!reachable && (
          <p role="alert" className="border-b border-[#DC2626]/25 bg-[#DC2626]/8 px-6 py-2 text-xs font-medium text-[#DC2626]">
            The server cannot be reached right now. Data on this page may be missing or out of date.
          </p>
        )}

        <div data-shell-scroll className="flex-1 overflow-y-auto">
          <div
            key={activeWorkspaceId || "default"}
            className="p-5 lg:p-7 max-w-[1480px] mx-auto"
          >
            {children}
          </div>
        </div>
      </div>

      <CommandCenter open={commandOpen} onClose={() => setCommandOpen(false)} />
    </div>
  );
}

export function DashboardShell({ children }: { children: React.ReactNode }) {
  return (
    <WorkspaceProvider>
      <ShellInner>{children}</ShellInner>
    </WorkspaceProvider>
  );
}
