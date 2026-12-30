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
import { TrendingUp, Play, RotateCw, FileDown } from "lucide-react";

function formatTimestamp(value: string, frequency: string): string {
  return frequency === "H" ? value.slice(0, 16).replace("T", " ") : value.slice(0, 10);
}

function ForecastingContent() {
  const searchParams = useSearchParams();
  const queryDatasetId = searchParams.get("dataset");
  const { activeWorkspaceId, canWriteAnalytics } = useWorkspace();

  const [datasets, setDatasets] = React.useState<Dataset[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = React.useState<string>("");
  const [timestampColumn, setTimestampColumn] = React.useState<string>("");
  const [targetColumn, setTargetColumn] = React.useState<string>("");
  const [availableTimestamps, setAvailableTimestamps] = React.useState<string[]>([]);
  const [availableTargets, setAvailableTargets] = React.useState<string[]>([]);
  const [frequency, setFrequency] = React.useState<string>("D");
  const [horizon, setHorizon] = React.useState<string>("14");
  const [algorithm, setAlgorithm] = React.useState<string>("random_forest");

  const [loading, setLoading] = React.useState(true);
  const [isForecasting, setIsForecasting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [apiMeta, setApiMeta] = React.useState<{ isLive: boolean; latencyMs?: number }>({
    isLive: false,
  });

  const [metrics, setMetrics] = React.useState<any>(null);
  const [forecastPoints, setForecastPoints] = React.useState<any[]>([]);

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
    setMetrics(null);
    setForecastPoints([]);
    setError(null);
    analyticsApi.getForecastingSchema(selectedDatasetId).then((res) => {
      if (!active) return;
      setApiMeta((prev) => ({ ...prev, isLive: res.isLive }));
      if (res.data) {
        const tsCols = res.data.recommended_timestamps || [];
        const tgtCols = res.data.recommended_targets || [];
        setAvailableTimestamps(tsCols);
        setAvailableTargets(tgtCols);
        setTimestampColumn(tsCols[0] || "");
        setTargetColumn(tgtCols[0] || "");
        if (res.data.inferred_frequency) setFrequency(res.data.inferred_frequency);
      } else {
        setAvailableTimestamps([]);
        setAvailableTargets([]);
        setError(res.message || "The columns of this dataset could not be loaded.");
      }
    });
    return () => {
      active = false;
    };
  }, [selectedDatasetId, datasets]);

  const handleGenerateForecast = async () => {
    if (!selectedDatasetId || !targetColumn || !timestampColumn) return;
    setIsForecasting(true);
    setError(null);
    try {
      const runRes = await analyticsApi.runForecasting(selectedDatasetId, {
        timestamp_column: timestampColumn,
        target_column: targetColumn,
        algorithm,
        frequency,
        forecast_horizon: Number(horizon),
        configuration: { confidence_level: 0.95 },
        run_async: false,
      });
      setApiMeta({ isLive: runRes.isLive, latencyMs: runRes.latencyMs });
      if (runRes.data?.status === "failed") {
        setError(runRes.data.error_summary || "The forecast could not be computed.");
      } else if (runRes.data?.id) {
        setMetrics(runRes.data.evaluation_metrics?.test || runRes.data.evaluation_metrics?.validation || null);
        const detail = await analyticsApi.getForecastingResults(runRes.data.id, "forecast");
        if (!detail.success) setError(detail.message || "The forecast values could not be loaded.");
        if (detail.data) {
          const pts = Array.isArray(detail.data)
            ? detail.data
            : detail.data.results || [];
          setForecastPoints(pts);
        }
      } else {
        setError(runRes.message || "Forecast generation returned no results. Verify date and numeric target columns.");
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to generate forecast.");
    } finally {
      setIsForecasting(false);
    }
  };

  const handleExport = () => {
    const blob = new Blob(
      [JSON.stringify({ dataset_id: selectedDatasetId, metrics, points: forecastPoints }, null, 2)],
      { type: "application/json" }
    );
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `forecast_${selectedDatasetId}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!loading && datasets.length === 0) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Forecasting"
          description="Time-series forecasting with confidence intervals and error metrics."
          breadcrumbs={[{ label: "Forecasting" }]}
        />
        <EmptyState
          icon={<TrendingUp className="h-5 w-5" />}
          title="No datasets yet"
          description="Upload a time-series dataset with a date column and numeric target to generate forecasts."
          actionLabel="Upload Dataset"
          actionHref="/dashboard/datasets"
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Forecasting"
        description="Configure time-series horizon, train forecasting models, and inspect prediction intervals."
        breadcrumbs={[{ label: "Forecasting" }]}
        actions={
          <div className="flex items-center gap-2.5">
            <ApiStatusBadge isLive={apiMeta.isLive} latencyMs={apiMeta.latencyMs} />
            <button
              type="button"
              onClick={handleExport}
              disabled={forecastPoints.length === 0}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white px-3 py-2 text-xs font-medium text-[#344054] hover:bg-[#F7F8FC] disabled:opacity-50 dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
            >
              <FileDown className="h-3.5 w-3.5" />
              Export
            </button>
          </div>
        }
      />

      {loading ? (
        <LoadingState message="Loading Forecasting workspace..." rows={4} />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left Configuration */}
          <div className="lg:col-span-4 rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-4 dark:border-[#1F2937] dark:bg-[#111827]">
            <h2 className="text-sm font-semibold text-[#111827] dark:text-white">Forecast Configuration</h2>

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
              <label className="block text-xs font-medium text-[#667085] mb-1">Date / Timestamp Column</label>
              <select
                value={timestampColumn}
                onChange={(e) => setTimestampColumn(e.target.value)}
                className="w-full rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3 py-2 text-xs font-medium text-[#111827] dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              >
                {availableTimestamps.map((col) => (
                  <option key={col} value={col}>{col}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#667085] mb-1">Target Metric Column</label>
              <select
                value={targetColumn}
                onChange={(e) => setTargetColumn(e.target.value)}
                className="w-full rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3 py-2 text-xs font-medium text-[#111827] dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              >
                {availableTargets.map((col) => (
                  <option key={col} value={col}>{col}</option>
                ))}
              </select>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-[#667085] mb-1">Horizon</label>
                <select
                  value={horizon}
                  onChange={(e) => setHorizon(e.target.value)}
                  className="w-full rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-2.5 py-2 text-xs text-[#111827] dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                >
                  <option value="7">7 periods</option>
                  <option value="14">14 periods</option>
                  <option value="30">30 periods</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-[#667085] mb-1">Model</label>
                <select
                  value={algorithm}
                  onChange={(e) => setAlgorithm(e.target.value)}
                  className="w-full rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-2.5 py-2 text-xs text-[#111827] dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                >
                  <option value="random_forest">Random Forest</option>
                  <option value="gradient_boosting">Gradient Boosting</option>
                  <option value="holt_winters">Holt-Winters</option>
                  <option value="arima">ARIMA</option>
                  <option value="seasonal_naive">Seasonal Naive</option>
                  <option value="exponential_smoothing">Exponential Smoothing</option>
                </select>
              </div>
            </div>

            {canWriteAnalytics && (
              <button
                type="button"
                onClick={handleGenerateForecast}
                disabled={isForecasting || !timestampColumn || !targetColumn}
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-4 py-2.5 text-xs font-medium text-white disabled:opacity-50"
              >
                {isForecasting ? (
                  <>
                    <RotateCw className="h-3.5 w-3.5 animate-spin" />
                    Forecasting...
                  </>
                ) : (
                  <>
                    <Play className="h-3.5 w-3.5" />
                    Generate Forecast
                  </>
                )}
              </button>
            )}
          </div>

          {/* Right Forecast Results */}
          <div className="lg:col-span-8 space-y-5">
            {error && <ErrorState message={error} onRetry={handleGenerateForecast} />}

            {metrics || forecastPoints.length > 0 ? (
              <>
                {metrics && (
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    {[
                      { label: "RMSE", val: metrics.rmse != null ? Number(metrics.rmse).toFixed(2) : "—" },
                      { label: "MAE", val: metrics.mae != null ? Number(metrics.mae).toFixed(2) : "—" },
                      { label: "sMAPE", val: metrics.smape != null ? `${Number(metrics.smape).toFixed(2)}%` : "—" },
                      { label: "R² Score", val: metrics.r2 != null ? Number(metrics.r2).toFixed(3) : "—" },
                    ].map((m) => (
                      <div
                        key={m.label}
                        className="rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]"
                      >
                        <span className="text-xs text-[#667085]">{m.label}</span>
                        <p className="mt-1 font-mono text-xl font-semibold text-[#0EA5A4]">{m.val}</p>
                      </div>
                    ))}
                  </div>
                )}

                <div className="rounded-xl border border-[#E7EAF0] bg-white overflow-x-auto dark:border-[#1F2937] dark:bg-[#111827]">
                  <table className="w-full text-left text-xs font-mono">
                    <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085] dark:bg-[#0B0F19] dark:border-[#1F2937]">
                      <tr>
                        <th className="px-4 py-2.5">Timestamp</th>
                        <th className="px-4 py-2.5">Type</th>
                        <th className="px-4 py-2.5">Value</th>
                        <th className="px-4 py-2.5">95% Interval</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#E7EAF0] dark:divide-[#1F2937]">
                      {forecastPoints.slice(0, 40).map((pt: any, i: number) => (
                        <tr key={i} className="hover:bg-[#F7F8FC] dark:hover:bg-[#1A2234]">
                          <td className="px-4 py-2 text-[#111827] dark:text-white">{formatTimestamp(pt.timestamp, frequency)}</td>
                          <td className="px-4 py-2">
                            <span
                              className={`rounded-full px-2 py-0.5 text-[10px] font-sans font-medium ${
                                pt.point_type === "forecast"
                                  ? "bg-[#4F46E5]/10 text-[#4F46E5]"
                                  : "bg-[#F1F4F9] text-[#667085]"
                              }`}
                            >
                              {pt.point_type || "forecast"}
                            </span>
                          </td>
                          <td className="px-4 py-2 font-semibold text-[#0EA5A4]">
                            {pt.predicted_value == null ? "—" : Number(pt.predicted_value).toFixed(2)}
                          </td>
                          <td className="px-4 py-2 text-[#667085]">
                            {pt.lower_bound != null && pt.upper_bound != null
                              ? `[${Number(pt.lower_bound).toFixed(2)}, ${Number(pt.upper_bound).toFixed(2)}]`
                              : "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            ) : (
              <div className="rounded-xl border border-dashed border-[#D0D5DD] bg-white p-12 text-center space-y-2 dark:border-[#374151] dark:bg-[#111827]">
                <TrendingUp className="mx-auto h-7 w-7 text-[#98A2B3]" />
                <h3 className="text-sm font-semibold text-[#111827] dark:text-white">
                  Configure and generate a forecast
                </h3>
                <p className="text-xs text-[#667085] max-w-md mx-auto">
                  Select your timestamp and target columns, choose a forecast horizon, and click &ldquo;Generate Forecast&rdquo;.
                </p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default function ForecastingPage() {
  return (
    <React.Suspense fallback={<LoadingState message="Loading Forecasting workspace..." rows={4} />}>
      <ForecastingContent />
    </React.Suspense>
  );
}
