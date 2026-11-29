"use client";

import * as React from "react";
import { PageHeader } from "@/components/dashboard/page-header";
import { ApiStatusBadge } from "@/components/dashboard/api-status-badge";
import { LoadingState } from "@/components/dashboard/loading-state";
import { ErrorState } from "@/components/dashboard/error-state";
import { EmptyState } from "@/components/dashboard/empty-state";
import { analyticsApi, type Dataset } from "@/lib/api/analytics-client";
import { useWorkspace } from "@/lib/workspace/workspace-context";
import {
  GitBranch,
  Play,
  RotateCw,
  Plus,
  Square,
  Save,
  Eye,
  ShieldCheck,
  X,
  ArrowRight,
  Terminal,
} from "lucide-react";

const ETL_STAGES = [
  "Source",
  "Validation",
  "Cleaning",
  "Transformation",
  "Silver",
  "Gold",
];

function buildDefaultStep(stepType: string): { type: string; parameters: Record<string, any> } {
  switch (stepType) {
    case "handle_missing":
      return { type: "handle_missing", parameters: { strategy: "drop" } };
    case "normalize_strings":
      return { type: "normalize_strings", parameters: { columns: [], operations: ["strip"] } };
    case "deduplicate":
    default:
      return { type: "deduplicate", parameters: { keep: "first" } };
  }
}

