"use client";

import * as React from "react";
import { useSearchParams } from "next/navigation";
import { AlertTriangle, CheckCircle2, ChevronDown, Circle, ClipboardList, FileDown, Loader2, MinusCircle, Play, Printer, RotateCw, XCircle } from "lucide-react";
import { PageHeader } from "@/components/dashboard/page-header";
import { LoadingState } from "@/components/dashboard/loading-state";
import { EmptyState } from "@/components/dashboard/empty-state";
import { ErrorState } from "@/components/dashboard/error-state";
import { SummaryReport } from "@/components/summary/summary-report";
import { analyticsApi, type Dataset } from "@/lib/api/analytics-client";
import type { WorkflowOptions, WorkflowPhase, WorkflowRun, WorkflowSummaryResult } from "@/lib/api/workflow-types";
import { useWorkspace } from "@/lib/workspace/workspace-context";

const POLL_MS = 1500;
const CARD = "rounded-xl border border-[#E7EAF0] bg-white p-5 dark:border-[#1F2937] dark:bg-[#111827]";
const FIELD =
  "w-full rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3 py-2 text-xs font-medium text-[#111827] focus:border-[#4F46E5] focus:outline-none disabled:opacity-60 dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white";
const LABEL = "mb-1 block text-xs font-medium text-[#667085] dark:text-[#9CA3AF]";
const SECONDARY =
  "inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-white px-3 py-2 text-xs font-medium text-[#344054] hover:border-[#4F46E5] hover:text-[#4F46E5] disabled:opacity-50 dark:border-[#374151] dark:bg-[#111827] dark:text-[#D1D5DB]";

const STATUS = {
  not_started: { label: "Not started", icon: Circle, tone: "text-[#667085] dark:text-[#9CA3AF]" },
  in_progress: { label: "In progress", icon: Loader2, tone: "text-[#4F46E5] dark:text-[#818CF8]" },
  passed: { label: "Passed", icon: CheckCircle2, tone: "text-[#15803D] dark:text-[#4ADE80]" },
  failed: { label: "Failed", icon: XCircle, tone: "text-[#DC2626] dark:text-[#F87171]" },
  skipped: { label: "Skipped", icon: MinusCircle, tone: "text-[#B45309] dark:text-[#FBBF24]" },
} as const;
const RUN_STATUS = { queued: "Waiting to start", running: "In progress", completed: "Completed", failed: "Stopped" } as const;

const isActive = (run: WorkflowRun | null) => run?.status === "queued" || run?.status === "running";

