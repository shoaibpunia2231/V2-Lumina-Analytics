"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { PageHeader } from "@/components/dashboard/page-header";
import { ErrorState } from "@/components/dashboard/error-state";
import {
  FileText,
  ArrowRight,
  ArrowLeft,
  Check,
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
  { id: "anomaly_detection", title: "Anomaly Detection Report", desc: "Outlier contamination rates and flagged records.", icon: ShieldCheck },
  { id: "machine_learning", title: "Machine Learning Report", desc: "Model leaderboard, metrics, and feature importances.", icon: Sliders },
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
  { id: "anomaly_detection", title: "Anomaly Detection Outliers" },
  { id: "machine_learning", title: "Machine Learning Leaderboard" },
  { id: "forecasting", title: "Time-Series Forecasting" },
  { id: "ai_insights", title: "Automated AI Insights & Findings" },
  { id: "recommendations", title: "Strategic Recommendations" },
  { id: "methodology", title: "Governance Lineage & Methodology" },
];

const BASE_SECTIONS = ["cover", "executive_summary", "dataset_overview", "methodology"];

/** What each report type covers. Every type also has a cover, summary, overview and methodology. */
const TYPE_SECTIONS: Record<string, string[]> = {
  dataset_analysis: ["data_quality", "eda"],
  statistical_analysis: ["statistical_analysis"],
  anomaly_detection: ["anomaly_detection"],
  machine_learning: ["machine_learning"],
  forecasting: ["forecasting"],
  executive: ["data_quality", "eda", "statistical_analysis", "ai_insights", "recommendations"],
  custom: AVAILABLE_SECTIONS.map((section) => section.id),
};

/** Sections of the given types, without repeats and in reading order. */
function sectionsFor(types: string[]): string[] {
  const wanted = new Set([...BASE_SECTIONS, ...types.flatMap((type) => TYPE_SECTIONS[type] ?? [])]);
  return AVAILABLE_SECTIONS.map((section) => section.id).filter((id) => wanted.has(id));
}

const typeTitle = (id: string) => REPORT_TYPES.find((type) => type.id === id)?.title ?? id;

