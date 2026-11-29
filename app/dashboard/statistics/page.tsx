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
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  FileDown,
  FlaskConical,
  Info,
  Loader2,
  Play,
} from "lucide-react";

type DatasetColumn = Dataset["schema"][number];
type StatMode = "descriptive" | "confidence" | "normality" | "one_sample_t" | "two_sample_t" | "anova";

function normalizeCols(cols: any[] | undefined): DatasetColumn[] {
  if (!Array.isArray(cols)) return [];
  return cols
    .filter((c) => c && c.name)
    .map((c) => ({
      name: String(c.name),
      type: String(c.type || "unknown"),
      nullable: Boolean(c.nullable ?? true),
      nullCount: Number(c.nullCount ?? c.null_count ?? 0),
      distinctCount: Number(c.distinctCount ?? c.distinct_count ?? 0),
    }));
}

function fmtNum(val: any, digits = 4): string {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
  const num = Number(val);
  if (Math.abs(num) > 0 && Math.abs(num) < 0.0001) return num.toExponential(3);
  if (Number.isInteger(num)) return num.toLocaleString();
  return num.toFixed(digits).replace(/\.?0+$/, "");
}

function fmtPValue(p: any): string {
  if (p === null || p === undefined || Number.isNaN(Number(p))) return "—";
  const num = Number(p);
  if (num < 0.0001) return "< 0.0001";
  return num.toFixed(4);
}

