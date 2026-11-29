"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { PageHeader } from "@/components/dashboard/page-header";
import {
  FileText,
  ArrowRight,
  ArrowLeft,
  CheckCircle2,
  Sparkles,
  BarChart3,
  Layers,
  Database,
  FileSpreadsheet,
  FileCode,
  ShieldCheck,
  RefreshCw,
  Sliders,
} from "lucide-react";
import { analyticsApi, type Dataset } from "@/lib/api/analytics-client";
import { useWorkspace } from "@/lib/workspace/workspace-context";

const REPORT_TYPES = [
  { id: "dataset_analysis", title: "Dataset Analysis Report", desc: "Shape, column types, completeness, and key distributions.", icon: Database },
  { id: "statistical_analysis", title: "Statistical Analysis Report", desc: "Hypothesis tests, p-values, and correlation matrices.", icon: BarChart3 },
  { id: "machine_learning", title: "Machine Learning Report", desc: "Model leaderboard, metrics, and feature importances.", icon: Sliders },
  { id: "anomaly_detection", title: "Anomaly Detection Report", desc: "Outlier contamination rates and flagged records.", icon: ShieldCheck },
  { id: "forecasting", title: "Forecasting Report", desc: "Time-series projections and 95% confidence intervals.", icon: Layers },
  { id: "executive", title: "Executive Intelligence Report", desc: "Evidence-grounded summary for decision-makers.", icon: Sparkles },
  { id: "custom", title: "Custom Analytical Report", desc: "Choose custom sections and export parameters.", icon: FileText },
];

const AVAILABLE_SECTIONS = [
  { id: "cover", title: "Cover Page & Branding" },
  { id: "executive_summary", title: "AI Executive Summary" },
  { id: "dataset_overview", title: "Dataset Overview & Metadata" },
  { id: "data_quality", title: "Data Quality & Profiling" },
  { id: "eda", title: "Exploratory Data Analysis" },
  { id: "statistical_analysis", title: "Statistical Tests & Correlations" },
  { id: "machine_learning", title: "Machine Learning Leaderboard" },
  { id: "anomaly_detection", title: "Anomaly Detection Outliers" },
  { id: "forecasting", title: "Time-Series Forecasting" },
  { id: "ai_insights", title: "Automated AI Insights & Findings" },
  { id: "recommendations", title: "Strategic Recommendations" },
  { id: "methodology", title: "Governance Lineage & Methodology" },
];

