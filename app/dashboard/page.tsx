"use client";

import * as React from "react";
import Link from "next/link";
import {
  Database,
  ShieldCheck,
  Activity,
  Sparkles,
  ArrowUpRight,
  UploadCloud,
  GitBranch,
  BarChart3,
  AlertTriangle,
  TrendingUp,
  CheckCircle2,
  XCircle,
  Loader2,
  Clock,
  FileText,
  Brain,
  ArrowRight,
  Layers,
} from "lucide-react";
import { analyticsApi, type Dataset, type AIInsightItem } from "@/lib/api/analytics-client";
import type { BackgroundJob } from "@/lib/api/types";
import { useWorkspace } from "@/lib/workspace/workspace-context";
import { ApiStatusBadge } from "@/components/dashboard/api-status-badge";
import { EmptyState } from "@/components/dashboard/empty-state";
import { LoadingState } from "@/components/dashboard/loading-state";

type MedallionStageId = "upload" | "bronze" | "silver" | "gold" | "analytics" | "intelligence";

function getGreeting(): string {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

export default function DashboardOverviewPage() {
  const { user, activeWorkspace, activeWorkspaceId, loading: wsLoading, canWriteAnalytics } = useWorkspace();
  const [datasets, setDatasets] = React.useState<Dataset[]>([]);
  const [jobs, setJobs] = React.useState<BackgroundJob[]>([]);
  const [insights, setInsights] = React.useState<AIInsightItem[]>([]);
  const [reportsCount, setReportsCount] = React.useState<number>(0);
  const [loading, setLoading] = React.useState(true);
  const [apiMeta, setApiMeta] = React.useState<{ isLive: boolean; latencyMs?: number }>({
    isLive: false,
  });
  const [selectedStage, setSelectedStage] = React.useState<MedallionStageId>("upload");

  const loadWorkspaceOverview = React.useCallback(async () => {
    if (wsLoading) return;
    setLoading(true);
    try {
      const [dsRes, jobsRes, repRes] = await Promise.all([
        analyticsApi.getDatasets(activeWorkspaceId || undefined),
        analyticsApi.getJobs(activeWorkspaceId || undefined),
        activeWorkspaceId
          ? analyticsApi.getReports(activeWorkspaceId).catch(() => ({ success: false, data: { items: [], total: 0 } }))
          : Promise.resolve({ success: false, data: { items: [], total: 0 } }),
      ]);

      const dsList = dsRes.data || [];
      setDatasets(dsList);
      setJobs(jobsRes.data || []);
      setReportsCount(repRes.data?.total || repRes.data?.items?.length || 0);
      setApiMeta({ isLive: dsRes.isLive, latencyMs: dsRes.latencyMs });

      if (dsList.length > 0) {
        const insRes = await analyticsApi.getDatasetInsights(dsList[0].id).catch(() => ({ success: false, data: [] }));
        setInsights(insRes.data || []);
      } else {
        setInsights([]);
      }
    } finally {
      setLoading(false);
    }
  }, [activeWorkspaceId, wsLoading]);

  React.useEffect(() => {
    if (!wsLoading) {
      void loadWorkspaceOverview();
    }
  }, [wsLoading, loadWorkspaceOverview]);

  const firstName = user?.user?.full_name?.split(" ")[0] || "Analyst";
  const totalRecords = datasets.reduce((acc, d) => acc + (d.rows || 0), 0);
  const checkedScores = datasets.map((d) => d.qualityScore).filter((score): score is number => score !== null);
  const avgQuality =
    checkedScores.length > 0
      ? (checkedScores.reduce((acc, score) => acc + score, 0) / checkedScores.length).toFixed(1)
      : null;
  const activeJobsCount = jobs.filter((j) => j.status === "Running" || j.status === "Queued").length;

  const bronzeCount = datasets.filter((d) => d.tier === "Bronze").length;
  const silverCount = datasets.filter((d) => d.tier === "Silver").length;
  const goldCount = datasets.filter((d) => d.tier === "Gold").length;

  const medallionStages: Array<{
    id: MedallionStageId;
    label: string;
    count: string;
    status: string;
    description: string;
    href: string;
    actionLabel: string;
  }> = [
    {
      id: "upload",
      label: "Upload",
      count: `${datasets.length} ingested`,
      status: datasets.length > 0 ? "Active" : "Ready",
      description: "Ingest CSV, Excel, JSON, or Parquet files into isolated workspace storage.",
      href: "/dashboard/datasets",
      actionLabel: "Open Datasets",
    },
    {
      id: "bronze",
      label: "Bronze",
      count: `${bronzeCount} tables`,
      status: bronzeCount > 0 ? "Populated" : "Empty",
      description: "Raw immutable ingestion layer preserving original schema and source lineage.",
      href: "/dashboard/datasets",
      actionLabel: "Inspect Bronze",
    },
    {
      id: "silver",
      label: "Silver",
      count: `${silverCount} tables`,
      status: silverCount > 0 ? "Validated" : "Pending ETL",
      description: "Cleaned, deduplicated, and quality-checked records ready for modeling.",
      href: "/dashboard/etl",
      actionLabel: "Open ETL",
    },
    {
      id: "gold",
      label: "Gold",
      count: `${goldCount} marts`,
      status: goldCount > 0 ? "Curated" : "Pending ETL",
      description: "Aggregated business-ready feature tables and executive analytical marts.",
      href: "/dashboard/etl",
      actionLabel: "Configure Gold",
    },
    {
      id: "analytics",
      label: "Analytics",
      count: `${datasets.length} ready`,
      status: datasets.length > 0 ? "Available" : "Awaiting Data",
      description: "Exploratory analysis, inferential statistics, ML training, and forecasting.",
      href: "/dashboard/exploration",
      actionLabel: "Launch EDA",
    },
    {
      id: "intelligence",
      label: "Intelligence",
      count: `${insights.length} insights`,
      status: insights.length > 0 ? "Generated" : "Ready",
      description: "Evidence-grounded AI explanations, Ask Data, and executive reports.",
      href: "/dashboard/ai-insights",
      actionLabel: "View AI Insights",
    },
  ];

  const currentStage = medallionStages.find((s) => s.id === selectedStage) || medallionStages[0];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-[28px] leading-[1.2] font-semibold tracking-tight text-[#111827] dark:text-[#F9FAFB]">
            {getGreeting()}, {firstName}
          </h1>
          <p className="mt-1 text-sm text-[#667085] dark:text-[#9CA3AF]">
            Here&apos;s what&apos;s happening across{" "}
            <span className="font-medium text-[#111827] dark:text-white">
              {activeWorkspace?.name || "your workspace"}
            </span>
            .
          </p>
        </div>
        <div className="flex items-center gap-2.5 flex-wrap">
          <ApiStatusBadge
            isLive={apiMeta.isLive}
            latencyMs={apiMeta.latencyMs}
            onRefresh={loadWorkspaceOverview}
          />
          {canWriteAnalytics && (
            <Link
              href="/dashboard/datasets"
              className="inline-flex items-center gap-2 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-4 py-2 text-xs font-medium text-white transition-colors shadow-xs"
            >
              <UploadCloud className="h-3.5 w-3.5" />
              Upload Dataset
            </Link>
          )}
        </div>
      </div>

      {loading ? (
        <LoadingState message="Loading workspace telemetry..." rows={4} />
      ) : (
        <>
          {/* Data Health Summary Strip */}
          <section aria-label="Workspace Data Health">
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-[#667085]">Total Datasets</span>
                  <Database className="h-4 w-4 text-[#4F46E5]" />
                </div>
                <p className="mt-2 text-2xl font-semibold tracking-tight text-[#111827] dark:text-white">
                  {datasets.length}
                </p>
                <p className="mt-1 text-xs text-[#667085]">
                  {totalRecords > 0 ? `${totalRecords.toLocaleString()} total records` : "No records ingested yet"}
                </p>
              </div>

              <div className="rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-[#667085]">Data Quality Score</span>
                  <ShieldCheck className="h-4 w-4 text-[#0EA5A4]" />
                </div>
                <p className="mt-2 text-2xl font-semibold tracking-tight text-[#111827] dark:text-white">
                  {avgQuality ? `${avgQuality}%` : "—"}
                </p>
                <p className="mt-1 text-xs text-[#667085]">
                  {avgQuality ? `Average of ${checkedScores.length} checked dataset${checkedScores.length === 1 ? "" : "s"}` : "Run a quality check"}
                </p>
              </div>

              <div className="rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-[#667085]">Cluster &amp; ETL Jobs</span>
                  <Activity className="h-4 w-4 text-[#4F46E5]" />
                </div>
                <p className="mt-2 text-2xl font-semibold tracking-tight text-[#111827] dark:text-white">
                  {jobs.length}
                </p>
                <p className="mt-1 text-xs text-[#667085]">
                  {activeJobsCount > 0 ? `${activeJobsCount} currently running` : "No active jobs running"}
                </p>
              </div>

              <div className="rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-[#667085]">Reports &amp; Insights</span>
                  <FileText className="h-4 w-4 text-[#0EA5A4]" />
                </div>
                <p className="mt-2 text-2xl font-semibold tracking-tight text-[#111827] dark:text-white">
                  {reportsCount + insights.length}
                </p>
                <p className="mt-1 text-xs text-[#667085]">
                  {reportsCount} reports · {insights.length} AI findings
                </p>
              </div>
            </div>
          </section>

          {/* Interactive Medallion Data Journey */}
          <section className="rounded-xl border border-[#E7EAF0] bg-white p-5 dark:border-[#1F2937] dark:bg-[#111827]">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="text-base font-semibold text-[#111827] dark:text-white">
                  Medallion Data Journey
                </h2>
                <p className="text-xs text-[#667085]">
                  Click any stage to inspect real workspace pipeline status and jump to tools.
                </p>
              </div>
              <Link
                href="/dashboard/etl"
                className="text-xs font-medium text-[#4F46E5] hover:text-[#4338CA] inline-flex items-center gap-1"
              >
                ETL Workflows <ArrowUpRight className="h-3.5 w-3.5" />
              </Link>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
              {medallionStages.map((stage, idx) => {
                const isSelected = stage.id === selectedStage;
                return (
                  <button
                    key={stage.id}
                    type="button"
                    onClick={() => setSelectedStage(stage.id)}
                    className={`relative text-left rounded-lg border p-3 transition-all ${
                      isSelected
                        ? "border-[#4F46E5] bg-[#4F46E5]/[0.04] ring-1 ring-[#4F46E5]/20"
                        : "border-[#E7EAF0] bg-[#F7F8FC] hover:border-[#D0D5DD] dark:border-[#1F2937] dark:bg-[#0B0F19]"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-[#667085]">
                        0{idx + 1}
                      </span>
                      <span
                        className={`h-2 w-2 rounded-full ${
                          stage.status === "Active" ||
                          stage.status === "Populated" ||
                          stage.status === "Validated" ||
                          stage.status === "Curated" ||
                          stage.status === "Available" ||
                          stage.status === "Generated"
                            ? "bg-[#16A34A]"
                            : "bg-[#D0D5DD]"
                        }`}
                      />
                    </div>
                    <p className="mt-1.5 text-sm font-semibold text-[#111827] dark:text-white">
                      {stage.label}
                    </p>
                    <p className="mt-0.5 text-xs text-[#0EA5A4] font-medium">{stage.count}</p>
                  </button>
                );
              })}
            </div>

            <div className="mt-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-4 py-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
              <div className="space-y-0.5">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold text-[#111827] dark:text-white">
                    {currentStage.label} Stage
                  </span>
                  <span className="rounded-full bg-white border border-[#E7EAF0] px-2 py-0.5 text-[11px] font-medium text-[#667085] dark:bg-[#111827] dark:border-[#374151]">
                    {currentStage.status}
                  </span>
                </div>
                <p className="text-xs text-[#667085]">{currentStage.description}</p>
              </div>
              <Link
                href={currentStage.href}
                className="inline-flex items-center gap-1.5 rounded-lg bg-white border border-[#E7EAF0] hover:border-[#4F46E5] px-3 py-1.5 text-xs font-medium text-[#111827] hover:text-[#4F46E5] transition-colors shrink-0 dark:bg-[#111827] dark:border-[#374151] dark:text-white"
              >
                {currentStage.actionLabel}
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </section>

          {/* Main Analytical Grid: Datasets Overview + Intelligence + Activity */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Left 2 Columns: Workspace Datasets & Quality Bar */}
            <div className="lg:col-span-2 space-y-6">
              <div className="rounded-xl border border-[#E7EAF0] bg-white p-5 dark:border-[#1F2937] dark:bg-[#111827]">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h2 className="text-base font-semibold text-[#111827] dark:text-white">
                      Workspace Datasets
                    </h2>
                    <p className="text-xs text-[#667085]">
                      Live quality &amp; record distribution across ingested tables
                    </p>
                  </div>
                  <Link
                    href="/dashboard/datasets"
                    className="text-xs font-medium text-[#4F46E5] hover:text-[#4338CA]"
                  >
                    View all →
                  </Link>
                </div>

                {datasets.length === 0 ? (
                  <EmptyState
                    icon={<Database className="h-5 w-5" />}
                    title="No datasets yet"
                    description="Upload your first CSV, Excel, JSON, or Parquet dataset to start profiling, running ML, and generating AI insights."
                    actionLabel={canWriteAnalytics ? "Upload Dataset" : undefined}
                    actionHref="/dashboard/datasets"
                  />
                ) : (
                  <div className="space-y-3">
                    {datasets.slice(0, 5).map((ds) => (
                      <div
                        key={ds.id}
                        className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-lg border border-[#E7EAF0] bg-[#F7F8FC]/60 px-4 py-3 hover:border-[#D0D5DD] transition-colors dark:border-[#1F2937] dark:bg-[#0B0F19]"
                      >
                        <div className="min-w-0">
                          <div className="flex items-center gap-2">
                            <Link
                              href={`/dashboard/datasets?dataset=${encodeURIComponent(ds.id)}`}
                              className="text-sm font-semibold text-[#111827] hover:text-[#4F46E5] truncate dark:text-white"
                            >
                              {ds.name}
                            </Link>
                            <span className="rounded-md bg-white border border-[#E7EAF0] px-1.5 py-0.5 text-[10px] font-medium text-[#667085] dark:bg-[#111827] dark:border-[#374151]">
                              {ds.tier}
                            </span>
                          </div>
                          <p className="text-xs text-[#667085] mt-0.5">
                            {ds.rows.toLocaleString()} rows · {ds.columns} columns · {ds.format}
                          </p>
                        </div>

                        <div className="flex items-center gap-4 shrink-0">
                          <div className="w-28">
                            <div className="flex items-center justify-between text-[11px] mb-1">
                              <span className="text-[#667085]">Quality</span>
                              <span className="font-semibold text-[#0EA5A4]">{ds.qualityScore === null ? "Not checked" : `${ds.qualityScore}%`}</span>
                            </div>
                            <div className="h-1.5 w-full rounded-full bg-[#E7EAF0] dark:bg-[#1F2937] overflow-hidden">
                              <div
                                className="h-full rounded-full bg-[#0EA5A4]"
                                style={{ width: `${Math.min(100, Math.max(0, ds.qualityScore || 0))}%` }}
                              />
                            </div>
                          </div>

                          <Link
                            href={`/dashboard/exploration?dataset=${encodeURIComponent(ds.id)}`}
                            className="rounded-lg border border-[#E7EAF0] bg-white px-2.5 py-1.5 text-xs font-medium text-[#344054] hover:border-[#4F46E5] hover:text-[#4F46E5] transition-colors dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
                          >
                            Analyze
                          </Link>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Quick Analytics Modules */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {[
                  {
                    title: "Exploratory Data Analysis",
                    desc: "Distributions, correlations & scatter plots",
                    href: "/dashboard/exploration",
                    icon: <BarChart3 className="h-4 w-4 text-[#0EA5A4]" />,
                  },
                  {
                    title: "Anomaly Detection",
                    desc: "Isolation Forest & Z-score outlier scans",
                    href: "/dashboard/anomalies",
                    icon: <AlertTriangle className="h-4 w-4 text-[#D97706]" />,
                  },
                  {
                    title: "Model Lab (AutoML)",
                    desc: "Train, compare & evaluate predictive models",
                    href: "/dashboard/machine-learning",
                    icon: <Brain className="h-4 w-4 text-[#4F46E5]" />,
                  },
                  {
                    title: "Time-Series Forecasting",
                    desc: "Multi-horizon predictions with confidence bands",
                    href: "/dashboard/forecasting",
                    icon: <TrendingUp className="h-4 w-4 text-[#0EA5A4]" />,
                  },
                ].map((mod) => (
                  <Link
                    key={mod.href}
                    href={mod.href}
                    className="group flex items-start gap-3 rounded-xl border border-[#E7EAF0] bg-white p-4 hover:border-[#4F46E5]/40 transition-colors dark:border-[#1F2937] dark:bg-[#111827]"
                  >
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#F7F8FC] border border-[#E7EAF0] dark:bg-[#1A2234] dark:border-[#374151]">
                      {mod.icon}
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-[#111827] group-hover:text-[#4F46E5] dark:text-white">
                        {mod.title}
                      </p>
                      <p className="text-xs text-[#667085] mt-0.5">{mod.desc}</p>
                    </div>
                  </Link>
                ))}
              </div>
            </div>

            {/* Right Column: Intelligence & Recent Activity */}
            <div className="space-y-6">
              {/* Lumina Intelligence Panel */}
              <div className="rounded-xl border border-[#E7EAF0] bg-white p-5 dark:border-[#1F2937] dark:bg-[#111827]">
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2">
                    <Sparkles className="h-4 w-4 text-[#4F46E5]" />
                    <h2 className="text-sm font-semibold text-[#111827] dark:text-white">
                      Lumina Intelligence
                    </h2>
                  </div>
                  <Link
                    href="/dashboard/ai-insights"
                    className="text-xs font-medium text-[#4F46E5] hover:text-[#4338CA]"
                  >
                    Explore →
                  </Link>
                </div>

                {insights.length > 0 ? (
                  <div className="space-y-3">
                    {insights.slice(0, 2).map((ins) => (
                      <div
                        key={ins.id}
                        className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3.5 space-y-1.5 dark:border-[#1F2937] dark:bg-[#0B0F19]"
                      >
                        <div className="flex items-center justify-between">
                          <span className="text-[11px] font-semibold uppercase tracking-wide text-[#0EA5A4]">
                            {ins.category || "Finding"}
                          </span>
                          <span className="text-[11px] text-[#667085] capitalize">
                            {ins.evidence_strength ? `${ins.evidence_strength} evidence` : ""}
                          </span>
                        </div>
                        <p className="text-xs font-semibold text-[#111827] dark:text-white">
                          {ins.title}
                        </p>
                        <p className="text-xs text-[#667085] line-clamp-3 leading-relaxed">
                          {ins.summary || ins.details}
                        </p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="rounded-lg border border-dashed border-[#D0D5DD] p-4 text-center space-y-2 dark:border-[#374151]">
                    <p className="text-xs text-[#667085]">
                      {datasets.length > 0
                        ? "Generate evidence-grounded AI insights for your ingested datasets."
                        : "Upload a dataset to unlock evidence-grounded AI insights and Ask Data."}
                    </p>
                    <Link
                      href={datasets.length > 0 ? "/dashboard/ai-insights" : "/dashboard/datasets"}
                      className="inline-flex items-center gap-1.5 text-xs font-medium text-[#4F46E5] hover:underline"
                    >
                      {datasets.length > 0 ? "Generate Insights" : "Upload Dataset"} →
                    </Link>
                  </div>
                )}
              </div>

              {/* Recent Activity / Jobs */}
              <div className="rounded-xl border border-[#E7EAF0] bg-white p-5 dark:border-[#1F2937] dark:bg-[#111827]">
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2">
                    <Clock className="h-4 w-4 text-[#667085]" />
                    <h2 className="text-sm font-semibold text-[#111827] dark:text-white">
                      Recent Activity
                    </h2>
                  </div>
                  <Link
                    href="/dashboard/jobs"
                    className="text-xs font-medium text-[#4F46E5] hover:text-[#4338CA]"
                  >
                    All jobs →
                  </Link>
                </div>

                {jobs.length === 0 ? (
                  <p className="text-xs text-[#667085] py-4 text-center">
                    No recent execution jobs recorded in this workspace.
                  </p>
                ) : (
                  <div className="divide-y divide-[#E7EAF0] dark:divide-[#1F2937]">
                    {jobs.slice(0, 5).map((job) => (
                      <div key={job.id} className="py-2.5 flex items-center justify-between gap-2">
                        <div className="min-w-0">
                          <p className="text-xs font-medium text-[#111827] dark:text-white truncate">
                            {job.name}
                          </p>
                          <p className="text-[11px] text-[#667085]">{job.type}</p>
                        </div>
                        <span
                          className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-medium shrink-0 ${
                            job.status === "Success"
                              ? "bg-[#16A34A]/10 text-[#16A34A]"
                              : job.status === "Running"
                              ? "bg-[#4F46E5]/10 text-[#4F46E5]"
                              : job.status === "Failed"
                              ? "bg-[#DC2626]/10 text-[#DC2626]"
                              : "bg-[#F1F4F9] text-[#667085]"
                          }`}
                        >
                          {job.status === "Success" && <CheckCircle2 className="h-3 w-3" />}
                          {job.status === "Running" && <Loader2 className="h-3 w-3 animate-spin" />}
                          {job.status === "Failed" && <XCircle className="h-3 w-3" />}
                          {job.status}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