function PhaseRow({ phase, canRetry, busy, onRetry }: { phase: WorkflowPhase; canRetry: boolean; busy: boolean; onRetry: () => void }) {
  const [open, setOpen] = React.useState(false);
  const { label, icon: Icon, tone } = STATUS[phase.status];
  const passed = phase.checks.filter((check) => check.passed).length;
  const seconds = phase.started_at && phase.completed_at ? (new Date(phase.completed_at).getTime() - new Date(phase.started_at).getTime()) / 1000 : null;
  return (
    <li className="py-2.5">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <Icon className={`h-4 w-4 shrink-0 ${tone} ${phase.status === "in_progress" ? "animate-spin" : ""}`} aria-hidden="true" />
        <span className="min-w-0 flex-1 text-sm font-medium text-[#111827] dark:text-white">
          {phase.position}. {phase.label}
        </span>
        <span className={`text-xs font-medium ${tone}`}>{label}</span>
        <span className="w-14 text-right text-xs tabular-nums text-[#667085] dark:text-[#9CA3AF]">{seconds === null ? "" : `${seconds.toFixed(1)} s`}</span>
        {phase.checks.length > 0 && (
          <button type="button" onClick={() => setOpen(!open)} aria-expanded={open} className="inline-flex items-center gap-1 rounded text-xs text-[#667085] hover:text-[#4F46E5] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5] dark:text-[#9CA3AF]">
            {passed} of {phase.checks.length} checks
            <ChevronDown className={`h-3.5 w-3.5 transition-transform ${open ? "rotate-180" : ""}`} aria-hidden="true" />
          </button>
        )}
        {canRetry && phase.can_retry && (
          <button type="button" onClick={onRetry} disabled={busy} className={SECONDARY} aria-label={`${phase.status === "failed" ? "Retry" : "Run again"}: ${phase.label}`}>
            <RotateCw className="h-3 w-3" aria-hidden="true" /> {phase.status === "failed" ? "Retry" : "Run again"}
          </button>
        )}
      </div>
      {(phase.error_message || phase.skip_reason) && (
        <p className={`ml-7 mt-1 text-xs ${phase.error_message ? STATUS.failed.tone : "text-[#667085] dark:text-[#9CA3AF]"}`}>{phase.error_message || phase.skip_reason}</p>
      )}
      {open && (
        <ul className="ml-7 mt-2 space-y-1 text-xs text-[#475467] dark:text-[#D1D5DB]">
          {phase.checks.map((check) => (
            <li key={check.name} className="flex gap-2">
              {check.passed ? (
                <CheckCircle2 className={`mt-0.5 h-3.5 w-3.5 shrink-0 ${STATUS.passed.tone}`} aria-label="Passed" />
              ) : (
                <AlertTriangle className={`mt-0.5 h-3.5 w-3.5 shrink-0 ${check.blocking ? STATUS.failed.tone : STATUS.skipped.tone}`} aria-label={check.blocking ? "Failed" : "Warning"} />
              )}
              <span><span className="font-medium">{check.name}</span>{check.detail && `: ${check.detail}`}</span>
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}

function ExecutiveSummaryContent() {
  const queryDatasetId = useSearchParams().get("dataset");
  const { activeWorkspaceId, canWriteAnalytics } = useWorkspace();

  const [datasets, setDatasets] = React.useState<Dataset[]>([]);
  const [datasetId, setDatasetId] = React.useState("");
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);

  const [options, setOptions] = React.useState<WorkflowOptions | null>(null);
  const [optionsError, setOptionsError] = React.useState<string | null>(null);
  const [target, setTarget] = React.useState("");
  const [dateColumn, setDateColumn] = React.useState("");
  const [valueColumn, setValueColumn] = React.useState("");
  const [frequency, setFrequency] = React.useState("");
  const [horizon, setHorizon] = React.useState("12");

  const [runs, setRuns] = React.useState<WorkflowRun[]>([]);
  const [run, setRun] = React.useState<WorkflowRun | null>(null);
  const [result, setResult] = React.useState<WorkflowSummaryResult | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [exporting, setExporting] = React.useState<string | null>(null);
  const [message, setMessage] = React.useState<string | null>(null);

  React.useEffect(() => {
    let current = true;
    analyticsApi.getDatasets(activeWorkspaceId || undefined).then((res) => {
      if (!current) return;
      setDatasets(res.data);
      setLoadError(res.success ? null : res.message || "The datasets could not be loaded.");
      const wanted = res.data.find((d) => d.id === queryDatasetId) ?? res.data[0];
      setDatasetId(wanted?.id ?? "");
      setLoading(false);
    });
    return () => { current = false; };
  }, [activeWorkspaceId, queryDatasetId]);

  const selectDataset = (id: string) => {
    if (id === datasetId) return;
    // Results of one dataset are never shown under the name of another.
    setOptions(null);
    setOptionsError(null);
    setRuns([]);
    setRun(null);
    setResult(null);
    setMessage(null);
    setDatasetId(id);
  };

  React.useEffect(() => {
    if (!datasetId) return;
    let current = true;
    void Promise.all([analyticsApi.getWorkflowOptions(datasetId), analyticsApi.getWorkflowRuns(datasetId)]).then(([opts, list]) => {
      if (!current) return;
      setOptions(opts.data);
      setOptionsError(opts.success ? null : opts.message || "The columns of this dataset could not be read.");
      setRuns(list.data);
      setRun(list.data[0] ?? null);
      if (!list.success) setMessage(list.message || "Earlier runs could not be loaded.");
      // "Run again" repeats the settings of the last run, as far as the columns still exist.
      const last = list.data[0]?.config;
      const forecast = last?.forecast;
      const o = opts.data;
      setTarget(o?.targets.some((t) => t.column === last?.target_column) ? last?.target_column ?? "" : "");
      setDateColumn(last && !forecast ? "" : o?.date_columns.find((d) => d === forecast?.timestamp_column) ?? o?.date_columns[0] ?? "");
      setValueColumn(o?.value_columns.find((v) => v === forecast?.target_column) ?? o?.value_columns[0] ?? "");
      setFrequency(forecast ? forecast.frequency ?? "" : o?.suggested_frequency ?? "");
      if (forecast) setHorizon(String(forecast.horizon));
    });
    return () => { current = false; };
  }, [datasetId]);

  // Follow a run until it ends.
  const runId = run?.id;
  const active = isActive(run);
  React.useEffect(() => {
    if (!runId || !active) return;
    let current = true;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      const res = await analyticsApi.getWorkflowRun(datasetId, runId);
      if (!current) return;
      if (res.data) setRun(res.data);
      setMessage(res.success ? null : res.message || "The status could not be updated. Trying again.");
      timer = setTimeout(poll, res.success ? POLL_MS : POLL_MS * 4);
    };
    timer = setTimeout(poll, POLL_MS);
    return () => { current = false; clearTimeout(timer); };
  }, [datasetId, runId, active]);

  // Load the summary, or the reasons why there is none, once the run has ended.
  const finishedAt = run?.completed_at;
  React.useEffect(() => {
    if (!runId || active) return;
    let current = true;
    analyticsApi.getWorkflowSummary(datasetId, runId).then((res) => {
      if (!current) return;
      setResult(res.data);
      if (!res.success) setMessage(res.message || "The summary could not be loaded.");
    });
    return () => { current = false; };
  }, [datasetId, runId, active, finishedAt]);

  const showRun = (next: WorkflowRun | null) => {
    setResult(null);
    setMessage(null);
    setRun(next);
    if (next) setRuns((list) => [next, ...list.filter((r) => r.id !== next.id)].sort((a, b) => b.created_at.localeCompare(a.created_at)));
  };

  const periods = Number(horizon);
  const horizonError = dateColumn && valueColumn && !(Number.isInteger(periods) && periods >= 1 && periods <= 365);

  const start = async () => {
    setBusy(true);
    setMessage(null);
    const chosen = options?.targets.find((t) => t.column === target);
    const res = await analyticsApi.startWorkflow(datasetId, {
      ...(chosen && { target_column: chosen.column, task_type: chosen.task_type }),
      ...(dateColumn && valueColumn && {
        forecast: { timestamp_column: dateColumn, target_column: valueColumn, horizon: periods, ...(frequency && { frequency }) },
      }),
    });
    setBusy(false);
    if (res.data) showRun(res.data);
    else setMessage(res.message || "The analysis could not be started.");
  };

  const retry = async (phase: string) => {
    if (!run) return;
    setBusy(true);
    const res = await analyticsApi.retryWorkflowPhase(datasetId, run.id, phase);
    setBusy(false);
    if (res.data) showRun(res.data);
    else setMessage(res.message || "The phase could not be repeated.");
  };

  const download = async (format: "pdf" | "xlsx") => {
    if (!run) return;
    setExporting(format);
    setMessage(null);
    const res = await analyticsApi.downloadFile(analyticsApi.getWorkflowSummaryExportUrl(datasetId, run.id, format), `executive-summary.${format}`);
    setExporting(null);
    if (!res.success) setMessage(res.message || "The file could not be created.");
  };

  if (loading) return <LoadingState message="Loading datasets..." rows={4} />;
  const header = (
    <PageHeader
      title="Executive Summary"
      description="Runs every analysis step on a dataset, checks each result, and writes the summary only when all required steps have passed."
      breadcrumbs={[{ label: "Executive Summary" }]}
    />
  );
  if (loadError) return <div className="space-y-6">{header}<ErrorState message={loadError} onRetry={() => window.location.reload()} /></div>;
  if (datasets.length === 0) {
    return (
      <div className="space-y-6">
        {header}
        <EmptyState icon={<ClipboardList className="h-5 w-5" />} title="No datasets yet" description="Upload a dataset to run the analysis and get its summary." actionLabel="Upload Dataset" actionHref="/dashboard/datasets" />
      </div>
    );
  }

  const summary = result?.available ? result.summary : null;
  const done = run ? run.phases.filter((p) => p.status === "passed" || p.status === "skipped").length : 0;

  return (
    <div className="space-y-6">
      <div className="print:hidden">{header}</div>

      <div className={`${CARD} space-y-4 print:hidden`}>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label htmlFor="es-dataset" className={LABEL}>Dataset</label>
            <select id="es-dataset" value={datasetId} onChange={(e) => selectDataset(e.target.value)} disabled={busy} className={FIELD}>
              {datasets.map((d) => <option key={d.id} value={d.id}>{d.name} ({d.rows.toLocaleString()} rows)</option>)}
            </select>
          </div>
          {canWriteAnalytics && options && (
            <>
              <div>
                <label htmlFor="es-target" className={LABEL}>Column to predict</label>
                <select id="es-target" value={target} onChange={(e) => setTarget(e.target.value)} disabled={active} className={FIELD}>
                  <option value="">None: skip machine learning</option>
                  {options.targets.map((t) => <option key={t.column} value={t.column}>{t.column} ({t.task_type === "regression" ? "number" : `${t.distinct} classes`})</option>)}
                </select>
              </div>
              <div>
                <label htmlFor="es-date" className={LABEL}>Date column for the forecast</label>
                <select id="es-date" value={dateColumn} onChange={(e) => setDateColumn(e.target.value)} disabled={active || options.date_columns.length === 0} className={FIELD}>
                  <option value="">{options.date_columns.length ? "None: skip forecasting" : "No date column found"}</option>
                  {options.date_columns.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              {dateColumn && (
                <>
                  <div>
                    <label htmlFor="es-value" className={LABEL}>Value to forecast</label>
                    <select id="es-value" value={valueColumn} onChange={(e) => setValueColumn(e.target.value)} disabled={active} className={FIELD}>
                      {options.value_columns.map((c) => <option key={c} value={c}>{c}</option>)}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="es-frequency" className={LABEL}>Period</label>
                    <select id="es-frequency" value={frequency} onChange={(e) => setFrequency(e.target.value)} disabled={active} className={FIELD}>
                      <option value="">Detect from the dates</option>
                      {options.frequencies.map((f) => <option key={f.code} value={f.code}>{f.label}</option>)}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="es-horizon" className={LABEL}>Periods to forecast</label>
                    <input id="es-horizon" type="number" min={1} max={365} value={horizon} onChange={(e) => setHorizon(e.target.value)} disabled={active} aria-invalid={Boolean(horizonError)} className={FIELD} />
                    {horizonError && <p role="alert" className="mt-1 text-xs text-[#DC2626]">Enter a whole number from 1 to 365.</p>}
                  </div>
                </>
              )}
            </>
          )}
        </div>
        {optionsError && <p role="alert" className="text-xs text-[#DC2626]">{optionsError}</p>}
        <div className="flex flex-wrap items-center gap-3">
          {canWriteAnalytics ? (
            <button type="button" onClick={start} disabled={busy || active || !options || Boolean(horizonError)} className="inline-flex items-center gap-2 rounded-lg bg-[#4F46E5] px-4 py-2.5 text-xs font-medium text-white hover:bg-[#4338CA] disabled:opacity-50">
              {busy || active ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : <Play className="h-3.5 w-3.5" aria-hidden="true" />}
              {active ? "Analysis running..." : run ? "Run the analysis again" : "Run the analysis"}
            </button>
          ) : (
            <p className="text-xs text-[#667085] dark:text-[#9CA3AF]">Your role can read summaries but not start an analysis.</p>
          )}
          {!options && !optionsError && <span className="text-xs text-[#667085] dark:text-[#9CA3AF]">Reading the columns...</span>}
          {runs.length > 1 && (
            <label className="ml-auto flex items-center gap-2 text-xs text-[#667085] dark:text-[#9CA3AF]">
              Earlier runs
              <select value={run?.id ?? ""} onChange={(e) => showRun(runs.find((r) => r.id === e.target.value) ?? null)} disabled={active} className={`${FIELD} w-auto`}>
                {runs.map((r) => <option key={r.id} value={r.id}>{new Date(r.created_at).toLocaleString()} · {RUN_STATUS[r.status]}</option>)}
              </select>
            </label>
          )}
        </div>
      </div>

      {message && <p role="alert" className="rounded-lg border border-[#DC2626]/25 bg-[#DC2626]/5 p-3 text-xs font-medium text-[#DC2626] dark:text-[#F87171] print:hidden">{message}</p>}

      {!run ? (
        <EmptyState icon={<ClipboardList className="h-5 w-5" />} title="No analysis has run on this dataset" description="Choose what to include and run the analysis. The summary appears here when every required step has passed." />
      ) : (
        <>
          <details open={!summary} key={`${run.id}-${Boolean(summary)}`} className={`${CARD} print:hidden`}>
            <summary className="cursor-pointer rounded text-sm font-semibold text-[#111827] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5] dark:text-white">
              Analysis steps <span aria-live="polite" className="font-normal text-[#667085] dark:text-[#9CA3AF]">· {RUN_STATUS[run.status]}, {done} of {run.phases.length} done</span>
            </summary>
            <div role="progressbar" aria-label="Analysis progress" aria-valuemin={0} aria-valuemax={run.phases.length} aria-valuenow={done} className="mt-3 h-1.5 overflow-hidden rounded-full bg-[#F1F4F9] dark:bg-[#1F2937]">
              <div className="h-full rounded-full bg-[#4F46E5] transition-all dark:bg-[#818CF8]" style={{ width: `${(done / Math.max(1, run.phases.length)) * 100}%` }} />
            </div>
            <ol className="mt-2 divide-y divide-[#E7EAF0] dark:divide-[#1F2937]">
              {run.phases.map((phase) => <PhaseRow key={phase.phase} phase={phase} canRetry={canWriteAnalytics} busy={busy} onRetry={() => void retry(phase.phase)} />)}
            </ol>
          </details>

          {!active && result && !result.available && (
            <div role="alert" className="space-y-3 rounded-xl border border-[#D97706]/30 bg-[#D97706]/8 p-5">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-[#111827] dark:text-white">
                <AlertTriangle className="h-4 w-4 text-[#D97706]" aria-hidden="true" /> There is no summary for this run
              </h2>
              {result.reason && <p className="text-sm text-[#475467] dark:text-[#D1D5DB]">{result.reason}</p>}
              <ul className="space-y-2">
                {result.blocking.map((item) => (
                  <li key={item.phase} className="text-sm text-[#475467] dark:text-[#D1D5DB]">
                    <strong className="text-[#111827] dark:text-white">{item.label}</strong> ({STATUS[item.status as keyof typeof STATUS]?.label ?? item.status}): {item.message} {item.action}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {!active && !result && !message && <LoadingState message="Loading the summary..." rows={4} />}

          {summary && (
            <article className="space-y-6">
              <header className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                <div className="min-w-0">
                  <h1 className="break-words text-2xl font-semibold tracking-tight text-[#111827] dark:text-white">{summary.title}</h1>
                  <p className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-[#667085] dark:text-[#9CA3AF]">
                    <span className={`inline-flex items-center gap-1 font-medium ${STATUS.passed.tone}`}><CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" /> All required steps passed</span>
                    {summary.skipped.length > 0 && <span>{summary.skipped.length} skipped: {summary.skipped.map((item) => item.label).join(", ")}</span>}
                    <span>Dataset version {summary.execution.dataset_version}</span>
                    <span>Created {new Date(summary.generated_at).toLocaleString()}</span>
                  </p>
                </div>
                <div className="flex shrink-0 flex-wrap gap-2 print:hidden">
                  {(["pdf", "xlsx"] as const).map((format) => (
                    <button key={format} type="button" onClick={() => void download(format)} disabled={exporting !== null} className={SECONDARY}>
                      {exporting === format ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : <FileDown className="h-3.5 w-3.5" aria-hidden="true" />}
                      {format === "pdf" ? "Download PDF" : "Download Excel"}
                    </button>
                  ))}
                  <button type="button" onClick={() => window.print()} className={SECONDARY}><Printer className="h-3.5 w-3.5" aria-hidden="true" /> Print</button>
                </div>
              </header>
              <SummaryReport summary={summary} />
            </article>
          )}
        </>
      )}
    </div>
  );
}

export default function ExecutiveSummaryPage() {
  return (
    <React.Suspense fallback={<LoadingState message="Loading Executive Summary..." rows={4} />}>
      <ExecutiveSummaryContent />
    </React.Suspense>
  );
}
