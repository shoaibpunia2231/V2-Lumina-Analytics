export type WorkspaceRole = "OWNER" | "ADMIN" | "MEMBER" | "VIEWER";
export type WorkspaceStatus = "active" | "archived";
export type InvitationStatus = "pending" | "accepted" | "revoked" | "expired";

export interface WorkspaceSummary {
  id: string;
  name: string;
  slug: string;
  description?: string | null;
  status: WorkspaceStatus;
  owner_id: string;
  role: WorkspaceRole;
  created_at: string;
}

export interface WorkspaceDetail {
  id: string;
  name: string;
  slug: string;
  description?: string | null;
  status: WorkspaceStatus;
  owner_id: string;
  current_user_role: WorkspaceRole;
  created_at: string;
  updated_at: string;
  member_count?: number;
}

export interface WorkspaceMember {
  id: string;
  user_id: string;
  workspace_id: string;
  email: string;
  full_name: string;
  role: WorkspaceRole;
  status: "active" | "suspended";
  joined_at: string;
}

export interface WorkspaceInvitation {
  id: string;
  workspace_id: string;
  inviter_id: string;
  email: string;
  role: WorkspaceRole;
  status: InvitationStatus;
  expires_at: string;
  created_at: string;
}

export interface InvitationCreateResult {
  invitation: WorkspaceInvitation;
  dev_invitation_token?: string | null;
  dev_invitation_link?: string | null;
  dev_notice?: string | null;
}

export interface InvitationPreview {
  workspace_id: string;
  workspace_name: string;
  workspace_slug: string;
  inviter_name: string;
  invited_email: string;
  role: WorkspaceRole;
  status: InvitationStatus;
  expires_at: string;
  is_expired: boolean;
}

export interface AuditEvent {
  id: string;
  workspace_id?: string | null;
  actor_id?: string | null;
  actor_email?: string | null;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  correlation_id?: string | null;
  ip_address?: string | null;
  event_metadata?: Record<string, unknown> | null;
  created_at: string;
}

export interface AuditLogList {
  items: AuditEvent[];
  total: number;
  page: number;
  page_size: number;
}
