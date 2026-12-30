"use client";

import * as React from "react";
import { WorkspaceService } from "@/lib/workspace/workspace-service";
import type { WorkspaceSummary, WorkspaceRole } from "@/lib/workspace/workspace-types";
import { analyticsApi, type AuthUserProfile } from "@/lib/api/analytics-client";

interface WorkspaceContextValue {
  workspaces: WorkspaceSummary[];
  activeWorkspace: WorkspaceSummary | null;
  activeWorkspaceId: string;
  activeRole: WorkspaceRole;
  user: AuthUserProfile | null;
  loading: boolean;
  /** Why the profile could not be loaded, when the server did not reject the session. */
  loadError: string | null;
  switchWorkspace: (workspaceId: string) => void;
  createWorkspace: (name: string, description?: string) => Promise<void>;
  refreshContext: () => Promise<void>;
  canManageMembers: boolean;
  canWriteAnalytics: boolean;
  isViewer: boolean;
}

const WorkspaceContext = React.createContext<WorkspaceContextValue>({
  workspaces: [],
  activeWorkspace: null,
  activeWorkspaceId: "",
  activeRole: "VIEWER",
  user: null,
  loading: true,
  loadError: null,
  switchWorkspace: () => {},
  createWorkspace: async () => {},
  refreshContext: async () => {},
  canManageMembers: false,
  canWriteAnalytics: false,
  isViewer: true,
});

const ACTIVE_WS_STORAGE_KEY = "lumina_active_workspace_id";
const wsService = new WorkspaceService();

export function WorkspaceProvider({ children }: { children: React.ReactNode }) {
  const [workspaces, setWorkspaces] = React.useState<WorkspaceSummary[]>([]);
  const [activeWorkspaceId, setActiveWorkspaceId] = React.useState<string>("");
  const [user, setUser] = React.useState<AuthUserProfile | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);

  const loadContext = React.useCallback(async () => {
    setLoading(true);
    try {
      const [profileRes, wsList] = await Promise.all([
        analyticsApi.getCurrentProfile().catch(() => null),
        wsService.listWorkspaces().catch(() => [] as WorkspaceSummary[]),
      ]);

      if (profileRes?.success && profileRes.data) {
        setUser(profileRes.data);
        setLoadError(null);
      } else {
        setLoadError(profileRes?.message || "Your profile could not be loaded.");
        return;
      }

      const list = Array.isArray(wsList) ? wsList : [];
      setWorkspaces(list);

      if (list.length > 0) {
        let savedId = "";
        try {
          savedId = localStorage.getItem(ACTIVE_WS_STORAGE_KEY) || "";
        } catch {
          savedId = "";
        }
        const matched = list.find((w) => w.id === savedId) || list[0];
        setActiveWorkspaceId(matched.id);
        try {
          localStorage.setItem(ACTIVE_WS_STORAGE_KEY, matched.id);
        } catch {
          // ignore
        }
      }
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void loadContext();
  }, [loadContext]);

  const switchWorkspace = React.useCallback((workspaceId: string) => {
    setActiveWorkspaceId(workspaceId);
    try {
      localStorage.setItem(ACTIVE_WS_STORAGE_KEY, workspaceId);
    } catch {
      // ignore
    }
  }, []);

  const createWorkspace = React.useCallback(
    async (name: string, description?: string) => {
      const created = await wsService.createWorkspace(name, description);
      await loadContext();
      if (created?.id) {
        switchWorkspace(created.id);
      }
    },
    [loadContext, switchWorkspace]
  );

  const activeWorkspace = React.useMemo(
    () => workspaces.find((w) => w.id === activeWorkspaceId) || workspaces[0] || null,
    [workspaces, activeWorkspaceId]
  );

  const activeRole: WorkspaceRole = (activeWorkspace?.role as WorkspaceRole) || "VIEWER";
  const canManageMembers = activeRole === "OWNER" || activeRole === "ADMIN";
  const canWriteAnalytics = activeRole === "OWNER" || activeRole === "ADMIN" || activeRole === "MEMBER";
  const isViewer = activeRole === "VIEWER";

  return (
    <WorkspaceContext.Provider
      value={{
        workspaces,
        activeWorkspace,
        activeWorkspaceId: activeWorkspace?.id || activeWorkspaceId,
        activeRole,
        user,
        loading,
        loadError,
        switchWorkspace,
        createWorkspace,
        refreshContext: loadContext,
        canManageMembers,
        canWriteAnalytics,
        isViewer,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace() {
  return React.useContext(WorkspaceContext);
}
