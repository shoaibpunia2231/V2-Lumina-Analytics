"use client";

import * as React from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/dashboard/page-header";
import { ApiStatusBadge } from "@/components/dashboard/api-status-badge";
import { LoadingState } from "@/components/dashboard/loading-state";
import { ErrorState } from "@/components/dashboard/error-state";
import { EmptyState } from "@/components/dashboard/empty-state";
import { analyticsApi, type Dataset, type QualityMetric } from "@/lib/api/analytics-client";
import { useWorkspace } from "@/lib/workspace/workspace-context";
import {
  Database,
  UploadCloud,
  Search,
  CheckCircle2,
  AlertCircle,
  Loader2,
  FileSpreadsheet,
  X,
  Trash2,
  Download,
  RefreshCw,
  ArrowUpRight,
  ShieldCheck,
  BarChart3,
  Brain,
  Table as TableIcon,
  Layers,
} from "lucide-react";

type DatasetTab = "overview" | "schema" | "quality" | "preview" | "eda" | "ml";

function DatasetsWorkspaceContent() {
  const searchParams = useSearchParams();
  const queryDatasetId = searchParams.get("dataset");
  const { activeWorkspaceId, canWriteAnalytics, canManageMembers } = useWorkspace();

  const [datasets, setDatasets] = React.useState<Dataset[]>([]);
  const [selectedId, setSelectedId] = React.useState<string>("");
  const [activeTab, setActiveTab] = React.useState<DatasetTab>("overview");
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [apiMeta, setApiMeta] = React.useState<{ isLive: boolean; latencyMs?: number }>({
    isLive: false,
  });

  const [searchTerm, setSearchTerm] = React.useState("");
  const [selectedTier, setSelectedTier] = React.useState<string>("All");

  // Upload modal state
  const [uploadModalOpen, setUploadModalOpen] = React.useState(false);
  const [isUploading, setIsUploading] = React.useState(false);
  const [uploadSuccess, setUploadSuccess] = React.useState(false);
  const [uploadError, setUploadError] = React.useState<string | null>(null);
  const [selectedFile, setSelectedFile] = React.useState<File | null>(null);

  // Tab data states
  const [previewData, setPreviewData] = React.useState<{
    columns: string[];
    rows: Record<string, any>[];
    total_rows: number;
  } | null>(null);
  const [previewLoading, setPreviewLoading] = React.useState(false);
  const [previewError, setPreviewError] = React.useState<string | null>(null);

  const [qualityMetrics, setQualityMetrics] = React.useState<QualityMetric[]>([]);
  const [qualityLoading, setQualityLoading] = React.useState(false);

  const [edaSummary, setEdaSummary] = React.useState<any>(null);
  const [edaLoading, setEdaLoading] = React.useState(false);

  const [mlModels, setMlModels] = React.useState<any[]>([]);
  const [mlLoading, setMlLoading] = React.useState(false);

  const [actionMsg, setActionMsg] = React.useState<{ type: "success" | "error"; text: string } | null>(null);
  const [processingProfile, setProcessingProfile] = React.useState(false);
  const [deletingId, setDeletingId] = React.useState<string | null>(null);

  const loadData = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await analyticsApi.getDatasets(activeWorkspaceId || undefined);
      const list = res.data || [];
      setDatasets(list);
      setApiMeta({ isLive: res.isLive, latencyMs: res.latencyMs });
      if (list.length > 0) {
        if (queryDatasetId && list.some((d) => d.id === queryDatasetId)) {
          setSelectedId(queryDatasetId);
        } else if (!selectedId || !list.some((d) => d.id === selectedId)) {
          setSelectedId(list[0].id);
        }
      } else {
        setSelectedId("");
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load datasets catalog.");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspaceId, queryDatasetId, selectedId]);

  React.useEffect(() => {
    void loadData();
  }, [activeWorkspaceId, queryDatasetId]);

  const selectedDataset = React.useMemo(
    () => datasets.find((d) => d.id === selectedId) || datasets[0] || null,
    [datasets, selectedId]
  );

  // Load tab-specific data on demand
  React.useEffect(() => {
    if (!selectedDataset) return;
    let active = true;

    if (activeTab === "preview") {
      setPreviewLoading(true);
      setPreviewError(null);
      analyticsApi
        .getDatasetPreview(selectedDataset.id, 0, 25)
        .then((res) => {
          if (!active) return;
          if (res.success && res.data) {
            setPreviewData(res.data);
          } else {
            setPreviewError("Preview unavailable for this dataset.");
          }
        })
        .catch((err) => {
          if (active) setPreviewError(err instanceof Error ? err.message : "Failed to load preview");
        })
        .finally(() => {
          if (active) setPreviewLoading(false);
        });
    } else if (activeTab === "quality") {
      setQualityLoading(true);
      analyticsApi
        .getQualityMetrics(selectedDataset.id)
        .then((res) => {
          if (active) setQualityMetrics(res.data || []);
        })
        .finally(() => {
          if (active) setQualityLoading(false);
        });
    } else if (activeTab === "eda") {
      setEdaLoading(true);
      const firstCol = selectedDataset.schema?.[0]?.name || "";
      if (firstCol) {
        analyticsApi
          .getExplorationSummary(selectedDataset.id, firstCol)
          .then((res: any) => {
            if (active) setEdaSummary(res.data || null);
          })
          .finally(() => {
            if (active) setEdaLoading(false);
          });
      } else {
        setEdaLoading(false);
      }
    } else if (activeTab === "ml") {
      setMlLoading(true);
      analyticsApi
        .getMlRuns(selectedDataset.id)
        .then((res: any) => {
          if (active) setMlModels(Array.isArray(res.data) ? res.data : res.data?.items || []);
        })
        .finally(() => {
          if (active) setMlLoading(false);
        });
    }

    return () => {
      active = false;
    };
  }, [selectedDataset, activeTab]);

  const handleUploadSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setUploadError(null);
    setUploadSuccess(false);

    const formData = new FormData(e.currentTarget);
    const file = (formData.get("file") as File) || selectedFile;
    if (!file || file.size === 0 || !file.name) {
      setUploadError("Please select a valid file (CSV, XLSX, JSON, or Parquet).");
      return;
    }

    const allowedExt = [".csv", ".xlsx", ".xls", ".json", ".parquet", ".txt"];
    const lowerName = file.name.toLowerCase();
    if (!allowedExt.some((ext) => lowerName.endsWith(ext))) {
      setUploadError("Unsupported file format. Supported formats: CSV, Excel (.xlsx/.xls), JSON, Parquet.");
      return;
    }

    setIsUploading(true);
    try {
      const res = await analyticsApi.uploadDataset(formData);
      if (res.success) {
        setUploadSuccess(true);
        setTimeout(() => {
          setUploadSuccess(false);
          setUploadModalOpen(false);
          setSelectedFile(null);
          void loadData();
        }, 900);
      } else {
        setUploadError(res.message || "Dataset upload failed.");
      }
    } catch (err: unknown) {
      setUploadError(err instanceof Error ? err.message : "Network error during upload.");
    } finally {
      setIsUploading(false);
    }
  };

  const handleRunProfile = async () => {
    if (!selectedDataset) return;
    setProcessingProfile(true);
    setActionMsg(null);
    try {
      const res = await analyticsApi.runDatasetProfile(selectedDataset.id);
      if (res.success) {
        setActionMsg({ type: "success", text: `Profiling completed for ${selectedDataset.name}.` });
        await loadData();
      } else {
        setActionMsg({ type: "error", text: res.message || "Profiling request failed." });
      }
    } catch (err: unknown) {
      setActionMsg({ type: "error", text: err instanceof Error ? err.message : "Profiling failed." });
    } finally {
      setProcessingProfile(false);
    }
  };

  const handleDeleteDataset = async (ds: Dataset) => {
    if (!confirm(`Delete dataset "${ds.name}"? This cannot be undone.`)) return;
    setDeletingId(ds.id);
    setActionMsg(null);
    try {
      const res = await analyticsApi.deleteDataset(ds.id);
      if (res.success) {
        setActionMsg({ type: "success", text: `Deleted ${ds.name}.` });
        await loadData();
      } else {
        setActionMsg({ type: "error", text: res.message || "Failed to delete dataset." });
      }
    } catch (err: unknown) {
      setActionMsg({ type: "error", text: err instanceof Error ? err.message : "Failed to delete dataset." });
    } finally {
      setDeletingId(null);
    }
  };

  const handleExportCsv = async () => {
    if (!selectedDataset || !activeWorkspaceId) return;
    const url = analyticsApi.getDatasetExportCsvUrl(activeWorkspaceId, selectedDataset.id);
    const res = await analyticsApi.downloadFile(url, `${selectedDataset.name || "dataset"}.csv`);
    if (!res.success) {
      setActionMsg({ type: "error", text: res.message || "Failed to export dataset CSV." });
    }
  };

  const filteredDatasets = datasets.filter((ds) => {
    const matchesSearch =
      ds.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      ds.description.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesTier = selectedTier === "All" || ds.tier === selectedTier;
    return matchesSearch && matchesTier;
  });

  const formatSize = (bytes: number) => {
    if (bytes >= 1e9) return (bytes / 1e9).toFixed(2) + " GB";
    if (bytes >= 1e6) return (bytes / 1e6).toFixed(1) + " MB";
    return Math.max(1, Math.round(bytes / 1024)) + " KB";
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Datasets"
        description="Upload, profile, preview, and analyze datasets across your workspace."
        breadcrumbs={[{ label: "Datasets" }]}
        actions={
          <div className="flex items-center gap-2.5">
            <ApiStatusBadge
              isLive={apiMeta.isLive}
              latencyMs={apiMeta.latencyMs}
              onRefresh={loadData}
            />
            {canWriteAnalytics && (
              <button
                type="button"
                onClick={() => setUploadModalOpen(true)}
                className="inline-flex items-center gap-2 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-4 py-2 text-xs font-medium text-white transition-colors shadow-xs"
              >
                <UploadCloud className="h-4 w-4" />
                Upload Dataset
              </button>
            )}
          </div>
        }
      />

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
        <ErrorState message={error} onRetry={loadData} />
      ) : loading ? (
        <LoadingState message="Loading workspace datasets..." rows={5} />
      ) : datasets.length === 0 ? (
        <EmptyState
          icon={<Database className="h-5 w-5" />}
          title="No datasets yet"
          description="Upload your first CSV, Excel, JSON, or Parquet dataset to start analyzing your data."
          actionLabel={canWriteAnalytics ? "Upload Dataset" : undefined}
          onAction={canWriteAnalytics ? () => setUploadModalOpen(true) : undefined}
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left Dataset List */}
          <div className="lg:col-span-4 rounded-xl border border-[#E7EAF0] bg-white overflow-hidden dark:border-[#1F2937] dark:bg-[#111827]">
            <div className="p-3 border-b border-[#E7EAF0] space-y-2.5 dark:border-[#1F2937]">
              <div className="relative">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[#98A2B3]" />
                <input
                  type="text"
                  placeholder="Filter datasets..."
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  className="w-full rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] pl-8 pr-3 py-1.5 text-xs text-[#111827] placeholder:text-[#98A2B3] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                />
              </div>
              <div className="flex gap-1">
                {["All", "Bronze", "Silver", "Gold"].map((tier) => (
                  <button
                    key={tier}
                    type="button"
                    onClick={() => setSelectedTier(tier)}
                    className={`flex-1 rounded-md py-1 text-[11px] font-medium transition-colors ${
                      selectedTier === tier
                        ? "bg-[#4F46E5] text-white"
                        : "bg-[#F7F8FC] text-[#667085] hover:text-[#111827] dark:bg-[#0B0F19] dark:text-[#9CA3AF]"
                    }`}
                  >
                    {tier}
                  </button>
                ))}
              </div>
            </div>

            <div className="divide-y divide-[#E7EAF0] max-h-[600px] overflow-y-auto dark:divide-[#1F2937]">
              {filteredDatasets.length === 0 ? (
                <div className="p-6 text-center text-xs text-[#667085]">
                  No datasets match &ldquo;{searchTerm}&rdquo;.
                </div>
              ) : (
                filteredDatasets.map((ds) => {
                  const active = ds.id === selectedDataset?.id;
                  return (
                    <button
                      key={ds.id}
                      type="button"
                      onClick={() => setSelectedId(ds.id)}
                      className={`w-full text-left px-4 py-3 transition-colors ${
                        active
                          ? "bg-[#4F46E5]/[0.06] border-l-2 border-l-[#4F46E5]"
                          : "hover:bg-[#F7F8FC] dark:hover:bg-[#1A2234]"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-medium text-[#111827] dark:text-white truncate">
                          {ds.name}
                        </span>
                        <span className="rounded bg-[#F1F4F9] px-1.5 py-0.5 text-[10px] font-medium text-[#667085] dark:bg-[#1A2234]">
                          {ds.tier}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-[#667085]">
                        {ds.rows.toLocaleString()} rows · {ds.columns} cols · {ds.qualityScore}% quality
                      </p>
                    </button>
                  );
                })
              )}
            </div>
          </div>

          {/* Right Analytical Workspace */}
          {selectedDataset && (
            <div className="lg:col-span-8 rounded-xl border border-[#E7EAF0] bg-white overflow-hidden dark:border-[#1F2937] dark:bg-[#111827]">
              {/* Workspace Header */}
              <div className="p-5 border-b border-[#E7EAF0] dark:border-[#1F2937]">
                <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2.5 flex-wrap">
                      <h2 className="text-xl font-semibold text-[#111827] dark:text-white">
                        {selectedDataset.name}
                      </h2>
                      <span className="rounded-full bg-[#0EA5A4]/10 text-[#0EA5A4] px-2.5 py-0.5 text-xs font-medium">
                        {selectedDataset.tier} Tier
                      </span>
                    </div>
                    <p className="mt-1 text-sm text-[#667085]">
                      {selectedDataset.rows.toLocaleString()} rows · {selectedDataset.columns} columns ·{" "}
                      {selectedDataset.qualityScore}% quality · {formatSize(selectedDataset.sizeBytes)}
                    </p>
                  </div>

                  <div className="flex items-center gap-2 flex-wrap">
                    {canWriteAnalytics && (
                      <button
                        type="button"
                        onClick={handleRunProfile}
                        disabled={processingProfile}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white px-3 py-1.5 text-xs font-medium text-[#344054] hover:border-[#4F46E5] hover:text-[#4F46E5] disabled:opacity-50 dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
                      >
                        <RefreshCw className={`h-3.5 w-3.5 ${processingProfile ? "animate-spin" : ""}`} />
                        {processingProfile ? "Profiling..." : "Re-Profile"}
                      </button>
                    )}
                    {activeWorkspaceId && (
                      <button
                        type="button"
                        onClick={handleExportCsv}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white px-3 py-1.5 text-xs font-medium text-[#344054] hover:bg-[#F7F8FC] dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
                      >
                        <Download className="h-3.5 w-3.5" />
                        Export CSV
                      </button>
                    )}
                    {canManageMembers && (
                      <button
                        type="button"
                        onClick={() => handleDeleteDataset(selectedDataset)}
                        disabled={deletingId === selectedDataset.id}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#DC2626]/25 px-3 py-1.5 text-xs font-medium text-[#DC2626] hover:bg-[#DC2626]/5 disabled:opacity-50"
                        title="Delete dataset"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Delete
                      </button>
                    )}
                  </div>
                </div>

                {/* Functional Tabs */}
                <div className="mt-5 flex items-center gap-1 border-b border-[#E7EAF0] -mb-5 overflow-x-auto dark:border-[#1F2937]">
                  {(
                    [
                      { id: "overview", label: "Overview" },
                      { id: "schema", label: "Schema" },
                      { id: "quality", label: "Quality" },
                      { id: "preview", label: "Preview" },
                      { id: "eda", label: "EDA" },
                      { id: "ml", label: "ML" },
                    ] as const
                  ).map((tab) => (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setActiveTab(tab.id)}
                      className={`px-3.5 py-2.5 text-xs font-medium border-b-2 transition-colors whitespace-nowrap ${
                        activeTab === tab.id
                          ? "border-[#4F46E5] text-[#4F46E5]"
                          : "border-transparent text-[#667085] hover:text-[#111827] dark:text-[#9CA3AF]"
                      }`}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Tab Content */}
              <div className="p-5">
                {activeTab === "overview" && (
                  <div className="space-y-5">
                    <p className="text-sm text-[#667085] leading-relaxed">
                      {selectedDataset.description || "Uploaded analytical dataset."}
                    </p>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                      <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                        <span className="text-[11px] font-medium text-[#667085]">Format</span>
                        <p className="mt-1 text-sm font-semibold text-[#111827] dark:text-white">
                          {selectedDataset.format}
                        </p>
                      </div>
                      <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                        <span className="text-[11px] font-medium text-[#667085]">Rows</span>
                        <p className="mt-1 text-sm font-semibold text-[#111827] dark:text-white">
                          {selectedDataset.rows.toLocaleString()}
                        </p>
                      </div>
                      <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                        <span className="text-[11px] font-medium text-[#667085]">Columns</span>
                        <p className="mt-1 text-sm font-semibold text-[#111827] dark:text-white">
                          {selectedDataset.columns}
                        </p>
                      </div>
                      <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                        <span className="text-[11px] font-medium text-[#667085]">Owner</span>
                        <p className="mt-1 text-sm font-semibold text-[#111827] dark:text-white truncate">
                          {selectedDataset.owner}
                        </p>
                      </div>
                    </div>

                    <div className="flex flex-wrap gap-2 pt-2">
                      <Link
                        href={`/dashboard/data-quality?dataset=${encodeURIComponent(selectedDataset.id)}`}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-3.5 py-2 text-xs font-medium text-white transition-colors"
                      >
                        <ShieldCheck className="h-3.5 w-3.5" />
                        Run Quality Audit
                      </Link>
                      <Link
                        href={`/dashboard/exploration?dataset=${encodeURIComponent(selectedDataset.id)}`}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white hover:border-[#4F46E5] px-3.5 py-2 text-xs font-medium text-[#111827] dark:bg-[#111827] dark:border-[#374151] dark:text-white"
                      >
                        <BarChart3 className="h-3.5 w-3.5 text-[#0EA5A4]" />
                        Open in EDA
                      </Link>
                      <Link
                        href={`/dashboard/statistics?dataset=${encodeURIComponent(selectedDataset.id)}`}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white hover:border-[#4F46E5] px-3.5 py-2 text-xs font-medium text-[#111827] dark:bg-[#111827] dark:border-[#374151] dark:text-white"
                      >
                        Statistics
                      </Link>
                      <Link
                        href={`/dashboard/machine-learning?dataset=${encodeURIComponent(selectedDataset.id)}`}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white hover:border-[#4F46E5] px-3.5 py-2 text-xs font-medium text-[#111827] dark:bg-[#111827] dark:border-[#374151] dark:text-white"
                      >
                        <Brain className="h-3.5 w-3.5 text-[#4F46E5]" />
                        Model Lab
                      </Link>
                    </div>
                  </div>
                )}

                {activeTab === "schema" && (
                  <div className="overflow-x-auto rounded-lg border border-[#E7EAF0] dark:border-[#1F2937]">
                    {selectedDataset.schema && selectedDataset.schema.length > 0 ? (
                      <table className="w-full text-left text-xs">
                        <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085] font-medium dark:bg-[#0B0F19] dark:border-[#1F2937]">
                          <tr>
                            <th className="px-4 py-2.5">Column</th>
                            <th className="px-4 py-2.5">Type</th>
                            <th className="px-4 py-2.5">Nullable</th>
                            <th className="px-4 py-2.5">Null Count</th>
                            <th className="px-4 py-2.5">Distinct</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#E7EAF0] font-mono dark:divide-[#1F2937]">
                          {selectedDataset.schema.map((col) => (
                            <tr key={col.name} className="hover:bg-[#F7F8FC] dark:hover:bg-[#1A2234]">
                              <td className="px-4 py-2.5 font-semibold text-[#111827] dark:text-white">
                                {col.name}
                              </td>
                              <td className="px-4 py-2.5 text-[#0EA5A4]">{col.type}</td>
                              <td className="px-4 py-2.5 text-[#667085]">
                                {col.nullable ? "Yes" : "No"}
                              </td>
                              <td className="px-4 py-2.5 text-[#667085]">
                                {(col.nullCount || 0).toLocaleString()}
                              </td>
                              <td className="px-4 py-2.5 text-[#667085]">
                                {(col.distinctCount || 0).toLocaleString()}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    ) : (
                      <div className="p-8 text-center text-xs text-[#667085]">
                        Schema metadata is not yet profiled. Click &ldquo;Re-Profile&rdquo; to extract column types.
                      </div>
                    )}
                  </div>
                )}

                {activeTab === "quality" && (
                  <div className="space-y-4">
                    {qualityLoading ? (
                      <LoadingState message="Evaluating data quality dimensions..." rows={3} />
                    ) : (
                      <>
                        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                          {qualityMetrics.map((m) => (
                            <div
                              key={m.dimension}
                              className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3.5 dark:border-[#1F2937] dark:bg-[#0B0F19]"
                            >
                              <div className="flex items-center justify-between">
                                <span className="text-xs font-semibold text-[#111827] dark:text-white">
                                  {m.dimension}
                                </span>
                                <span
                                  className={`text-xs font-semibold ${
                                    m.status === "Passed"
                                      ? "text-[#16A34A]"
                                      : m.status === "Warning"
                                      ? "text-[#D97706]"
                                      : "text-[#DC2626]"
                                  }`}
                                >
                                  {m.score}%
                                </span>
                              </div>
                              <div className="mt-2 h-1.5 w-full rounded-full bg-[#E7EAF0] dark:bg-[#1F2937] overflow-hidden">
                                <div
                                  className="h-full rounded-full bg-[#0EA5A4]"
                                  style={{ width: `${Math.min(100, m.score)}%` }}
                                />
                              </div>
                              <p className="mt-2 text-[11px] text-[#667085]">{m.description}</p>
                            </div>
                          ))}
                        </div>
                        <div className="flex justify-end">
                          <Link
                            href={`/dashboard/data-quality?dataset=${encodeURIComponent(selectedDataset.id)}`}
                            className="inline-flex items-center gap-1 text-xs font-medium text-[#4F46E5] hover:underline"
                          >
                            Open full Data Quality workspace <ArrowUpRight className="h-3.5 w-3.5" />
                          </Link>
                        </div>
                      </>
                    )}
                  </div>
                )}

                {activeTab === "preview" && (
                  <div>
                    {previewLoading ? (
                      <LoadingState message="Loading row preview..." rows={4} />
                    ) : previewError || !previewData || previewData.rows.length === 0 ? (
                      <div className="p-8 text-center text-xs text-[#667085] border border-dashed border-[#D0D5DD] rounded-lg">
                        {previewError || "No row preview records available from backend yet."}
                      </div>
                    ) : (
                      <div className="overflow-x-auto rounded-lg border border-[#E7EAF0] dark:border-[#1F2937]">
                        <table className="w-full text-left text-xs">
                          <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085] font-medium dark:bg-[#0B0F19] dark:border-[#1F2937]">
                            <tr>
                              {previewData.columns.map((col) => (
                                <th key={col} className="px-3 py-2 whitespace-nowrap font-mono">
                                  {col}
                                </th>
                              ))}
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[#E7EAF0] font-mono dark:divide-[#1F2937]">
                            {previewData.rows.map((row, idx) => (
                              <tr key={idx} className="hover:bg-[#F7F8FC] dark:hover:bg-[#1A2234]">
                                {previewData.columns.map((col) => (
                                  <td key={col} className="px-3 py-2 whitespace-nowrap text-[#344054] dark:text-[#D1D5DB]">
                                    {row[col] === null || row[col] === undefined ? (
                                      <span className="text-[#98A2B3] italic">null</span>
                                    ) : (
                                      String(row[col])
                                    )}
                                  </td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                )}

                {activeTab === "eda" && (
                  <div className="space-y-4">
                    {edaLoading ? (
                      <LoadingState message="Computing exploratory summary..." rows={3} />
                    ) : edaSummary ? (
                      <div className="space-y-3">
                        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                          <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3">
                            <span className="text-[11px] text-[#667085]">Numeric Features</span>
                            <p className="text-lg font-semibold text-[#111827]">
                              {edaSummary.numeric_columns?.length ?? selectedDataset.schema?.filter((c) => c.type.includes("int") || c.type.includes("float") || c.type.includes("double")).length ?? 0}
                            </p>
                          </div>
                          <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3">
                            <span className="text-[11px] text-[#667085]">Categorical Features</span>
                            <p className="text-lg font-semibold text-[#111827]">
                              {edaSummary.categorical_columns?.length ?? selectedDataset.schema?.filter((c) => c.type.includes("string") || c.type.includes("object")).length ?? 0}
                            </p>
                          </div>
                          <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3">
                            <span className="text-[11px] text-[#667085]">Correlations</span>
                            <p className="text-lg font-semibold text-[#0EA5A4]">Computed</p>
                          </div>
                        </div>
                        <Link
                          href={`/dashboard/exploration?dataset=${encodeURIComponent(selectedDataset.id)}`}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F46E5] px-4 py-2 text-xs font-medium text-white hover:bg-[#4338CA]"
                        >
                          Launch Interactive EDA <ArrowUpRight className="h-3.5 w-3.5" />
                        </Link>
                      </div>
                    ) : (
                      <div className="p-6 text-center text-xs text-[#667085]">
                        <p className="mb-3">Open the interactive EDA module to inspect histograms, scatter plots, and correlations.</p>
                        <Link
                          href={`/dashboard/exploration?dataset=${encodeURIComponent(selectedDataset.id)}`}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F46E5] px-4 py-2 text-xs font-medium text-white"
                        >
                          Open EDA Workspace
                        </Link>
                      </div>
                    )}
                  </div>
                )}

                {activeTab === "ml" && (
                  <div className="space-y-4">
                    {mlLoading ? (
                      <LoadingState message="Loading trained models..." rows={3} />
                    ) : mlModels.length > 0 ? (
                      <div className="space-y-2.5">
                        {mlModels.map((m: any) => (
                          <div
                            key={m.id}
                            className="flex items-center justify-between rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-4 py-3"
                          >
                            <div>
                              <p className="text-sm font-semibold text-[#111827]">{m.model_name || m.algorithm}</p>
                              <p className="text-xs text-[#667085]">
                                {m.task_type} · Validation score: {m.validation_score ?? "—"}
                              </p>
                            </div>
                            <span className="rounded-full bg-[#16A34A]/10 text-[#16A34A] px-2.5 py-0.5 text-xs font-medium">
                              Trained
                            </span>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="p-6 text-center text-xs text-[#667085] border border-dashed border-[#D0D5DD] rounded-lg">
                        <p className="mb-3">No ML models trained on this dataset yet.</p>
                        <Link
                          href={`/dashboard/machine-learning?dataset=${encodeURIComponent(selectedDataset.id)}`}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F46E5] px-4 py-2 text-xs font-medium text-white"
                        >
                          Train Model in Model Lab
                        </Link>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Upload Dataset Modal */}
      {uploadModalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#111827]/30 backdrop-blur-[2px]"
          onClick={() => setUploadModalOpen(false)}
        >
          <div
            className="w-full max-w-lg rounded-xl border border-[#E7EAF0] bg-white p-6 shadow-xl space-y-4 dark:border-[#374151] dark:bg-[#111827]"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between pb-3 border-b border-[#E7EAF0] dark:border-[#1F2937]">
              <div className="flex items-center gap-2">
                <UploadCloud className="h-5 w-5 text-[#4F46E5]" />
                <h2 className="text-base font-semibold text-[#111827] dark:text-white">
                  Upload Dataset
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setUploadModalOpen(false)}
                className="text-[#667085] hover:text-[#111827]"
                aria-label="Close upload modal"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {uploadSuccess ? (
              <div className="py-10 text-center space-y-2.5">
                <CheckCircle2 className="mx-auto h-10 w-10 text-[#16A34A]" />
                <h3 className="text-base font-semibold text-[#111827] dark:text-white">
                  Dataset Uploaded Successfully
                </h3>
                <p className="text-xs text-[#667085]">
                  Catalog and schema profiling updated.
                </p>
              </div>
            ) : (
              <form onSubmit={handleUploadSubmit} className="space-y-4">
                {uploadError && (
                  <div className="flex items-start gap-2 rounded-lg border border-[#DC2626]/25 bg-[#DC2626]/5 px-3.5 py-2.5 text-xs text-[#DC2626]">
                    <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                    <span>{uploadError}</span>
                  </div>
                )}

                <div className="rounded-xl border border-dashed border-[#D0D5DD] bg-[#F7F8FC] p-6 text-center dark:border-[#374151] dark:bg-[#0B0F19]">
                  <FileSpreadsheet className="mx-auto h-9 w-9 text-[#4F46E5] mb-2" />
                  <p className="text-xs font-medium text-[#111827] dark:text-white">
                    {selectedFile ? selectedFile.name : "Select CSV, Excel (.xlsx), JSON, or Parquet file"}
                  </p>
                  <p className="text-[11px] text-[#667085] mt-1">
                    {selectedFile ? formatSize(selectedFile.size) : "Validated and processed on the backend"}
                  </p>
                  <label className="mt-3 inline-flex cursor-pointer items-center gap-2 rounded-lg border border-[#E7EAF0] bg-white px-3.5 py-1.5 text-xs font-medium text-[#111827] hover:border-[#4F46E5] dark:bg-[#111827] dark:border-[#374151] dark:text-white">
                    <span>Choose File</span>
                    <input
                      type="file"
                      name="file"
                      accept=".csv,.parquet,.json,.xlsx,.xls"
                      className="sr-only"
                      onChange={(e) => {
                        const f = e.target.files?.[0] || null;
                        setSelectedFile(f);
                        setUploadError(null);
                      }}
                    />
                  </label>
                </div>

                <div>
                  <label className="block text-xs font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">
                    Medallion Tier Target
                  </label>
                  <select
                    name="tier"
                    defaultValue="Bronze"
                    className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-xs text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                  >
                    <option value="Bronze">Bronze (Raw Ingest)</option>
                    <option value="Silver">Silver (Cleaned &amp; Validated)</option>
                    <option value="Gold">Gold (Analytical Mart)</option>
                  </select>
                </div>

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setUploadModalOpen(false)}
                    disabled={isUploading}
                    className="rounded-lg border border-[#D0D5DD] px-4 py-2 text-xs font-medium text-[#344054] hover:bg-[#F7F8FC] disabled:opacity-50 dark:border-[#374151] dark:text-[#D1D5DB] dark:hover:bg-[#1A2234]"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={isUploading}
                    className="inline-flex items-center gap-2 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-4 py-2 text-xs font-medium text-white disabled:opacity-60"
                  >
                    {isUploading ? (
                      <>
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        Uploading...
                      </>
                    ) : (
                      "Upload & Ingest"
                    )}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default function DatasetsPage() {
  return (
    <React.Suspense fallback={<LoadingState message="Loading Datasets workspace..." rows={5} />}>
      <DatasetsWorkspaceContent />
    </React.Suspense>
  );
}
