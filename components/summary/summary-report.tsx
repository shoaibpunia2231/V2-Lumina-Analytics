"use client";

import * as React from "react";
import type { ExecutiveSummary } from "@/lib/api/workflow-types";
import { Bars, ChartCard, DataTable, ForecastChart, Histogram, Matrix, Scatter, formatNumber } from "./charts";

const CARD = "rounded-xl border border-[#E7EAF0] bg-white p-5 dark:border-[#1F2937] dark:bg-[#111827]";
const BODY = "text-sm leading-relaxed text-[#344054] dark:text-[#D1D5DB]";
const percent = (value: number) => `${formatNumber(value, 1)}%`;
const pValue = (value: number | null) => (value === null ? "—" : value < 0.001 ? "< 0.001" : value.toFixed(3));
const dateTime = (value: string | null) => (value ? new Date(value).toLocaleString() : "—");
const words = (value: string) => value.replace(/_/g, " ");

function Section({ id, title, children }: { id: string; title: string; children: React.ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="scroll-mt-4 space-y-4">
      <h2 id={`${id}-title`} className="break-after-avoid text-lg font-semibold tracking-tight text-[#111827] dark:text-white">{title}</h2>
      {children}
    </section>
  );
}

function TextList({ items }: { items: string[] }) {
  return <ul className={`list-disc space-y-1.5 pl-5 ${BODY}`}>{items.map((item, i) => <li key={i}>{item}</li>)}</ul>;
}

function Skipped({ reason, what }: { reason?: string; what: string }) {
  return <p className={`${CARD} ${BODY}`}>{what} was skipped. {reason || "It was not part of this run."}</p>;
}

function Kpi({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <div className="min-w-0 rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]">
      <p className="text-xs font-medium text-[#667085] dark:text-[#9CA3AF]">{label}</p>
      <p className="mt-1.5 truncate text-2xl font-semibold tracking-tight text-[#111827] dark:text-white">{value}</p>
      <p className="mt-0.5 truncate text-xs text-[#667085] dark:text-[#9CA3AF]" title={note}>{note}</p>
    </div>
  );
}

const ERROR_NAMES: Record<string, string> = { mae: "MAE", rmse: "RMSE", mape: "MAPE", smape: "sMAPE" };
const RECOMMENDATION_TITLES = {
  data_quality: "Data quality",
  analytical: "Analysis",
  business: "Business",
  further_investigation: "Further investigation",
} as const;

