"use client";

import * as React from "react";
import { PageHeader } from "@/components/dashboard/page-header";
import { ApiStatusBadge } from "@/components/dashboard/api-status-badge";
import { LoadingState } from "@/components/dashboard/loading-state";
import { ErrorState } from "@/components/dashboard/error-state";
import { EmptyState } from "@/components/dashboard/empty-state";
import { analyticsApi } from "@/lib/api/analytics-client";
import type { BackgroundJob } from "@/lib/api/types";
import { useWorkspace } from "@/lib/workspace/workspace-context";
import { Activity, Terminal, X } from "lucide-react";

export default function JobsPage() {
  const { activeWorkspaceId } = useWorkspace();
  const [jobs, setJobs] = React.useState<BackgroundJob[]>([]);
  const [selectedJob, setSelectedJob] = React.useState<BackgroundJob | null>(null);
  const [statusFilter, setStatusFilter] = React.useState<string>("All");
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [apiMeta, setApiMeta] = React.useState<{ isLive: boolean; latencyMs?: number }>({
    isLive: false,
  });

  const loadJobs = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await analyticsApi.getJobs(activeWorkspaceId || undefined);
      setJobs(res.data || []);
      if (!res.success) setError(res.message || "The jobs could not be loaded.");
      setApiMeta({ isLive: res.isLive, latencyMs: res.latencyMs });
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load background jobs.");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspaceId]);

  React.useEffect(() => {
    void loadJobs();
  }, [loadJobs]);

  const filteredJobs = jobs.filter(
    (j) => statusFilter === "All" || j.status.toLowerCase() === statusFilter.toLowerCase()
  );

  const getStatusDot = (status: string) => {
    const s = status.toLowerCase();
    if (s === "success" || s === "completed") return "bg-[#16A34A]";
    if (s === "running") return "bg-[#4F46E5] animate-pulse";
    if (s === "failed") return "bg-[#DC2626]";
    return "bg-[#D97706]";
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Jobs"
        description="Monitor asynchronous ETL pipelines, ML training runs, and report exports."
        breadcrumbs={[{ label: "Jobs" }]}
        actions={
          <ApiStatusBadge isLive={apiMeta.isLive} latencyMs={apiMeta.latencyMs} onRefresh={loadJobs} />
        }
      />

      {error ? (
        <ErrorState message={error} onRetry={loadJobs} />
      ) : loading ? (
        <LoadingState message="Loading execution jobs..." rows={5} />
      ) : jobs.length === 0 ? (
        <EmptyState
          icon={<Activity className="h-5 w-5" />}
          title="No jobs yet"
          description="Background jobs appear here when you run ETL pipelines, AutoML training, or report generation."
          actionLabel="Open Datasets"
          actionHref="/dashboard/datasets"
        />
      ) : (
        <>
          <div className="flex items-center gap-1.5 rounded-xl border border-[#E7EAF0] bg-white p-2 dark:border-[#1F2937] dark:bg-[#111827]">
            {["All", "Running", "Success", "Failed", "Queued", "Cancelled"].map((st) => (
              <button
                key={st}
                type="button"
                onClick={() => setStatusFilter(st)}
                className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                  statusFilter === st
                    ? "bg-[#4F46E5] text-white"
                    : "text-[#667085] hover:text-[#111827] hover:bg-[#F7F8FC] dark:text-[#9CA3AF]"
                }`}
              >
                {st}
              </button>
            ))}
          </div>

          <div className="rounded-xl border border-[#E7EAF0] bg-white overflow-x-auto dark:border-[#1F2937] dark:bg-[#111827]">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085] font-medium dark:bg-[#0B0F19] dark:border-[#1F2937]">
                <tr>
                  <th className="px-4 py-3">Job ID</th>
                  <th className="px-4 py-3">Task</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Duration</th>
                  <th className="px-4 py-3">Started</th>
                  <th className="px-4 py-3 text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E7EAF0] dark:divide-[#1F2937]">
                {filteredJobs.map((job) => (
                  <tr key={job.id} className="hover:bg-[#F7F8FC] dark:hover:bg-[#1A2234]">
                    <td className="px-4 py-3 font-mono text-[#667085]">{job.id.slice(0, 12)}</td>
                    <td className="px-4 py-3 font-medium text-[#111827] dark:text-white">{job.name}</td>
                    <td className="px-4 py-3 text-[#667085]">{job.type}</td>
                    <td className="px-4 py-3">
                      <span className="inline-flex items-center gap-1.5 font-medium text-[#111827] dark:text-white">
                        <span className={`h-2 w-2 rounded-full ${getStatusDot(job.status)}`} />
                        {job.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-mono text-[#0EA5A4]">{job.duration || "—"}</td>
                    <td className="px-4 py-3 text-[#667085]">{job.startedAt}</td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => setSelectedJob(job)}
                        className="inline-flex items-center gap-1 text-xs font-medium text-[#4F46E5] hover:underline"
                      >
                        <Terminal className="h-3.5 w-3.5" />
                        Details
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {selectedJob && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#111827]/30 backdrop-blur-[2px]"
          onClick={() => setSelectedJob(null)}
        >
          <div
            className="w-full max-w-lg rounded-xl border border-[#E7EAF0] bg-white p-5 shadow-xl space-y-3 dark:border-[#374151] dark:bg-[#111827]"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between pb-2 border-b border-[#E7EAF0] dark:border-[#1F2937]">
              <h3 className="text-sm font-semibold text-[#111827] dark:text-white">
                {selectedJob.name}
              </h3>
              <button type="button" onClick={() => setSelectedJob(null)} aria-label="Close">
                <X className="h-4 w-4 text-[#667085]" />
              </button>
            </div>
            <pre className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 font-mono text-xs text-[#344054] max-h-72 overflow-y-auto dark:border-[#374151] dark:bg-[#0B0F19] dark:text-[#D1D5DB]">
              {[
                `Job ID: ${selectedJob.id}`,
                `Status: ${selectedJob.status}`,
                `Started: ${selectedJob.startedAt}`,
                selectedJob.duration && `Duration: ${selectedJob.duration}`,
                selectedJob.dataset && `Dataset: ${selectedJob.dataset}`,
                selectedJob.logSummary && `\nError: ${selectedJob.logSummary}`,
              ].filter(Boolean).join("\n")}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}