export default function NewReportWizardPage() {
  const router = useRouter();
  const { activeWorkspaceId } = useWorkspace();
  const [currentStep, setCurrentStep] = React.useState(1);
  const [datasets, setDatasets] = React.useState<Dataset[]>([]);
  const [submitting, setSubmitting] = React.useState(false);

  const [title, setTitle] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [selectedDatasetId, setSelectedDatasetId] = React.useState("");
  const [reportTypes, setReportTypes] = React.useState<string[]>(["executive"]);
  const [separateFiles, setSeparateFiles] = React.useState(false);
  const [selectedSections, setSelectedSections] = React.useState<string[]>(() => sectionsFor(["executive"]));
  const [error, setError] = React.useState<string | null>(null);
  // Reports created before one of several failed, so that trying again does not create them twice.
  const created = React.useRef<Record<string, string>>({});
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

  const toggleType = (typeId: string) => {
    const next = reportTypes.includes(typeId) ? reportTypes.filter((id) => id !== typeId) : [...reportTypes, typeId];
    if (next.length === 0) return;
    // Same order as the list, whatever the order of the clicks.
    const ordered = REPORT_TYPES.map((type) => type.id).filter((id) => next.includes(id));
    setReportTypes(ordered);
    setSelectedSections(sectionsFor(ordered));
  };

  const goToStep = (step: number) => {
    created.current = {};
    setError(null);
    setCurrentStep(Math.min(7, Math.max(1, step)));
  };

  // A CSV file holds one table, so several types always become several files.
  const makesSeparateFiles = reportTypes.length > 1 && (separateFiles || outputFormat === "csv");

  const buildPayload = (types: string[]) => {
    const baseTitle = title.trim() || "Automated Analytics Report";
    const all = sectionsFor(reportTypes);
    const own = sectionsFor(types);
    const sections = AVAILABLE_SECTIONS.filter(({ id }) => {
      if (!selectedSections.includes(id)) return false;
      if (id === "executive_summary" && !includeAiSummary) return false;
      if (id === "ai_insights" && !includeAiInsights) return false;
      // In separate files each type keeps its own sections; sections added by hand go into every file.
      return own.includes(id) || !all.includes(id);
    });
    return {
      title: makesSeparateFiles ? `${baseTitle.slice(0, 200)} - ${typeTitle(types[0])}` : baseTitle,
      description: description.trim() || undefined,
      dataset_id: selectedDatasetId || undefined,
      report_type: types.length > 1 ? "custom" : types[0],
      output_format: outputFormat,
      configuration: {
        report_types: types,
        sections: sections.map((section, idx) => ({
          section_id: section.id,
          title: section.title,
          order: idx + 1,
          visible: true,
        })),
        include_ai_summary: includeAiSummary,
        include_ai_insights: includeAiInsights,
        include_charts: includeCharts,
        summary_type: summaryStyle,
      },
    };
  };

  const handleFinish = async () => {
    if (!activeWorkspaceId || submitting) return;
    setSubmitting(true);
    setError(null);
    const files = makesSeparateFiles ? reportTypes.map((type) => [type]) : [reportTypes];
    const failures: string[] = [];
    for (const types of files) {
      const key = types.join("+");
      if (!created.current[key]) {
        const createRes = await analyticsApi.createReport(activeWorkspaceId, buildPayload(types));
        if (!createRes.success || !createRes.data?.id) {
          failures.push(`${types.map(typeTitle).join(", ")}: ${createRes.message || "The report could not be created."}`);
          continue;
        }
        const generateRes = await analyticsApi.generateReport(activeWorkspaceId, createRes.data.id, outputFormat);
        created.current[key] = createRes.data.id;
        if (!generateRes.success) {
          failures.push(`${types.map(typeTitle).join(", ")}: created, but not generated. ${generateRes.message || ""} Start it from the report list.`);
        }
      }
    }
    if (failures.length > 0) {
      setError(`${files.length - failures.length} of ${files.length} reports were started. ${failures.join(" ")}`);
      setSubmitting(false);
      return;
    }
    const ids = files.map((types) => created.current[types.join("+")]);
    router.push(ids.length === 1 ? `/dashboard/reports/${ids[0]}` : `/dashboard/reports?selected=${ids.join(",")}`);
  };

  const steps = ["Details", "Types", "Sections", "Charts", "AI Summary", "Format", "Review"];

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
            <h2 className="text-base font-semibold text-[#111827] dark:text-white">Step 2 — Report Types</h2>
            <p className="text-xs text-[#667085] dark:text-[#9CA3AF]">Choose one or more. {reportTypes.length} selected.</p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {REPORT_TYPES.map((t) => {
                const Icon = t.icon;
                const isSelected = reportTypes.includes(t.id);
                return (
                  <button
                    key={t.id}
                    type="button"
                    role="checkbox"
                    aria-checked={isSelected}
                    onClick={() => toggleType(t.id)}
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
                      <div className="min-w-0 flex-1">
                        <h3 className="text-xs font-semibold text-[#111827] dark:text-white">{t.title}</h3>
                        <p className="text-[11px] text-[#667085] mt-0.5">{t.desc}</p>
                      </div>
                      <span
                        aria-hidden="true"
                        className={`flex h-4 w-4 shrink-0 items-center justify-center rounded border ${
                          isSelected ? "border-[#4F46E5] bg-[#4F46E5] text-white" : "border-[#D0D5DD] bg-white dark:border-[#4B5563] dark:bg-[#111827]"
                        }`}
                      >
                        {isSelected && <Check className="h-3 w-3" />}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
            {reportTypes.length > 1 && (
              <fieldset className="space-y-2 rounded-xl border border-[#E7EAF0] p-4 dark:border-[#1F2937]">
                <legend className="px-1 text-xs font-semibold text-[#111827] dark:text-white">How should they be delivered?</legend>
                {[
                  { separate: false, label: "One combined report", desc: "A single file with the sections of all selected types." },
                  { separate: true, label: "A separate file for each type", desc: `${reportTypes.length} files, which you can download together.` },
                ].map((option) => (
                  <label key={option.label} className="flex cursor-pointer items-start gap-2.5 text-xs">
                    <input
                      type="radio"
                      name="report-delivery"
                      checked={separateFiles === option.separate}
                      onChange={() => setSeparateFiles(option.separate)}
                      className="mt-0.5 accent-[#4F46E5]"
                    />
                    <span>
                      <span className="font-medium text-[#111827] dark:text-white">{option.label}</span>
                      <span className="block text-[11px] text-[#667085] dark:text-[#9CA3AF]">{option.desc}</span>
                    </span>
                  </label>
                ))}
              </fieldset>
            )}
          </div>
        )}

        {currentStep === 3 && (
          <div className="space-y-4">
            <h2 className="text-base font-semibold text-[#111827] dark:text-white">Step 3 — Sections</h2>
            <p className="text-xs text-[#667085] dark:text-[#9CA3AF]">
              Preselected for your report types. {makesSeparateFiles && "Each file gets the sections of its own type; sections you add go into every file."}
            </p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
              {AVAILABLE_SECTIONS.map((sec) => {
                const isChecked = selectedSections.includes(sec.id);
                return (
                  <label
                    key={sec.id}
                    className={`flex items-center gap-3 p-3 rounded-lg border cursor-pointer ${
                      isChecked
                        ? "bg-[#4F46E5]/[0.05] border-[#4F46E5]/40 text-[#111827] dark:text-white"
                        : "bg-[#F7F8FC] border-[#E7EAF0] text-[#667085] dark:bg-[#0B0F19] dark:border-[#1F2937]"
                    }`}
                  >
                    <input type="checkbox" checked={isChecked} onChange={() => toggleSection(sec.id)} className="rounded text-[#4F46E5]" />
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
              className="flex items-start gap-3 p-4 rounded-xl border border-[#E7EAF0] bg-[#F7F8FC] cursor-pointer dark:border-[#1F2937] dark:bg-[#0B0F19]"
            >
              <input type="checkbox" checked={includeCharts} onChange={() => setIncludeCharts(!includeCharts)} className="mt-1 rounded text-[#4F46E5]" />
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
              className="flex items-center gap-3 p-3.5 bg-[#F7F8FC] border border-[#E7EAF0] rounded-xl cursor-pointer dark:bg-[#0B0F19] dark:border-[#1F2937]"
            >
              <input type="checkbox" checked={includeAiSummary} onChange={() => setIncludeAiSummary(!includeAiSummary)} className="rounded text-[#4F46E5]" />
              <span className="text-xs font-medium text-[#111827] dark:text-white">Include Evidence-Grounded Executive Summary</span>
            </label>
            <label
              className="flex items-center gap-3 p-3.5 bg-[#F7F8FC] border border-[#E7EAF0] rounded-xl cursor-pointer dark:bg-[#0B0F19] dark:border-[#1F2937]"
            >
              <input type="checkbox" checked={includeAiInsights} onChange={() => setIncludeAiInsights(!includeAiInsights)} className="rounded text-[#4F46E5]" />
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
              {([
                { id: "pdf", title: "PDF Document", desc: "Formatted report with sections & tables.", icon: FileText },
                { id: "xlsx", title: "Excel Workbook", desc: "Multi-tab spreadsheet workbook.", icon: FileSpreadsheet },
                { id: "csv", title: "CSV Archive", desc: "Structured comma-separated data.", icon: FileCode },
              ] as const).map((fmt) => {
                const Icon = fmt.icon;
                const isSelected = outputFormat === fmt.id;
                return (
                  <button
                    key={fmt.id}
                    type="button"
                    onClick={() => setOutputFormat(fmt.id)}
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
            {outputFormat === "csv" && reportTypes.length > 1 && (
              <p className="text-xs text-[#667085] dark:text-[#9CA3AF]">A CSV file holds one table, so each report type becomes its own file.</p>
            )}
          </div>
        )}

        {currentStep === 7 && (
          <div className="space-y-4">
            <h2 className="text-base font-semibold text-[#111827] dark:text-white">Step 7 — Review &amp; Generate</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
              <div className="rounded-xl border border-[#E7EAF0] bg-[#F7F8FC] p-4 space-y-2 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                <p className="text-[#667085]">Title</p>
                <p className="font-semibold text-[#111827] dark:text-white">{title || "Automated Analytics Report"}</p>
                <p className="text-[#667085] pt-2">Report types</p>
                <p className="font-semibold text-[#111827] dark:text-white">{reportTypes.map(typeTitle).join(", ")}</p>
                <p className="text-[#667085] pt-2">Files</p>
                <p className="font-semibold text-[#111827] dark:text-white">
                  {makesSeparateFiles ? `${reportTypes.length} separate files` : reportTypes.length > 1 ? "1 combined file" : "1 file"}
                </p>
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

      {error && <ErrorState title="Not every report could be generated" message={error} />}

      {/* Footer Nav */}
      <div className="flex items-center justify-between">
        <button
          type="button"
          onClick={() => goToStep(currentStep - 1)}
          disabled={currentStep === 1 || submitting}
          className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-[#344054] bg-white border border-[#E7EAF0] rounded-lg disabled:opacity-40 dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
        >
          <ArrowLeft className="w-3.5 h-3.5" /> Previous
        </button>

        {currentStep < 7 ? (
          <button
            type="button"
            onClick={() => goToStep(currentStep + 1)}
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
            {submitting ? "Starting..." : makesSeparateFiles ? `Generate ${reportTypes.length} Reports` : "Generate Report"}
          </button>
        )}
      </div>
    </div>
  );
}
