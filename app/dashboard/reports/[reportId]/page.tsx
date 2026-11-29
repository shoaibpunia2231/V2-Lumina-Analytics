"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { PageHeader } from "@/components/dashboard/page-header";
import { LoadingState } from "@/components/dashboard/loading-state";
import {
  FileText,
  Download,
  RefreshCw,
  Trash2,
  Calendar,
  AlertCircle,
  ArrowLeft,
  History,
  Shield,
  Play,
  Plus,
} from "lucide-react";
import {
  analyticsApi,
  type ReportItem,
  type ReportVersionItem,
  type ReportScheduleItem,
  type ReportPreviewData,
} from "@/lib/api/analytics-client";
import { useWorkspace } from "@/lib/workspace/workspace-context";

export default function ReportDetailPage() {
  const params = useParams();
  const router = useRouter();
  const reportId = params?.reportId as string;
  const { activeWorkspaceId } = useWorkspace();

  const [report, setReport] = React.useState<ReportItem | null>(null);
  const [preview, setPreview] = React.useState<ReportPreviewData | null>(null);
  const [versions, setVersions] = React.useState<ReportVersionItem[]>([]);
  const [schedules, setSchedules] = React.useState<ReportScheduleItem[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [activeTab, setActiveTab] = React.useState<"preview" | "lineage" | "versions" | "schedules">("preview");

  const [isGenerating, setIsGenerating] = React.useState(false);
  const [isDownloading, setIsDownloading] = React.useState(false);
  const [downloadError, setDownloadError] = React.useState<string | null>(null);
  const [showScheduleModal, setShowScheduleModal] = React.useState(false);
  const [newScheduleFreq, setNewScheduleFreq] = React.useState("weekly");
  const [newScheduleHour, setNewScheduleHour] = React.useState(9);
  const [newScheduleTz, setNewScheduleTz] = React.useState("UTC");
  const [isCreatingSchedule, setIsCreatingSchedule] = React.useState(false);

  React.useEffect(() => {
    async function loadData() {
      if (!reportId || !activeWorkspaceId) {
        setLoading(false);
        return;
      }
      setLoading(true);
      try {
        const [repRes, prevRes, versRes, schedRes] = await Promise.all([
          analyticsApi.getReport(activeWorkspaceId, reportId),
          analyticsApi.getReportPreview(activeWorkspaceId, reportId),
          analyticsApi.getReportVersions(activeWorkspaceId, reportId),
          analyticsApi.getReportSchedules(activeWorkspaceId, reportId),
        ]);
        if (repRes.data) setReport(repRes.data);
        if (prevRes.data) setPreview(prevRes.data);
        if (versRes.data?.items) setVersions(versRes.data.items);
        if (schedRes.data?.items) setSchedules(schedRes.data.items);
      } finally {
        setLoading(false);
      }
    }
    void loadData();
  }, [reportId, activeWorkspaceId]);

  React.useEffect(() => {
    if (!report || (report.status !== "queued" && report.status !== "running") || !activeWorkspaceId) return;
    const interval = setInterval(async () => {
      const statusRes = await analyticsApi.getReportStatus(activeWorkspaceId, reportId);
      if (statusRes.data) {
        setReport((prev) => (prev ? { ...prev, ...statusRes.data } : prev));
        if (statusRes.data.status === "completed" || statusRes.data.status === "failed") {
          clearInterval(interval);
          const [repRes, prevRes, versRes] = await Promise.all([
            analyticsApi.getReport(activeWorkspaceId, reportId),
            analyticsApi.getReportPreview(activeWorkspaceId, reportId),
            analyticsApi.getReportVersions(activeWorkspaceId, reportId),
          ]);
          if (repRes.data) setReport(repRes.data);
          if (prevRes.data) setPreview(prevRes.data);
          if (versRes.data?.items) setVersions(versRes.data.items);
        }
      }
    }, 2000);
    return () => clearInterval(interval);
  }, [report?.status, activeWorkspaceId, reportId]);

  const handleDownload = async (version?: number) => {
    if (!activeWorkspaceId || !report || isDownloading) return;
    setIsDownloading(true);
    setDownloadError(null);
    try {
      const url =
        version !== undefined
          ? analyticsApi.getReportVersionDownloadUrl(activeWorkspaceId, report.id, version)
          : analyticsApi.getReportDownloadUrl(activeWorkspaceId, report.id);
      const safeTitle = (report.title || "report").replace(/[^a-zA-Z0-9_-]+/g, "_");
      const ext = (report.output_format || "pdf").toLowerCase();
      const verLabel = version ?? report.current_version ?? 1;
      const res = await analyticsApi.downloadFile(url, `${safeTitle}-v${verLabel}.${ext}`);
      if (!res.success) {
        setDownloadError(res.message || "Unable to download report.");
      }
    } finally {
      setIsDownloading(false);
    }
  };

  const handleRegenerate = async () => {
    if (!activeWorkspaceId || !report) return;
    setIsGenerating(true);
    try {
      await analyticsApi.generateReport(activeWorkspaceId, report.id, report.output_format);
      setReport((prev) => (prev ? { ...prev, status: "running", progress_percent: 15 } : prev));
    } finally {
      setIsGenerating(false);
    }
  };

  const handleDelete = async () => {
    if (!activeWorkspaceId || !report || !confirm("Delete this report permanently?")) return;
    await analyticsApi.deleteReport(activeWorkspaceId, report.id);
    router.push("/dashboard/reports");
  };

  const handleCreateSchedule = async () => {
    if (!activeWorkspaceId || !report) return;
    setIsCreatingSchedule(true);
    try {
      const res = await analyticsApi.createReportSchedule(activeWorkspaceId, report.id, {
        frequency: newScheduleFreq,
        schedule_configuration: { hour: newScheduleHour, minute: 0, day_of_week: 1 },
        timezone: newScheduleTz,
        enabled: true,
        output_format: report.output_format,
      });
      if (res.data) {
        setSchedules((prev) => [res.data, ...prev]);
        setShowScheduleModal(false);
      }
    } finally {
      setIsCreatingSchedule(false);
    }
  };

  const handleTriggerSchedule = async (scheduleId: string) => {
    if (!activeWorkspaceId) return;
    await analyticsApi.triggerReportSchedule(activeWorkspaceId, scheduleId);
    setReport((prev) => (prev ? { ...prev, status: "queued", progress_percent: 5 } : prev));
  };

  const handleDeleteSchedule = async (scheduleId: string) => {
    if (!activeWorkspaceId || !confirm("Delete this recurring schedule?")) return;
    await analyticsApi.deleteReportSchedule(activeWorkspaceId, scheduleId);
    setSchedules((prev) => prev.filter((s) => s.id !== scheduleId));
  };

  if (loading && !report) {
    return <LoadingState message="Loading report artifact metadata..." rows={4} />;
  }

  if (!report) {
    return (
      <div className="rounded-xl border border-[#E7EAF0] bg-white p-12 text-center space-y-3 dark:border-[#1F2937] dark:bg-[#111827]">
        <AlertCircle className="w-8 h-8 mx-auto text-[#DC2626]" />
        <p className="text-sm font-semibold text-[#111827] dark:text-white">Report not found</p>
        <Link
          href="/dashboard/reports"
          className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-white bg-[#4F46E5] rounded-lg"
        >
          <ArrowLeft className="w-3.5 h-3.5" /> Back to Reports
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-5xl mx-auto pb-12">
      <PageHeader
        title={report.title}
        description={report.description || "Automated multi-module intelligence report."}
        breadcrumbs={[{ label: "Reports", href: "/dashboard/reports" }, { label: report.title }]}
        actions={
          <div className="flex items-center gap-2">
            {report.status === "completed" && activeWorkspaceId && (
              <button
                type="button"
                onClick={() => void handleDownload()}
                disabled={isDownloading}
                className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-white bg-[#4F46E5] hover:bg-[#4338CA] rounded-lg disabled:opacity-50"
              >
                <Download className="w-3.5 h-3.5" />
                {isDownloading ? "Downloading..." : `Download ${report.output_format.toUpperCase()}`}
              </button>
            )}
            <button
              type="button"
              onClick={handleRegenerate}
              disabled={isGenerating || report.status === "running"}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-[#344054] bg-white border border-[#E7EAF0] rounded-lg hover:bg-[#F7F8FC] disabled:opacity-40 dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${report.status === "running" ? "animate-spin text-[#4F46E5]" : ""}`} />
              Regenerate
            </button>
            <button
              type="button"
              onClick={handleDelete}
              className="p-2 text-[#667085] hover:text-[#DC2626] border border-[#E7EAF0] bg-white rounded-lg dark:bg-[#111827] dark:border-[#374151]"
              title="Delete report"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          </div>
        }
      />

      {downloadError && (
        <div className="flex items-center gap-2 rounded-xl border border-[#DC2626]/25 bg-[#DC2626]/5 px-4 py-3 text-xs text-[#DC2626]">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{downloadError}</span>
        </div>
      )}

      {(report.status === "running" || report.status === "queued") && (
        <div className="rounded-xl border border-[#4F46E5]/30 bg-[#4F46E5]/5 p-4 space-y-2">
          <div className="flex items-center justify-between text-xs font-medium text-[#4F46E5]">
            <span className="flex items-center gap-2">
              <RefreshCw className="w-3.5 h-3.5 animate-spin" />
              Compiling: {report.progress_stage?.replace(/_/g, " ").toUpperCase() || "PROCESSING"}
            </span>
            <span>{report.progress_percent}%</span>
          </div>
          <div className="w-full bg-[#E7EAF0] rounded-full h-1.5 overflow-hidden">
            <div className="bg-[#4F46E5] h-1.5 rounded-full" style={{ width: `${report.progress_percent}%` }} />
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {[
          { label: "Status", val: report.status },
          { label: "Format", val: report.output_format.toUpperCase() },
          { label: "Version", val: `v${report.current_version}` },
          { label: "File Size", val: report.file_size_bytes ? `${(report.file_size_bytes / 1024).toFixed(1)} KB` : "N/A" },
          { label: "Completed", val: report.completed_at ? new Date(report.completed_at).toLocaleTimeString() : "Pending" },
        ].map((item) => (
          <div key={item.label} className="rounded-xl border border-[#E7EAF0] bg-white p-3.5 dark:border-[#1F2937] dark:bg-[#111827]">
            <p className="text-[11px] font-medium text-[#667085]">{item.label}</p>
            <p className="text-xs font-semibold text-[#111827] dark:text-white mt-1 capitalize">{item.val}</p>
          </div>
        ))}
      </div>

      <div className="flex border-b border-[#E7EAF0] text-xs font-medium dark:border-[#1F2937]">
        {[
          { id: "preview", label: "Preview", icon: FileText },
          { id: "lineage", label: "Lineage", icon: Shield },
          { id: "versions", label: `Versions (${versions.length})`, icon: History },
          { id: "schedules", label: `Schedules (${schedules.length})`, icon: Calendar },
        ].map((t) => {
          const Icon = t.icon;
          const active = activeTab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setActiveTab(t.id as any)}
              className={`py-2.5 px-4 border-b-2 flex items-center gap-1.5 ${
                active ? "border-[#4F46E5] text-[#4F46E5]" : "border-transparent text-[#667085] hover:text-[#111827]"
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {t.label}
            </button>
          );
        })}
      </div>

      {activeTab === "preview" && (
        <div className="space-y-4">
          {preview?.sections && preview.sections.length > 0 ? (
            preview.sections.map((sec) => {
              const mp: any = sec.metrics_preview || {};
              const tp: any[] = Array.isArray(sec.table_preview) ? sec.table_preview : [];
              const histograms: any[] = Array.isArray(mp.histograms) ? mp.histograms : [];
              const colComp: any[] = Array.isArray(mp.column_completeness) ? mp.column_completeness : [];
              const corrMatrix = mp.correlation_matrix;
              const findings: any[] = Array.isArray(mp.key_findings) ? mp.key_findings : [];
              const recs: any[] = Array.isArray(mp.recommendations) ? mp.recommendations : [];

              return (
                <div key={sec.section_id} className="rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-4 dark:border-[#1F2937] dark:bg-[#111827]">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-[#111827] dark:text-white">{sec.title}</h3>
                    {sec.chart_available && (
                      <span className="rounded-full bg-[#0EA5A4]/10 px-2.5 py-0.5 text-[10px] font-medium text-[#0EA5A4]">
                        Chart Embedded in PDF
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-[#344054] dark:text-[#D1D5DB] leading-relaxed">{sec.summary}</p>

                  {findings.length > 0 && (
                    <ul className="space-y-1 text-xs text-[#344054] dark:text-[#D1D5DB] list-disc pl-4">
                      {findings.map((f, i) => (
                        <li key={i}>{typeof f === "string" ? f : f?.finding || JSON.stringify(f)}</li>
                      ))}
                    </ul>
                  )}

                  {recs.length > 0 && (
                    <ul className="space-y-1 text-xs text-[#344054] dark:text-[#D1D5DB] list-disc pl-4">
                      {recs.map((r, i) => (
                        <li key={i}>{String(r)}</li>
                      ))}
                    </ul>
                  )}

                  {colComp.length > 0 && (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-1">
                      {colComp.slice(0, 10).map((c) => (
                        <div key={c.column} className="space-y-1 text-[11px]">
                          <div className="flex justify-between">
                            <span className="font-mono font-medium text-[#111827] dark:text-white truncate">{c.column}</span>
                            <span className="font-mono text-[#0EA5A4]">{Number(c.completeness_pct ?? 100).toFixed(1)}%</span>
                          </div>
                          <div className="h-1.5 rounded-full bg-[#F1F4F9] dark:bg-[#1F2937] overflow-hidden">
                            <div
                              className="h-full rounded-full bg-[#0EA5A4]"
                              style={{ width: `${Math.min(100, Number(c.completeness_pct ?? 100))}%` }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  {histograms.length > 0 && (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1">
                      {histograms.slice(0, 4).map((h) => {
                        const counts: number[] = h.counts || [];
                        const maxC = Math.max(1, ...counts);
                        return (
                          <div key={h.column} className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 space-y-2 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                            <div className="flex justify-between text-[11px]">
                              <span className="font-mono font-semibold text-[#111827] dark:text-white">{h.column}</span>
                              <span className="font-mono text-[#667085]">mean: {h.mean} · med: {h.median}</span>
                            </div>
                            <div className="flex items-end gap-1 h-16">
                              {counts.map((cnt, bIdx) => (
                                <div
                                  key={bIdx}
                                  className="flex-1 rounded-t bg-[#0EA5A4]/85"
                                  style={{ height: `${Math.max(4, Math.round((cnt / maxC) * 100))}%` }}
                                  title={`Count: ${cnt}`}
                                />
                              ))}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}

                  {corrMatrix?.columns?.length >= 2 && Array.isArray(corrMatrix.matrix) && (
                    <div className="overflow-x-auto rounded-lg border border-[#E7EAF0] dark:border-[#1F2937]">
                      <table className="w-full text-center text-[11px] font-mono">
                        <thead className="bg-[#F7F8FC] text-[#667085] dark:bg-[#0B0F19]">
                          <tr>
                            <th className="p-1.5 text-left">Feature</th>
                            {corrMatrix.columns.slice(0, 7).map((col: string) => (
                              <th key={col} className="p-1.5">{col}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#E7EAF0] dark:divide-[#1F2937]">
                          {corrMatrix.matrix.slice(0, 7).map((row: any[], ri: number) => (
                            <tr key={ri}>
                              <td className="p-1.5 text-left font-semibold text-[#111827] dark:text-white">
                                {corrMatrix.columns[ri]}
                              </td>
                              {row.slice(0, 7).map((val: any, ci: number) => {
                                const num = Number(val ?? 0);
                                const strong = Math.abs(num) >= 0.5 && ri !== ci;
                                return (
                                  <td
                                    key={ci}
                                    className={`p-1.5 ${
                                      ri === ci
                                        ? "bg-[#F1F4F9] text-[#667085] dark:bg-[#1A2234]"
                                        : strong
                                        ? "bg-[#0EA5A4]/15 text-[#0EA5A4] font-semibold"
                                        : "text-[#344054] dark:text-[#D1D5DB]"
                                    }`}
                                  >
                                    {val == null ? "—" : num.toFixed(2)}
                                  </td>
                                );
                              })}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}

                  {tp.length > 0 && (() => {
                    const keys = Object.keys(tp[0]).slice(0, 7);
                    return (
                      <div className="overflow-x-auto rounded-lg border border-[#E7EAF0] dark:border-[#1F2937]">
                        <table className="w-full text-left text-[11px] font-mono">
                          <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085] dark:bg-[#0B0F19] dark:border-[#1F2937]">
                            <tr>
                              {keys.map((k) => (
                                <th key={k} className="px-2.5 py-1.5 whitespace-nowrap">{k}</th>
                              ))}
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[#E7EAF0] dark:divide-[#1F2937]">
                            {tp.slice(0, 8).map((row, ri) => (
                              <tr key={ri}>
                                {keys.map((k) => (
                                  <td key={k} className="px-2.5 py-1.5 whitespace-nowrap text-[#111827] dark:text-[#D1D5DB]">
                                    {row[k] == null ? "—" : typeof row[k] === "object" ? JSON.stringify(row[k]) : String(row[k])}
                                  </td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    );
                  })()}
                </div>
              );
            })
          ) : (
            <div className="rounded-xl border border-[#E7EAF0] bg-white p-10 text-center text-xs text-[#667085] dark:bg-[#111827] dark:border-[#1F2937]">
              Preview populates after report compilation completes.
            </div>
          )}
        </div>
      )}

      {activeTab === "lineage" && (
        <div className="rounded-xl border border-[#E7EAF0] bg-white p-6 space-y-3 text-xs dark:border-[#1F2937] dark:bg-[#111827]">
          <h3 className="text-sm font-semibold text-[#111827] dark:text-white">Data Lineage</h3>
          <p className="text-[#667085]">Dataset: {report.lineage?.dataset_id || "Workspace"}</p>
          <p className="text-[#667085]">Version: v{report.lineage?.dataset_version || 1}</p>
        </div>
      )}

      {activeTab === "versions" && (
        <div className="rounded-xl border border-[#E7EAF0] bg-white divide-y divide-[#E7EAF0] dark:border-[#1F2937] dark:bg-[#111827]">
          {versions.length === 0 ? (
            <div className="p-8 text-center text-xs text-[#667085]">No versions recorded yet.</div>
          ) : (
            versions.map((ver) => (
              <div key={ver.id} className="p-4 flex items-center justify-between text-xs">
                <div>
                  <p className="font-semibold text-[#111827] dark:text-white">
                    Version {ver.version} ({ver.artifact_format.toUpperCase()})
                  </p>
                  <p className="text-[#667085]">{new Date(ver.created_at).toLocaleString()}</p>
                </div>
                {activeWorkspaceId && (
                  <button
                    type="button"
                    onClick={() => void handleDownload(ver.version)}
                    disabled={isDownloading}
                    className="text-[#4F46E5] font-medium hover:underline disabled:opacity-50"
                  >
                    Download
                  </button>
                )}
              </div>
            ))
          )}
        </div>
      )}

      {activeTab === "schedules" && (
        <div className="rounded-xl border border-[#E7EAF0] bg-white p-6 space-y-4 dark:border-[#1F2937] dark:bg-[#111827]">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#111827] dark:text-white">Automated Schedules</h3>
            <button
              type="button"
              onClick={() => setShowScheduleModal(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F46E5] px-3 py-1.5 text-xs font-medium text-white"
            >
              <Plus className="w-3.5 h-3.5" /> New Schedule
            </button>
          </div>
          {schedules.length === 0 ? (
            <p className="text-xs text-[#667085] py-4 text-center">No recurring schedules configured.</p>
          ) : (
            <div className="divide-y divide-[#E7EAF0]">
              {schedules.map((sch) => (
                <div key={sch.id} className="py-3 flex items-center justify-between text-xs">
                  <div>
                    <p className="font-semibold capitalize text-[#111827] dark:text-white">{sch.frequency}</p>
                    <p className="text-[#667085]">Timezone: {sch.timezone}</p>
                  </div>
                  <div className="flex gap-2">
                    <button type="button" onClick={() => handleTriggerSchedule(sch.id)} title="Run now">
                      <Play className="w-3.5 h-3.5 text-[#16A34A]" />
                    </button>
                    <button type="button" onClick={() => handleDeleteSchedule(sch.id)} title="Delete">
                      <Trash2 className="w-3.5 h-3.5 text-[#DC2626]" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {showScheduleModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#111827]/30 p-4">
          <div className="bg-white border border-[#E7EAF0] rounded-xl max-w-md w-full p-6 space-y-4 shadow-xl dark:bg-[#111827] dark:border-[#374151]">
            <h3 className="text-sm font-semibold text-[#111827] dark:text-white">Create Automated Schedule</h3>
            <div className="space-y-3 text-xs">
              <div>
                <label className="block font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">Frequency</label>
                <select
                  value={newScheduleFreq}
                  onChange={(e) => setNewScheduleFreq(e.target.value)}
                  className="w-full px-3 py-2 bg-white border border-[#D0D5DD] rounded-lg text-[#111827] dark:bg-[#0B0F19] dark:border-[#374151] dark:text-white"
                >
                  <option value="daily">Daily</option>
                  <option value="weekly">Weekly</option>
                  <option value="monthly">Monthly</option>
                </select>
              </div>
              <div>
                <label className="block font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">Hour (0-23 UTC)</label>
                <input
                  type="number"
                  min={0}
                  max={23}
                  value={newScheduleHour}
                  onChange={(e) => setNewScheduleHour(Number(e.target.value))}
                  className="w-full px-3 py-2 bg-white border border-[#D0D5DD] rounded-lg text-[#111827] dark:bg-[#0B0F19] dark:border-[#374151] dark:text-white"
                />
              </div>
              <div>
                <label className="block font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">Timezone</label>
                <input
                  type="text"
                  value={newScheduleTz}
                  onChange={(e) => setNewScheduleTz(e.target.value)}
                  placeholder="e.g., UTC"
                  className="w-full px-3 py-2 bg-white border border-[#D0D5DD] rounded-lg text-[#111827] placeholder:text-[#98A2B3] dark:bg-[#0B0F19] dark:border-[#374151] dark:text-white"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowScheduleModal(false)}
                className="px-3 py-2 text-xs font-medium text-[#344054] border border-[#D0D5DD] rounded-lg"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleCreateSchedule}
                disabled={isCreatingSchedule}
                className="px-4 py-2 text-xs font-medium text-white bg-[#4F46E5] rounded-lg"
              >
                {isCreatingSchedule ? "Saving..." : "Save Schedule"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
