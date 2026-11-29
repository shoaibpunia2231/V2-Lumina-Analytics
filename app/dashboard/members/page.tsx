"use client";

import * as React from "react";
import { PageHeader } from "@/components/dashboard/page-header";
import { LoadingState } from "@/components/dashboard/loading-state";
import { ErrorState } from "@/components/dashboard/error-state";
import { EmptyState } from "@/components/dashboard/empty-state";
import { WorkspaceService } from "@/lib/workspace/workspace-service";
import { useWorkspace } from "@/lib/workspace/workspace-context";
import type { WorkspaceMember, WorkspaceInvitation, WorkspaceRole } from "@/lib/workspace/workspace-types";
import { Users, UserPlus, Trash2, Mail, X, Clock } from "lucide-react";

const wsService = new WorkspaceService();

export default function MembersPage() {
  const { activeWorkspaceId, activeRole, canManageMembers } = useWorkspace();
  const [members, setMembers] = React.useState<WorkspaceMember[]>([]);
  const [invitations, setInvitations] = React.useState<WorkspaceInvitation[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [actionMsg, setActionMsg] = React.useState<{ type: "success" | "error"; text: string } | null>(null);

  const [inviteOpen, setInviteOpen] = React.useState(false);
  const [inviteEmail, setInviteEmail] = React.useState("");
  const [inviteRole, setInviteRole] = React.useState<WorkspaceRole>("MEMBER");
  const [inviting, setInviting] = React.useState(false);

  const loadMembers = React.useCallback(async () => {
    if (!activeWorkspaceId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [mList, invList] = await Promise.all([
        wsService.listMembers(activeWorkspaceId),
        canManageMembers ? wsService.listInvitations(activeWorkspaceId).catch(() => []) : Promise.resolve([]),
      ]);
      setMembers(mList || []);
      setInvitations(invList || []);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load workspace members.");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspaceId, canManageMembers]);

  React.useEffect(() => {
    void loadMembers();
  }, [loadMembers]);

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspaceId || !inviteEmail.trim()) return;
    setInviting(true);
    setActionMsg(null);
    try {
      await wsService.createInvitation(activeWorkspaceId, inviteEmail.trim(), inviteRole);
      setInviteEmail("");
      setInviteOpen(false);
      setActionMsg({ type: "success", text: `Invitation sent to ${inviteEmail.trim()}.` });
      await loadMembers();
    } catch (err: unknown) {
      setActionMsg({ type: "error", text: err instanceof Error ? err.message : "Failed to send invitation." });
    } finally {
      setInviting(false);
    }
  };

  const handleRoleChange = async (userId: string, newRole: WorkspaceRole) => {
    if (!activeWorkspaceId) return;
    try {
      await wsService.updateMemberRole(activeWorkspaceId, userId, newRole);
      setActionMsg({ type: "success", text: "Member role updated." });
      await loadMembers();
    } catch (err: unknown) {
      setActionMsg({ type: "error", text: err instanceof Error ? err.message : "Role update failed." });
    }
  };

  const handleRemoveMember = async (member: WorkspaceMember) => {
    if (!activeWorkspaceId || !confirm(`Remove ${member.full_name} from workspace?`)) return;
    try {
      await wsService.removeMember(activeWorkspaceId, member.user_id);
      setActionMsg({ type: "success", text: `Removed ${member.full_name}.` });
      await loadMembers();
    } catch (err: unknown) {
      setActionMsg({ type: "error", text: err instanceof Error ? err.message : "Failed to remove member." });
    }
  };

  const handleRevokeInvite = async (invId: string) => {
    if (!activeWorkspaceId) return;
    try {
      await wsService.revokeInvitation(activeWorkspaceId, invId);
      await loadMembers();
    } catch (err: unknown) {
      setActionMsg({ type: "error", text: err instanceof Error ? err.message : "Failed to revoke invitation." });
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Members"
        description={`Team access, invitations, and workspace RBAC roles (${activeRole} view).`}
        breadcrumbs={[{ label: "Members" }]}
        actions={
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-full border border-[#4F46E5]/25 bg-[#4F46E5]/8 px-2.5 py-1 text-[11px] font-semibold text-[#4F46E5]">
              <Clock className="h-3 w-3" />
              Coming Soon · Future Plan
            </span>
            {canManageMembers && (
              <button
                type="button"
                onClick={() => setInviteOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-3.5 py-2 text-xs font-medium text-white"
              >
                <UserPlus className="h-3.5 w-3.5" />
                Invite Member
              </button>
            )}
          </div>
        }
      />

      <div className="rounded-xl border border-[#4F46E5]/20 bg-[#4F46E5]/5 px-4 py-3 text-xs text-[#344054] flex items-start gap-2.5 dark:bg-[#4F46E5]/10 dark:text-[#D1D5DB]">
        <Clock className="h-4 w-4 text-[#4F46E5] shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold text-[#111827] dark:text-white">Future Plan Feature: </span>
          Multi-seat team collaboration, email invitations, and granular member role controls are scheduled for an upcoming release.
        </div>
      </div>

      {actionMsg && (
        <div
          className={`flex items-center justify-between rounded-lg border px-4 py-2.5 text-xs font-medium ${
            actionMsg.type === "success"
              ? "border-[#16A34A]/25 bg-[#16A34A]/8 text-[#16A34A]"
              : "border-[#DC2626]/25 bg-[#DC2626]/8 text-[#DC2626]"
          }`}
        >
          <span>{actionMsg.text}</span>
          <button type="button" onClick={() => setActionMsg(null)} aria-label="Dismiss">
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {error ? (
        <ErrorState message={error} onRetry={loadMembers} />
      ) : loading ? (
        <LoadingState message="Loading workspace members..." rows={4} />
      ) : members.length === 0 ? (
        <EmptyState
          icon={<Users className="h-5 w-5" />}
          title="No members found"
          description="Invite collaborators to share datasets, ETL pipelines, and reports."
          actionLabel={canManageMembers ? "Invite Member" : undefined}
          onAction={canManageMembers ? () => setInviteOpen(true) : undefined}
        />
      ) : (
        <div className="space-y-6">
          <div className="rounded-xl border border-[#E7EAF0] bg-white overflow-x-auto dark:border-[#1F2937] dark:bg-[#111827]">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085] font-medium dark:bg-[#0B0F19] dark:border-[#1F2937]">
                <tr>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">Email</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Joined</th>
                  {canManageMembers && <th className="px-4 py-3 text-right">Actions</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E7EAF0] dark:divide-[#1F2937]">
                {members.map((m) => (
                  <tr key={m.user_id} className="hover:bg-[#F7F8FC] dark:hover:bg-[#1A2234]">
                    <td className="px-4 py-3 font-medium text-[#111827] dark:text-white">{m.full_name}</td>
                    <td className="px-4 py-3 text-[#667085]">{m.email}</td>
                    <td className="px-4 py-3">
                      {canManageMembers && m.role !== "OWNER" ? (
                        <select
                          value={m.role}
                          onChange={(e) => handleRoleChange(m.user_id, e.target.value as WorkspaceRole)}
                          className="rounded border border-[#E7EAF0] bg-[#F7F8FC] px-2 py-1 text-xs font-medium text-[#111827] dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                        >
                          <option value="ADMIN">ADMIN</option>
                          <option value="MEMBER">MEMBER</option>
                          <option value="VIEWER">VIEWER</option>
                        </select>
                      ) : (
                        <span className="rounded-full bg-[#4F46E5]/10 text-[#4F46E5] px-2.5 py-0.5 text-[11px] font-semibold">
                          {m.role}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-[#667085]">
                      {new Date(m.joined_at).toLocaleDateString()}
                    </td>
                    {canManageMembers && (
                      <td className="px-4 py-3 text-right">
                        {m.role !== "OWNER" && (
                          <button
                            type="button"
                            onClick={() => handleRemoveMember(m)}
                            className="text-[#667085] hover:text-[#DC2626]"
                            title="Remove member"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {canManageMembers && invitations.length > 0 && (
            <div className="rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-3 dark:border-[#1F2937] dark:bg-[#111827]">
              <h3 className="text-sm font-semibold text-[#111827] dark:text-white flex items-center gap-2">
                <Mail className="h-4 w-4 text-[#4F46E5]" />
                Pending Invitations ({invitations.length})
              </h3>
              <div className="divide-y divide-[#E7EAF0] dark:divide-[#1F2937]">
                {invitations.map((inv) => (
                  <div key={inv.id} className="py-2.5 flex items-center justify-between text-xs">
                    <div>
                      <p className="font-medium text-[#111827] dark:text-white">{inv.email}</p>
                      <p className="text-[#667085]">
                        Role: {inv.role} · Status: {inv.status}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleRevokeInvite(inv.id)}
                      className="text-[#DC2626] hover:underline font-medium"
                    >
                      Revoke
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {inviteOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#111827]/30 backdrop-blur-[2px]"
          onClick={() => setInviteOpen(false)}
        >
          <div
            className="w-full max-w-md rounded-xl border border-[#E7EAF0] bg-white p-6 shadow-xl space-y-4 dark:border-[#374151] dark:bg-[#111827]"
            onClick={(e) => e.stopPropagation()}
          >
            <h3 className="text-base font-semibold text-[#111827] dark:text-white">
              Invite Workspace Member
            </h3>
            <form onSubmit={handleInvite} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">
                  Email Address *
                </label>
                <input
                  type="email"
                  required
                  value={inviteEmail}
                  onChange={(e) => setInviteEmail(e.target.value)}
                  placeholder="colleague@company.com"
                  className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-sm text-[#111827] placeholder:text-[#98A2B3] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">
                  Role
                </label>
                <select
                  value={inviteRole}
                  onChange={(e) => setInviteRole(e.target.value as WorkspaceRole)}
                  className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-xs text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                >
                  <option value="ADMIN">ADMIN (Full workspace management)</option>
                  <option value="MEMBER">MEMBER (Create &amp; run analytics)</option>
                  <option value="VIEWER">VIEWER (Read-only access)</option>
                </select>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setInviteOpen(false)}
                  className="rounded-lg border border-[#D0D5DD] bg-white px-3.5 py-2 text-xs font-medium text-[#344054] dark:border-[#374151] dark:bg-[#111827] dark:text-[#D1D5DB]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={inviting}
                  className="rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-4 py-2 text-xs font-medium text-white disabled:opacity-50"
                >
                  {inviting ? "Sending..." : "Send Invitation"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
