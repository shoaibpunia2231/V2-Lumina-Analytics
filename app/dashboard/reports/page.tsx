"use client";

import * as React from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/dashboard/page-header";
import { LoadingState } from "@/components/dashboard/loading-state";
import { EmptyState } from "@/components/dashboard/empty-state";
import { ErrorState } from "@/components/dashboard/error-state";
import { Checkbox } from "@/components/ui/checkbox";
import { analyticsApi, type ReportItem } from "@/lib/api/analytics-client";
import { useWorkspace } from "@/lib/workspace/workspace-context";
import {
  FileText,
  Download,
  Plus,
  Eye,
  Trash2,
  RefreshCw,
  Search,
} from "lucide-react";

const MAX_SELECTED = 50;

const isRunning = (report: ReportItem) => report.status === "queued" || report.status === "running";

function typeLabel(report: ReportItem): string {
  const types = report.configuration?.report_types?.length ? report.configuration.report_types : [report.report_type];
  return types.map((type) => (type || "").replace(/_/g, " ")).join(", ");
}

export default function ReportsPage() {
  return (
    <React.Suspense fallback={<LoadingState message="Loading workspace reports..." rows={4} />}>
      <ReportList />
    </React.Suspense>
  );
}

function ReportList() {
  const { activeWorkspaceId, canWriteAnalytics, canManageMembers } = useWorkspace();
  const [reports, setReports] = React.useState<ReportItem[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [searchTerm, setSearchTerm] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState("all");
  const [generatingId, setGeneratingId] = React.useState<string | null>(null);

  // The wizard links here with the reports it has just started.
  const searchParams = useSearchParams();
  const [selectedIds, setSelectedIds] = React.useState<string[]>(
    () => (searchParams.get("selected") ?? "").split(",").filter(Boolean).slice(0, MAX_SELECTED)
  );
  const [downloading, setDownloading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const loadReports = React.useCallback(async (quiet = false) => {
    if (!activeWorkspaceId) {
      setLoading(false);
      return;
    }
    if (!quiet) setLoading(true);
    try {
      const res = await analyticsApi.getReports(activeWorkspaceId, { page_size: 100 });
      if (res.success) setReports(res.data?.items || []);
      if (!quiet) setError(res.success ? null : res.message || "The reports could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspaceId]);

  const anyRunning = reports.some(isRunning);
  React.useEffect(() => {
    if (!anyRunning) return;
    const timer = setInterval(() => void loadReports(true), 2500);
    return () => clearInterval(timer);
  }, [anyRunning, loadReports]);

  React.useEffect(() => {
    void loadReports();
  }, [loadReports]);

  const handleGenerate = async (reportId: string) => {
    if (!activeWorkspaceId) return;
    setGeneratingId(reportId);
    try {
      const res = await analyticsApi.generateReport(activeWorkspaceId, reportId);
      setError(res.success ? null : res.message || "The report could not be generated.");
      await loadReports(true);
    } finally {
      setGeneratingId(null);
    }
  };

  const handleDelete = async (reportId: string) => {
    if (!activeWorkspaceId || !confirm("Delete this report?")) return;
    const res = await analyticsApi.deleteReport(activeWorkspaceId, reportId);
    setSelectedIds((prev) => prev.filter((id) => id !== reportId));
    await loadReports(true);
    if (!res.success) setError(res.message || "The report could not be deleted.");
  };

  const handleDownload = async (report: ReportItem) => {
    if (!activeWorkspaceId) return;
    const url = analyticsApi.getReportDownloadUrl(activeWorkspaceId, report.id);
    const safeTitle = (report.title || "report").replace(/[^a-zA-Z0-9_-]+/g, "_");
    const ext = (report.output_format || "pdf").toLowerCase();
    const res = await analyticsApi.downloadFile(url, `${safeTitle}-v${report.current_version || 1}.${ext}`);
    setError(res.success ? null : res.message || "The report could not be downloaded.");
  };

  const selected = reports.filter((r) => selectedIds.includes(r.id));
  const ready = selected.filter((r) => r.status === "completed");
  const waiting = selected.filter(isRunning);
  const notReady = selected.length - ready.length - waiting.length;

  const handleDownloadSelected = async () => {
    if (!activeWorkspaceId || ready.length === 0 || downloading) return;
    setDownloading(true);
    try {
      if (ready.length === 1) {
        await handleDownload(ready[0]);
      } else {
        const url = analyticsApi.getReportsArchiveUrl(activeWorkspaceId, ready.map((r) => r.id));
        const res = await analyticsApi.downloadFile(url, "lumina-reports.zip");
        setError(res.success ? null : res.message || "The reports could not be downloaded.");
      }
    } finally {
      setDownloading(false);
    }
  };

  const toggleSelected = (reportId: string) =>
    setSelectedIds((prev) => (prev.includes(reportId) ? prev.filter((id) => id !== reportId) : [...prev, reportId].slice(0, MAX_SELECTED)));

  const filtered = reports.filter((r) => {
    const matchesSearch = r.title.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesStatus = statusFilter === "all" || r.status === statusFilter;
    return matchesSearch && matchesStatus;
  });
  const selectable = filtered.filter((r) => r.status === "completed").slice(0, MAX_SELECTED);
  const allSelected = selectable.length > 0 && selectable.every((r) => selectedIds.includes(r.id));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reports"
        description="Create, configure, generate, schedule, and export analytical reports."
        breadcrumbs={[{ label: "Reports" }]}
        actions={
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void loadReports()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white px-3 py-2 text-xs font-medium text-[#344054] hover:bg-[#F7F8FC] dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </button>
            {canWriteAnalytics && (
              <Link
                href="/dashboard/reports/new"
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-3.5 py-2 text-xs font-medium text-white"
              >
                <Plus className="h-3.5 w-3.5" />
                New Report
              </Link>
            )}
          </div>
        }
      />

      {error && <ErrorState title="Something went wrong" message={error} />}

      {loading ? (
        <LoadingState message="Loading workspace reports..." rows={4} />
      ) : reports.length === 0 ? (
        <EmptyState
          icon={<FileText className="h-5 w-5" />}
          title="No reports yet"
          description="Create your first analytical report combining dataset metrics, charts, and AI insights."
          actionLabel={canWriteAnalytics ? "Create Report" : undefined}
          actionHref="/dashboard/reports/new"
        />
      ) : (
        <>
          <div className="flex flex-col sm:flex-row gap-3 rounded-xl border border-[#E7EAF0] bg-white p-3 dark:border-[#1F2937] dark:bg-[#111827]">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[#98A2B3]" />
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search reports..."
                className="w-full rounded-lg border border-[#D0D5DD] bg-[#F7F8FC] pl-8 pr-3 py-1.5 text-xs text-[#111827] placeholder:text-[#98A2B3] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              />
            </div>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3 py-1.5 text-xs text-[#111827] dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
            >
              <option value="all">All Statuses</option>
              <option value="completed">Completed</option>
              <option value="draft">Draft</option>
              <option value="queued">Queued</option>
              <option value="running">Generating</option>
              <option value="failed">Failed</option>
            </select>
          </div>

          {selected.length > 0 && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#4F46E5]/30 bg-[#4F46E5]/[0.05] px-4 py-3 text-xs" aria-live="polite">
              <p className="text-[#344054] dark:text-[#D1D5DB]">
                <strong>{selected.length} selected</strong>
                {waiting.length > 0 && ` · ${waiting.length} still being generated`}
                {notReady > 0 && ` · ${notReady} without a file`}
              </p>
              <div className="flex items-center gap-2">
                <button type="button" onClick={() => setSelectedIds([])} className="rounded-lg px-3 py-2 font-medium text-[#667085] hover:text-[#111827] dark:text-[#9CA3AF] dark:hover:text-white">
                  Clear
                </button>
                <button
                  type="button"
                  onClick={handleDownloadSelected}
                  disabled={downloading || waiting.length > 0 || ready.length === 0}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F46E5] px-3.5 py-2 font-medium text-white hover:bg-[#4338CA] disabled:opacity-50"
                >
                  {downloading || waiting.length > 0 ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
                  {downloading ? "Preparing..." : waiting.length > 0 ? "Generating..." : ready.length > 1 ? `Download ${ready.length} reports (ZIP)` : "Download report"}
                </button>
              </div>
            </div>
          )}

          <div className="rounded-xl border border-[#E7EAF0] bg-white overflow-x-auto dark:border-[#1F2937] dark:bg-[#111827]">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085] font-medium dark:bg-[#0B0F19] dark:border-[#1F2937]">
                <tr>
                  <th className="w-10 px-4 py-3">
                    <Checkbox
                      aria-label="Select all finished reports"
                      checked={allSelected}
                      disabled={selectable.length === 0}
                      onCheckedChange={(on) => setSelectedIds(on ? selectable.map((r) => r.id) : [])}
                    />
                  </th>
                  <th className="px-4 py-3">Report Title</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Format</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Created</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E7EAF0] dark:divide-[#1F2937]">
                {filtered.map((rep) => (
                  <tr key={rep.id} className="hover:bg-[#F7F8FC] dark:hover:bg-[#1A2234]">
                    <td className="px-4 py-3">
                      <Checkbox
                        aria-label={`Select ${rep.title}`}
                        checked={selectedIds.includes(rep.id)}
                        disabled={rep.status !== "completed" && !selectedIds.includes(rep.id)}
                        onCheckedChange={() => toggleSelected(rep.id)}
                      />
                    </td>
                    <td className="px-4 py-3 font-medium text-[#111827] dark:text-white">
                      <Link href={`/dashboard/reports/${rep.id}`} className="hover:text-[#4F46E5]">
                        {rep.title}
                      </Link>
                    </td>
                    <td className="px-4 py-3 capitalize text-[#667085]">
                      {typeLabel(rep)}
                    </td>
                    <td className="px-4 py-3 uppercase font-mono text-[#667085]">{rep.output_format}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-medium capitalize ${
                          rep.status === "completed"
                            ? "bg-[#16A34A]/10 text-[#16A34A]"
                            : rep.status === "failed"
                            ? "bg-[#DC2626]/10 text-[#DC2626]"
                            : "bg-[#4F46E5]/10 text-[#4F46E5]"
                        }`}
                      >
                        {rep.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-[#667085]">
                      {new Date(rep.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-2">
                        <Link
                          href={`/dashboard/reports/${rep.id}`}
                          className="text-[#667085] hover:text-[#4F46E5]"
                          title="Preview & Schedules"
                        >
                          <Eye className="h-4 w-4" />
                        </Link>
                        {canWriteAnalytics && (
                          <button
                            type="button"
                            onClick={() => handleGenerate(rep.id)}
                            disabled={generatingId === rep.id}
                            className="text-[#667085] hover:text-[#4F46E5]"
                            title="Generate"
                          >
                            <RefreshCw className={`h-4 w-4 ${generatingId === rep.id ? "animate-spin" : ""}`} />
                          </button>
                        )}
                        {rep.status === "completed" && (
                          <button
                            type="button"
                            onClick={() => handleDownload(rep)}
                            className="text-[#667085] hover:text-[#0EA5A4]"
                            title="Download"
                          >
                            <Download className="h-4 w-4" />
                          </button>
                        )}
                        {canManageMembers && (
                          <button
                            type="button"
                            onClick={() => handleDelete(rep.id)}
                            className="text-[#667085] hover:text-[#DC2626]"
                            title="Delete"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