function StatisticsContent() {
  const searchParams = useSearchParams();
  const queryDatasetId = searchParams.get("dataset");
  const { activeWorkspaceId, loading: wsLoading } = useWorkspace();

  const [datasets, setDatasets] = React.useState<Dataset[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = React.useState<string>("");
  const [selectedColumn, setSelectedColumn] = React.useState<string>("");
  const [secondaryColumn, setSecondaryColumn] = React.useState<string>("");
  const [popmean, setPopmean] = React.useState<string>("0");
  const [analysisMode, setAnalysisMode] = React.useState<StatMode>("descriptive");
  const [loading, setLoading] = React.useState(true);
  const [running, setRunning] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [result, setResult] = React.useState<any>(null);
  const [showRawJson, setShowRawJson] = React.useState(false);
  const [apiMeta, setApiMeta] = React.useState<{ isLive: boolean; latencyMs?: number }>({
    isLive: false,
  });

  const pickDefaultColumns = React.useCallback((schema: DatasetColumn[]) => {
    if (!schema || schema.length === 0) {
      setSelectedColumn("");
      setSecondaryColumn("");
      return;
    }
    const numericCols = schema.filter((c) =>
      /int|float|double|number|numeric|decimal/i.test(c.type)
    );
    const first = numericCols[0]?.name || schema[0].name;
    const second =
      numericCols[1]?.name ||
      schema.find((c) => c.name !== first)?.name ||
      schema[0].name;
    setSelectedColumn(first);
    setSecondaryColumn(second);
  }, []);

  React.useEffect(() => {
    if (wsLoading) return;
    let active = true;
    setLoading(true);
    analyticsApi.getDatasets(activeWorkspaceId || undefined).then(async (res) => {
      if (!active) return;
      const list = res.data || [];
      if (list.length > 0) {
        const initId =
          queryDatasetId && list.some((d) => d.id === queryDatasetId) ? queryDatasetId : list[0].id;
        let ds = list.find((d) => d.id === initId) || list[0];
        let schema = normalizeCols(ds.schema);

        if (schema.length === 0 && activeWorkspaceId) {
          const schemaRes = await analyticsApi.getDatasetSchema(ds.id, activeWorkspaceId);
          if (!active) return;
          const fetched = normalizeCols(schemaRes.data?.columns);
          if (fetched.length > 0) {
            schema = fetched;
            ds = { ...ds, schema: fetched };
          }
        }

        setDatasets(list.map((d) => (d.id === ds.id ? { ...d, schema } : d)));
        setSelectedDatasetId(ds.id);
        pickDefaultColumns(schema);
        setApiMeta({ isLive: res.isLive, latencyMs: res.latencyMs });
      } else {
        setDatasets([]);
        setSelectedDatasetId("");
        pickDefaultColumns([]);
      }
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, [queryDatasetId, activeWorkspaceId, wsLoading, pickDefaultColumns]);

  const currentDataset = React.useMemo(
    () => datasets.find((d) => d.id === selectedDatasetId) || datasets[0] || null,
    [datasets, selectedDatasetId]
  );

  React.useEffect(() => {
    if (!selectedDatasetId || !currentDataset) return;
    if (currentDataset.schema && currentDataset.schema.length > 0) return;

    let active = true;
    analyticsApi.getDatasetSchema(selectedDatasetId, activeWorkspaceId || undefined).then((schemaRes) => {
      if (!active) return;
      const cols = normalizeCols(schemaRes.data?.columns);
      if (cols.length > 0) {
        setDatasets((prev) =>
          prev.map((d) => (d.id === selectedDatasetId ? { ...d, schema: cols } : d))
        );
        pickDefaultColumns(cols);
      }
    });
    return () => {
      active = false;
    };
  }, [selectedDatasetId, currentDataset, activeWorkspaceId, pickDefaultColumns]);

  const runTest = React.useCallback(async () => {
    if (!selectedDatasetId || !selectedColumn) return;
    setRunning(true);
    setError(null);
    try {
      let res: any;
      if (analysisMode === "descriptive") {
        res = await analyticsApi.runDescriptiveStats(selectedDatasetId, [selectedColumn]);
      } else if (analysisMode === "confidence") {
        res = await analyticsApi.runConfidenceIntervals(selectedDatasetId, selectedColumn, 0.95);
      } else if (analysisMode === "normality") {
        res = await analyticsApi.runNormalityAnalysis(selectedDatasetId, selectedColumn, 12);
      } else if (analysisMode === "one_sample_t") {
        const parsedMean = Number(popmean);
        res = await analyticsApi.runStatisticalHypothesis(selectedDatasetId, "one_sample_t", {
          column: selectedColumn,
          popmean: Number.isFinite(parsedMean) ? parsedMean : 0,
        });
      } else if (analysisMode === "two_sample_t") {
        res = await analyticsApi.runStatisticalHypothesis(selectedDatasetId, "two_sample_t", {
          column_1: selectedColumn,
          column_2: secondaryColumn || selectedColumn,
        });
      } else if (analysisMode === "anova") {
        res = await analyticsApi.runGroupComparison(
          selectedDatasetId,
          selectedColumn,
          secondaryColumn || selectedColumn,
          "anova"
        );
      }

      setApiMeta({ isLive: res.isLive, latencyMs: res.latencyMs });
      if (res.success && res.data) {
        if (res.data.status === "failed" && res.data.error_message) {
          setResult(null);
          setError(res.data.error_message);
        } else {
          setResult(res.data);
        }
      } else {
        setResult(null);
        setError(
          res.message ||
            "Statistical computation did not return results. Ensure the selected columns contain valid data."
        );
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to run statistical analysis.");
    } finally {
      setRunning(false);
    }
  }, [selectedDatasetId, selectedColumn, secondaryColumn, popmean, analysisMode]);

  React.useEffect(() => {
    if (selectedDatasetId && selectedColumn) {
      void runTest();
    }
  }, [selectedDatasetId, selectedColumn, analysisMode]);

  const handleExport = () => {
    if (!result) return;
    const blob = new Blob([JSON.stringify(result, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `statistics_${currentDataset?.name || "dataset"}_${analysisMode}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!loading && datasets.length === 0) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Statistics"
          description="Descriptive statistics, confidence intervals, and hypothesis testing."
          breadcrumbs={[{ label: "Statistics" }]}
        />
        <EmptyState
          icon={<FlaskConical className="h-5 w-5" />}
          title="No datasets yet"
          description="Upload a dataset to compute descriptive statistics, confidence intervals, and hypothesis tests."
          actionLabel="Upload Dataset"
          actionHref="/dashboard/datasets"
        />
      </div>
    );
  }

  const columns = currentDataset?.schema || [];
  const payload = result?.result || result || null;
  const colSummary =
    payload?.columns?.[selectedColumn] ||
    (payload?.columns ? Object.values(payload.columns)[0] : null);
  const assumptionChecks: any[] = payload?.assumption_checks || [];
  const warningsList: string[] = [
    ...(Array.isArray(result?.warnings) ? result.warnings : []),
    ...(Array.isArray(payload?.warnings) ? payload.warnings : []),
  ];

  const renderConfidenceResult = (data: any) => {
    const est = data.estimate;
    const low = data.lower_bound;
    const high = data.upper_bound;
    const confPct = Math.round((Number(data.confidence_level ?? 0.95)) * 100);
    const nObs = data.sample_size ?? currentDataset?.rows;
    const hasInterval = est != null && low != null && high != null;

    return (
      <div className="space-y-5">
        {/* Plain-English Interpretation Banner */}
        <div className="rounded-xl border border-[#4F46E5]/20 bg-[#4F46E5]/5 p-4 dark:bg-[#4F46E5]/10">
          <div className="flex items-start gap-2.5">
            <Info className="h-4 w-4 text-[#4F46E5] shrink-0 mt-0.5" />
            <div className="space-y-1 text-xs">
              <p className="font-semibold text-[#111827] dark:text-white">
                What This Result Means ({confPct}% Confidence Interval)
              </p>
              {hasInterval ? (
                <p className="text-[#344054] dark:text-[#D1D5DB] leading-relaxed">
                  Based on <span className="font-semibold">{nObs ? Number(nObs).toLocaleString() : "the"}</span>{" "}
                  observations in <span className="font-mono font-semibold text-[#0EA5A4]">{data.column_name || selectedColumn}</span>,
                  the sample average (mean) is <span className="font-semibold">{fmtNum(est)}</span>. We are{" "}
                  <span className="font-semibold">{confPct}% confident</span> that the true population mean lies between{" "}
                  <span className="font-semibold text-[#4F46E5]">{fmtNum(low)}</span> and{" "}
                  <span className="font-semibold text-[#4F46E5]">{fmtNum(high)}</span>{" "}
                  {data.margin_of_error != null && `(± ${fmtNum(data.margin_of_error)} margin of error)`}.
                </p>
              ) : (
                <p className="text-[#667085]">Insufficient valid numeric observations to compute an interval.</p>
              )}
            </div>
          </div>
        </div>

        {/* Visual Interval Range */}
        {hasInterval && (
          <div className="rounded-xl border border-[#E7EAF0] bg-[#F7F8FC] p-4 dark:border-[#1F2937] dark:bg-[#0B0F19]">
            <div className="flex items-center justify-between text-[11px] font-medium text-[#667085] mb-3">
              <span>Lower Bound ({fmtNum(low)})</span>
              <span className="text-[#111827] dark:text-white font-semibold">
                Mean Estimate: {fmtNum(est)}
              </span>
              <span>Upper Bound ({fmtNum(high)})</span>
            </div>
            <div className="relative h-3 w-full rounded-full bg-[#E7EAF0] dark:bg-[#1F2937]">
              <div
                className="absolute top-0 h-3 rounded-full bg-[#4F46E5]/30 border border-[#4F46E5]"
                style={{ left: "15%", width: "70%" }}
              />
              <div
                className="absolute -top-1 h-5 w-1.5 -translate-x-1/2 rounded-full bg-[#0EA5A4]"
                style={{ left: "50%" }}
                title={`Point Estimate: ${fmtNum(est)}`}
              />
            </div>
          </div>
        )}

        {/* Key Metric Cards */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {[
            { label: "Sample Mean", value: fmtNum(est), accent: true },
            { label: "Lower Bound", value: fmtNum(low) },
            { label: "Upper Bound", value: fmtNum(high) },
            { label: "Margin of Error", value: data.margin_of_error != null ? `± ${fmtNum(data.margin_of_error)}` : "—" },
            { label: "Standard Error", value: fmtNum(data.standard_error) },
            { label: "Sample Size (n)", value: nObs != null ? Number(nObs).toLocaleString() : "—" },
          ].map((m) => (
            <div
              key={m.label}
              className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]"
            >
              <span className="text-[11px] text-[#667085]">{m.label}</span>
              <p
                className={`mt-1 font-mono text-sm font-semibold ${
                  m.accent ? "text-[#0EA5A4]" : "text-[#111827] dark:text-white"
                }`}
              >
                {m.value}
              </p>
            </div>
          ))}
        </div>

        {/* Method & Assumptions */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          <div className="rounded-lg border border-[#E7EAF0] bg-white p-3.5 dark:border-[#1F2937] dark:bg-[#111827]">
            <span className="text-[11px] font-medium text-[#667085]">Statistical Method</span>
            <p className="mt-1 font-semibold text-[#111827] dark:text-white">{data.method || "Student's t-interval"}</p>
            {data.degrees_of_freedom != null && (
              <p className="mt-0.5 text-[11px] text-[#667085]">Degrees of freedom (df): {data.degrees_of_freedom}</p>
            )}
          </div>
          <div className="rounded-lg border border-[#E7EAF0] bg-white p-3.5 dark:border-[#1F2937] dark:bg-[#111827]">
            <span className="text-[11px] font-medium text-[#667085]">Statistical Assumptions</span>
            <p className="mt-1 text-[#344054] dark:text-[#D1D5DB]">{data.assumptions || "Independent sample observations."}</p>
          </div>
        </div>
      </div>
    );
  };

  const renderDescriptiveResult = (col: any) => {
    if (!col) return null;
    if (col.column_type === "categorical") {
      return (
        <div className="space-y-4">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {[
              { label: "Total Rows", value: col.total_count?.toLocaleString() ?? "—" },
              { label: "Valid Values", value: col.valid_count?.toLocaleString() ?? "—" },
              { label: "Unique Categories", value: col.distinct_count?.toLocaleString() ?? "—" },
              { label: "Most Common", value: col.most_frequent_category ?? "—" },
            ].map((m) => (
              <div key={m.label} className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                <span className="text-[11px] text-[#667085]">{m.label}</span>
                <p className="mt-1 font-mono text-sm font-semibold text-[#111827] dark:text-white truncate">{m.value}</p>
              </div>
            ))}
          </div>
          {Array.isArray(col.frequency_distribution) && col.frequency_distribution.length > 0 && (
            <div className="overflow-x-auto rounded-lg border border-[#E7EAF0] dark:border-[#1F2937]">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085] dark:bg-[#0B0F19] dark:border-[#1F2937]">
                  <tr>
                    <th className="px-3 py-2">Category</th>
                    <th className="px-3 py-2">Count</th>
                    <th className="px-3 py-2">Share</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E7EAF0] font-mono dark:divide-[#1F2937]">
                  {col.frequency_distribution.slice(0, 12).map((row: any) => (
                    <tr key={row.category}>
                      <td className="px-3 py-2 font-semibold text-[#111827] dark:text-white">{row.category}</td>
                      <td className="px-3 py-2">{row.count?.toLocaleString()}</td>
                      <td className="px-3 py-2 text-[#0EA5A4]">{fmtNum(row.percentage, 1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      );
    }

    if (col.column_type === "datetime") {
      return (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {[
            { label: "Valid Timestamps", value: col.valid_count?.toLocaleString() ?? "—" },
            { label: "Earliest Date", value: col.min_timestamp || "—" },
            { label: "Latest Date", value: col.max_timestamp || "—" },
            { label: "Span (Days)", value: fmtNum(col.duration_days, 1) },
          ].map((m) => (
            <div key={m.label} className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
              <span className="text-[11px] text-[#667085]">{m.label}</span>
              <p className="mt-1 font-mono text-xs font-semibold text-[#111827] dark:text-white">{m.value}</p>
            </div>
          ))}
        </div>
      );
    }

    // Numeric summary
    const pctEntries = col.percentiles ? Object.entries(col.percentiles) : [];
    const skewVal = col.skewness;
    const skewLabel =
      skewVal == null
        ? null
        : skewVal > 1
        ? "heavily right-skewed (high outliers pull the mean above the median)"
        : skewVal > 0.5
        ? "moderately right-skewed"
        : skewVal < -1
        ? "heavily left-skewed"
        : skewVal < -0.5
        ? "moderately left-skewed"
        : "approximately symmetric";

    return (
      <div className="space-y-4">
        {skewLabel && (
          <div className="rounded-xl border border-[#0EA5A4]/20 bg-[#0EA5A4]/5 p-4 text-xs text-[#344054] dark:text-[#D1D5DB]">
            <span className="font-semibold text-[#111827] dark:text-white">Summary Insight: </span>
            Values in <span className="font-mono font-semibold text-[#0EA5A4]">{col.column_name}</span> average{" "}
            <span className="font-semibold">{fmtNum(col.mean)}</span> (median <span className="font-semibold">{fmtNum(col.median)}</span>),
            spanning from <span className="font-semibold">{fmtNum(col.min)}</span> to{" "}
            <span className="font-semibold">{fmtNum(col.max)}</span>. The distribution is{" "}
            <span className="font-semibold">{skewLabel}</span> (skewness = {fmtNum(skewVal, 2)}).
          </div>
        )}

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {[
            { label: "Mean (Average)", value: fmtNum(col.mean), accent: true },
            { label: "Median (50th %)", value: fmtNum(col.median) },
            { label: "Std Deviation", value: fmtNum(col.std) },
            { label: "Valid / Missing", value: `${col.valid_count?.toLocaleString() ?? 0} / ${col.missing_count ?? 0}` },
            { label: "Minimum", value: fmtNum(col.min) },
            { label: "Maximum", value: fmtNum(col.max) },
            { label: "Q1 — Q3 (IQR)", value: `${fmtNum(col.q1)} — ${fmtNum(col.q3)} (${fmtNum(col.iqr)})` },
            { label: "Skewness / Kurtosis", value: `${fmtNum(col.skewness, 2)} / ${fmtNum(col.kurtosis, 2)}` },
          ].map((m) => (
            <div key={m.label} className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
              <span className="text-[11px] text-[#667085]">{m.label}</span>
              <p className={`mt-1 font-mono text-sm font-semibold ${m.accent ? "text-[#0EA5A4]" : "text-[#111827] dark:text-white"}`}>
                {m.value}
              </p>
            </div>
          ))}
        </div>

        {pctEntries.length > 0 && (
          <div className="rounded-lg border border-[#E7EAF0] p-3.5 dark:border-[#1F2937]">
            <h4 className="text-xs font-semibold text-[#111827] dark:text-white mb-2.5">
              Percentile Breakdown
            </h4>
            <div className="grid grid-cols-3 sm:grid-cols-5 lg:grid-cols-9 gap-2 text-center">
              {pctEntries.map(([k, v]) => (
                <div key={k} className="rounded-md bg-[#F7F8FC] px-2 py-1.5 dark:bg-[#0B0F19]">
                  <span className="block text-[10px] uppercase text-[#667085]">{k}</span>
                  <span className="font-mono text-xs font-semibold text-[#111827] dark:text-white">
                    {fmtNum(v, 2)}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    );
  };

  const renderNormalityResult = (data: any) => {
    const norm = data.normality_test || assumptionChecks[0];
    const bins: any[] = data.histogram?.bins || [];
    const maxCount = Math.max(1, ...bins.map((b) => b.count || 0));

    return (
      <div className="space-y-4">
        {norm && (
          <div
            className={`rounded-xl border p-4 text-xs ${
              norm.passed
                ? "border-[#16A34A]/25 bg-[#16A34A]/5"
                : "border-[#D97706]/25 bg-[#D97706]/5"
            }`}
          >
            <div className="flex items-center justify-between gap-2 mb-1">
              <span className="font-semibold text-[#111827] dark:text-white">
                {norm.passed ? "Follows a Normal Distribution" : "Does Not Follow a Normal Distribution"}
              </span>
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                  norm.passed ? "bg-[#16A34A]/15 text-[#16A34A]" : "bg-[#D97706]/15 text-[#D97706]"
                }`}
              >
                p = {fmtPValue(norm.p_value)}
              </span>
            </div>
            <p className="text-[#344054] dark:text-[#D1D5DB]">{norm.details}</p>
            {norm.recommendation && (
              <p className="mt-1.5 text-[11px] text-[#667085]">
                Recommendation: {norm.recommendation}
              </p>
            )}
          </div>
        )}

        <div className="grid grid-cols-3 gap-3">
          <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
            <span className="text-[11px] text-[#667085]">Sample Size</span>
            <p className="mt-1 font-mono text-sm font-semibold text-[#111827] dark:text-white">
              {data.sample_size?.toLocaleString() ?? "—"}
            </p>
          </div>
          <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
            <span className="text-[11px] text-[#667085]">Mean</span>
            <p className="mt-1 font-mono text-sm font-semibold text-[#0EA5A4]">{fmtNum(data.mean)}</p>
          </div>
          <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
            <span className="text-[11px] text-[#667085]">Std Dev</span>
            <p className="mt-1 font-mono text-sm font-semibold text-[#111827] dark:text-white">
              {fmtNum(data.std)}
            </p>
          </div>
        </div>

        {bins.length > 0 && (
          <div className="rounded-lg border border-[#E7EAF0] p-4 dark:border-[#1F2937]">
            <h4 className="text-xs font-semibold text-[#111827] dark:text-white mb-3">
              Empirical Frequency Distribution
            </h4>
            <div className="space-y-2">
              {bins.map((b, i) => (
                <div key={i} className="flex items-center gap-3 text-[11px]">
                  <span className="w-28 shrink-0 font-mono text-[#667085] truncate">
                    {fmtNum(b.bin_start, 2)} – {fmtNum(b.bin_end, 2)}
                  </span>
                  <div className="flex-1 h-2 rounded-full bg-[#F1F4F9] overflow-hidden dark:bg-[#1F2937]">
                    <div
                      className="h-full rounded-full bg-[#4F46E5]"
                      style={{ width: `${Math.max(2, Math.round(((b.count || 0) / maxCount) * 100))}%` }}
                    />
                  </div>
                  <span className="w-12 text-right font-mono text-[#111827] dark:text-white">
                    {b.count}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    );
  };

  const renderHypothesisResult = (data: any) => {
    const pVal = data.p_value;
    const alpha = data.significance_level ?? 0.05;
    const significant = pVal != null && Number(pVal) < Number(alpha);

    return (
      <div className="space-y-4">
        <div
          className={`rounded-xl border p-4 text-xs ${
            significant ? "border-[#16A34A]/25 bg-[#16A34A]/5" : "border-[#E7EAF0] bg-[#F7F8FC] dark:border-[#1F2937] dark:bg-[#0B0F19]"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
            <span className="font-semibold text-[#111827] dark:text-white">
              {significant
                ? "Statistically Significant Difference Detected (Reject H0)"
                : "No Statistically Significant Difference (Fail to Reject H0)"}
            </span>
            <span
              className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                significant ? "bg-[#16A34A]/15 text-[#16A34A]" : "bg-[#E7EAF0] text-[#667085]"
              }`}
            >
              p = {fmtPValue(pVal)} (α = {alpha})
            </span>
          </div>
          {data.interpretation && (
            <p className="text-[#344054] dark:text-[#D1D5DB] leading-relaxed">{data.interpretation}</p>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          <div className="rounded-lg border border-[#E7EAF0] bg-white p-3.5 dark:border-[#1F2937] dark:bg-[#111827]">
            <span className="text-[11px] text-[#667085]">Null Hypothesis (H0)</span>
            <p className="mt-1 font-medium text-[#111827] dark:text-white">{data.null_hypothesis}</p>
          </div>
          <div className="rounded-lg border border-[#E7EAF0] bg-white p-3.5 dark:border-[#1F2937] dark:bg-[#111827]">
            <span className="text-[11px] text-[#667085]">Alternative Hypothesis (H1)</span>
            <p className="mt-1 font-medium text-[#111827] dark:text-white">{data.alternative_hypothesis}</p>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {[
            { label: "Test Statistic", value: fmtNum(data.test_statistic) },
            { label: "p-Value", value: fmtPValue(pVal), accent: true },
            { label: "Degrees of Freedom", value: fmtNum(data.degrees_of_freedom, 2) },
            {
              label: data.effect_size?.name || "Effect Size",
              value: fmtNum(data.effect_size?.value),
            },
          ].map((m) => (
            <div key={m.label} className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
              <span className="text-[11px] text-[#667085]">{m.label}</span>
              <p className={`mt-1 font-mono text-sm font-semibold ${m.accent ? "text-[#0EA5A4]" : "text-[#111827] dark:text-white"}`}>
                {m.value}
              </p>
            </div>
          ))}
        </div>
      </div>
    );
  };

  const renderGroupComparisonResult = (data: any) => {
    const omnibus = data.omnibus_test || {};
    const groups = data.group_summaries ? Object.entries(data.group_summaries) : [];
    const postHoc: any[] = data.post_hoc_comparisons?.comparisons || [];

    return (
      <div className="space-y-4">
        <div className="rounded-xl border border-[#4F46E5]/20 bg-[#4F46E5]/5 p-4 text-xs space-y-1">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-[#111827] dark:text-white">
              {omnibus.test_name || (data.test_selected === "kruskal" ? "Kruskal-Wallis Test" : "One-Way ANOVA")} Across {data.group_count} Groups
            </span>
            {omnibus.p_value != null && (
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                  Number(omnibus.p_value) < 0.05
                    ? "bg-[#16A34A]/15 text-[#16A34A]"
                    : "bg-[#E7EAF0] text-[#667085]"
                }`}
              >
                p = {fmtPValue(omnibus.p_value)}
              </span>
            )}
          </div>
          {data.test_selection_reason && (
            <p className="text-[#344054] dark:text-[#D1D5DB]">{data.test_selection_reason}</p>
          )}
          {omnibus.interpretation && (
            <p className="text-[#667085] pt-1">{omnibus.interpretation}</p>
          )}
        </div>

        {groups.length > 0 && (
          <div className="overflow-x-auto rounded-lg border border-[#E7EAF0] dark:border-[#1F2937]">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085] dark:bg-[#0B0F19] dark:border-[#1F2937]">
                <tr>
                  <th className="px-3 py-2">Group ({data.group_column})</th>
                  <th className="px-3 py-2">n</th>
                  <th className="px-3 py-2">Mean</th>
                  <th className="px-3 py-2">Median</th>
                  <th className="px-3 py-2">Std Dev</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E7EAF0] font-mono dark:divide-[#1F2937]">
                {groups.map(([name, g]: [string, any]) => (
                  <tr key={name}>
                    <td className="px-3 py-2 font-semibold text-[#111827] dark:text-white">{name}</td>
                    <td className="px-3 py-2">{g.n ?? g.count}</td>
                    <td className="px-3 py-2 text-[#0EA5A4]">{fmtNum(g.mean)}</td>
                    <td className="px-3 py-2">{fmtNum(g.median)}</td>
                    <td className="px-3 py-2 text-[#667085]">{fmtNum(g.std)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {postHoc.length > 0 && (
          <div className="overflow-x-auto rounded-lg border border-[#E7EAF0] dark:border-[#1F2937]">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085] dark:bg-[#0B0F19] dark:border-[#1F2937]">
                <tr>
                  <th className="px-3 py-2">Pairwise Comparison</th>
                  <th className="px-3 py-2">Mean Diff</th>
                  <th className="px-3 py-2">Adjusted p-Value</th>
                  <th className="px-3 py-2">Significant</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E7EAF0] font-mono dark:divide-[#1F2937]">
                {postHoc.map((p, idx) => (
                  <tr key={idx}>
                    <td className="px-3 py-2 font-semibold text-[#111827] dark:text-white">
                      {p.group_a} vs {p.group_b}
                    </td>
                    <td className="px-3 py-2">{fmtNum(p.mean_difference)}</td>
                    <td className="px-3 py-2">{fmtPValue(p.adjusted_p_value)}</td>
                    <td className="px-3 py-2">
                      {p.significant_adjusted ? (
                        <span className="text-[#16A34A] font-semibold">Yes</span>
                      ) : (
                        <span className="text-[#667085]">No</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Statistics"
        description="Compute descriptive statistics, confidence intervals, and hypothesis tests on real dataset columns."
        breadcrumbs={[{ label: "Statistics" }]}
        actions={
          <div className="flex items-center gap-2.5">
            <ApiStatusBadge isLive={apiMeta.isLive} latencyMs={apiMeta.latencyMs} onRefresh={runTest} />
            <button
              type="button"
              onClick={handleExport}
              disabled={!result}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white px-3 py-2 text-xs font-medium text-[#344054] hover:bg-[#F7F8FC] disabled:opacity-50 dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
            >
              <FileDown className="h-3.5 w-3.5" />
              Export Results
            </button>
          </div>
        }
      />

      {loading ? (
        <LoadingState message="Loading statistical workspace..." rows={4} />
      ) : (
        <>
          {/* Configuration Bar */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4 rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]">
            <div>
              <label className="block text-[11px] font-medium text-[#667085] dark:text-[#9CA3AF] mb-1">
                Dataset
              </label>
              <select
                value={selectedDatasetId}
                onChange={(e) => {
                  const id = e.target.value;
                  setSelectedDatasetId(id);
                  const ds = datasets.find((d) => d.id === id);
                  pickDefaultColumns(normalizeCols(ds?.schema));
                }}
                className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-1.5 text-xs font-medium text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              >
                {datasets.map((ds) => (
                  <option key={ds.id} value={ds.id}>
                    {ds.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-medium text-[#667085] dark:text-[#9CA3AF] mb-1">
                {analysisMode === "two_sample_t"
                  ? "First Column"
                  : analysisMode === "anova"
                  ? "Value Column (Numeric)"
                  : "Target Column"}
              </label>
              <select
                value={selectedColumn}
                onChange={(e) => setSelectedColumn(e.target.value)}
                className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-1.5 text-xs font-medium text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              >
                {columns.length === 0 ? (
                  <option value="">No columns loaded</option>
                ) : (
                  columns.map((col) => (
                    <option key={col.name} value={col.name}>
                      {col.name} ({col.type})
                    </option>
                  ))
                )}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-medium text-[#667085] dark:text-[#9CA3AF] mb-1">
                Statistical Test
              </label>
              <select
                value={analysisMode}
                onChange={(e) => setAnalysisMode(e.target.value as StatMode)}
                className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-1.5 text-xs font-medium text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              >
                <option value="descriptive">Descriptive Statistics</option>
                <option value="confidence">95% Confidence Interval</option>
                <option value="normality">Normality Check &amp; Distribution</option>
                <option value="one_sample_t">One-Sample t-Test</option>
                <option value="two_sample_t">Two-Sample t-Test</option>
                <option value="anova">Group Comparison (ANOVA)</option>
              </select>
            </div>

            {analysisMode === "one_sample_t" ? (
              <div>
                <label className="block text-[11px] font-medium text-[#667085] dark:text-[#9CA3AF] mb-1">
                  Hypothesized Mean (μ0)
                </label>
                <input
                  type="number"
                  step="any"
                  value={popmean}
                  onChange={(e) => setPopmean(e.target.value)}
                  className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-1.5 text-xs font-medium text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                />
              </div>
            ) : analysisMode === "two_sample_t" || analysisMode === "anova" ? (
              <div>
                <label className="block text-[11px] font-medium text-[#667085] dark:text-[#9CA3AF] mb-1">
                  {analysisMode === "anova" ? "Grouping Column" : "Second Column"}
                </label>
                <select
                  value={secondaryColumn}
                  onChange={(e) => setSecondaryColumn(e.target.value)}
                  className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-1.5 text-xs font-medium text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                >
                  {columns.map((col) => (
                    <option key={col.name} value={col.name}>
                      {col.name} ({col.type})
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <div className="hidden lg:block" />
            )}

            <div className="flex items-end">
              <button
                type="button"
                onClick={runTest}
                disabled={running || !selectedColumn}
                className="w-full inline-flex items-center justify-center gap-1.5 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-4 py-2 text-xs font-medium text-white disabled:opacity-50"
              >
                {running ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Computing...
                  </>
                ) : (
                  <>
                    <Play className="h-3.5 w-3.5" />
                    Run Analysis
                  </>
                )}
              </button>
            </div>
          </div>

          {error ? (
            <ErrorState title="Statistical Calculation Notice" message={error} onRetry={runTest} />
          ) : running ? (
            <LoadingState message="Executing statistical engine on backend..." rows={3} />
          ) : payload ? (
            <div className="rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-5 dark:border-[#1F2937] dark:bg-[#111827]">
              <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[#E7EAF0] dark:border-[#1F2937]">
                <div>
                  <h3 className="text-base font-semibold text-[#111827] dark:text-white">
                    {analysisMode === "descriptive"
                      ? "Descriptive Statistics Summary"
                      : analysisMode === "confidence"
                      ? "95% Confidence Interval Results"
                      : analysisMode === "normality"
                      ? "Normality & Distribution Analysis"
                      : analysisMode === "one_sample_t"
                      ? "One-Sample t-Test Results"
                      : analysisMode === "two_sample_t"
                      ? "Two-Sample t-Test Results"
                      : "Group Comparison (ANOVA / Kruskal-Wallis)"}
                  </h3>
                  <p className="text-xs text-[#667085]">
                    Dataset: {currentDataset?.name} · Column: <span className="font-mono">{selectedColumn}</span>
                  </p>
                </div>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                    payload.status === "valid"
                      ? "bg-[#16A34A]/10 text-[#16A34A]"
                      : "bg-[#D97706]/10 text-[#D97706]"
                  }`}
                >
                  {payload.status === "valid" ? "All Assumptions Met" : "Valid with Notes"}
                </span>
              </div>

              {/* Human-Readable View by Analysis Mode */}
              {analysisMode === "confidence" && renderConfidenceResult(payload)}
              {analysisMode === "descriptive" && renderDescriptiveResult(colSummary)}
              {analysisMode === "normality" && renderNormalityResult(payload)}
              {(analysisMode === "one_sample_t" || analysisMode === "two_sample_t") &&
                renderHypothesisResult(payload)}
              {analysisMode === "anova" && renderGroupComparisonResult(payload)}

              {/* Assumption Checks */}
              {assumptionChecks.length > 0 && (
                <div className="space-y-2.5 pt-2">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-[#667085]">
                    Diagnostic Assumption Checks
                  </h4>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {assumptionChecks.map((chk, idx) => (
                      <div
                        key={idx}
                        className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3.5 text-xs space-y-1 dark:border-[#1F2937] dark:bg-[#0B0F19]"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="inline-flex items-center gap-1.5 font-semibold text-[#111827] dark:text-white">
                            {chk.passed ? (
                              <CheckCircle2 className="h-3.5 w-3.5 text-[#16A34A]" />
                            ) : (
                              <AlertTriangle className="h-3.5 w-3.5 text-[#D97706]" />
                            )}
                            {chk.name}
                          </span>
                          {chk.p_value != null && (
                            <span className="font-mono text-[11px] text-[#667085]">
                              p = {fmtPValue(chk.p_value)}
                            </span>
                          )}
                        </div>
                        <p className="text-[#344054] dark:text-[#D1D5DB]">{chk.details}</p>
                        {chk.recommendation && (
                          <p className="text-[11px] text-[#667085]">{chk.recommendation}</p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Warnings */}
              {warningsList.length > 0 && (
                <div className="rounded-lg border border-[#D97706]/25 bg-[#D97706]/5 p-3 text-xs text-[#D97706] space-y-1">
                  {warningsList.map((w, i) => (
                    <p key={i}>• {w}</p>
                  ))}
                </div>
              )}

              {/* Collapsible Raw JSON (for debugging/export inspection) */}
              <div className="pt-2 border-t border-[#E7EAF0] dark:border-[#1F2937]">
                <button
                  type="button"
                  onClick={() => setShowRawJson((v) => !v)}
                  className="inline-flex items-center gap-1 text-[11px] font-medium text-[#667085] hover:text-[#111827] dark:hover:text-white"
                >
                  {showRawJson ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                  {showRawJson ? "Hide Raw Output JSON" : "Show Raw Output JSON"}
                </button>
                {showRawJson && (
                  <pre className="mt-2 rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 text-[11px] font-mono text-[#111827] overflow-x-auto dark:border-[#1F2937] dark:bg-[#0B0F19] dark:text-[#E5E7EB]">
                    {JSON.stringify(payload, null, 2)}
                  </pre>
                )}
              </div>
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-[#D0D5DD] bg-white p-10 text-center text-xs text-[#667085] dark:bg-[#111827] dark:border-[#374151]">
              Select a column and click &ldquo;Run Analysis&rdquo; to compute statistical metrics.
            </div>
          )}
        </>
      )}
    </div>
  );
}

export default function StatisticsPage() {
  return (
    <React.Suspense fallback={<LoadingState message="Loading Statistics workspace..." rows={4} />}>
      <StatisticsContent />
    </React.Suspense>
  );
}