export function SummaryReport({ summary: s }: { summary: ExecutiveSummary }) {
  const skipReason = (phase: string) => s.skipped.find((item) => item.phase === phase)?.reason;
  const before = s.quality.before;
  const after = s.quality.after;
  const missing = before.columns.filter((c) => c.missing_count > 0).sort((a, b) => b.missing_pct - a.missing_pct);
  const scored = s.machine_learning?.models.filter((m) => m.cv_score !== null) ?? [];
  const classification = s.machine_learning?.task_type === "classification";
  const dimensions = ["completeness", "uniqueness", "validity", "consistency", "overall"] as const;
  const top = s.anomalies?.top ?? [];

  return (
    <div className="space-y-9">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6 print:grid-cols-3">
        <Kpi label="Records" value={s.kpis.rows.toLocaleString()} note="in the uploaded file" />
        <Kpi label="Columns" value={s.kpis.columns.toLocaleString()} note="in the uploaded file" />
        <Kpi label="Data quality" value={percent(s.kpis.quality)} note="overall score as uploaded" />
        <Kpi label="Missing values" value={percent(s.kpis.missing_pct)} note="of all cells as uploaded" />
        <Kpi
          label="Model performance"
          value={s.kpis.model ? (s.kpis.model.format === "percent" ? percent(s.kpis.model.value * 100) : formatNumber(s.kpis.model.value, 3)) : "Skipped"}
          note={s.kpis.model?.name ?? "no model in this run"}
        />
        <Kpi
          label="Anomalies"
          value={s.kpis.anomalies === null ? "Skipped" : s.kpis.anomalies.toLocaleString()}
          note={s.anomalies ? `${percent(s.anomalies.percentage)} of checked rows` : "not part of this run"}
        />
      </div>

      <Section id="overview" title="1. Overview">
        <div className={`${CARD} space-y-2`}>{s.overview.map((text, i) => <p key={i} className={BODY}>{text}</p>)}</div>
      </Section>

      <Section id="dataset" title="2. Dataset information">
        <div className={`${CARD} space-y-4`}>
          <dl className="grid grid-cols-2 gap-x-6 gap-y-3 text-sm md:grid-cols-4">
            {[
              ["File", s.dataset.file_name],
              ["Format", s.dataset.file_format.toUpperCase()],
              ["Size", `${formatNumber(s.dataset.file_size_bytes / 1024, 1)} KB`],
              ["Uploaded", dateTime(s.dataset.uploaded_at)],
              ["Column types", Object.entries(s.dataset.column_kinds).filter(([, n]) => n > 0).map(([kind, n]) => `${n} ${kind}`).join(", ")],
              ["Missing cells", s.dataset.missing_cells.toLocaleString()],
              ["Duplicate rows", s.dataset.duplicate_rows.toLocaleString()],
              ["Date range", s.dataset.date_ranges.map((r) => `${r.column}: ${r.start.slice(0, 10)} to ${r.end.slice(0, 10)}`).join("; ") || "No date column"],
            ].map(([label, value]) => (
              <div key={label} className="min-w-0">
                <dt className="text-xs text-[#667085] dark:text-[#9CA3AF]">{label}</dt>
                <dd className="break-words font-medium text-[#111827] dark:text-white">{value}</dd>
              </div>
            ))}
          </dl>
          <DataTable caption="Columns" head={["Column", "Type", "Distinct values"]} rows={s.dataset.column_list.map((c) => [c.column, c.kind, c.distinct])} />
        </div>
      </Section>

      <Section id="quality" title="3. Data quality">
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <ChartCard
            title="Data quality scores" note="Percent, before and after cleaning" source="Data validation"
            legend={[{ label: "As uploaded", series: "first" }, { label: "After cleaning", series: "second" }]}
            table={{ head: ["Score", "As uploaded (%)", "After cleaning (%)", "Formula"], rows: dimensions.map((d) => [words(d), before.scores[d], after.scores[d], before.formulas[d] ?? ""]) }}
          >
            <Bars
              max={100} unit="percent" format={(v) => `${formatNumber(v, 1)}%`} seriesLabels={["As uploaded", "After cleaning"]}
              rows={dimensions.map((d) => ({ label: d[0].toUpperCase() + d.slice(1), value: before.scores[d], second: after.scores[d] }))}
            />
          </ChartCard>
          <ChartCard
            title="Missing values by column" note="As uploaded; columns without missing values are left out" source="Data validation"
            empty={missing.length === 0 && "No column has missing values."}
            table={{ head: ["Column", "Missing", "Missing (%)"], rows: missing.map((c) => [c.column, c.missing_count, c.missing_pct]) }}
          >
            <Bars unit="percent of rows" format={(v) => `${formatNumber(v, 1)}%`} rows={missing.slice(0, 12).map((c) => ({ label: c.column, value: c.missing_pct, note: `${c.missing_count.toLocaleString()} rows` }))} />
          </ChartCard>
          <ChartCard
            title="Unique and duplicate rows" note="As uploaded" source="Data validation"
            table={{ head: ["Rows", "Count"], rows: [["Unique", before.row_count - before.duplicate_rows], ["Duplicate", before.duplicate_rows]] }}
          >
            <Bars unit="rows" format={(v) => v.toLocaleString()} rows={[{ label: "Unique rows", value: before.row_count - before.duplicate_rows }, { label: "Duplicate rows", value: before.duplicate_rows }]} />
          </ChartCard>
          <div className={`${CARD} space-y-3`}>
            <h4 className="text-sm font-semibold text-[#111827] dark:text-white">Cleaning steps</h4>
            {s.cleaning.steps.length === 0 ? (
              <p className={BODY}>Nothing had to be changed.</p>
            ) : (
              <DataTable head={["Step", "Changed", "Detail"]} rows={s.cleaning.steps.map((step) => [words(step.operation), `${step.count.toLocaleString()} ${step.unit}`, step.detail])} />
            )}
            <p className="text-xs text-[#667085] dark:text-[#9CA3AF]">
              Rows: {s.cleaning.rows_before.toLocaleString()} → {s.cleaning.rows_after.toLocaleString()}. Columns: {s.cleaning.columns_before} → {s.cleaning.columns_after}.
              {s.cleaning.note && ` ${s.cleaning.note}`}
            </p>
          </div>
        </div>
      </Section>

      <Section id="findings" title="4. Exploratory findings">
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {s.eda.histograms.map((h) => (
            <ChartCard
              key={h.column} title={`Distribution of ${h.column}`} note={`Mean ${formatNumber(h.mean)}, median ${formatNumber(h.median)}`} source="Exploratory analysis"
              table={{ head: ["From", "To", "Rows"], rows: h.counts.map((count, i) => [h.edges[i], h.edges[i + 1], count]) }}
            >
              <Histogram edges={h.edges} counts={h.counts} xLabel={h.column} yLabel="Rows" />
            </ChartCard>
          ))}
          {s.eda.categories.map((c) => (
            <ChartCard
              key={c.column} title={`Most frequent values of ${c.column}`} note={`${c.unique_count.toLocaleString()} different values`} source="Exploratory analysis"
              table={{ head: ["Value", "Rows", "Share (%)"], rows: c.top_values.map((v) => [String(v.value), v.count, v.percentage]) }}
            >
              <Bars unit="rows" format={(v) => v.toLocaleString()} rows={c.top_values.map((v) => ({ label: String(v.value), value: v.count, note: `${formatNumber(v.percentage, 1)}% of rows` }))} />
            </ChartCard>
          ))}
          <ChartCard
            wide title="Correlation between numeric columns" note="Pearson correlation; −1 and +1 are perfect relationships, 0 is none" source="Exploratory analysis"
            empty={!s.eda.correlation && "Fewer than two numeric columns can be compared."}
          >
            {s.eda.correlation && <Matrix kind="correlation" rows={s.eda.correlation.columns} columns={s.eda.correlation.columns} values={s.eda.correlation.matrix} />}
          </ChartCard>
        </div>
      </Section>

      <Section id="statistics" title="5. Statistical findings">
        <div className={`${CARD} space-y-4`}>
          <DataTable
            caption="Descriptive statistics" head={["Column", "Count", "Mean", "Median", "Std. dev.", "Min", "25%", "75%", "Max"]}
            rows={s.statistics.descriptive.map((d) => [d.column, d.count, ...([d.mean, d.median, d.std, d.min, d.p25, d.p75, d.max].map((v) => v ?? "—"))])}
          />
          <div className="space-y-2">
            <h4 className="text-sm font-semibold text-[#111827] dark:text-white">Correlations</h4>
            {s.statistics.correlations.length === 0 ? (
              <p className={BODY}>No correlations were calculated.</p>
            ) : (
              <DataTable
                caption="Correlations" head={["Columns", "r", "95% interval", "Adjusted p", "Significant", "Rows"]}
                rows={s.statistics.correlations.map((c) => [`${c.column_1} – ${c.column_2}`, c.r.toFixed(2), `${c.lower.toFixed(2)} to ${c.upper.toFixed(2)}`, pValue(c.p_adjusted), c.p_adjusted !== null && c.p_adjusted < s.statistics.significance_level ? "Yes" : "No", c.count])}
              />
            )}
            {s.statistics.correlations_total > s.statistics.correlations.length && (
              <p className="text-xs text-[#667085] dark:text-[#9CA3AF]">The {s.statistics.correlations.length} strongest of {s.statistics.correlations_total} are shown.</p>
            )}
          </div>
          {s.statistics.tests.length > 0 && (
            <div className="space-y-2">
              <h4 className="text-sm font-semibold text-[#111827] dark:text-white">Group comparisons</h4>
              <DataTable
                caption="Group comparisons" head={["Question", "Test", "Adjusted p", "Effect size", "Significant"]}
                rows={s.statistics.tests.map((t) => [
                  `Does ${t.value_column} differ by ${t.group_column}?`, words(t.test), pValue(t.p_adjusted),
                  t.effect_size === null ? "—" : `${words(t.effect_name)} ${t.effect_size.toFixed(2)}`,
                  t.p_adjusted < s.statistics.significance_level ? "Yes" : "No",
                ])}
              />
            </div>
          )}
          {s.statistics.note && <p className="text-xs text-[#667085] dark:text-[#9CA3AF]">{s.statistics.note}</p>}
        </div>
      </Section>

      <Section id="anomalies" title="6. Anomalies">
        {!s.anomalies ? (
          <Skipped what="Anomaly detection" reason={skipReason("anomaly_detection")} />
        ) : (
          <>
            <p className={`${CARD} ${BODY}`}>
              {s.anomalies.count.toLocaleString()} of {s.anomalies.checked.toLocaleString()} rows ({percent(s.anomalies.percentage)}) stand out: {s.anomalies.severity.high} high, {s.anomalies.severity.medium} medium and {s.anomalies.severity.low} low severity. Method: {words(s.anomalies.algorithm)}.
              {s.anomalies.note && ` ${s.anomalies.note}`}
            </p>
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              <ChartCard
                title="Distribution of anomaly scores" note="Higher scores are more unusual" source="Anomaly detection"
                empty={s.anomalies.score_histogram.length === 0 && "No scores are stored."}
                table={{ head: ["From", "To", "Rows"], rows: s.anomalies.score_histogram.map((b) => [b.bin_start, b.bin_end, b.count]) }}
              >
                <Histogram
                  counts={s.anomalies.score_histogram.map((b) => b.count)}
                  edges={[...s.anomalies.score_histogram.map((b) => b.bin_start), ...s.anomalies.score_histogram.slice(-1).map((b) => b.bin_end)]}
                  xLabel="Anomaly score" yLabel="Rows"
                />
              </ChartCard>
              <div className={`${CARD} min-w-0 space-y-3`}>
                <h4 className="text-sm font-semibold text-[#111827] dark:text-white">Most unusual rows</h4>
                {top.length === 0 ? <p className={BODY}>No row was flagged.</p> : (
                  <DataTable caption="Most unusual rows" head={["Row", "Score", "Severity", "Why"]} rows={top.map((a) => [String(a.row), a.score.toFixed(3), a.severity, a.why])} />
                )}
              </div>
            </div>
          </>
        )}
      </Section>

      <Section id="model" title="7. Machine learning results">
        {!s.machine_learning || !s.evaluation ? (
          <Skipped what="Machine learning" reason={skipReason("machine_learning")} />
        ) : (
          <>
            <div className={`${CARD} space-y-3`}>
              <p className={BODY}>
                <strong className="text-[#111827] dark:text-white">{s.evaluation.name}</strong> was selected to predict {s.machine_learning.target_column}. It was measured on {s.evaluation.test_rows.toLocaleString()} rows it had not seen.
                {s.evaluation.baseline && s.evaluation.better_than_baseline !== null && (
                  <> It is {s.evaluation.better_than_baseline ? "better" : "not better"} than the simple baseline ({words(s.evaluation.baseline.name)}, {words(s.evaluation.baseline.metric)} {formatNumber(s.evaluation.baseline.value, 3)}).</>
                )}
              </p>
              <DataTable
                caption="Test metrics" head={["Metric on test data", "Value"]}
                rows={Object.entries(s.evaluation.metrics).filter(([, v]) => typeof v === "number").map(([name, v]) => [
                  words(name), name === "mape" ? percent((v as number) * 100) : formatNumber(v as number, 3),
                ])}
              />
              {s.evaluation.warnings.length > 0 && <TextList items={s.evaluation.warnings} />}
            </div>
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              <ChartCard
                title="Model comparison" note={`Cross-validation score (${words(s.machine_learning.cv_metric)}); higher is better`} source="Machine learning"
                empty={scored.length === 0 && "No model could be scored."}
                table={{ head: ["Model", "Score", "Std. dev.", "Seconds", "Selected"], rows: s.machine_learning.models.map((m) => [m.name, m.cv_score ?? "failed", m.cv_std ?? "—", m.seconds ?? "—", m.selected ? "Yes" : ""]) }}
              >
                <Bars unit={words(s.machine_learning.cv_metric)} format={(v) => v.toFixed(3)} rows={scored.map((m) => ({ label: m.selected ? `${m.name} (selected)` : m.name, value: m.cv_score, note: m.cv_std === null ? undefined : `± ${m.cv_std.toFixed(3)} between folds` }))} />
              </ChartCard>
              <ChartCard
                title="Feature importance" note="How much the selected model relies on each input" source="Machine learning"
                empty={s.machine_learning.importance.length === 0 && "The selected model does not report feature importance."}
                table={{ head: ["Feature", "Share (%)"], rows: s.machine_learning.importance.map((i) => [i.feature, i.percentage]) }}
              >
                <Bars unit="share of total importance" format={(v) => `${formatNumber(v, 1)}%`} rows={s.machine_learning.importance.slice(0, 12).map((i) => ({ label: i.feature, value: i.percentage }))} />
              </ChartCard>
              {classification && s.evaluation.confusion_matrix && s.evaluation.classes && (
                <ChartCard wide title="Confusion matrix" note="Rows in the test data; correct predictions are on the diagonal" source="Model evaluation">
                  <Matrix kind="counts" rowTitle="Actual" columnTitle="Predicted" rows={s.evaluation.classes.map(String)} columns={s.evaluation.classes.map(String)} values={s.evaluation.confusion_matrix} />
                </ChartCard>
              )}
              {s.evaluation.actual_vs_predicted && (
                <ChartCard
                  wide title={`Actual and predicted ${s.machine_learning.target_column}`} note="Each dot is one row of the test data; dots on the line are exact" source="Model evaluation"
                  empty={s.evaluation.actual_vs_predicted.length === 0 && "No predictions are stored."}
                  table={{ head: ["Actual", "Predicted"], rows: s.evaluation.actual_vs_predicted.map((p) => [p.actual, p.predicted]) }}
                >
                  <Scatter points={s.evaluation.actual_vs_predicted.map((p) => ({ x: p.actual, y: p.predicted }))} xLabel="Actual value" yLabel="Predicted value" />
                </ChartCard>
              )}
            </div>
          </>
        )}
      </Section>

      <Section id="forecast" title="8. Forecast">
        {!s.forecast ? (
          <Skipped what="Forecasting" reason={skipReason("forecasting")} />
        ) : (
          <>
            <ChartCard
              title={`${s.forecast.target_column}: observed and forecast`} note={`${s.forecast.horizon} periods ahead, method: ${words(s.forecast.algorithm)}; the shaded area is the 95% interval`} source="Forecasting"
              legend={[{ label: "Observed", series: "first", line: true }, { label: "Forecast", series: "second", line: true }]}
              table={{ head: ["Date", "Value", "Lower 95%", "Upper 95%"], rows: [...s.forecast.observed.map((p) => [p.date.slice(0, 10), p.value, "observed", ""]), ...s.forecast.forecast.map((p) => [p.date.slice(0, 10), p.value, p.lower ?? "—", p.upper ?? "—"])] }}
            >
              <ForecastChart observed={s.forecast.observed} forecast={s.forecast.forecast} yLabel={s.forecast.target_column} />
            </ChartCard>
            {s.forecast.test_metrics && (
              <DataTable
                caption="Forecast error" head={["Error on held-out periods", "This forecast", "Simple baseline"]}
                rows={(["mae", "rmse", "mape", "smape"] as const).map((k) => {
                  const show = (v: number | null | undefined) => (v == null ? "—" : k === "mape" || k === "smape" ? percent(v) : formatNumber(v));
                  return [ERROR_NAMES[k], show(s.forecast?.test_metrics?.[k]), show(s.forecast?.baseline_metrics?.[k])];
                })}
              />
            )}
            {s.forecast.warnings.length > 0 && <TextList items={s.forecast.warnings} />}
          </>
        )}
      </Section>

      <Section id="insights" title="9. Insights">
        <p className="text-xs text-[#667085] dark:text-[#9CA3AF]">{s.insights.source}</p>
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {s.insights.items.map((item, i) => (
            <article key={i} className={`${CARD} break-inside-avoid space-y-2`}>
              <p className="text-xs font-medium capitalize text-[#0F766E] dark:text-[#2DD4BF]">{words(item.category)} · {item.evidence_strength} evidence</p>
              <h4 className="text-sm font-semibold text-[#111827] dark:text-white">{item.title}</h4>
              <p className={BODY}>{item.summary}</p>
              {item.details && item.details !== item.summary && <p className="text-xs leading-relaxed text-[#667085] dark:text-[#9CA3AF]">{item.details}</p>}
              {item.recommended_action && <p className={BODY}><strong>Next step:</strong> {item.recommended_action}</p>}
            </article>
          ))}
        </div>
      </Section>

      <Section id="recommendations" title="10. Recommendations">
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {(Object.keys(RECOMMENDATION_TITLES) as (keyof typeof RECOMMENDATION_TITLES)[]).filter((k) => s.recommendations[k].length > 0).map((k) => (
            <div key={k} className={`${CARD} space-y-2`}>
              <h4 className="text-sm font-semibold text-[#111827] dark:text-white">{RECOMMENDATION_TITLES[k]}</h4>
              <TextList items={s.recommendations[k]} />
            </div>
          ))}
        </div>
      </Section>

      <Section id="limits" title="11. Methods and limitations">
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className={`${CARD} space-y-2`}><h4 className="text-sm font-semibold text-[#111827] dark:text-white">Methods</h4><TextList items={s.methodology} /></div>
          <div className={`${CARD} space-y-2`}><h4 className="text-sm font-semibold text-[#111827] dark:text-white">Limitations</h4><TextList items={s.limitations} /></div>
        </div>
      </Section>

      <Section id="history" title="12. Run details">
        <div className={`${CARD} space-y-4`}>
          <DataTable
            caption="Phases" head={["Phase", "Status", "Started", "Finished", "Attempt", "Checks passed", "Note"]}
            rows={s.phases.map((p) => [p.label, words(p.status), dateTime(p.started_at), dateTime(p.completed_at), String(p.attempt), `${p.checks_passed} of ${p.checks_total}`, p.skip_reason ?? ""])}
          />
          <dl className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-2">
            {[["Run", s.execution.id], ["Dataset", `${s.execution.dataset_id} (version ${s.execution.dataset_version})`], ["Data checksum", s.execution.dataset_fingerprint], ["Summary created", dateTime(s.generated_at)]].map(([label, value]) => (
              <div key={label} className="min-w-0"><dt className="text-[#667085] dark:text-[#9CA3AF]">{label}</dt><dd className="break-all font-mono text-[#344054] dark:text-[#D1D5DB]">{value}</dd></div>
            ))}
          </dl>
        </div>
      </Section>
    </div>
  );
}