export default function NewReportWizardPage() {
  const router = useRouter();
  const { activeWorkspaceId } = useWorkspace();
  const [currentStep, setCurrentStep] = React.useState(1);
  const [datasets, setDatasets] = React.useState<Dataset[]>([]);
  const [submitting, setSubmitting] = React.useState(false);

  const [title, setTitle] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [selectedDatasetId, setSelectedDatasetId] = React.useState("");
  const [reportType, setReportType] = React.useState("executive");
  const [selectedSections, setSelectedSections] = React.useState<string[]>([
    "cover",
    "executive_summary",
    "dataset_overview",
    "data_quality",
    "eda",
    "statistical_analysis",
    "ai_insights",
    "recommendations",
    "methodology",
  ]);
  const [includeCharts, setIncludeCharts] = React.useState(true);
  const [includeAiSummary, setIncludeAiSummary] = React.useState(true);
  const [includeAiInsights, setIncludeAiInsights] = React.useState(true);
  const [summaryStyle, setSummaryStyle] = React.useState("executive");
  const [outputFormat, setOutputFormat] = React.useState<"pdf" | "xlsx" | "csv">("pdf");

  React.useEffect(() => {
    analyticsApi.getDatasets(activeWorkspaceId || undefined).then((res) => {
      if (res.data && res.data.length > 0) {
        setDatasets(res.data);
        setSelectedDatasetId(res.data[0].id);
      }
    });
  }, [activeWorkspaceId]);

  const toggleSection = (secId: string) => {
    if (selectedSections.includes(secId)) {
      if (selectedSections.length > 1) {
        setSelectedSections((prev) => prev.filter((id) => id !== secId));
      }
    } else {
      setSelectedSections((prev) => [...prev, secId]);
    }
  };

  const handleFinish = async () => {
    if (!activeWorkspaceId) return;
    setSubmitting(true);
    try {
      const payload = {
        title: title.trim() || "Automated Analytics Report",
        description: description.trim() || undefined,
        dataset_id: selectedDatasetId || undefined,
        report_type: reportType,
        output_format: outputFormat,
        configuration: {
          sections: selectedSections.map((s, idx) => ({
            section_id: s,
            title: AVAILABLE_SECTIONS.find((sec) => sec.id === s)?.title || s,
            order: idx + 1,
            visible: true,
          })),
          include_ai_summary: includeAiSummary,
          include_ai_insights: includeAiInsights,
          include_charts: includeCharts,
          summary_type: summaryStyle,
        },
      };

      const createRes = await analyticsApi.createReport(activeWorkspaceId, payload);
      if (createRes.data && createRes.data.id) {
        const repId = createRes.data.id;
        await analyticsApi.generateReport(activeWorkspaceId, repId, outputFormat);
        router.push(`/dashboard/reports/${repId}`);
      }
    } catch (err) {
      console.error("Failed to generate report:", err);
      setSubmitting(false);
    }
  };

  const steps = ["Details", "Type", "Sections", "Charts", "AI Summary", "Format", "Review"];

  return (
    <div className="space-y-6 max-w-4xl mx-auto pb-12">
      <PageHeader
        title="New Report"
        description="Configure structured analytics reports with customizable sections and exports."
        breadcrumbs={[{ label: "Reports", href: "/dashboard/reports" }, { label: "New" }]}
        actions={
          <Link
            href="/dashboard/reports"
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-[#344054] bg-white hover:bg-[#F7F8FC] border border-[#E7EAF0] rounded-lg dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Reports
          </Link>
        }
      />

      {/* Stepper */}
      <div className="rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]">
        <div className="flex items-center justify-between">
          {steps.map((st, idx) => {
            const stepNum = idx + 1;
            const isCompleted = currentStep > stepNum;
            const isCurrent = currentStep === stepNum;
            return (
              <div key={st} className="flex flex-col items-center flex-1">
                <div
                  className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-semibold ${
                    isCompleted
                      ? "bg-[#16A34A] text-white"
                      : isCurrent
                      ? "bg-[#4F46E5] text-white ring-4 ring-[#4F46E5]/15"
                      : "bg-[#F1F4F9] text-[#667085] dark:bg-[#1A2234]"
                  }`}
                >
                  {isCompleted ? <CheckCircle2 className="w-4 h-4" /> : stepNum}
                </div>
                <span className={`text-[11px] mt-1.5 hidden md:block font-medium ${isCurrent ? "text-[#4F46E5]" : "text-[#667085]"}`}>
                  {st}
                </span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Body */}
      <div className="rounded-xl border border-[#E7EAF0] bg-white p-6 min-h-[360px] dark:border-[#1F2937] dark:bg-[#111827]">
        {currentStep === 1 && (
          <div className="space-y-4">
            <h2 className="text-base font-semibold text-[#111827] dark:text-white">Step 1 — Report Details</h2>
            <div>
              <label className="block text-xs font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">
                Report Title <span className="text-[#DC2626]">*</span>
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Q3 Executive Intelligence Report"
                className="w-full px-3.5 py-2 text-sm bg-white border border-[#D0D5DD] rounded-lg text-[#111827] placeholder:text-[#98A2B3] focus:outline-none focus:border-[#4F46E5] dark:bg-[#0B0F19] dark:border-[#374151] dark:text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">
                Description (Optional)
              </label>
              <textarea
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                rows={3}
                placeholder="Context and objectives..."
                className="w-full px-3.5 py-2 text-sm bg-white border border-[#D0D5DD] rounded-lg text-[#111827] placeholder:text-[#98A2B3] focus:outline-none focus:border-[#4F46E5] dark:bg-[#0B0F19] dark:border-[#374151] dark:text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">
                Target Dataset
              </label>
              <select
                value={selectedDatasetId}
                onChange={(e) => setSelectedDatasetId(e.target.value)}
                className="w-full px-3.5 py-2 text-xs bg-white border border-[#D0D5DD] rounded-lg text-[#111827] focus:outline-none focus:border-[#4F46E5] dark:bg-[#0B0F19] dark:border-[#374151] dark:text-white"
              >
                <option value="">Workspace Cross-Summary</option>
                {datasets.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} ({d.rows.toLocaleString()} rows)
                  </option>
                ))}
              </select>
            </div>
          </div>
        )}

        {currentStep === 2 && (
          <div className="space-y-4">
            <h2 className="text-base font-semibold text-[#111827] dark:text-white">Step 2 — Report Type</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {REPORT_TYPES.map((t) => {
                const Icon = t.icon;
                const isSelected = reportType === t.id;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setReportType(t.id)}
                    className={`text-left p-4 rounded-xl border transition-all ${
                      isSelected
                        ? "bg-[#4F46E5]/[0.05] border-[#4F46E5]"
                        : "bg-[#F7F8FC] border-[#E7EAF0] hover:border-[#D0D5DD] dark:bg-[#0B0F19] dark:border-[#1F2937]"
                    }`}
                  >
                    <div className="flex items-start gap-3">
                      <div className={`p-2 rounded-lg ${isSelected ? "bg-[#4F46E5] text-white" : "bg-white text-[#667085] border border-[#E7EAF0]"}`}>
                        <Icon className="w-4 h-4" />
                      </div>
                      <div>
                        <h3 className="text-xs font-semibold text-[#111827] dark:text-white">{t.title}</h3>
                        <p className="text-[11px] text-[#667085] mt-0.5">{t.desc}</p>
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {currentStep === 3 && (
          <div className="space-y-4">
            <h2 className="text-base font-semibold text-[#111827] dark:text-white">Step 3 — Sections</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
              {AVAILABLE_SECTIONS.map((sec) => {
                const isChecked = selectedSections.includes(sec.id);
                return (
                  <label
                    key={sec.id}
                    onClick={() => toggleSection(sec.id)}
                    className={`flex items-center gap-3 p-3 rounded-lg border cursor-pointer ${
                      isChecked
                        ? "bg-[#4F46E5]/[0.05] border-[#4F46E5]/40 text-[#111827] dark:text-white"
                        : "bg-[#F7F8FC] border-[#E7EAF0] text-[#667085] dark:bg-[#0B0F19] dark:border-[#1F2937]"
                    }`}
                  >
                    <input type="checkbox" checked={isChecked} onChange={() => {}} className="rounded text-[#4F46E5]" />
                    <span className="text-xs font-medium">{sec.title}</span>
                  </label>
                );
              })}
            </div>
          </div>
        )}

        {currentStep === 4 && (
          <div className="space-y-4">
            <h2 className="text-base font-semibold text-[#111827] dark:text-white">Step 4 — Charts</h2>
            <label
              onClick={() => setIncludeCharts(!includeCharts)}
              className="flex items-start gap-3 p-4 rounded-xl border border-[#E7EAF0] bg-[#F7F8FC] cursor-pointer dark:border-[#1F2937] dark:bg-[#0B0F19]"
            >
              <input type="checkbox" checked={includeCharts} onChange={() => {}} className="mt-1 rounded text-[#4F46E5]" />
              <div>
                <h3 className="text-xs font-semibold text-[#111827] dark:text-white flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-[#0EA5A4]" /> Include Charts &amp; Diagrams
                </h3>
                <p className="text-xs text-[#667085] mt-1">Embeds vector bar charts and distribution plots computed from stored metrics.</p>
              </div>
            </label>
          </div>
        )}

        {currentStep === 5 && (
          <div className="space-y-4">
            <h2 className="text-base font-semibold text-[#111827] dark:text-white">Step 5 — AI Summary</h2>
            <label
              onClick={() => setIncludeAiSummary(!includeAiSummary)}
              className="flex items-center gap-3 p-3.5 bg-[#F7F8FC] border border-[#E7EAF0] rounded-xl cursor-pointer dark:bg-[#0B0F19] dark:border-[#1F2937]"
            >
              <input type="checkbox" checked={includeAiSummary} onChange={() => {}} className="rounded text-[#4F46E5]" />
              <span className="text-xs font-medium text-[#111827] dark:text-white">Include Evidence-Grounded Executive Summary</span>
            </label>
            <label
              onClick={() => setIncludeAiInsights(!includeAiInsights)}
              className="flex items-center gap-3 p-3.5 bg-[#F7F8FC] border border-[#E7EAF0] rounded-xl cursor-pointer dark:bg-[#0B0F19] dark:border-[#1F2937]"
            >
              <input type="checkbox" checked={includeAiInsights} onChange={() => {}} className="rounded text-[#4F46E5]" />
              <span className="text-xs font-medium text-[#111827] dark:text-white">Include Categorized Dataset Insights</span>
            </label>
            <div>
              <label className="block text-xs font-medium text-[#344054] dark:text-[#D1D5DB] mb-1">Summary Tone</label>
              <select
                value={summaryStyle}
                onChange={(e) => setSummaryStyle(e.target.value)}
                className="w-full px-3.5 py-2 text-xs bg-white border border-[#D0D5DD] rounded-lg text-[#111827] dark:bg-[#0B0F19] dark:border-[#374151] dark:text-white"
              >
                <option value="executive">Executive Summary</option>
                <option value="technical">Technical Summary</option>
                <option value="business">Business Operations</option>
                <option value="beginner">Plain Language</option>
              </select>
            </div>
          </div>
        )}

        {currentStep === 6 && (
          <div className="space-y-4">
            <h2 className="text-base font-semibold text-[#111827] dark:text-white">Step 6 — Output Format</h2>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {[
                { id: "pdf", title: "PDF Document", desc: "Formatted report with sections & tables.", icon: FileText },
                { id: "xlsx", title: "Excel Workbook", desc: "Multi-tab spreadsheet workbook.", icon: FileSpreadsheet },
                { id: "csv", title: "CSV Archive", desc: "Structured comma-separated data.", icon: FileCode },
              ].map((fmt) => {
                const Icon = fmt.icon;
                const isSelected = outputFormat === fmt.id;
                return (
                  <button
                    key={fmt.id}
                    type="button"
                    onClick={() => setOutputFormat(fmt.id as any)}
                    className={`text-left p-4 rounded-xl border ${
                      isSelected ? "bg-[#4F46E5]/[0.05] border-[#4F46E5]" : "bg-[#F7F8FC] border-[#E7EAF0] dark:bg-[#0B0F19] dark:border-[#1F2937]"
                    }`}
                  >
                    <Icon className={`w-5 h-5 mb-2 ${isSelected ? "text-[#4F46E5]" : "text-[#667085]"}`} />
                    <h3 className="text-xs font-semibold text-[#111827] dark:text-white">{fmt.title}</h3>
                    <p className="text-[11px] text-[#667085] mt-1">{fmt.desc}</p>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {currentStep === 7 && (
          <div className="space-y-4">
            <h2 className="text-base font-semibold text-[#111827] dark:text-white">Step 7 — Review &amp; Generate</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
              <div className="rounded-xl border border-[#E7EAF0] bg-[#F7F8FC] p-4 space-y-2 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                <p className="text-[#667085]">Title</p>
                <p className="font-semibold text-[#111827] dark:text-white">{title || "Automated Analytics Report"}</p>
                <p className="text-[#667085] pt-2">Format</p>
                <p className="font-semibold uppercase text-[#0EA5A4]">{outputFormat}</p>
              </div>
              <div className="rounded-xl border border-[#E7EAF0] bg-[#F7F8FC] p-4 space-y-2 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                <p className="text-[#667085]">Sections</p>
                <p className="font-semibold text-[#111827] dark:text-white">{selectedSections.length} sections selected</p>
                <p className="text-[#667085] pt-2">AI Summary</p>
                <p className="font-semibold text-[#111827] dark:text-white">{includeAiSummary ? `Enabled (${summaryStyle})` : "Disabled"}</p>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Footer Nav */}
      <div className="flex items-center justify-between">
        <button
          type="button"
          onClick={() => setCurrentStep((p) => Math.max(1, p - 1))}
          disabled={currentStep === 1 || submitting}
          className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-[#344054] bg-white border border-[#E7EAF0] rounded-lg disabled:opacity-40 dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
        >
          <ArrowLeft className="w-3.5 h-3.5" /> Previous
        </button>

        {currentStep < 7 ? (
          <button
            type="button"
            onClick={() => setCurrentStep((p) => Math.min(7, p + 1))}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-white bg-[#4F46E5] hover:bg-[#4338CA] rounded-lg"
          >
            Next Step <ArrowRight className="w-3.5 h-3.5" />
          </button>
        ) : (
          <button
            type="button"
            onClick={handleFinish}
            disabled={submitting}
            className="inline-flex items-center gap-1.5 px-5 py-2 text-xs font-medium text-white bg-[#16A34A] hover:bg-[#15803D] rounded-lg disabled:opacity-50"
          >
            {submitting ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
            {submitting ? "Compiling..." : "Generate Report"}
          </button>
        )}
      </div>
    </div>
  );
}