export default function EtlPage() {
  const { activeWorkspaceId, loading: wsLoading, canWriteAnalytics } = useWorkspace();
  const [pipelines, setPipelines] = React.useState<any[]>([]);
  const [datasets, setDatasets] = React.useState<Dataset[]>([]);
  const [selectedPipeline, setSelectedPipeline] = React.useState<any | null>(null);
  const [runs, setRuns] = React.useState<any[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [apiMeta, setApiMeta] = React.useState<{ isLive: boolean; latencyMs?: number }>({
    isLive: false,
  });

  const [actionLoading, setActionLoading] = React.useState<string | null>(null);
  const [statusMessage, setStatusMessage] = React.useState<{ type: "success" | "error"; text: string } | null>(null);
  const [previewRows, setPreviewRows] = React.useState<any[] | null>(null);
  const [validationResult, setValidationResult] = React.useState<any | null>(null);

  // Create pipeline modal
  const [createOpen, setCreateOpen] = React.useState(false);
  const [newName, setNewName] = React.useState("");
  const [newDesc, setNewDesc] = React.useState("");
  const [newSourceId, setNewSourceId] = React.useState("");
  const [newDestLayer, setNewDestLayer] = React.useState<"silver" | "gold">("silver");
  const [newOp, setNewOp] = React.useState("deduplicate");
  const [creating, setCreating] = React.useState(false);

  const loadPipelines = React.useCallback(async () => {
    if (wsLoading) return;
    if (!activeWorkspaceId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [pipeRes, dsRes] = await Promise.all([
        analyticsApi.getPipelines(activeWorkspaceId),
        analyticsApi.getDatasets(activeWorkspaceId),
      ]);
      const list = pipeRes.data || [];
      const dsList = dsRes.data || [];
      setPipelines(list);
      setDatasets(dsList);
      if (dsList.length > 0) {
        setNewSourceId((prev) => (prev && dsList.some((d) => d.id === prev) ? prev : dsList[0].id));
      }
      if (list.length > 0) {
        setSelectedPipeline((prev: any) =>
          prev && list.some((p: any) => p.id === prev.id)
            ? list.find((p: any) => p.id === prev.id)
            : list[0]
        );
      } else {
        setSelectedPipeline(null);
      }
      setApiMeta({ isLive: pipeRes.isLive, latencyMs: pipeRes.latencyMs });
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load ETL pipelines.");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspaceId, wsLoading]);

  React.useEffect(() => {
    void loadPipelines();
  }, [loadPipelines]);

  const loadRuns = React.useCallback(async (pipelineId: string) => {
    const res = await analyticsApi.getEtlPipelineRuns(pipelineId);
    setRuns(res.data || []);
  }, []);

  React.useEffect(() => {
    if (selectedPipeline?.id) {
      setPreviewRows(null);
      setValidationResult(null);
      void loadRuns(selectedPipeline.id);
    }
  }, [selectedPipeline?.id, loadRuns]);

  const handleCreatePipeline = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspaceId || !newSourceId || !newName.trim()) return;
    setCreating(true);
    setStatusMessage(null);
    try {
      const res = await analyticsApi.createEtlPipeline({
        workspace_id: activeWorkspaceId,
        source_dataset_id: newSourceId,
        name: newName.trim(),
        description: newDesc.trim() || undefined,
        destination_layer: newDestLayer,
        steps: [buildDefaultStep(newOp)],
      });
      if (res.success && res.data) {
        setCreateOpen(false);
        setNewName("");
        setNewDesc("");
        setStatusMessage({ type: "success", text: `Created pipeline "${res.data.name}".` });
        await loadPipelines();
        setSelectedPipeline(res.data);
      } else {
        setStatusMessage({ type: "error", text: res.message || "Failed to create pipeline." });
      }
    } catch (err: unknown) {
      setStatusMessage({ type: "error", text: err instanceof Error ? err.message : "Create failed." });
    } finally {
      setCreating(false);
    }
  };

  const handleRunPipeline = async (id: string) => {
    setActionLoading("run");
    setStatusMessage(null);
    try {
      const res = await analyticsApi.triggerPipeline(id);
      if (res.success) {
        setStatusMessage({ type: "success", text: "Pipeline execution initiated." });
        await loadRuns(id);
      } else {
        setStatusMessage({ type: "error", text: res.message || "Failed to start pipeline." });
      }
    } finally {
      setActionLoading(null);
    }
  };

  const handleValidate = async (id: string) => {
    setActionLoading("validate");
    setStatusMessage(null);
    try {
      const res = await analyticsApi.validateEtlPipeline(id);
      if (res.success && res.data) {
        setValidationResult(res.data);
      } else {
        setStatusMessage({ type: "error", text: res.message || "Validation failed." });
      }
    } finally {
      setActionLoading(null);
    }
  };

  const handlePreview = async (id: string) => {
    setActionLoading("preview");
    setStatusMessage(null);
    try {
      const res = await analyticsApi.previewEtlPipeline(id);
      if (res.success && res.data) {
        setPreviewRows(res.data.preview_rows || res.data.rows || []);
      } else {
        setStatusMessage({ type: "error", text: res.message || "Preview failed." });
      }
    } finally {
      setActionLoading(null);
    }
  };

  const handleSaveTransformation = async () => {
    if (!selectedPipeline) return;
    setActionLoading("save");
    setStatusMessage(null);
    try {
      const res = await analyticsApi.updateEtlPipeline(selectedPipeline.id, {
        steps: selectedPipeline.steps || [],
      });
      if (res.success) {
        setStatusMessage({ type: "success", text: "Pipeline transformation steps saved." });
      } else {
        setStatusMessage({ type: "error", text: res.message || "Save failed." });
      }
    } finally {
      setActionLoading(null);
    }
  };

  const handleCancelRun = async (runId: string) => {
    setActionLoading(`cancel-${runId}`);
    try {
      await analyticsApi.cancelEtlRun(runId);
      if (selectedPipeline?.id) await loadRuns(selectedPipeline.id);
    } finally {
      setActionLoading(null);
    }
  };

  const handleRetryRun = async (runId: string) => {
    setActionLoading(`retry-${runId}`);
    try {
      await analyticsApi.retryEtlRun(runId);
      if (selectedPipeline?.id) await loadRuns(selectedPipeline.id);
    } finally {
      setActionLoading(null);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="ETL Pipelines"
        description="Build, validate, and execute Medallion transformations from Bronze to Silver and Gold."
        breadcrumbs={[{ label: "ETL" }]}
        actions={
          <div className="flex items-center gap-2.5">
            <ApiStatusBadge
              isLive={apiMeta.isLive}
              latencyMs={apiMeta.latencyMs}
              onRefresh={loadPipelines}
            />
            {canWriteAnalytics && (
              <button
                type="button"
                onClick={() => setCreateOpen(true)}
                disabled={datasets.length === 0}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-3.5 py-2 text-xs font-medium text-white transition-colors disabled:opacity-50"
              >
                <Plus className="h-3.5 w-3.5" />
                Create Pipeline
              </button>
            )}
          </div>
        }
      />

      {statusMessage && (
        <div
          className={`flex items-center justify-between rounded-lg border px-4 py-2.5 text-xs font-medium ${
            statusMessage.type === "success"
              ? "border-[#16A34A]/25 bg-[#16A34A]/8 text-[#16A34A]"
              : "border-[#DC2626]/25 bg-[#DC2626]/8 text-[#DC2626]"
          }`}
        >
          <span>{statusMessage.text}</span>
          <button type="button" onClick={() => setStatusMessage(null)} aria-label="Dismiss">
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Medallion ETL Stage Flow */}
      <div className="rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]">
        <div className="flex items-center justify-between flex-wrap gap-2">
          {ETL_STAGES.map((stage, idx) => (
            <React.Fragment key={stage}>
              <div className="flex items-center gap-2 rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3 py-2 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                <span className="h-5 w-5 rounded-full bg-[#4F46E5]/10 text-[#4F46E5] text-[10px] font-semibold flex items-center justify-center">
                  {idx + 1}
                </span>
                <span className="text-xs font-medium text-[#111827] dark:text-white">{stage}</span>
              </div>
              {idx < ETL_STAGES.length - 1 && (
                <ArrowRight className="h-3.5 w-3.5 text-[#98A2B3] hidden sm:block" />
              )}
            </React.Fragment>
          ))}
        </div>
      </div>

      {error ? (
        <ErrorState message={error} onRetry={loadPipelines} />
      ) : loading ? (
        <LoadingState message="Loading ETL pipelines..." rows={4} />
      ) : pipelines.length === 0 ? (
        <EmptyState
          icon={<GitBranch className="h-5 w-5" />}
          title="No ETL pipelines yet"
          description={
            datasets.length > 0
              ? "Create your first transformation pipeline to clean and promote datasets into Silver or Gold layers."
              : "Upload a source dataset first, then create an ETL pipeline to transform it."
          }
          actionLabel={datasets.length > 0 && canWriteAnalytics ? "Create Pipeline" : "Upload Dataset"}
          actionHref={datasets.length === 0 ? "/dashboard/datasets" : undefined}
          onAction={datasets.length > 0 && canWriteAnalytics ? () => setCreateOpen(true) : undefined}
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Pipeline List */}
          <div className="lg:col-span-4 space-y-2.5">
            {pipelines.map((pipe) => {
              const selected = selectedPipeline?.id === pipe.id;
              return (
                <button
                  key={pipe.id}
                  type="button"
                  onClick={() => setSelectedPipeline(pipe)}
                  className={`w-full text-left rounded-xl border p-4 transition-colors ${
                    selected
                      ? "border-[#4F46E5] bg-[#4F46E5]/[0.04]"
                      : "border-[#E7EAF0] bg-white hover:border-[#D0D5DD] dark:border-[#1F2937] dark:bg-[#111827]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-[#111827] dark:text-white truncate">
                      {pipe.name}
                    </span>
                    <span className="rounded-full bg-[#0EA5A4]/10 text-[#0EA5A4] px-2 py-0.5 text-[10px] font-medium uppercase">
                      {pipe.destination_layer || "silver"}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-[#667085] line-clamp-1">
                    {pipe.description || "Medallion transformation pipeline"}
                  </p>
                </button>
              );
            })}
          </div>

          {/* Pipeline Detail & Controls */}
          {selectedPipeline && (
            <div className="lg:col-span-8 space-y-4">
              <div className="rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-5 dark:border-[#1F2937] dark:bg-[#111827]">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-[#E7EAF0] dark:border-[#1F2937]">
                  <div>
                    <h2 className="text-base font-semibold text-[#111827] dark:text-white">
                      {selectedPipeline.name}
                    </h2>
                    <p className="text-xs text-[#667085] mt-0.5">
                      Target Layer: <span className="font-medium capitalize">{selectedPipeline.destination_layer || "silver"}</span>
                    </p>
                  </div>

                  {canWriteAnalytics && (
                    <div className="flex items-center gap-2 flex-wrap">
                      <button
                        type="button"
                        onClick={() => handleValidate(selectedPipeline.id)}
                        disabled={actionLoading !== null}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white px-3 py-1.5 text-xs font-medium text-[#344054] hover:bg-[#F7F8FC] disabled:opacity-50 dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
                      >
                        <ShieldCheck className="h-3.5 w-3.5 text-[#0EA5A4]" />
                        Validate
                      </button>
                      <button
                        type="button"
                        onClick={() => handlePreview(selectedPipeline.id)}
                        disabled={actionLoading !== null}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white px-3 py-1.5 text-xs font-medium text-[#344054] hover:bg-[#F7F8FC] disabled:opacity-50 dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
                      >
                        <Eye className="h-3.5 w-3.5" />
                        Preview
                      </button>
                      <button
                        type="button"
                        onClick={handleSaveTransformation}
                        disabled={actionLoading !== null}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white px-3 py-1.5 text-xs font-medium text-[#344054] hover:bg-[#F7F8FC] disabled:opacity-50 dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
                      >
                        <Save className="h-3.5 w-3.5" />
                        Save Transformation
                      </button>
                      <button
                        type="button"
                        onClick={() => handleRunPipeline(selectedPipeline.id)}
                        disabled={actionLoading !== null}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-3.5 py-1.5 text-xs font-medium text-white disabled:opacity-50"
                      >
                        {actionLoading === "run" ? (
                          <RotateCw className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Play className="h-3.5 w-3.5" />
                        )}
                        Run Pipeline
                      </button>
                    </div>
                  )}
                </div>

                {/* Steps */}
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#667085]">
                    Configured Transformation Steps
                  </h3>
                  {(selectedPipeline.steps || []).length === 0 ? (
                    <p className="text-xs text-[#667085] py-2">No explicit steps configured.</p>
                  ) : (
                    <div className="space-y-2">
                      {(selectedPipeline.steps || []).map((step: any, i: number) => (
                        <div
                          key={i}
                          className="flex items-center justify-between rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3.5 py-2.5 text-xs dark:border-[#1F2937] dark:bg-[#0B0F19]"
                        >
                          <div className="flex items-center gap-2.5">
                            <span className="h-5 w-5 rounded bg-[#4F46E5]/10 text-[#4F46E5] font-semibold flex items-center justify-center text-[11px]">
                              {i + 1}
                            </span>
                            <span className="font-mono font-medium text-[#111827] dark:text-white">
                              {step.type || step.operation}
                            </span>
                          </div>
                          <span className="text-[11px] text-[#667085] font-mono">
                            {JSON.stringify(step.parameters || step.params || {})}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {validationResult && (
                  <div className="rounded-lg border border-[#0EA5A4]/30 bg-[#0EA5A4]/5 p-3 text-xs space-y-1">
                    <p className="font-semibold text-[#0EA5A4]">
                      Validation: {validationResult.is_valid ? "Passed" : "Issues Found"}
                    </p>
                    {validationResult.errors?.length > 0 && (
                      <p className="text-[#DC2626]">
                        {validationResult.errors.map((e: any) => e.message || String(e)).join("; ")}
                      </p>
                    )}
                    {validationResult.warnings?.length > 0 && (
                      <p className="text-[#D97706]">
                        {validationResult.warnings.map((w: any) => w.message || String(w)).join("; ")}
                      </p>
                    )}
                  </div>
                )}

                {previewRows && (
                  <div className="overflow-x-auto rounded-lg border border-[#E7EAF0] dark:border-[#1F2937]">
                    <table className="w-full text-left text-xs font-mono">
                      <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085]">
                        <tr>
                          {previewRows[0] &&
                            Object.keys(previewRows[0]).map((k) => (
                              <th key={k} className="px-3 py-2">{k}</th>
                            ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#E7EAF0]">
                        {previewRows.slice(0, 8).map((row, idx) => (
                          <tr key={idx}>
                            {Object.values(row).map((val: any, cIdx) => (
                              <td key={cIdx} className="px-3 py-2 text-[#344054]">
                                {val === null ? "null" : String(val)}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {/* Execution Runs & Logs */}
                <div className="pt-4 border-t border-[#E7EAF0] space-y-3 dark:border-[#1F2937]">
                  <div className="flex items-center gap-2">
                    <Terminal className="h-4 w-4 text-[#667085]" />
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[#667085]">
                      Execution Runs &amp; Results
                    </h3>
                  </div>

                  {runs.length === 0 ? (
                    <p className="text-xs text-[#667085] py-3">
                      No execution runs recorded for this pipeline yet. Click &ldquo;Run Pipeline&rdquo; to execute.
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {runs.map((run) => (
                        <div
                          key={run.id}
                          className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3.5 py-2.5 text-xs dark:border-[#1F2937] dark:bg-[#0B0F19]"
                        >
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="font-mono font-medium text-[#111827] dark:text-white">
                                {run.id.slice(0, 8)}
                              </span>
                              <span
                                className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${
                                  run.status === "completed" || run.status === "success"
                                    ? "bg-[#16A34A]/10 text-[#16A34A]"
                                    : run.status === "failed"
                                    ? "bg-[#DC2626]/10 text-[#DC2626]"
                                    : "bg-[#4F46E5]/10 text-[#4F46E5]"
                                }`}
                              >
                                {run.status}
                              </span>
                            </div>
                            <p className="text-[11px] text-[#667085] mt-0.5">
                              {run.total_rows_out !== undefined && run.total_rows_out !== null
                                ? `${run.total_rows_out} rows processed`
                                : "Queued"}
                              {run.error_message ? ` · ${run.error_message}` : ""}
                            </p>
                          </div>

                          <div className="flex items-center gap-2">
                            {(run.status === "running" || run.status === "queued") && canWriteAnalytics && (
                              <button
                                type="button"
                                onClick={() => handleCancelRun(run.id)}
                                disabled={actionLoading === `cancel-${run.id}`}
                                className="inline-flex items-center gap-1 rounded border border-[#DC2626]/30 px-2.5 py-1 text-[11px] font-medium text-[#DC2626] hover:bg-[#DC2626]/5"
                              >
                                <Square className="h-3 w-3" />
                                Stop
                              </button>
                            )}
                            {(run.status === "failed" || run.status === "cancelled") && canWriteAnalytics && (
                              <button
                                type="button"
                                onClick={() => handleRetryRun(run.id)}
                                disabled={actionLoading === `retry-${run.id}`}
                                className="inline-flex items-center gap-1 rounded border border-[#4F46E5]/30 px-2.5 py-1 text-[11px] font-medium text-[#4F46E5] hover:bg-[#4F46E5]/5"
                              >
                                <RotateCw className="h-3 w-3" />
                                Retry
                              </button>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Create Pipeline Modal */}
      {createOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#111827]/30 backdrop-blur-[2px]"
          onClick={() => setCreateOpen(false)}
        >
          <div
            className="w-full max-w-md rounded-xl border border-[#E7EAF0] bg-white p-6 shadow-xl space-y-4 dark:border-[#374151] dark:bg-[#111827]"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-[#111827] dark:text-white">
                Create ETL Pipeline
              </h3>
              <button type="button" onClick={() => setCreateOpen(false)} aria-label="Close">
                <X className="h-4 w-4 text-[#667085]" />
              </button>
            </div>
            <form onSubmit={handleCreatePipeline} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">
                  Pipeline Name *
                </label>
                <input
                  type="text"
                  required
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="e.g., Cleanse & Promote to Silver"
                  className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-sm text-[#111827] placeholder:text-[#98A2B3] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">
                  Source Dataset *
                </label>
                <select
                  value={newSourceId}
                  onChange={(e) => setNewSourceId(e.target.value)}
                  className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-xs text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                >
                  {datasets.map((ds) => (
                    <option key={ds.id} value={ds.id}>{ds.name}</option>
                  ))}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">
                    Target Layer
                  </label>
                  <select
                    value={newDestLayer}
                    onChange={(e) => setNewDestLayer(e.target.value as "silver" | "gold")}
                    className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-xs text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                  >
                    <option value="silver">Silver</option>
                    <option value="gold">Gold</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">
                    Initial Step
                  </label>
                  <select
                    value={newOp}
                    onChange={(e) => setNewOp(e.target.value)}
                    className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-xs text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                  >
                    <option value="deduplicate">Deduplicate Rows</option>
                    <option value="handle_missing">Drop Missing Rows</option>
                    <option value="normalize_strings">Normalize Strings</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">
                  Description
                </label>
                <input
                  type="text"
                  value={newDesc}
                  onChange={(e) => setNewDesc(e.target.value)}
                  placeholder="Optional pipeline description"
                  className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-sm text-[#111827] placeholder:text-[#98A2B3] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setCreateOpen(false)}
                  className="rounded-lg border border-[#D0D5DD] bg-white px-3.5 py-2 text-xs font-medium text-[#344054] hover:bg-[#F7F8FC] dark:border-[#374151] dark:bg-[#111827] dark:text-[#D1D5DB]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating || !newName.trim()}
                  className="rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-4 py-2 text-xs font-medium text-white disabled:opacity-50"
                >
                  {creating ? "Creating..." : "Create Pipeline"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
