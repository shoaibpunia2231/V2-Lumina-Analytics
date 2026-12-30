"use client";

import * as React from "react";
import Link from "next/link";
import { PageHeader } from "@/components/dashboard/page-header";
import { ApiStatusBadge } from "@/components/dashboard/api-status-badge";
import { LoadingState } from "@/components/dashboard/loading-state";
import { ErrorState } from "@/components/dashboard/error-state";
import { EmptyState } from "@/components/dashboard/empty-state";
import {
  analyticsApi,
  type Dataset,
  type AIInsightItem,
  type ExecutiveSummaryItem,
} from "@/lib/api/analytics-client";
import { useWorkspace } from "@/lib/workspace/workspace-context";
import {
  Sparkles,
  RotateCw,
  CheckCircle2,
  ArrowRight,
  FileText,
} from "lucide-react";

export default function AiInsightsPage() {
  const { activeWorkspaceId, canWriteAnalytics } = useWorkspace();
  const [datasets, setDatasets] = React.useState<Dataset[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = React.useState<string>("");
  const [activeTab, setActiveTab] = React.useState<"insights" | "executive_summary">("insights");
  const [categoryFilter, setCategoryFilter] = React.useState<string>("all");
  const [summaryStyle, setSummaryStyle] = React.useState<string>("executive");

  const [insights, setInsights] = React.useState<AIInsightItem[]>([]);
  const [executiveSummary, setExecutiveSummary] = React.useState<ExecutiveSummaryItem | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [isGenerating, setIsGenerating] = React.useState(false);
  const [isLoadingSummary, setIsLoadingSummary] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [apiMeta, setApiMeta] = React.useState<{ isLive: boolean; latencyMs?: number }>({
    isLive: false,
  });

  React.useEffect(() => {
    let active = true;
    async function loadInitial() {
      setLoading(true);
      const dsRes = await analyticsApi.getDatasets(activeWorkspaceId || undefined);
      if (!active) return;
      const list = dsRes.data || [];
      setDatasets(list);
      if (list.length > 0) {
        setSelectedDatasetId(list[0].id);
      }
      setLoading(false);
    }
    void loadInitial();
    return () => {
      active = false;
    };
  }, [activeWorkspaceId]);

  React.useEffect(() => {
    if (!selectedDatasetId) return;
    let active = true;
    async function fetchDatasetData() {
      setIsGenerating(true);
      const cat = categoryFilter === "all" ? undefined : categoryFilter;
      const res = await analyticsApi.getDatasetInsights(selectedDatasetId, cat);
      if (!active) return;
      setApiMeta({ isLive: res.isLive, latencyMs: res.latencyMs });
      if (!res.success || res.data.length > 0 || cat || !canWriteAnalytics) {
        // An empty category stays empty: generating again would replace all insights.
        setInsights(res.data);
        setError(res.success ? null : res.message || "The insights could not be loaded.");
      } else {
        const genRes = await analyticsApi.generateDatasetInsights(selectedDatasetId);
        if (!active) return;
        setInsights(genRes.data || []);
        setError(genRes.success ? null : genRes.message || "The insights could not be generated.");
      }
      setIsGenerating(false);

      const sumRes = await analyticsApi.getLatestExecutiveSummary(selectedDatasetId, summaryStyle);
      if (active) setExecutiveSummary(sumRes.data || null);
    }
    void fetchDatasetData();
    return () => {
      active = false;
    };
  }, [selectedDatasetId, categoryFilter, summaryStyle, canWriteAnalytics]);

  const handleRegenerateInsights = async () => {
    if (!selectedDatasetId) return;
    setIsGenerating(true);
    const res = await analyticsApi.generateDatasetInsights(selectedDatasetId);
    setApiMeta({ isLive: res.isLive, latencyMs: res.latencyMs });
    if (res.success) setInsights(res.data);
    setError(res.success ? null : res.message || "The insights could not be generated.");
    setIsGenerating(false);
  };

  const handleGenerateSummary = async () => {
    if (!selectedDatasetId) return;
    setIsLoadingSummary(true);
    const res = await analyticsApi.generateExecutiveSummary(selectedDatasetId, summaryStyle);
    setApiMeta({ isLive: res.isLive, latencyMs: res.latencyMs });
    if (res.data) setExecutiveSummary(res.data);
    setError(res.success ? null : res.message || "The summary could not be generated.");
    setIsLoadingSummary(false);
  };

  const currentDataset = datasets.find((d) => d.id === selectedDatasetId);

  if (!loading && datasets.length === 0) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="AI Insights"
          description="Evidence-grounded findings backed by computed analytics and ML results."
          breadcrumbs={[{ label: "AI Insights" }]}
        />
        <EmptyState
          icon={<Sparkles className="h-5 w-5" />}
          title="No datasets yet"
          description="Upload a dataset to generate evidence-grounded AI insights and executive summaries."
          actionLabel="Upload Dataset"
          actionHref="/dashboard/datasets"
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Insights"
        description="Evidence-based intelligence distinguishing computed dataset statistics from AI-generated explanations."
        breadcrumbs={[{ label: "AI Insights" }]}
        actions={
          <div className="flex items-center gap-2.5 flex-wrap">
            <ApiStatusBadge isLive={apiMeta.isLive} latencyMs={apiMeta.latencyMs} />
            {canWriteAnalytics && (
              <button
                type="button"
                onClick={handleRegenerateInsights}
                disabled={isGenerating}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-3.5 py-2 text-xs font-medium text-white disabled:opacity-50"
              >
                <RotateCw className={`h-3.5 w-3.5 ${isGenerating ? "animate-spin" : ""}`} />
                {isGenerating ? "Generating..." : "Refresh Insights"}
              </button>
            )}
          </div>
        }
      />

      {loading ? (
        <LoadingState message="Loading Lumina Intelligence..." rows={4} />
      ) : (
        <>
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]">
            <div className="flex items-center gap-3">
              <label className="text-xs font-medium text-[#667085]">Dataset:</label>
              <select
                value={selectedDatasetId}
                onChange={(e) => setSelectedDatasetId(e.target.value)}
                className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3 py-1.5 text-xs font-medium text-[#111827] dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              >
                {datasets.map((ds) => (
                  <option key={ds.id} value={ds.id}>{ds.name}</option>
                ))}
              </select>
            </div>

            <div className="flex rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-0.5 text-xs dark:border-[#374151] dark:bg-[#0B0F19]">
              <button
                type="button"
                onClick={() => setActiveTab("insights")}
                className={`rounded-md px-3 py-1 font-medium ${
                  activeTab === "insights" ? "bg-white text-[#4F46E5] shadow-xs dark:bg-[#111827]" : "text-[#667085]"
                }`}
              >
                Evidence Cards
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("executive_summary")}
                className={`rounded-md px-3 py-1 font-medium ${
                  activeTab === "executive_summary" ? "bg-white text-[#4F46E5] shadow-xs dark:bg-[#111827]" : "text-[#667085]"
                }`}
              >
                Executive Summary
              </button>
            </div>
          </div>

          {error && <ErrorState message={error} />}

          {activeTab === "insights" ? (
            <div className="space-y-4">
              {/* Category Filter */}
              <div className="flex flex-wrap gap-1.5">
                {[
                  { id: "all", label: "All" },
                  { id: "data_quality", label: "Data Quality" },
                  { id: "statistical", label: "Statistical" },
                  { id: "business", label: "Business" },
                  { id: "machine_learning", label: "ML" },
                  { id: "anomaly", label: "Anomalies" },
                  { id: "forecasting", label: "Forecasting" },
                ].map((cat) => (
                  <button
                    key={cat.id}
                    type="button"
                    onClick={() => setCategoryFilter(cat.id)}
                    className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                      categoryFilter === cat.id
                        ? "bg-[#4F46E5] text-white"
                        : "bg-white border border-[#E7EAF0] text-[#667085] hover:text-[#111827] dark:bg-[#111827] dark:border-[#374151]"
                    }`}
                  >
                    {cat.label}
                  </button>
                ))}
              </div>

              {isGenerating ? (
                <LoadingState message="Synthesizing evidence-grounded findings..." rows={4} />
              ) : insights.length === 0 ? (
                <EmptyState
                  icon={<Sparkles className="h-5 w-5" />}
                  title="No insights generated yet"
                  description="Click Refresh Insights to analyze dataset statistics and produce evidence-backed findings."
                  actionLabel={canWriteAnalytics ? "Generate Insights" : undefined}
                  onAction={canWriteAnalytics ? handleRegenerateInsights : undefined}
                />
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {insights.map((ins) => (
                    <div
                      key={ins.id}
                      className="rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-4 dark:border-[#1F2937] dark:bg-[#111827]"
                    >
                      <div className="flex items-center justify-between">
                        <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#4F46E5]">
                          <Sparkles className="h-3.5 w-3.5" />
                          Lumina Intelligence
                        </span>
                        <span className="rounded-full bg-[#0EA5A4]/10 text-[#0EA5A4] px-2.5 py-0.5 text-[11px] font-medium capitalize">
                          {ins.category?.replace("_", " ") || "Finding"}
                        </span>
                      </div>

                      <div>
                        <p className="text-[11px] font-semibold uppercase tracking-wider text-[#667085]">
                          What I found
                        </p>
                        <h3 className="mt-1 text-base font-semibold text-[#111827] dark:text-white">
                          {ins.title}
                        </h3>
                      </div>

                      <div>
                        <p className="text-[11px] font-semibold uppercase tracking-wider text-[#667085]">
                          Why &amp; Explanation
                        </p>
                        <p className="mt-1 text-sm text-[#344054] dark:text-[#D1D5DB] leading-relaxed">
                          {ins.summary || ins.details}
                        </p>
                      </div>

                      <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 space-y-1.5 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                        <p className="text-[11px] font-semibold uppercase tracking-wider text-[#667085]">
                          Supporting Evidence
                        </p>
                        <div className="grid grid-cols-2 gap-1.5 text-xs text-[#344054] dark:text-[#D1D5DB]">
                          <span className="inline-flex items-center gap-1.5">
                            <CheckCircle2 className="h-3.5 w-3.5 text-[#16A34A]" />
                            Dataset analyzed
                          </span>
                          <span className="inline-flex items-center gap-1.5">
                            <CheckCircle2 className="h-3.5 w-3.5 text-[#16A34A]" />
                            {`${(currentDataset?.rows ?? 0).toLocaleString()} records`}
                          </span>
                          <span className="inline-flex items-center gap-1.5">
                            <CheckCircle2 className="h-3.5 w-3.5 text-[#16A34A]" />
                            Computed analytics
                          </span>
                          <span className="inline-flex items-center gap-1.5">
                            <CheckCircle2 className="h-3.5 w-3.5 text-[#16A34A]" />
                            {ins.evidence_strength ? `${ins.evidence_strength} evidence` : "Evidence not rated"}
                          </span>
                        </div>
                      </div>

                      <div className="flex justify-end">
                        <Link
                          href={`/dashboard/exploration?dataset=${encodeURIComponent(selectedDatasetId)}`}
                          className="inline-flex items-center gap-1.5 text-xs font-medium text-[#4F46E5] hover:underline"
                        >
                          Explore Analysis <ArrowRight className="h-3.5 w-3.5" />
                        </Link>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="rounded-xl border border-[#E7EAF0] bg-white p-6 space-y-4 dark:border-[#1F2937] dark:bg-[#111827]">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-[#E7EAF0] dark:border-[#1F2937]">
                <div className="flex items-center gap-2">
                  <FileText className="h-4 w-4 text-[#4F46E5]" />
                  <h3 className="text-base font-semibold text-[#111827] dark:text-white">
                    Executive Summary
                  </h3>
                </div>
                <div className="flex items-center gap-2">
                  <select
                    value={summaryStyle}
                    onChange={(e) => setSummaryStyle(e.target.value)}
                    className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3 py-1.5 text-xs font-medium text-[#111827] dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                  >
                    <option value="executive">Executive Brief</option>
                    <option value="technical">Technical Summary</option>
                  </select>
                  {canWriteAnalytics && (
                    <button
                      type="button"
                      onClick={handleGenerateSummary}
                      disabled={isLoadingSummary}
                      className="rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-3.5 py-1.5 text-xs font-medium text-white disabled:opacity-50"
                    >
                      {isLoadingSummary ? "Generating..." : "Generate Summary"}
                    </button>
                  )}
                </div>
              </div>

              <p className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 text-xs text-[#667085] dark:border-[#1F2937] dark:bg-[#0B0F19] dark:text-[#9CA3AF]">
                A short text from the results stored so far. For the complete summary with charts and exports, open the{" "}
                <Link href={`/dashboard/executive-summary?dataset=${encodeURIComponent(selectedDatasetId)}`} className="font-medium text-[#4F46E5] hover:underline">
                  Executive Summary page
                </Link>
                .
              </p>

              {executiveSummary ? (
                <div className="space-y-3 text-sm text-[#344054] dark:text-[#D1D5DB] leading-relaxed break-words">
                  <p className="font-semibold text-[#111827] dark:text-white">
                    {executiveSummary.title}
                  </p>
                  <p className="whitespace-pre-line">{executiveSummary.content}</p>
                </div>
              ) : (
                <p className="text-xs text-[#667085] py-6 text-center">
                  Click &ldquo;Generate Summary&rdquo; to compile an evidence-grounded summary for this dataset.
                </p>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
