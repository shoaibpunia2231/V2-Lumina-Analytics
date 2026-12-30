import {
  WorkspaceSummary,
  WorkspaceDetail,
  WorkspaceMember,
  WorkspaceRole,
  WorkspaceInvitation,
  InvitationCreateResult,
  InvitationPreview,
  AuditLogList,
} from "./workspace-types";
import { getApiBaseUrl } from "@/lib/config/env";

function getCsrfTokenFromCookie(): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(/(?:^|;\s*)lumina_csrf=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : null;
}

export class WorkspaceService {
  private get baseUrl(): string {
    return getApiBaseUrl();
  }

  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      Accept: "application/json",
      ...(options.headers as Record<string, string>),
    };

    // Attach CSRF header for state-changing requests
    if (["POST", "PUT", "PATCH", "DELETE"].includes((options.method || "GET").toUpperCase())) {
      const csrf = getCsrfTokenFromCookie();
      if (csrf) {
        headers["X-CSRF-Token"] = csrf;
      }
    }

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);

    try {
      const res = await fetch(`${this.baseUrl}${endpoint}`, {
        ...options,
        headers,
        credentials: "include",
        signal: controller.signal,
      });
      clearTimeout(timer);

      if (!res.ok) {
        const errorBody = await res.json().catch(() => null);
        const detail = errorBody?.detail || `HTTP ${res.status} error`;
        throw new Error(detail);
      }

      return res.json() as Promise<T>;
    } catch (err) {
      clearTimeout(timer);
      throw err;
    }
  }

  // Workspaces
  async listWorkspaces(): Promise<WorkspaceSummary[]> {
    return this.request<WorkspaceSummary[]>("/api/v1/workspaces");
  }

  async getWorkspace(workspaceId: string): Promise<WorkspaceDetail> {
    return this.request<WorkspaceDetail>(`/api/v1/workspaces/${workspaceId}`);
  }

  async createWorkspace(name: string, description?: string): Promise<WorkspaceDetail> {
    return this.request<WorkspaceDetail>("/api/v1/workspaces", {
      method: "POST",
      body: JSON.stringify({ name, description }),
    });
  }

  async updateWorkspace(workspaceId: string, data: { name?: string; description?: string }): Promise<WorkspaceDetail> {
    return this.request<WorkspaceDetail>(`/api/v1/workspaces/${workspaceId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  }

  async deleteWorkspace(workspaceId: string): Promise<{ message: string }> {
    return this.request<{ message: string }>(`/api/v1/workspaces/${workspaceId}`, {
      method: "DELETE",
    });
  }

  async transferOwnership(workspaceId: string, targetUserId: string): Promise<{ message: string }> {
    return this.request<{ message: string }>(`/api/v1/workspaces/${workspaceId}/transfer-ownership`, {
      method: "POST",
      body: JSON.stringify({ target_user_id: targetUserId }),
    });
  }

  // Members
  async listMembers(workspaceId: string): Promise<WorkspaceMember[]> {
    return this.request<WorkspaceMember[]>(`/api/v1/workspaces/${workspaceId}/members`);
  }

  async updateMemberRole(workspaceId: string, userId: string, role: WorkspaceRole): Promise<WorkspaceMember> {
    return this.request<WorkspaceMember>(`/api/v1/workspaces/${workspaceId}/members/${userId}`, {
      method: "PATCH",
      body: JSON.stringify({ role }),
    });
  }

  async removeMember(workspaceId: string, userId: string): Promise<{ message: string }> {
    return this.request<{ message: string }>(`/api/v1/workspaces/${workspaceId}/members/${userId}`, {
      method: "DELETE",
    });
  }

  // Invitations
  async listInvitations(workspaceId: string): Promise<WorkspaceInvitation[]> {
    return this.request<WorkspaceInvitation[]>(`/api/v1/workspaces/${workspaceId}/invitations`);
  }

  async createInvitation(workspaceId: string, email: string, role: WorkspaceRole): Promise<InvitationCreateResult> {
    return this.request<InvitationCreateResult>(`/api/v1/workspaces/${workspaceId}/invitations`, {
      method: "POST",
      body: JSON.stringify({ email, role }),
    });
  }

  async revokeInvitation(workspaceId: string, invitationId: string): Promise<{ message: string }> {
    return this.request<{ message: string }>(`/api/v1/workspaces/${workspaceId}/invitations/${invitationId}`, {
      method: "DELETE",
    });
  }

  async previewInvitation(token: string): Promise<InvitationPreview> {
    return this.request<InvitationPreview>(`/api/v1/invitations/${token}`);
  }

  async acceptInvitation(token: string): Promise<{ message: string; workspace_id: string; role: string }> {
    return this.request<{ message: string; workspace_id: string; role: string }>(`/api/v1/invitations/${token}/accept`, {
      method: "POST",
    });
  }

  // Audit Logs
  async getAuditLogs(
    workspaceId: string,
    params: { page?: number; page_size?: number; action?: string } = {}
  ): Promise<AuditLogList> {
    const searchParams = new URLSearchParams();
    if (params.page) searchParams.set("page", params.page.toString());
    if (params.page_size) searchParams.set("page_size", params.page_size.toString());
    if (params.action) searchParams.set("action", params.action);

    const query = searchParams.toString() ? `?${searchParams.toString()}` : "";
    return this.request<AuditLogList>(`/api/v1/workspaces/${workspaceId}/audit-logs${query}`);
  }
}

export const workspaceService = new WorkspaceService();
