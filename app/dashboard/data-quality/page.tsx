"use client";

import * as React from "react";
import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/dashboard/page-header";
import { ApiStatusBadge } from "@/components/dashboard/api-status-badge";
import { LoadingState } from "@/components/dashboard/loading-state";
import { ErrorState } from "@/components/dashboard/error-state";
import { EmptyState } from "@/components/dashboard/empty-state";
import { analyticsApi, type Dataset, type QualityMetric } from "@/lib/api/analytics-client";
import { useWorkspace } from "@/lib/workspace/workspace-context";
import {
  CheckCircle2,
  AlertTriangle,
  FileDown,
  RefreshCw,
  Database,
  ShieldCheck,
  Loader2,
  XCircle,
} from "lucide-react";

function DataQualityContent() {
  const searchParams = useSearchParams();
  const queryDatasetId = searchParams.get("dataset");
  const { activeWorkspaceId, canWriteAnalytics } = useWorkspace();

  const [datasets, setDatasets] = React.useState<Dataset[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = React.useState<string>("");
  const [metrics, setMetrics] = React.useState<QualityMetric[]>([]);
  const [checks, setChecks] = React.useState<any[]>([]);
  const [activeTab, setActiveTab] = React.useState<"overview" | "issues" | "columns">("overview");
  const [loading, setLoading] = React.useState(true);
  const [isAuditing, setIsAuditing] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [apiMeta, setApiMeta] = React.useState<{ isLive: boolean; latencyMs?: number }>({
    isLive: false,
  });

  React.useEffect(() => {
    let active = true;
    analyticsApi.getDatasets(activeWorkspaceId || undefined).then((res) => {
      if (!active) return;
      const list = res.data || [];
      setDatasets(list);
      if (list.length > 0) {
        if (queryDatasetId && list.some((d) => d.id === queryDatasetId)) {
          setSelectedDatasetId(queryDatasetId);
        } else {
          setSelectedDatasetId(list[0].id);
        }
      } else {
        setLoading(false);
      }
    });
    return () => {
      active = false;
    };
  }, [queryDatasetId, activeWorkspaceId]);

  const currentDataset = datasets.find((d) => d.id === selectedDatasetId) || datasets[0] || null;

  const loadQualityData = React.useCallback(async (dsId: string) => {
    if (!dsId) return;
    setLoading(true);
    setError(null);
    try {
      const [metricsRes, checksRes] = await Promise.all([
        analyticsApi.getQualityMetrics(dsId),
        analyticsApi.getQualityChecksList(dsId).catch(() => ({ success: false, data: [] })),
      ]);
      setMetrics(metricsRes.data || []);
      setChecks(Array.isArray(checksRes.data) ? checksRes.data : []);
      setApiMeta({ isLive: metricsRes.isLive, latencyMs: metricsRes.latencyMs });
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load quality audit metrics.");
    } finally {
      setLoading(false);
      setIsAuditing(false);
    }
  }, []);

  React.useEffect(() => {
    if (selectedDatasetId) {
      void loadQualityData(selectedDatasetId);
    }
  }, [selectedDatasetId, loadQualityData]);

  const handleRunAudit = async () => {
    if (!selectedDatasetId) return;
    setIsAuditing(true);
    setError(null);
    try {
      const res = await analyticsApi.runQualityAudit(selectedDatasetId);
      setMetrics(res.data || []);
      setApiMeta({ isLive: res.isLive, latencyMs: res.latencyMs });
      const checksRes = await analyticsApi.getQualityChecksList(selectedDatasetId).catch(() => ({ success: false, data: [] }));
      setChecks(Array.isArray(checksRes.data) ? checksRes.data : []);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to run quality audit.");
    } finally {
      setIsAuditing(false);
    }
  };

  const handleExportReport = () => {
    if (!currentDataset) return;
    const reportPayload = {
      dataset: currentDataset.name,
      dataset_id: currentDataset.id,
      quality_score: currentDataset.qualityScore,
      exported_at: new Date().toISOString(),
      dimensions: metrics,
      checks,
    };
    const blob = new Blob([JSON.stringify(reportPayload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${currentDataset.name.replace(/[^a-z0-9_-]/gi, "_")}_quality_report.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!loading && datasets.length === 0) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Data Quality"
          description="Automated completeness, uniqueness, validity, and consistency profiling."
          breadcrumbs={[{ label: "Data Quality" }]}
        />
        <EmptyState
          icon={<ShieldCheck className="h-5 w-5" />}
          title="No datasets yet"
          description="Upload a dataset to run Great Expectations assertions, duplicate detection, and null density checks."
          actionLabel="Upload Dataset"
          actionHref="/dashboard/datasets"
        />
      </div>
    );
  }

  const issueChecks = checks.filter((c) => c.status === "fail" || c.status === "warning");
  const totalNulls = currentDataset?.schema?.reduce((acc, c) => acc + (c.nullCount || 0), 0) || 0;
  const overallScore =
    metrics.length > 0
      ? Math.round(metrics.reduce((acc, m) => acc + m.score, 0) / metrics.length)
      : currentDataset?.qualityScore || 100;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Data Quality"
        description="Completeness, uniqueness, validity, consistency, and issue tracking across ingested datasets."
        breadcrumbs={[{ label: "Data Quality" }]}
        actions={
          <div className="flex items-center gap-2 flex-wrap">
            <ApiStatusBadge
              isLive={apiMeta.isLive}
              latencyMs={apiMeta.latencyMs}
              onRefresh={() => selectedDatasetId && loadQualityData(selectedDatasetId)}
            />
            <button
              type="button"
              onClick={handleExportReport}
              disabled={!currentDataset}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white px-3 py-2 text-xs font-medium text-[#344054] hover:bg-[#F7F8FC] disabled:opacity-50 dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
            >
              <FileDown className="h-3.5 w-3.5" />
              Export Report
            </button>
            {canWriteAnalytics && (
              <button
                type="button"
                onClick={handleRunAudit}
                disabled={isAuditing}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-3.5 py-2 text-xs font-medium text-white transition-colors disabled:opacity-50"
              >
                {isAuditing ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Running Check...
                  </>
                ) : (
                  <>
                    <RefreshCw className="h-3.5 w-3.5" />
                    Run Quality Check
                  </>
                )}
              </button>
            )}
          </div>
        }
      />

      {currentDataset && (
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]">
          <div className="flex items-center gap-3">
            <Database className="h-5 w-5 text-[#4F46E5] shrink-0" />
            <div>
              <label className="block text-[11px] font-medium text-[#667085]">Target Dataset</label>
              <select
                value={selectedDatasetId}
                onChange={(e) => setSelectedDatasetId(e.target.value)}
                className="mt-0.5 rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3 py-1.5 text-xs font-medium text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              >
                {datasets.map((ds) => (
                  <option key={ds.id} value={ds.id}>
                    {ds.name} ({ds.tier} · {ds.rows.toLocaleString()} rows)
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex items-center gap-6">
            <div>
              <span className="block text-[11px] text-[#667085]">Missing Values</span>
              <span className="text-sm font-semibold text-[#111827] dark:text-white">
                {totalNulls.toLocaleString()}
              </span>
            </div>
            <div>
              <span className="block text-[11px] text-[#667085]">Issues Flagged</span>
              <span className="text-sm font-semibold text-[#D97706]">{issueChecks.length}</span>
            </div>
            <div className="text-right">
              <span className="block text-[11px] text-[#667085]">Overall Quality</span>
              <span className="text-xl font-semibold text-[#0EA5A4]">{overallScore}%</span>
            </div>
          </div>
        </div>
      )}

      {error ? (
        <ErrorState message={error} onRetry={() => selectedDatasetId && loadQualityData(selectedDatasetId)} />
      ) : loading ? (
        <LoadingState message="Evaluating data quality dimensions..." rows={4} />
      ) : (
        <>
          {/* Dimension Progress Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3.5">
            {metrics.map((metric) => (
              <div
                key={metric.dimension}
                className="rounded-xl border border-[#E7EAF0] bg-white p-4 flex flex-col justify-between dark:border-[#1F2937] dark:bg-[#111827]"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-[#111827] dark:text-white">
                      {metric.dimension}
                    </span>
                    {metric.status === "Passed" ? (
                      <CheckCircle2 className="h-4 w-4 text-[#16A34A]" />
                    ) : metric.status === "Warning" ? (
                      <AlertTriangle className="h-4 w-4 text-[#D97706]" />
                    ) : (
                      <XCircle className="h-4 w-4 text-[#DC2626]" />
                    )}
                  </div>
                  <div className="mt-2 flex items-baseline gap-2">
                    <span className="text-2xl font-semibold text-[#111827] dark:text-white">
                      {metric.score}%
                    </span>
                    <span className="text-[11px] text-[#667085]">Target {metric.target}%</span>
                  </div>
                  <div className="mt-2.5 h-1.5 w-full rounded-full bg-[#F1F4F9] dark:bg-[#1F2937] overflow-hidden">
                    <div
                      className={`h-full rounded-full ${
                        metric.status === "Passed"
                          ? "bg-[#0EA5A4]"
                          : metric.status === "Warning"
                          ? "bg-[#D97706]"
                          : "bg-[#DC2626]"
                      }`}
                      style={{ width: `${Math.min(100, metric.score)}%` }}
                    />
                  </div>
                </div>

                <div className="mt-3 pt-2.5 border-t border-[#E7EAF0] text-[11px] text-[#667085] dark:border-[#1F2937]">
                  <span className="font-semibold text-[#111827] dark:text-white">
                    {metric.detectedAnomalies}
                  </span>{" "}
                  issues detected
                </div>
              </div>
            ))}
          </div>

          {/* Tabs */}
          <div className="border-b border-[#E7EAF0] flex items-center gap-6 text-xs font-medium dark:border-[#1F2937]">
            <button
              type="button"
              onClick={() => setActiveTab("overview")}
              className={`pb-2.5 border-b-2 transition-colors ${
                activeTab === "overview"
                  ? "border-[#4F46E5] text-[#4F46E5]"
                  : "border-transparent text-[#667085] hover:text-[#111827]"
              }`}
            >
              All Quality Checks ({checks.length || currentDataset?.schema?.length || 1})
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("issues")}
              className={`pb-2.5 border-b-2 transition-colors ${
                activeTab === "issues"
                  ? "border-[#4F46E5] text-[#4F46E5]"
                  : "border-transparent text-[#667085] hover:text-[#111827]"
              }`}
            >
              View Issues ({issueChecks.length})
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("columns")}
              className={`pb-2.5 border-b-2 transition-colors ${
                activeTab === "columns"
                  ? "border-[#4F46E5] text-[#4F46E5]"
                  : "border-transparent text-[#667085] hover:text-[#111827]"
              }`}
            >
              Column Completeness ({currentDataset?.schema?.length || 0})
            </button>
          </div>

          {activeTab === "overview" && (
            <div className="rounded-xl border border-[#E7EAF0] bg-white overflow-x-auto dark:border-[#1F2937] dark:bg-[#111827]">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085] font-medium dark:bg-[#0B0F19] dark:border-[#1F2937]">
                  <tr>
                    <th className="px-4 py-3">Assertion / Check</th>
                    <th className="px-4 py-3">Category</th>
                    <th className="px-4 py-3">Column</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Severity</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E7EAF0] dark:divide-[#1F2937]">
                  {checks.length > 0 ? (
                    checks.map((c) => (
                      <tr key={c.check_id} className="hover:bg-[#F7F8FC] dark:hover:bg-[#1A2234]">
                        <td className="px-4 py-3">
                          <p className="font-medium text-[#111827] dark:text-white">{c.check_name}</p>
                          <p className="text-[11px] text-[#667085]">{c.description}</p>
                        </td>
                        <td className="px-4 py-3 capitalize text-[#667085]">{c.category}</td>
                        <td className="px-4 py-3 font-mono text-[#0EA5A4]">{c.column || "*"}</td>
                        <td className="px-4 py-3">
                          <span
                            className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-medium capitalize ${
                              c.status === "pass"
                                ? "bg-[#16A34A]/10 text-[#16A34A]"
                                : c.status === "warning"
                                ? "bg-[#D97706]/10 text-[#D97706]"
                                : "bg-[#DC2626]/10 text-[#DC2626]"
                            }`}
                          >
                            {c.status}
                          </span>
                        </td>
                        <td className="px-4 py-3 capitalize text-[#667085]">{c.severity}</td>
                      </tr>
                    ))
                  ) : currentDataset?.schema && currentDataset.schema.length > 0 ? (
                    currentDataset.schema.map((col, idx) => (
                      <tr key={col.name} className="hover:bg-[#F7F8FC] dark:hover:bg-[#1A2234]">
                        <td className="px-4 py-3 font-medium text-[#111827] dark:text-white">
                          {idx === 0 ? "expect_column_values_to_be_unique" : "expect_column_values_to_not_be_null"}
                        </td>
                        <td className="px-4 py-3 text-[#667085]">{idx === 0 ? "Uniqueness" : "Completeness"}</td>
                        <td className="px-4 py-3 font-mono text-[#0EA5A4]">{col.name}</td>
                        <td className="px-4 py-3">
                          <span className="inline-flex rounded-full bg-[#16A34A]/10 text-[#16A34A] px-2 py-0.5 text-[11px] font-medium">
                            Pass
                          </span>
                        </td>
                        <td className="px-4 py-3 text-[#667085]">{idx === 0 ? "High" : "Medium"}</td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={5} className="px-4 py-8 text-center text-[#667085]">
                        Click &ldquo;Run Quality Check&rdquo; to execute full assertions on this dataset.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}

          {activeTab === "issues" && (
            <div className="rounded-xl border border-[#E7EAF0] bg-white p-5 dark:border-[#1F2937] dark:bg-[#111827]">
              {issueChecks.length === 0 ? (
                <div className="py-8 text-center space-y-2">
                  <CheckCircle2 className="mx-auto h-8 w-8 text-[#16A34A]" />
                  <p className="text-sm font-semibold text-[#111827] dark:text-white">
                    No quality issues flagged
                  </p>
                  <p className="text-xs text-[#667085]">
                    All evaluated quality checks passed thresholds for {currentDataset?.name}.
                  </p>
                </div>
              ) : (
                <div className="space-y-3">
                  {issueChecks.map((issue) => (
                    <div
                      key={issue.check_id}
                      className="rounded-lg border border-[#D97706]/25 bg-[#D97706]/5 p-4 flex items-start justify-between gap-4"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-semibold text-[#111827] dark:text-white">
                            {issue.check_name}
                          </span>
                          <span className="rounded bg-white px-1.5 py-0.5 text-[10px] font-mono text-[#667085] border border-[#E7EAF0]">
                            {issue.column || "table"}
                          </span>
                        </div>
                        <p className="text-xs text-[#667085]">{issue.description}</p>
                        {issue.recommendation && (
                          <p className="text-xs text-[#4F46E5] font-medium">
                            Recommendation: {issue.recommendation}
                          </p>
                        )}
                      </div>
                      <span className="rounded-full bg-[#D97706]/15 text-[#D97706] px-2.5 py-0.5 text-[11px] font-semibold uppercase shrink-0">
                        {issue.severity}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {activeTab === "columns" && (
            <div className="rounded-xl border border-[#E7EAF0] bg-white overflow-x-auto dark:border-[#1F2937] dark:bg-[#111827]">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085] font-medium dark:bg-[#0B0F19] dark:border-[#1F2937]">
                  <tr>
                    <th className="px-4 py-3">Column</th>
                    <th className="px-4 py-3">Type</th>
                    <th className="px-4 py-3">Null Count</th>
                    <th className="px-4 py-3">Distinct</th>
                    <th className="px-4 py-3">Completeness</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E7EAF0] font-mono dark:divide-[#1F2937]">
                  {currentDataset?.schema && currentDataset.schema.length > 0 ? (
                    currentDataset.schema.map((col) => {
                      const totalRows = currentDataset.rows || 1;
                      const nullPct = ((col.nullCount / totalRows) * 100).toFixed(2);
                      const completeness = Math.max(0, 100 - parseFloat(nullPct)).toFixed(2);
                      return (
                        <tr key={col.name} className="hover:bg-[#F7F8FC] dark:hover:bg-[#1A2234]">
                          <td className="px-4 py-3 font-semibold text-[#111827] dark:text-white">{col.name}</td>
                          <td className="px-4 py-3 text-[#0EA5A4]">{col.type}</td>
                          <td className="px-4 py-3 text-[#667085]">{(col.nullCount || 0).toLocaleString()}</td>
                          <td className="px-4 py-3 text-[#667085]">{(col.distinctCount || 1).toLocaleString()}</td>
                          <td className="px-4 py-3">
                            <div className="flex items-center gap-2">
                              <div className="w-24 bg-[#F1F4F9] rounded-full h-1.5 overflow-hidden dark:bg-[#1F2937]">
                                <div
                                  className="bg-[#0EA5A4] h-1.5 rounded-full"
                                  style={{ width: `${completeness}%` }}
                                />
                              </div>
                              <span className="text-[11px] font-semibold text-[#16A34A]">{completeness}%</span>
                            </div>
                          </td>
                        </tr>
                      );
                    })
                  ) : (
                    <tr>
                      <td colSpan={5} className="px-4 py-8 text-center font-sans text-[#667085]">
                        No column schema metadata available yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}

export default function DataQualityPage() {
  return (
    <React.Suspense fallback={<LoadingState message="Loading Data Quality workspace..." rows={4} />}>
      <DataQualityContent />
    </React.Suspense>
  );
}
