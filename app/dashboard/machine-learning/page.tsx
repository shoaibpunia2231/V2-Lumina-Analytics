"use client";

import * as React from "react";
import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/dashboard/page-header";
import { ApiStatusBadge } from "@/components/dashboard/api-status-badge";
import { LoadingState } from "@/components/dashboard/loading-state";
import { EmptyState } from "@/components/dashboard/empty-state";
import { analyticsApi, type Dataset } from "@/lib/api/analytics-client";
import { useWorkspace } from "@/lib/workspace/workspace-context";
import { Brain, Play, CheckCircle2, Loader2, Send } from "lucide-react";

function MachineLearningContent() {
  const searchParams = useSearchParams();
  const queryDatasetId = searchParams.get("dataset");
  const { activeWorkspaceId, canWriteAnalytics } = useWorkspace();

  const [datasets, setDatasets] = React.useState<Dataset[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = React.useState<string>("");
  const [targetCol, setTargetCol] = React.useState<string>("");
  const [potentialTargets, setPotentialTargets] = React.useState<
    Array<{ column_name: string; suggested_task: string }>
  >([]);
  const [selectedTask, setSelectedTask] = React.useState<"classification" | "regression">("classification");
  const [testSize, setTestSize] = React.useState<number>(0.2);
  const [cvFolds, setCvFolds] = React.useState<number>(5);
  const [loading, setLoading] = React.useState(true);
  const [isTraining, setIsTraining] = React.useState(false);
  const [trainError, setTrainError] = React.useState<string | null>(null);
  const [apiMeta, setApiMeta] = React.useState<{ isLive: boolean; latencyMs?: number }>({
    isLive: false,
  });

  const [comparisonModels, setComparisonModels] = React.useState<any[]>([]);
  const [featureImportance, setFeatureImportance] = React.useState<any[]>([]);
  const [predictInputs, setPredictInputs] = React.useState<string>("{}");
  const [predictionOutput, setPredictionOutput] = React.useState<any>(null);
  const [isPredicting, setIsPredicting] = React.useState(false);

  const showResults = (results: { models?: Record<string, unknown>[]; recommended_model?: { feature_importance?: Record<string, unknown>[] } | null } | null) => {
    setComparisonModels(results?.models || []);
    setFeatureImportance(results?.recommended_model?.feature_importance || []);
  };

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
    setComparisonModels([]);
    setFeatureImportance([]);
    setPredictionOutput(null);
    setTrainError(null);
    async function loadMlContext() {
      const [schemaRes, modelsRes] = await Promise.all([
        analyticsApi.getMlSchema(selectedDatasetId, targetCol || undefined),
        analyticsApi.getLatestMlResults(selectedDatasetId),
      ]);
      if (!active) return;
      if (schemaRes.data) {
        setApiMeta({ isLive: schemaRes.isLive, latencyMs: schemaRes.latencyMs });
        if (schemaRes.data.potential_targets?.length > 0) {
          setPotentialTargets(schemaRes.data.potential_targets);
          const first = schemaRes.data.potential_targets[0];
          setTargetCol(first.column_name);
          setSelectedTask(first.suggested_task === "regression" ? "regression" : "classification");
        }
      }
      if (!schemaRes.success) setTrainError(schemaRes.message || "The columns of this dataset could not be loaded.");
      showResults(modelsRes.data);
    }
    void loadMlContext();
    return () => {
      active = false;
    };
  }, [selectedDatasetId]);

  const handleTrain = async () => {
    if (!selectedDatasetId || !targetCol) return;
    setIsTraining(true);
    setTrainError(null);
    setPredictionOutput(null);
    try {
      const res = await analyticsApi.trainAutoML(selectedDatasetId, {
        target_column: targetCol,
        task_type: selectedTask,
        test_size: testSize,
        cv_folds: cvFolds,
        enable_tuning: false,
        run_async: false,
      });
      setApiMeta({ isLive: res.isLive, latencyMs: res.latencyMs });
      if (res.success && res.data?.id) {
        const resultsRes = await analyticsApi.getMlRunResults(res.data.id);
        if (res.data.status === "failed" || !resultsRes.success) {
          setTrainError(res.data.error_summary || resultsRes.message || "Model training failed.");
        } else {
          showResults(resultsRes.data);
        }
      } else {
        setTrainError(res.message || "Model training could not be completed. Verify target column and backend service.");
      }
    } catch (err: unknown) {
      setTrainError(err instanceof Error ? err.message : "Training failed.");
    } finally {
      setIsTraining(false);
    }
  };

  const handlePredict = async () => {
    const model = comparisonModels.find((m) => m.is_recommended) || comparisonModels[0];
    if (!model?.id) return;
    setIsPredicting(true);
    try {
      const parsed = JSON.parse(predictInputs);
      const res = await analyticsApi.predictWithModel(model.id, [parsed]);
      if (res.success && res.data) {
        setPredictionOutput(res.data);
      } else {
        setTrainError(res.message || "The prediction could not be computed.");
      }
    } catch (err: unknown) {
      setTrainError(err instanceof Error ? err.message : "Invalid JSON input for prediction.");
    } finally {
      setIsPredicting(false);
    }
  };

  if (!loading && datasets.length === 0) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Model Lab"
          description="Train, compare, and evaluate supervised machine learning models."
          breadcrumbs={[{ label: "Machine Learning" }]}
        />
        <EmptyState
          icon={<Brain className="h-5 w-5" />}
          title="No datasets yet"
          description="Upload a dataset to train classification or regression models in Model Lab."
          actionLabel="Upload Dataset"
          actionHref="/dashboard/datasets"
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Model Lab"
        description="Configure target columns, train AutoML candidates, compare evaluation metrics, and run predictions."
        breadcrumbs={[{ label: "Machine Learning" }]}
        actions={
          <ApiStatusBadge
            isLive={apiMeta.isLive}
            latencyMs={apiMeta.latencyMs}
          />
        }
      />

      {loading ? (
        <LoadingState message="Loading Model Lab..." rows={4} />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left Configuration Panel */}
          <div className="lg:col-span-4 rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-4 dark:border-[#1F2937] dark:bg-[#111827]">
            <h2 className="text-sm font-semibold text-[#111827] dark:text-white">Training Configuration</h2>

            <div>
              <label className="block text-xs font-medium text-[#667085] mb-1">Dataset</label>
              <select
                value={selectedDatasetId}
                onChange={(e) => setSelectedDatasetId(e.target.value)}
                className="w-full rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3 py-2 text-xs font-medium text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              >
                {datasets.map((ds) => (
                  <option key={ds.id} value={ds.id}>{ds.name}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#667085] mb-1">Target Column</label>
              <select
                value={targetCol}
                onChange={(e) => setTargetCol(e.target.value)}
                className="w-full rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3 py-2 text-xs font-medium text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              >
                {(potentialTargets.length > 0
                  ? potentialTargets.map((t) => t.column_name)
                  : datasets.find((d) => d.id === selectedDatasetId)?.schema?.map((c) => c.name) || []
                ).map((col) => (
                  <option key={col} value={col}>{col}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#667085] mb-1">Problem Type</label>
              <div className="grid grid-cols-2 gap-1.5 rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-1 dark:border-[#374151] dark:bg-[#0B0F19]">
                {(["classification", "regression"] as const).map((t) => (
                  <button
                    key={t}
                    type="button"
                    onClick={() => setSelectedTask(t)}
                    className={`rounded-md py-1.5 text-xs font-medium capitalize transition-colors ${
                      selectedTask === t
                        ? "bg-white text-[#4F46E5] shadow-xs dark:bg-[#111827]"
                        : "text-[#667085]"
                    }`}
                  >
                    {t}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-[#667085] mb-1">Test Split</label>
                <select
                  value={testSize}
                  onChange={(e) => setTestSize(Number(e.target.value))}
                  className="w-full rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-2.5 py-1.5 text-xs text-[#111827] dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                >
                  <option value={0.2}>20%</option>
                  <option value={0.25}>25%</option>
                  <option value={0.3}>30%</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-[#667085] mb-1">CV Folds</label>
                <select
                  value={cvFolds}
                  onChange={(e) => setCvFolds(Number(e.target.value))}
                  className="w-full rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-2.5 py-1.5 text-xs text-[#111827] dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                >
                  <option value={3}>3 Folds</option>
                  <option value={5}>5 Folds</option>
                  <option value={10}>10 Folds</option>
                </select>
              </div>
            </div>

            {trainError && (
              <p className="rounded-lg border border-[#DC2626]/25 bg-[#DC2626]/5 p-2.5 text-xs text-[#DC2626]">
                {trainError}
              </p>
            )}

            {canWriteAnalytics && (
              <button
                type="button"
                onClick={handleTrain}
                disabled={isTraining || !targetCol}
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-4 py-2.5 text-xs font-medium text-white disabled:opacity-50"
              >
                {isTraining ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Training Models...
                  </>
                ) : (
                  <>
                    <Play className="h-3.5 w-3.5" />
                    Train Model
                  </>
                )}
              </button>
            )}
          </div>

          {/* Right Model Comparison & Prediction */}
          <div className="lg:col-span-8 space-y-6">
            <div className="rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-4 dark:border-[#1F2937] dark:bg-[#111827]">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-[#111827] dark:text-white">
                  Model Comparison
                </h2>
                <span className="text-xs text-[#667085]">{comparisonModels.length} models</span>
              </div>

              {comparisonModels.length === 0 ? (
                <div className="py-10 text-center text-xs text-[#667085] border border-dashed border-[#D0D5DD] rounded-lg">
                  No trained models for this dataset yet. Select a target column and click &ldquo;Train Model&rdquo;.
                </div>
              ) : (
                <div className="space-y-2.5">
                  {comparisonModels.map((m) => {
                    const isRegression = m.task_type === "regression";
                    const score = isRegression ? m.test_metrics?.r2 : m.test_metrics?.accuracy;
                    const shown =
                      score == null ? "—" : isRegression ? Number(score).toFixed(3) : `${(Number(score) * 100).toFixed(1)}%`;
                    return (
                      <div
                        key={m.id}
                        className={`flex items-center justify-between rounded-lg border px-4 py-3 ${
                          m.is_recommended
                            ? "border-[#4F46E5]/40 bg-[#4F46E5]/[0.03]"
                            : "border-[#E7EAF0] bg-[#F7F8FC] dark:border-[#1F2937] dark:bg-[#0B0F19]"
                        }`}
                      >
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-semibold text-[#111827] dark:text-white">
                              {m.model_name || m.algorithm}
                            </span>
                            {m.is_recommended && (
                              <span className="rounded-full bg-[#16A34A]/10 text-[#16A34A] px-2 py-0.5 text-[10px] font-semibold">
                                BEST
                              </span>
                            )}
                          </div>
                          <p className="text-xs text-[#667085] mt-0.5">
                            {m.task_type} · {m.training_duration_seconds ? `${Number(m.training_duration_seconds).toFixed(1)} s` : "Trained"}
                          </p>
                        </div>
                        <span className="font-mono text-base font-semibold text-[#0EA5A4]">
                          {shown}
                          <span className="ml-1.5 font-sans text-[11px] font-normal text-[#667085]">
                            {isRegression ? "R² (test)" : "accuracy (test)"}
                          </span>
                        </span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {featureImportance.length > 0 && (
              <div className="rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-3 dark:border-[#1F2937] dark:bg-[#111827]">
                <h3 className="text-sm font-semibold text-[#111827] dark:text-white">Feature Importance</h3>
                <div className="space-y-2.5">
                  {featureImportance.slice(0, 6).map((fi: any) => (
                    <div key={fi.feature} className="space-y-1">
                      <div className="flex justify-between text-xs">
                        <span className="font-mono text-[#111827] dark:text-white">{fi.feature}</span>
                        <span className="font-mono text-[#667085]">{Number(fi.percentage || 0).toFixed(1)}%</span>
                      </div>
                      <div className="h-1.5 w-full rounded-full bg-[#F1F4F9] overflow-hidden">
                        <div
                          className="h-full rounded-full bg-[#4F46E5]"
                          style={{ width: `${Math.min(100, Number(fi.percentage || 0))}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {comparisonModels.length > 0 && (
              <div className="rounded-xl border border-[#E7EAF0] bg-white p-5 space-y-3 dark:border-[#1F2937] dark:bg-[#111827]">
                <h3 className="text-sm font-semibold text-[#111827] dark:text-white">Run Live Prediction</h3>
                <textarea
                  rows={3}
                  value={predictInputs}
                  onChange={(e) => setPredictInputs(e.target.value)}
                  className="w-full rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 font-mono text-xs text-[#111827] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
                />
                <div className="flex items-center justify-between">
                  <button
                    type="button"
                    onClick={handlePredict}
                    disabled={isPredicting}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[#0EA5A4] hover:bg-[#0D9488] px-3.5 py-2 text-xs font-medium text-white disabled:opacity-50"
                  >
                    <Send className="h-3.5 w-3.5" />
                    {isPredicting ? "Predicting..." : "Predict"}
                  </button>
                  {predictionOutput && (
                    <span className="font-mono text-xs text-[#16A34A]">
                      Output: {JSON.stringify(predictionOutput)}
                    </span>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default function MachineLearningPage() {
  return (
    <React.Suspense fallback={<LoadingState message="Loading Model Lab..." rows={4} />}>
      <MachineLearningContent />
    </React.Suspense>
  );
}
