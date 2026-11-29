"use client";

import * as React from "react";
import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/dashboard/page-header";
import { ApiStatusBadge } from "@/components/dashboard/api-status-badge";
import { LoadingState } from "@/components/dashboard/loading-state";
import { EmptyState } from "@/components/dashboard/empty-state";
import { ErrorState } from "@/components/dashboard/error-state";
import { analyticsApi, type Dataset } from "@/lib/api/analytics-client";
import { useWorkspace } from "@/lib/workspace/workspace-context";
import { AlertCircle, BarChart3, FileDown, RefreshCw } from "lucide-react";

type DatasetColumn = Dataset["schema"][number];

function normalizeSchemaCols(cols: any[] | undefined): DatasetColumn[] {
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

function ExplorationContent() {
  const searchParams = useSearchParams();
  const queryDatasetId = searchParams.get("dataset");
  const { activeWorkspaceId, loading: wsLoading } = useWorkspace();

  const [datasets, setDatasets] = React.useState<Dataset[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = React.useState<string>("");
  const [selectedFeature, setSelectedFeature] = React.useState<string>("");
  const [secondaryFeature, setSecondaryFeature] = React.useState<string>("");
  const [chartType, setChartType] = React.useState<"histogram" | "correlation" | "scatter">("histogram");
  const [loading, setLoading] = React.useState(true);
  const [analyzing, setAnalyzing] = React.useState(false);
  const [edaError, setEdaError] = React.useState<string | null>(null);
  const [apiMeta, setApiMeta] = React.useState<{ isLive: boolean; latencyMs?: number }>({
    isLive: false,
  });

  const [distData, setDistData] = React.useState<any>(null);
  const [corrData, setCorrData] = React.useState<any>(null);
  const [relData, setRelData] = React.useState<any>(null);

  const selectDatasetColumns = React.useCallback((schema: DatasetColumn[]) => {
    if (!schema || schema.length === 0) {
      setSelectedFeature("");
      setSecondaryFeature("");
      return;
    }
    setSelectedFeature(schema[0].name);
    setSecondaryFeature(schema[Math.min(1, schema.length - 1)].name);
  }, []);

  React.useEffect(() => {
    if (wsLoading) return;
    let active = true;
    setLoading(true);
    setEdaError(null);

    analyticsApi.getDatasets(activeWorkspaceId || undefined).then(async (res) => {
      if (!active) return;
      const list = res.data || [];
      if (list.length > 0) {
        const initialId =
          queryDatasetId && list.some((d) => d.id === queryDatasetId) ? queryDatasetId : list[0].id;
        let ds = list.find((d) => d.id === initialId) || list[0];
        let schema = normalizeSchemaCols(ds.schema);

        // Fallback: fetch dedicated /schema endpoint if list payload had no schema
        if (schema.length === 0 && activeWorkspaceId) {
          const schemaRes = await analyticsApi.getDatasetSchema(ds.id, activeWorkspaceId);
          if (!active) return;
          const fetchedCols = normalizeSchemaCols(schemaRes.data?.columns);
          if (fetchedCols.length > 0) {
            schema = fetchedCols;
            ds = { ...ds, schema: fetchedCols };
          }
        }

        const enrichedList = list.map((item) => (item.id === ds.id ? { ...item, schema } : item));
        setDatasets(enrichedList);
        setSelectedDatasetId(ds.id);
        selectDatasetColumns(schema);
        setApiMeta({ isLive: res.isLive, latencyMs: res.latencyMs });
      } else {
        setDatasets([]);
        setSelectedDatasetId("");
        selectDatasetColumns([]);
      }
      setLoading(false);
    });

    return () => {
      active = false;
    };
  }, [queryDatasetId, activeWorkspaceId, wsLoading, selectDatasetColumns]);

  const currentDataset = React.useMemo(
    () => datasets.find((d) => d.id === selectedDatasetId) || datasets[0] || null,
    [datasets, selectedDatasetId]
  );

  // Ensure schema is fetched when switching datasets if missing
  React.useEffect(() => {
    if (!selectedDatasetId || !currentDataset) return;
    if (currentDataset.schema && currentDataset.schema.length > 0) return;

    let active = true;
    analyticsApi.getDatasetSchema(selectedDatasetId, activeWorkspaceId || undefined).then((schemaRes) => {
      if (!active) return;
      const cols = normalizeSchemaCols(schemaRes.data?.columns);
      if (cols.length > 0) {
        setDatasets((prev) =>
          prev.map((d) => (d.id === selectedDatasetId ? { ...d, schema: cols } : d))
        );
        selectDatasetColumns(cols);
      }
    });
    return () => {
      active = false;
    };
  }, [selectedDatasetId, currentDataset, activeWorkspaceId, selectDatasetColumns]);

  const runAnalysis = React.useCallback(async () => {
    if (!selectedDatasetId) return;
    setAnalyzing(true);
    setEdaError(null);
    try {
      if (chartType === "histogram") {
        if (!selectedFeature) {
          setDistData(null);
          return;
        }
        const res = await analyticsApi.getExplorationSummary(selectedDatasetId, selectedFeature);
        setApiMeta({ isLive: res.isLive, latencyMs: res.latencyMs });
        if (!res.success || !res.data) {
          setEdaError(res.message || "Unable to compute column distribution.");
          setDistData(null);
        } else {
          setDistData(res.data);
        }
      } else if (chartType === "correlation") {
        // Let backend inspect all numeric columns in the dataset automatically
        const res = await analyticsApi.getEdaCorrelation(selectedDatasetId);
        setApiMeta({ isLive: res.isLive, latencyMs: res.latencyMs });
        if (!res.success || !res.data) {
          setEdaError(res.message || "Unable to compute correlation matrix.");
          setCorrData(null);
        } else {
          setCorrData(res.data);
        }
      } else if (chartType === "scatter") {
        if (!selectedFeature || !secondaryFeature) {
          setRelData(null);
          return;
        }
        const res = await analyticsApi.getEdaRelationship(
          selectedDatasetId,
          selectedFeature,
          secondaryFeature
        );
        setApiMeta({ isLive: res.isLive, latencyMs: res.latencyMs });
        if (!res.success || !res.data) {
          setEdaError(res.message || "Unable to compute bivariate relationship.");
          setRelData(null);
        } else {
          setRelData(res.data);
        }
      }
    } finally {
      setAnalyzing(false);
    }
  }, [selectedDatasetId, selectedFeature, secondaryFeature, chartType]);

  React.useEffect(() => {
    void runAnalysis();
  }, [runAnalysis]);

  const handleDatasetChange = (id: string) => {
    setSelectedDatasetId(id);
    setDistData(null);
    setCorrData(null);
    setRelData(null);
    const ds = datasets.find((d) => d.id === id);
    selectDatasetColumns(normalizeSchemaCols(ds?.schema));
  };

  const handleExport = () => {
    const payload = {
      dataset: currentDataset?.name,
      chartType,
      feature: selectedFeature,
      secondaryFeature,
      distribution: distData,
      correlation: corrData,
      relationship: relData,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `eda_${currentDataset?.name || "dataset"}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!loading && datasets.length === 0) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Exploratory Data Analysis"
          description="Inspect distributions, summary statistics, correlations, and bivariate relationships."
          breadcrumbs={[{ label: "EDA" }]}
        />
        <EmptyState
          icon={<BarChart3 className="h-5 w-5" />}
          title="No datasets yet"
          description="Upload a dataset to explore feature distributions, correlations, and summary statistics."
          actionLabel="Upload Dataset"
          actionHref="/dashboard/datasets"
        />
      </div>
    );
  }

  const bins: Array<{ label: string; count: number; pct: number }> = React.useMemo(() => {
    if (distData?.bins && Array.isArray(distData.bins) && distData.bins.length > 0) {
      const total = distData.bins.reduce((s: number, b: any) => s + (b.count || 0), 0) || 1;
      return distData.bins.map((b: any) => ({
        label: b.label || `${b.bin_start ?? ""} - ${b.bin_end ?? ""}`,
        count: b.count || 0,
        pct: Math.round(((b.count || 0) / total) * 100),
      }));
    }
    if (distData?.categories && Array.isArray(distData.categories) && distData.categories.length > 0) {
      const total = distData.categories.reduce((s: number, c: any) => s + (c.count || 0), 0) || 1;
      return distData.categories.slice(0, 12).map((c: any) => ({
        label: String(c.value ?? c.label),
        count: c.count || 0,
        pct: Math.round(((c.count || 0) / total) * 100),
      }));
    }
    if (distData?.points && Array.isArray(distData.points) && distData.points.length > 0) {
      const total = distData.points.reduce((s: number, p: any) => s + (p.count || 0), 0) || 1;
      return distData.points.slice(0, 15).map((p: any) => ({
        label: String(p.timestamp ?? ""),
        count: p.count || 0,
        pct: Math.round(((p.count || 0) / total) * 100),
      }));
    }
    return [];
  }, [distData]);

  const columns = currentDataset?.schema || [];
  const corrCols: string[] = corrData?.columns || [];
  const corrMatrix: number[][] = corrData?.matrix || [];
  const topPairs: any[] = corrData?.top_correlated_pairs || [];

  const scatterPoints: Array<{ x: number; y: number }> =
    relData?.chart_type === "scatter" && Array.isArray(relData?.chart_data?.points)
      ? relData.chart_data.points.filter(
          (p: any) => typeof p?.x === "number" && typeof p?.y === "number"
        )
      : [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Exploratory Data Analysis"
        description="Interactive feature distributions, summary statistics, correlations, and bivariate relationships."
        breadcrumbs={[{ label: "EDA" }]}
        actions={
          <div className="flex items-center gap-2.5">
            <ApiStatusBadge isLive={apiMeta.isLive} latencyMs={apiMeta.latencyMs} onRefresh={runAnalysis} />
            <button
              type="button"
              onClick={handleExport}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white px-3 py-2 text-xs font-medium text-[#344054] hover:bg-[#F7F8FC] dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
            >
              <FileDown className="h-3.5 w-3.5" />
              Export EDA
            </button>
          </div>
        }
      />

      {loading ? (
        <LoadingState message="Loading datasets for EDA..." rows={4} />
      ) : (
        <>
          {/* Controls Bar */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4 rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]">
            <div>
              <label className="block text-[11px] font-medium text-[#667085] dark:text-[#9CA3AF] mb-1">
                Dataset
              </label>
              <select
                value={selectedDatasetId}
                onChange={(e) => handleDatasetChange(e.target.value)}
                className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-1.5 text-xs font-medium text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              >
                {datasets.map((ds) => (
                  <option key={ds.id} value={ds.id}>
                    {ds.name} ({ds.rows.toLocaleString()} rows)
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-medium text-[#667085] dark:text-[#9CA3AF] mb-1">
                {chartType === "scatter" ? "X-Axis Column" : "Primary Column"}
              </label>
              <select
                value={selectedFeature}
                onChange={(e) => setSelectedFeature(e.target.value)}
                disabled={chartType === "correlation" || columns.length === 0}
                className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-1.5 text-xs font-medium text-[#111827] disabled:bg-[#F7F8FC] disabled:opacity-50 focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              >
                {columns.length === 0 ? (
                  <option value="">No columns available</option>
                ) : (
                  columns.map((col) => (
                    <option key={col.name} value={col.name}>
                      {col.name} ({col.type})
                    </option>
                  ))
                )}
              </select>
            </div>

            {chartType === "scatter" ? (
              <div>
                <label className="block text-[11px] font-medium text-[#667085] dark:text-[#9CA3AF] mb-1">
                  Y-Axis Column
                </label>
                <select
                  value={secondaryFeature}
                  onChange={(e) => setSecondaryFeature(e.target.value)}
                  disabled={columns.length === 0}
                  className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-1.5 text-xs font-medium text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                >
                  {columns.length === 0 ? (
                    <option value="">No columns available</option>
                  ) : (
                    columns.map((col) => (
                      <option key={col.name} value={col.name}>
                        {col.name} ({col.type})
                      </option>
                    ))
                  )}
                </select>
              </div>
            ) : (
              <div className="flex items-end">
                <button
                  type="button"
                  onClick={runAnalysis}
                  disabled={analyzing}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#D0D5DD] bg-white px-3 py-1.5 text-xs font-medium text-[#344054] hover:border-[#4F46E5] hover:text-[#4F46E5] disabled:opacity-50 dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${analyzing ? "animate-spin" : ""}`} />
                  Refresh Chart
                </button>
              </div>
            )}

            <div>
              <label className="block text-[11px] font-medium text-[#667085] dark:text-[#9CA3AF] mb-1">
                Visualization
              </label>
              <div className="flex rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-0.5 text-xs dark:border-[#374151] dark:bg-[#0B0F19]">
                {(
                  [
                    { id: "histogram", label: "Distribution" },
                    { id: "correlation", label: "Correlation" },
                    { id: "scatter", label: "Relationship" },
                  ] as const
                ).map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setChartType(t.id)}
                    className={`flex-1 rounded-md py-1 font-medium transition-colors ${
                      chartType === t.id
                        ? "bg-white text-[#4F46E5] shadow-xs dark:bg-[#111827]"
                        : "text-[#667085] hover:text-[#111827] dark:text-[#9CA3AF]"
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {edaError && <ErrorState message={edaError} onRetry={runAnalysis} />}

          {/* Distribution View */}
          {chartType === "histogram" && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2 rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-4 dark:border-[#1F2937] dark:bg-[#111827]">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-sm font-semibold text-[#111827] dark:text-white">
                      Distribution of{" "}
                      <span className="font-mono text-[#0EA5A4]">{selectedFeature || "column"}</span>
                    </h3>
                    <p className="text-xs text-[#667085]">
                      Computed on backend dataset records ({currentDataset?.rows.toLocaleString()} rows)
                    </p>
                  </div>
                  {distData?.summary?.type && (
                    <span className="rounded-full bg-[#0EA5A4]/10 px-2.5 py-0.5 text-[11px] font-medium text-[#0EA5A4] capitalize">
                      {distData.summary.type}
                    </span>
                  )}
                </div>

                {bins.length > 0 ? (
                  <div className="space-y-3 pt-2">
                    {bins.map((bucket) => (
                      <div key={bucket.label} className="space-y-1">
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-mono text-[#344054] dark:text-[#D1D5DB] truncate max-w-[60%]">
                            {bucket.label}
                          </span>
                          <span className="font-mono text-[#667085]">
                            {bucket.count.toLocaleString()} ({bucket.pct}%)
                          </span>
                        </div>
                        <div className="h-2.5 w-full rounded-full bg-[#F1F4F9] overflow-hidden dark:bg-[#1F2937]">
                          <div
                            className="h-full rounded-full bg-[#0EA5A4] transition-all duration-300"
                            style={{ width: `${Math.max(2, bucket.pct)}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="py-12 text-center text-xs text-[#667085] border border-dashed border-[#D0D5DD] rounded-lg dark:border-[#374151]">
                    {analyzing
                      ? "Computing distribution bins from backend..."
                      : selectedFeature
                      ? "Distribution data unavailable for this column."
                      : "Select a column above to inspect its distribution."}
                  </div>
                )}
              </div>

              {/* Summary Metrics */}
              <div className="rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-3 dark:border-[#1F2937] dark:bg-[#111827]">
                <h3 className="text-sm font-semibold text-[#111827] dark:text-white">
                  Summary Statistics
                </h3>
                <div className="divide-y divide-[#E7EAF0] text-xs dark:divide-[#1F2937]">
                  {[
                    {
                      label: "Total Rows",
                      value: (distData?.summary?.total_rows ?? currentDataset?.rows)?.toLocaleString() ?? "—",
                    },
                    {
                      label: "Null Count",
                      value:
                        distData?.summary?.null_count !== undefined
                          ? Number(distData.summary.null_count).toLocaleString()
                          : "—",
                    },
                    ...(distData?.stats
                      ? [
                          {
                            label: "Mean",
                            value:
                              distData.stats.mean != null ? Number(distData.stats.mean).toFixed(3) : "—",
                          },
                          {
                            label: "Std Dev",
                            value:
                              distData.stats.std != null ? Number(distData.stats.std).toFixed(3) : "—",
                          },
                          {
                            label: "Min",
                            value: distData.stats.min != null ? String(distData.stats.min) : "—",
                          },
                          {
                            label: "Median",
                            value: distData.stats.median != null ? String(distData.stats.median) : "—",
                          },
                          {
                            label: "Max",
                            value: distData.stats.max != null ? String(distData.stats.max) : "—",
                          },
                          ...(distData?.boxplot
                            ? [
                                {
                                  label: "IQR (Q3 - Q1)",
                                  value:
                                    distData.boxplot.iqr != null
                                      ? Number(distData.boxplot.iqr).toFixed(3)
                                      : "—",
                                },
                                {
                                  label: "IQR Outliers",
                                  value: String(distData.boxplot.outlier_count ?? 0),
                                },
                              ]
                            : []),
                        ]
                      : [
                          {
                            label: "Distinct Values",
                            value:
                              distData?.total_distinct !== undefined
                                ? Number(distData.total_distinct).toLocaleString()
                                : "—",
                          },
                          {
                            label: "Top Category",
                            value: distData?.categories?.[0]?.value
                              ? `${distData.categories[0].value} (${distData.categories[0].count})`
                              : "—",
                          },
                        ]),
                  ].map((item) => (
                    <div key={item.label} className="py-2.5 flex items-center justify-between">
                      <span className="text-[#667085]">{item.label}</span>
                      <span className="font-mono font-semibold text-[#111827] dark:text-white">
                        {item.value}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Correlation View */}
          {chartType === "correlation" && (
            <div className="space-y-4">
              <div className="rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-4 dark:border-[#1F2937] dark:bg-[#111827]">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-sm font-semibold text-[#111827] dark:text-white">
                      Pearson Correlation Matrix
                    </h3>
                    <p className="text-xs text-[#667085]">
                      Pairwise linear correlation across {corrCols.length} numeric features
                    </p>
                  </div>
                </div>

                {corrData?.warnings?.length > 0 && (
                  <div className="flex items-start gap-2 rounded-lg border border-[#D97706]/25 bg-[#D97706]/5 px-3 py-2 text-xs text-[#D97706]">
                    <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                    <span>{corrData.warnings.join(" ")}</span>
                  </div>
                )}

                {corrMatrix.length > 0 ? (
                  <div className="overflow-x-auto">
                    <table className="w-full text-center text-xs font-mono border-collapse">
                      <thead>
                        <tr>
                          <th className="p-2 text-left text-[#667085]">Feature</th>
                          {corrCols.map((c) => (
                            <th key={c} className="p-2 text-[#111827] dark:text-white whitespace-nowrap">
                              {c}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {corrMatrix.map((row, rIdx) => (
                          <tr key={rIdx} className="border-t border-[#E7EAF0] dark:border-[#1F2937]">
                            <td className="p-2 text-left font-semibold text-[#111827] dark:text-white whitespace-nowrap">
                              {corrCols[rIdx]}
                            </td>
                            {row.map((val, cIdx) => {
                              const num = val === null || val === undefined ? 0 : Number(val);
                              const strongPos = num >= 0.5 && rIdx !== cIdx;
                              const strongNeg = num <= -0.5 && rIdx !== cIdx;
                              return (
                                <td
                                  key={cIdx}
                                  title={`${corrCols[rIdx]} vs ${corrCols[cIdx]}: ${num.toFixed(4)}`}
                                  className={`p-2 rounded ${
                                    rIdx === cIdx
                                      ? "bg-[#F1F4F9] text-[#667085] dark:bg-[#1A2234]"
                                      : strongPos
                                      ? "bg-[#0EA5A4]/15 text-[#0EA5A4] font-semibold"
                                      : strongNeg
                                      ? "bg-[#DC2626]/10 text-[#DC2626] font-semibold"
                                      : "text-[#344054] dark:text-[#D1D5DB]"
                                  }`}
                                >
                                  {val === null || val === undefined ? "—" : num.toFixed(2)}
                                </td>
                              );
                            })}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <div className="py-10 text-center text-xs text-[#667085] border border-dashed border-[#D0D5DD] rounded-lg dark:border-[#374151]">
                    {analyzing
                      ? "Computing correlation matrix..."
                      : "Need at least 2 numeric columns with non-zero variance to compute correlations."}
                  </div>
                )}
              </div>

              {topPairs.length > 0 && (
                <div className="rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-3 dark:border-[#1F2937] dark:bg-[#111827]">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-[#667085]">
                    Top Correlated Feature Pairs
                  </h4>
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                    {topPairs.slice(0, 6).map((pair, idx) => (
                      <div
                        key={idx}
                        className="flex items-center justify-between rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3 py-2 text-xs dark:border-[#1F2937] dark:bg-[#0B0F19]"
                      >
                        <span className="font-mono text-[#111827] dark:text-white truncate mr-2">
                          {pair.column_1} ↔ {pair.column_2}
                        </span>
                        <span
                          className={`font-mono font-semibold shrink-0 ${
                            pair.correlation >= 0 ? "text-[#0EA5A4]" : "text-[#DC2626]"
                          }`}
                        >
                          {Number(pair.correlation).toFixed(3)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Relationship View */}
          {chartType === "scatter" && (
            <div className="rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-4 dark:border-[#1F2937] dark:bg-[#111827]">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-[#111827] dark:text-white">
                  Bivariate Relationship:{" "}
                  <span className="font-mono text-[#4F46E5]">{selectedFeature || "X"}</span> vs{" "}
                  <span className="font-mono text-[#0EA5A4]">{secondaryFeature || "Y"}</span>
                </h3>
                {relData?.chart_type && (
                  <span className="rounded-full bg-[#4F46E5]/10 px-2.5 py-0.5 text-[11px] font-medium text-[#4F46E5] capitalize">
                    {relData.chart_type}
                  </span>
                )}
              </div>

              {relData ? (
                <div className="space-y-4 text-xs">
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                      <span className="text-[#667085]">Relationship Type</span>
                      <p className="mt-1 font-semibold text-[#111827] dark:text-white">
                        {(relData.relationship_type || "computed").replace(/_/g, " ")}
                      </p>
                    </div>
                    <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                      <span className="text-[#667085]">Pearson Correlation</span>
                      <p className="mt-1 font-mono font-semibold text-[#0EA5A4]">
                        {relData.correlation != null ? Number(relData.correlation).toFixed(4) : "—"}
                      </p>
                    </div>
                    <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                      <span className="text-[#667085]">Spearman Correlation</span>
                      <p className="mt-1 font-mono font-semibold text-[#4F46E5]">
                        {relData.spearman != null ? Number(relData.spearman).toFixed(4) : "—"}
                      </p>
                    </div>
                    <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                      <span className="text-[#667085]">Linear Fit R²</span>
                      <p className="mt-1 font-mono font-semibold text-[#111827] dark:text-white">
                        {relData.regression?.r_squared != null
                          ? Number(relData.regression.r_squared).toFixed(4)
                          : "—"}
                      </p>
                    </div>
                  </div>

                  {/* Scatter Plot Visualization */}
                  {relData.chart_type === "scatter" && scatterPoints.length > 0 && (() => {
                    const xs = scatterPoints.map((p) => p.x);
                    const ys = scatterPoints.map((p) => p.y);
                    const minX = Math.min(...xs);
                    const maxX = Math.max(...xs);
                    const minY = Math.min(...ys);
                    const maxY = Math.max(...ys);
                    const spanX = maxX - minX || 1;
                    const spanY = maxY - minY || 1;
                    const w = 640;
                    const h = 260;
                    const pad = 32;
                    const toX = (x: number) => pad + ((x - minX) / spanX) * (w - pad * 2);
                    const toY = (y: number) => h - pad - ((y - minY) / spanY) * (h - pad * 2);

                    const reg = relData.regression;
                    const hasLine = reg && reg.slope != null && reg.intercept != null;
                    const yStart = hasLine ? reg.slope * minX + reg.intercept : 0;
                    const yEnd = hasLine ? reg.slope * maxX + reg.intercept : 0;

                    return (
                      <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-4 dark:border-[#1F2937] dark:bg-[#0B0F19]">
                        <div className="flex items-center justify-between text-[11px] text-[#667085] mb-2">
                          <span>Showing {scatterPoints.length.toLocaleString()} plotted observations</span>
                          <span className="font-mono">
                            X: [{minX.toFixed(1)}, {maxX.toFixed(1)}] · Y: [{minY.toFixed(1)}, {maxY.toFixed(1)}]
                          </span>
                        </div>
                        <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-64 overflow-visible">
                          <line x1={pad} y1={h - pad} x2={w - pad} y2={h - pad} stroke="#CBD5E1" strokeWidth="1" />
                          <line x1={pad} y1={pad} x2={pad} y2={h - pad} stroke="#CBD5E1" strokeWidth="1" />
                          {scatterPoints.map((p, i) => (
                            <circle
                              key={i}
                              cx={toX(p.x)}
                              cy={toY(p.y)}
                              r="3"
                              fill="#0EA5A4"
                              fillOpacity="0.65"
                            />
                          ))}
                          {hasLine && (
                            <line
                              x1={toX(minX)}
                              y1={Math.max(pad, Math.min(h - pad, toY(yStart)))}
                              x2={toX(maxX)}
                              y2={Math.max(pad, Math.min(h - pad, toY(yEnd)))}
                              stroke="#4F46E5"
                              strokeWidth="2"
                              strokeDasharray="4 3"
                            />
                          )}
                        </svg>
                      </div>
                    );
                  })()}

                  {/* Grouped Boxplot / Categorical vs Numeric */}
                  {relData.chart_type === "boxplot" && Array.isArray(relData.chart_data?.groups) && (
                    <div className="overflow-x-auto rounded-lg border border-[#E7EAF0] dark:border-[#1F2937]">
                      <table className="w-full text-left text-xs">
                        <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085] dark:bg-[#0B0F19] dark:border-[#1F2937]">
                          <tr>
                            <th className="px-3 py-2">Category</th>
                            <th className="px-3 py-2">Count</th>
                            <th className="px-3 py-2">Mean</th>
                            <th className="px-3 py-2">Median</th>
                            <th className="px-3 py-2">Min</th>
                            <th className="px-3 py-2">Max</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#E7EAF0] font-mono dark:divide-[#1F2937]">
                          {relData.chart_data.groups.map((g: any) => (
                            <tr key={g.category}>
                              <td className="px-3 py-2 font-semibold text-[#111827] dark:text-white">
                                {g.category}
                              </td>
                              <td className="px-3 py-2">{g.count}</td>
                              <td className="px-3 py-2 text-[#0EA5A4]">{g.mean?.toFixed?.(2) ?? g.mean}</td>
                              <td className="px-3 py-2">{g.median?.toFixed?.(2) ?? g.median}</td>
                              <td className="px-3 py-2 text-[#667085]">{g.min}</td>
                              <td className="px-3 py-2 text-[#667085]">{g.max}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}

                  {/* Crosstab / Categorical vs Categorical */}
                  {relData.chart_type === "crosstab" && Array.isArray(relData.chart_data?.matrix) && (
                    <div className="overflow-x-auto rounded-lg border border-[#E7EAF0] dark:border-[#1F2937]">
                      <table className="w-full text-center text-xs font-mono">
                        <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085] dark:bg-[#0B0F19] dark:border-[#1F2937]">
                          <tr>
                            <th className="px-3 py-2 text-left">{selectedFeature} \ {secondaryFeature}</th>
                            {(relData.chart_data.y_categories || []).map((yc: string) => (
                              <th key={yc} className="px-3 py-2">{yc}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#E7EAF0] dark:divide-[#1F2937]">
                          {(relData.chart_data.x_categories || []).map((xc: string, ri: number) => (
                            <tr key={xc}>
                              <td className="px-3 py-2 text-left font-semibold text-[#111827] dark:text-white">
                                {xc}
                              </td>
                              {(relData.chart_data.matrix[ri] || []).map((cell: number, ci: number) => (
                                <td key={ci} className="px-3 py-2">{cell}</td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              ) : (
                <div className="py-10 text-center text-xs text-[#667085] border border-dashed border-[#D0D5DD] rounded-lg dark:border-[#374151]">
                  {analyzing
                    ? "Computing bivariate relationship..."
                    : "Select X and Y columns above to inspect their bivariate relationship."}
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}

export default function ExplorationPage() {
  return (
    <React.Suspense fallback={<LoadingState message="Loading EDA workspace..." rows={4} />}>
      <ExplorationContent />
    </React.Suspense>
  );
}
