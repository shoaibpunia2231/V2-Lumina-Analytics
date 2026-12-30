"use client";

import * as React from "react";
import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/dashboard/page-header";
import { ApiStatusBadge } from "@/components/dashboard/api-status-badge";
import { LoadingState } from "@/components/dashboard/loading-state";
import { ErrorState } from "@/components/dashboard/error-state";
import { EmptyState } from "@/components/dashboard/empty-state";
import { analyticsApi, type Dataset } from "@/lib/api/analytics-client";
import { useWorkspace } from "@/lib/workspace/workspace-context";
import {
  AlertTriangle,
  Play,
  RotateCw,
  FileDown,
  ChevronDown,
  ChevronUp,
} from "lucide-react";

interface AnomalyRecord {
  id: string;
  record_index: number;
  record_identifier?: string;
  anomaly_label: number;
  anomaly_score: number;
  severity: string;
  feature_contributions: Record<string, number>;
  record_values: Record<string, any>;
}

function AnomaliesContent() {
  const searchParams = useSearchParams();
  const queryDatasetId = searchParams.get("dataset");
  const { activeWorkspaceId, canWriteAnalytics } = useWorkspace();

  const [datasets, setDatasets] = React.useState<Dataset[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = React.useState<string>("");
  const [availableFeatures, setAvailableFeatures] = React.useState<string[]>([]);
  const [selectedFeatures, setSelectedFeatures] = React.useState<string[]>([]);
  const [algorithm, setAlgorithm] = React.useState<string>("isolation_forest");
  const [contamination, setContamination] = React.useState<string>("0.05");
  const [severityFilter, setSeverityFilter] = React.useState<string>("all");

  const [loading, setLoading] = React.useState(true);
  const [isScanning, setIsScanning] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [apiMeta, setApiMeta] = React.useState<{ isLive: boolean; latencyMs?: number }>({
    isLive: false,
  });

  const [summaryMetrics, setSummaryMetrics] = React.useState<any>(null);
  const [anomaliesList, setAnomaliesList] = React.useState<AnomalyRecord[]>([]);
  const [expandedRow, setExpandedRow] = React.useState<string | null>(null);

  React.useEffect(() => {
    let active = true;
    setLoading(true);
    analyticsApi.getDatasets(activeWorkspaceId || undefined).then((res) => {
      if (!active) return;
      const list = res.data || [];
      setDatasets(list);
      if (list.length > 0) {
        const initId =
          queryDatasetId && list.some((d) => d.id === queryDatasetId) ? queryDatasetId : list[0].id;
        setSelectedDatasetId(initId);
      }
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, [queryDatasetId, activeWorkspaceId]);

  React.useEffect(() => {
    if (!selectedDatasetId) return;
    let active = true;
    setSummaryMetrics(null);
    setAnomaliesList([]);
    setError(null);
    analyticsApi.getAnomalySchema(selectedDatasetId).then((res) => {
      if (!active) return;
      setApiMeta((prev) => ({ ...prev, isLive: res.isLive }));
      if (res.data?.recommended_features) {
        setAvailableFeatures(res.data.recommended_features);
        setSelectedFeatures(res.data.recommended_features);
      } else {
        setAvailableFeatures([]);
        setSelectedFeatures([]);
        setError(res.message || "The columns of this dataset could not be loaded.");
      }
    });
    return () => {
      active = false;
    };
  }, [selectedDatasetId, datasets]);

  const handleRunDetection = async () => {
    if (!selectedDatasetId) return;
    setIsScanning(true);
    setError(null);
    try {
      const res = await analyticsApi.runAnomalyDetection(selectedDatasetId, {
        algorithm,
        selected_features: selectedFeatures,
        configuration: { contamination: Number(contamination) },
        run_async: false,
      });
      setApiMeta({ isLive: res.isLive, latencyMs: res.latencyMs });
      if (res.data?.status === "failed") {
        setError(res.data.error_summary || "The scan could not be completed.");
      } else if (res.data?.id) {
        setSummaryMetrics({ ...res.data, severity_counts: res.data.summary?.severity_counts });
        const detail = await analyticsApi.getAnomalyResults(res.data.id);
        if (detail.data) {
          const items = Array.isArray(detail.data) ? detail.data : detail.data.results || [];
          setAnomaliesList(items);
        }
      } else {
        setError(res.message || "Anomaly scan returned no results. Ensure numeric features are selected.");
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to run anomaly detection.");
    } finally {
      setIsScanning(false);
    }
  };

  const handleExport = () => {
    const payload = {
      dataset_id: selectedDatasetId,
      algorithm,
      summary: summaryMetrics,
      anomalies: anomaliesList,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `anomalies_${selectedDatasetId}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!loading && datasets.length === 0) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Anomaly Detection"
          description="Detect multivariate outliers and inspect feature-level anomaly contributions."
          breadcrumbs={[{ label: "Anomaly Detection" }]}
        />
        <EmptyState
          icon={<AlertTriangle className="h-5 w-5" />}
          title="No datasets yet"
          description="Upload a dataset to scan for outliers using Isolation Forest or Z-score methods."
          actionLabel="Upload Dataset"
          actionHref="/dashboard/datasets"
        />
      </div>
    );
  }

  const filteredAnomalies = anomaliesList.filter(
    (a) => severityFilter === "all" || a.severity?.toLowerCase() === severityFilter
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Anomaly Detection"
        description="Configure outlier detection algorithms, inspect anomaly scores, and export flagged records."
        breadcrumbs={[{ label: "Anomaly Detection" }]}
        actions={
          <div className="flex items-center gap-2.5">
            <ApiStatusBadge isLive={apiMeta.isLive} latencyMs={apiMeta.latencyMs} />
            <button
              type="button"
              onClick={handleExport}
              disabled={anomaliesList.length === 0}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white px-3 py-2 text-xs font-medium text-[#344054] hover:bg-[#F7F8FC] disabled:opacity-50 dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
            >
              <FileDown className="h-3.5 w-3.5" />
              Export
            </button>
          </div>
        }
      />

      {loading ? (
        <LoadingState message="Loading Anomaly Detection workspace..." rows={4} />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left Configuration */}
          <div className="lg:col-span-4 rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-4 dark:border-[#1F2937] dark:bg-[#111827]">
            <h2 className="text-sm font-semibold text-[#111827] dark:text-white">Scan Configuration</h2>

            <div>
              <label className="block text-xs font-medium text-[#667085] mb-1">Dataset</label>
              <select
                value={selectedDatasetId}
                onChange={(e) => setSelectedDatasetId(e.target.value)}
                className="w-full rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3 py-2 text-xs font-medium text-[#111827] dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              >
                {datasets.map((ds) => (
                  <option key={ds.id} value={ds.id}>{ds.name}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#667085] mb-1">Algorithm</label>
              <select
                value={algorithm}
                onChange={(e) => setAlgorithm(e.target.value)}
                className="w-full rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3 py-2 text-xs font-medium text-[#111827] dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              >
                <option value="isolation_forest">Isolation Forest</option>
                <option value="z_score">Statistical Z-Score</option>
                <option value="iqr">Interquartile Range (IQR)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#667085] mb-1">
                Contamination Ratio
              </label>
              <select
                value={contamination}
                onChange={(e) => setContamination(e.target.value)}
                className="w-full rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3 py-2 text-xs font-medium text-[#111827] dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              >
                <option value="0.01">1% (Strict)</option>
                <option value="0.05">5% (Standard)</option>
                <option value="0.10">10% (Broad)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#667085] mb-1.5">
                Features ({selectedFeatures.length}/{availableFeatures.length})
              </label>
              <div className="max-h-36 overflow-y-auto space-y-1.5 rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-2.5 dark:border-[#374151] dark:bg-[#0B0F19]">
                {availableFeatures.map((feat) => {
                  const checked = selectedFeatures.includes(feat);
                  return (
                    <label key={feat} className="flex items-center gap-2 text-xs cursor-pointer">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() =>
                          setSelectedFeatures((prev) =>
                            checked ? prev.filter((f) => f !== feat) : [...prev, feat]
                          )
                        }
                        className="rounded border-[#D0D5DD] text-[#4F46E5]"
                      />
                      <span className="font-mono text-[#111827] dark:text-white">{feat}</span>
                    </label>
                  );
                })}
              </div>
            </div>

            {canWriteAnalytics && (
              <button
                type="button"
                onClick={handleRunDetection}
                disabled={isScanning || selectedFeatures.length === 0}
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-4 py-2.5 text-xs font-medium text-white disabled:opacity-50"
              >
                {isScanning ? (
                  <>
                    <RotateCw className="h-3.5 w-3.5 animate-spin" />
                    Scanning...
                  </>
                ) : (
                  <>
                    <Play className="h-3.5 w-3.5" />
                    Run Anomaly Scan
                  </>
                )}
              </button>
            )}
          </div>

          {/* Right Results */}
          <div className="lg:col-span-8 space-y-5">
            {error && <ErrorState message={error} onRetry={handleRunDetection} />}

            {summaryMetrics ? (
              <>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]">
                    <span className="text-xs text-[#667085]">Observations</span>
                    <p className="mt-1 text-xl font-semibold text-[#111827] dark:text-white">
                      {(summaryMetrics.total_observations || 0).toLocaleString()}
                    </p>
                  </div>
                  <div className="rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]">
                    <span className="text-xs text-[#667085]">Anomalies Flagged</span>
                    <p className="mt-1 text-xl font-semibold text-[#DC2626]">
                      {(summaryMetrics.anomaly_count || 0).toLocaleString()}
                    </p>
                  </div>
                  <div className="rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]">
                    <span className="text-xs text-[#667085]">Anomaly Rate</span>
                    <p className="mt-1 text-xl font-semibold text-[#D97706]">
                      {Number(summaryMetrics.anomaly_percentage || 0).toFixed(2)}%
                    </p>
                  </div>
                  <div className="rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]">
                    <span className="text-xs text-[#667085]">High Severity</span>
                    <p className="mt-1 text-xl font-semibold text-[#111827] dark:text-white">
                      {summaryMetrics.severity_counts?.high ?? "—"}
                    </p>
                  </div>
                </div>

                <div className="rounded-xl border border-[#E7EAF0] bg-white overflow-hidden dark:border-[#1F2937] dark:bg-[#111827]">
                  <div className="flex items-center justify-between px-4 py-3 border-b border-[#E7EAF0] dark:border-[#1F2937]">
                    <h3 className="text-sm font-semibold text-[#111827] dark:text-white">
                      Flagged Records ({filteredAnomalies.length})
                    </h3>
                    <div className="flex gap-1">
                      {["all", "high", "medium", "low"].map((sev) => (
                        <button
                          key={sev}
                          type="button"
                          onClick={() => setSeverityFilter(sev)}
                          className={`rounded-md px-2.5 py-1 text-xs capitalize font-medium ${
                            severityFilter === sev
                              ? "bg-[#4F46E5] text-white"
                              : "bg-[#F7F8FC] text-[#667085]"
                          }`}
                        >
                          {sev}
                        </button>
                      ))}
                    </div>
                  </div>

                  {filteredAnomalies.length === 0 ? (
                    <div className="p-8 text-center text-xs text-[#667085]">
                      No anomalies match the selected severity filter.
                    </div>
                  ) : (
                    <div className="divide-y divide-[#E7EAF0] dark:divide-[#1F2937]">
                      {filteredAnomalies.slice(0, 30).map((rec) => {
                        const expanded = expandedRow === rec.id;
                        return (
                          <div key={rec.id} className="px-4 py-3 text-xs">
                            <div
                              onClick={() => setExpandedRow(expanded ? null : rec.id)}
                              className="flex items-center justify-between cursor-pointer"
                            >
                              <div className="flex items-center gap-3">
                                <span className="font-mono font-semibold text-[#111827] dark:text-white">
                                  {rec.record_identifier || `Row #${rec.record_index}`}
                                </span>
                                <span
                                  className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${
                                    rec.severity === "high"
                                      ? "bg-[#DC2626]/10 text-[#DC2626]"
                                      : rec.severity === "medium"
                                      ? "bg-[#D97706]/10 text-[#D97706]"
                                      : "bg-[#F1F4F9] text-[#667085]"
                                  }`}
                                >
                                  {rec.severity}
                                </span>
                              </div>
                              <div className="flex items-center gap-3">
                                <span className="font-mono text-[#0EA5A4]">
                                  Score: {Number(rec.anomaly_score).toFixed(3)}
                                </span>
                                {expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                              </div>
                            </div>
                            {expanded && (
                              <pre className="mt-2 rounded-lg bg-[#F7F8FC] p-3 font-mono text-[11px] text-[#344054] overflow-x-auto dark:bg-[#0B0F19] dark:text-[#D1D5DB]">
                                {JSON.stringify(
                                  {
                                    record_values: rec.record_values,
                                    feature_contributions: rec.feature_contributions,
                                  },
                                  null,
                                  2
                                )}
                              </pre>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              </>
            ) : (
              <div className="rounded-xl border border-dashed border-[#D0D5DD] bg-white p-12 text-center space-y-2 dark:border-[#374151] dark:bg-[#111827]">
                <AlertTriangle className="mx-auto h-7 w-7 text-[#98A2B3]" />
                <h3 className="text-sm font-semibold text-[#111827] dark:text-white">
                  Ready to scan for anomalies
                </h3>
                <p className="text-xs text-[#667085] max-w-md mx-auto">
                  Choose an algorithm and target features on the left, then click &ldquo;Run Anomaly Scan&rdquo; to inspect real outlier scores.
                </p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default function AnomaliesPage() {
  return (
    <React.Suspense fallback={<LoadingState message="Loading Anomaly Detection..." rows={4} />}>
      <AnomaliesContent />
    </React.Suspense>
  );
}
