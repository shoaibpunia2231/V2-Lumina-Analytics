"use client";

import * as React from "react";
import { PageHeader } from "@/components/dashboard/page-header";
import { LoadingState } from "@/components/dashboard/loading-state";
import { ErrorState } from "@/components/dashboard/error-state";
import { EmptyState } from "@/components/dashboard/empty-state";
import { WorkspaceService } from "@/lib/workspace/workspace-service";
import { useWorkspace } from "@/lib/workspace/workspace-context";
import type { AuditEvent } from "@/lib/workspace/workspace-types";
import { FileCheck, RefreshCw } from "lucide-react";

const wsService = new WorkspaceService();

export default function AuditLogsPage() {
  const { activeWorkspaceId } = useWorkspace();
  const [logs, setLogs] = React.useState<AuditEvent[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [actionFilter, setActionFilter] = React.useState("");

  const loadLogs = React.useCallback(async () => {
    if (!activeWorkspaceId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await wsService.getAuditLogs(activeWorkspaceId, {
        page: 1,
        page_size: 50,
        action: actionFilter || undefined,
      });
      setLogs(res.items || []);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Unable to load audit logs (Admin/Owner role may be required).");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspaceId, actionFilter]);

  React.useEffect(() => {
    void loadLogs();
  }, [loadLogs]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Audit Logs"
        description="Immutable security, dataset, member, and workspace event history."
        breadcrumbs={[{ label: "Audit Logs" }]}
        actions={
          <button
            type="button"
            onClick={loadLogs}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white px-3 py-2 text-xs font-medium text-[#344054] hover:bg-[#F7F8FC] dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        }
      />

      {error ? (
        <ErrorState title="Audit Log Access" message={error} onRetry={loadLogs} />
      ) : loading ? (
        <LoadingState message="Loading audit trail..." rows={5} />
      ) : logs.length === 0 ? (
        <EmptyState
          icon={<FileCheck className="h-5 w-5" />}
          title="No audit events yet"
          description="Security and workspace actions such as logins, uploads, and role changes will appear here."
        />
      ) : (
        <div className="space-y-4">
          <div className="flex items-center gap-3">
            <input
              type="text"
              value={actionFilter}
              onChange={(e) => setActionFilter(e.target.value)}
              placeholder="Filter by action (e.g., dataset, member, auth)..."
              className="w-full max-w-sm rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-xs text-[#111827] placeholder:text-[#98A2B3] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#111827] dark:text-white"
            />
          </div>

          <div className="rounded-xl border border-[#E7EAF0] bg-white overflow-x-auto dark:border-[#1F2937] dark:bg-[#111827]">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085] font-medium dark:bg-[#0B0F19] dark:border-[#1F2937]">
                <tr>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">User</th>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Resource</th>
                  <th className="px-4 py-3">IP Address</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E7EAF0] dark:divide-[#1F2937]">
                {logs.map((log) => (
                  <tr key={log.id} className="hover:bg-[#F7F8FC] dark:hover:bg-[#1A2234]">
                    <td className="px-4 py-3 text-[#667085] whitespace-nowrap">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 font-medium text-[#111827] dark:text-white">
                      {log.actor_email || log.actor_id || "System"}
                    </td>
                    <td className="px-4 py-3 font-mono text-[#4F46E5]">{log.action}</td>
                    <td className="px-4 py-3 font-mono text-[#667085]">
                      {log.resource_type}
                      {log.resource_id ? `:${log.resource_id.slice(0, 8)}` : ""}
                    </td>
                    <td className="px-4 py-3 font-mono text-[#667085]">{log.ip_address || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
