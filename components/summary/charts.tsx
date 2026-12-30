"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

/**
 * SVG/HTML charts of the executive summary, drawn without a chart library like the rest of the app.
 * Series colours are fixed: indigo = main or first series, teal = second series. Both pass contrast
 * and colour-blindness checks on the light and the dark card surface.
 */
export const SERIES = {
  first: { fill: "fill-[#4F46E5] dark:fill-[#818CF8]", bg: "bg-[#4F46E5] dark:bg-[#818CF8]", stroke: "stroke-[#4F46E5] dark:stroke-[#818CF8]" },
  second: { fill: "fill-[#0EA5A4]", bg: "bg-[#0EA5A4]", stroke: "stroke-[#0EA5A4]" },
} as const;
type SeriesKey = keyof typeof SERIES;

const AXIS_TEXT = "fill-[#667085] text-[11px] dark:fill-[#9CA3AF]";
const GRID = "stroke-[#E7EAF0] dark:stroke-[#1F2937]";
const BASE = "stroke-[#98A2B3] dark:stroke-[#6B7280]";

export function formatNumber(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  const size = Math.abs(value);
  if (size !== 0 && size < 0.001) return value.toExponential(1);
  return value.toLocaleString(undefined, { maximumFractionDigits: size >= 1000 ? 0 : size >= 100 ? 1 : size < 1 ? Math.max(digits, 3) : digits });
}

function compact(value: number): string {
  return Math.abs(value) >= 10000
    ? value.toLocaleString(undefined, { notation: "compact", maximumFractionDigits: 1 })
    : formatNumber(value);
}

/** Round tick values covering the range. */
export function niceTicks(min: number, max: number, count = 5): number[] {
  if (!Number.isFinite(min) || !Number.isFinite(max)) return [0, 1];
  if (min === max) {
    const pad = Math.abs(min) || 1;
    min -= pad / 2;
    max += pad / 2;
  }
  const raw = (max - min) / Math.max(1, count - 1);
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= raw) ?? raw;
  const first = Math.floor(min / step);
  const last = Math.ceil(max / step);
  return Array.from({ length: last - first + 1 }, (_, i) => Number(((first + i) * step).toPrecision(12)));
}

// ─── Card: title, legend, chart or table ─────────────────────────────────────

export interface TableData {
  head: string[];
  rows: (string | number)[][];
}

export function DataTable({ head, rows, caption }: TableData & { caption?: string }) {
  return (
    <div className="max-h-96 overflow-auto rounded-lg border border-[#E7EAF0] dark:border-[#1F2937] print:max-h-none print:overflow-visible" tabIndex={0} role="region" aria-label={caption || "Table"}>
      <table className="w-full text-left text-xs">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead className="border-b border-[#E7EAF0] bg-[#F7F8FC] text-[#667085] dark:border-[#1F2937] dark:bg-[#0B0F19] dark:text-[#9CA3AF]">
          <tr>{head.map((h, i) => <th key={i} scope="col" className="whitespace-nowrap px-3 py-2 font-medium">{h}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-[#E7EAF0] dark:divide-[#1F2937]">
          {rows.map((row, i) => (
            <tr key={i}>
              {row.map((cell, j) => (
                <td key={j} className={cn("px-3 py-1.5 text-[#344054] dark:text-[#D1D5DB]", typeof cell === "number" && "tabular-nums")}>
                  {typeof cell === "number" ? formatNumber(cell, 4) : cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ChartCard({ title, note, source, legend, table, empty, wide, children }: {
  title: string;
  note?: string;
  /** Workflow phase the numbers come from. */
  source: string;
  legend?: { label: string; series: SeriesKey; line?: boolean }[];
  table?: TableData;
  /** Shown instead of the chart when there is nothing to draw. */
  empty?: string | false | null;
  wide?: boolean;
  children?: React.ReactNode;
}) {
  const [asTable, setAsTable] = React.useState(false);
  return (
    <figure className={cn("min-w-0 break-inside-avoid rounded-xl border border-[#E7EAF0] bg-white p-4 dark:border-[#1F2937] dark:bg-[#111827]", wide && "lg:col-span-2")}>
      <figcaption className="mb-3 flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h4 className="text-sm font-semibold text-[#111827] dark:text-white">{title}</h4>
          {note && <p className="mt-0.5 text-xs text-[#667085] dark:text-[#9CA3AF]">{note}</p>}
        </div>
        {table && !empty && (
          <button
            type="button"
            onClick={() => setAsTable(!asTable)}
            aria-pressed={asTable}
            aria-label={`${asTable ? "Show chart" : "Show table"}: ${title}`}
            className="shrink-0 rounded-md border border-[#E7EAF0] px-2 py-1 text-[11px] font-medium text-[#667085] hover:border-[#4F46E5] hover:text-[#4F46E5] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5] dark:border-[#374151] dark:text-[#9CA3AF] print:hidden"
          >
            {asTable ? "Chart" : "Table"}
          </button>
        )}
      </figcaption>
      {empty ? (
        <p className="rounded-lg border border-dashed border-[#D0D5DD] p-6 text-center text-xs text-[#667085] dark:border-[#374151] dark:text-[#9CA3AF]">{empty}</p>
      ) : asTable && table ? (
        <DataTable {...table} caption={title} />
      ) : (
        <>
          {legend && (
            <ul className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-[#475467] dark:text-[#D1D5DB]">
              {legend.map((item) => (
                <li key={item.label} className="flex items-center gap-1.5">
                  <span aria-hidden="true" className={cn(SERIES[item.series].bg, item.line ? "h-0.5 w-4" : "h-2.5 w-2.5 rounded-sm")} />
                  {item.label}
                </li>
              ))}
            </ul>
          )}
          {children}
        </>
      )}
      <p className="mt-3 text-[11px] text-[#667085] dark:text-[#9CA3AF]">Source: {source} phase</p>
    </figure>
  );
}

// ─── Tooltip and width ───────────────────────────────────────────────────────

interface Tip {
  x: number;
  y: number;
  title: string;
  lines: { label: string; value: string; series?: SeriesKey }[];
}

function Tooltip({ tip, width }: { tip: Tip | null; width: number }) {
  if (!tip) return null;
  const left = Math.min(Math.max(tip.x, 90), Math.max(90, width - 90));
  return (
    <div
      role="status"
      className="pointer-events-none absolute z-10 w-max max-w-[240px] -translate-x-1/2 -translate-y-full rounded-lg border border-[#E7EAF0] bg-white px-2.5 py-1.5 text-xs shadow-lg dark:border-[#374151] dark:bg-[#1A2234]"
      style={{ left, top: Math.max(tip.y - 8, 44) }}
    >
      {tip.lines.map((line) => (
        <p key={line.label} className="flex items-center gap-1.5 text-[#667085] dark:text-[#9CA3AF]">
          {line.series && <span aria-hidden="true" className={cn("h-0.5 w-3", SERIES[line.series].bg)} />}
          <span className="font-semibold tabular-nums text-[#111827] dark:text-white">{line.value}</span>
          {line.label}
        </p>
      ))}
      <p className="break-words text-[11px] text-[#667085] dark:text-[#9CA3AF]">{tip.title}</p>
    </div>
  );
}

function useWidth(): [React.RefObject<HTMLDivElement | null>, number] {
  const ref = React.useRef<HTMLDivElement>(null);
  const [width, setWidth] = React.useState(560);
  React.useEffect(() => {
    const element = ref.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(240, Math.round(entry.contentRect.width))));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  return [ref, width];
}

// ─── Horizontal bars (one or two series) ─────────────────────────────────────

export interface BarRow {
  label: string;
  value: number | null;
  second?: number | null;
  note?: string;
}

export function Bars({ rows, max, format = formatNumber, unit, seriesLabels }: {
  rows: BarRow[];
  max?: number;
  format?: (value: number) => string;
  unit: string;
  seriesLabels?: [string, string];
}) {
  const values = rows.flatMap((r) => [r.value ?? 0, r.second ?? 0]);
  const low = Math.min(0, ...values);
  const high = max ?? Math.max(0, ...values);
  const span = high - low || 1;
  const bar = (value: number | null | undefined, series: SeriesKey, label: string, row: BarRow) => (
    <div
      tabIndex={0}
      role="img"
      aria-label={`${row.label}${seriesLabels ? `, ${label}` : ""}: ${value == null ? "not available" : `${format(value)} ${unit}`}`}
      className="group/bar relative flex h-5 items-center rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5]"
    >
      <div className="relative h-3 min-w-0 flex-1">
        {value != null && (
          <div
            className={cn("absolute h-3", value < 0 ? "rounded-l" : "rounded-r", SERIES[series].bg)}
            style={{ left: `${((Math.min(0, value) - low) / span) * 100}%`, width: `max(${(Math.abs(value) / span) * 100}%, ${value === 0 ? 0 : 2}px)` }}
          />
        )}
      </div>
      <span className="w-20 shrink-0 pl-2 text-right text-xs tabular-nums text-[#344054] dark:text-[#D1D5DB]">{value == null ? "—" : format(value)}</span>
      <span className="pointer-events-none absolute bottom-full left-1/4 z-10 hidden w-max max-w-[260px] rounded-lg border border-[#E7EAF0] bg-white px-2.5 py-1.5 text-xs text-[#667085] shadow-lg group-hover/bar:block group-focus/bar:block dark:border-[#374151] dark:bg-[#1A2234] dark:text-[#9CA3AF]">
        <strong className="text-[#111827] dark:text-white">{value == null ? "—" : format(value)}</strong> {unit}
        <br />
        {row.label}
        {seriesLabels && ` · ${label}`}
        {row.note && <><br />{row.note}</>}
      </span>
    </div>
  );
  return (
    <div className="space-y-2">
      {rows.map((row, i) => (
        <div key={i} className="grid grid-cols-[minmax(0,34%)_1fr] items-center gap-3">
          <span className="truncate text-right text-xs text-[#475467] dark:text-[#D1D5DB]" title={row.label}>{row.label}</span>
          <div>
            {bar(row.value, "first", seriesLabels?.[0] ?? "", row)}
            {seriesLabels && bar(row.second, "second", seriesLabels[1], row)}
          </div>
        </div>
      ))}
      <p className="text-right text-[11px] text-[#667085] dark:text-[#9CA3AF]">{unit}</p>
    </div>
  );
}

// ─── Histogram ───────────────────────────────────────────────────────────────

export function Histogram({ edges, counts, xLabel, yLabel, height = 200 }: {
  edges: number[];
  counts: number[];
  xLabel: string;
  yLabel: string;
  height?: number;
}) {
  const [ref, width] = useWidth();
  const [tip, setTip] = React.useState<Tip | null>(null);
  const m = { top: 10, right: 24, bottom: 42, left: 52 };
  const ticks = niceTicks(0, Math.max(1, ...counts), 4).filter((t) => Number.isInteger(t));
  const top = ticks[ticks.length - 1] || 1;
  const w = width - m.left - m.right;
  const h = height - m.top - m.bottom;
  const slot = w / counts.length;
  const labelEvery = Math.max(1, Math.ceil(counts.length / Math.max(2, Math.floor(w / 70))));
  return (
    <div ref={ref} className="relative" onMouseLeave={() => setTip(null)}>
      <svg width="100%" height={height} viewBox={`0 0 ${width} ${height}`} role="group" aria-label={`Histogram of ${xLabel}`}>
        {ticks.map((t) => {
          const y = m.top + h - (t / top) * h;
          return (
            <g key={t}>
              <line x1={m.left} x2={width - m.right} y1={y} y2={y} className={t === 0 ? BASE : GRID} />
              <text x={m.left - 8} y={y + 4} textAnchor="end" className={AXIS_TEXT}>{compact(t)}</text>
            </g>
          );
        })}
        {counts.map((count, i) => {
          const x = m.left + i * slot;
          const barHeight = (count / top) * h;
          const barWidth = Math.min(Math.max(1, slot - 2), 24);
          const left = x + (slot - barWidth) / 2;
          const r = Math.min(4, barHeight, barWidth / 2);
          const y = m.top + h - barHeight;
          const range = `${formatNumber(edges[i])} to ${formatNumber(edges[i + 1])}`;
          const show = () => setTip({ x: x + slot / 2, y, title: range, lines: [{ label: yLabel.toLowerCase(), value: count.toLocaleString() }] });
          return (
            <g key={i} tabIndex={0} role="img" aria-label={`${range}: ${count}`} onMouseEnter={show} onFocus={show} onBlur={() => setTip(null)} className="group focus:outline-none">
              <rect x={x} y={m.top} width={slot} height={h} className="fill-transparent group-hover:fill-[#4F46E5]/5 group-focus:fill-[#4F46E5]/10" />
              {count > 0 && (
                <path
                  d={`M${left},${m.top + h} V${y + r} Q${left},${y} ${left + r},${y} H${left + barWidth - r} Q${left + barWidth},${y} ${left + barWidth},${y + r} V${m.top + h} Z`}
                  className={SERIES.first.fill}
                />
              )}
            </g>
          );
        })}
        {edges.map((edge, i) => i % labelEvery === 0 && (
          <text key={i} x={m.left + i * slot} y={height - m.bottom + 16} textAnchor="middle" className={AXIS_TEXT}>{compact(edge)}</text>
        ))}
        <text x={m.left + w / 2} y={height - 6} textAnchor="middle" className={AXIS_TEXT}>{xLabel}</text>
        <text transform={`translate(12 ${m.top + h / 2}) rotate(-90)`} textAnchor="middle" className={AXIS_TEXT}>{yLabel}</text>
      </svg>
      <Tooltip tip={tip} width={width} />
    </div>
  );
}

// ─── Matrices: correlation (diverging) and confusion (one hue) ───────────────

function mix(base: number[], pole: number[], t: number): string {
  return `rgb(${base.map((c, i) => Math.round(c + (pole[i] - c) * t)).join(",")})`;
}
const NEUTRAL = [241, 244, 249];
const INDIGO = [79, 70, 229];
const ORANGE = [194, 89, 10];

export function Matrix({ rows, columns, values, kind, rowTitle, columnTitle }: {
  rows: string[];
  columns: string[];
  values: (number | null)[][];
  kind: "correlation" | "counts";
  rowTitle?: string;
  columnTitle?: string;
}) {
  const largest = Math.max(1, ...values.flat().map((v) => v ?? 0));
  const colour = (value: number) =>
    kind === "correlation" ? mix(NEUTRAL, value < 0 ? ORANGE : INDIGO, Math.min(1, Math.abs(value))) : mix(NEUTRAL, INDIGO, value / largest);
  const strength = (value: number) => (kind === "correlation" ? Math.abs(value) : value / largest);
  return (
    <div>
      <div className="overflow-x-auto pb-1" tabIndex={0} role="region" aria-label="Matrix, scrolls sideways on small screens">
        <table className="border-separate border-spacing-0.5 text-xs">
          <thead>
            {columnTitle && (
              <tr><th /><th colSpan={columns.length} className="pb-1 text-center font-medium text-[#667085] dark:text-[#9CA3AF]">{columnTitle}</th></tr>
            )}
            <tr>
              <th className="pr-2 text-right font-medium text-[#667085] dark:text-[#9CA3AF]">{rowTitle}</th>
              {columns.map((c, i) => (
                <th key={i} scope="col" title={c} className="max-w-[88px] truncate px-1 pb-1 font-normal text-[#475467] dark:text-[#D1D5DB]">{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                <th scope="row" title={r} className="max-w-[130px] truncate pr-2 text-right font-normal text-[#475467] dark:text-[#D1D5DB]">{r}</th>
                {columns.map((c, j) => {
                  const value = values[i]?.[j] ?? null;
                  const text = value === null ? "–" : kind === "correlation" ? value.toFixed(2) : value.toLocaleString();
                  return (
                    <td
                      key={j}
                      title={`${text} · ${rowTitle ? `${rowTitle} ` : ""}${r} × ${columnTitle ? `${columnTitle} ` : ""}${c}`}
                      className="h-8 min-w-[52px] rounded text-center tabular-nums"
                      style={value === null ? undefined : { backgroundColor: colour(value), color: strength(value) > 0.55 ? "#FFFFFF" : "#111827" }}
                    >
                      {text}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {kind === "correlation" && (
        <div className="mt-2 flex items-center gap-2 text-[11px] text-[#667085] dark:text-[#9CA3AF]">
          −1
          <span aria-hidden="true" className="h-2 w-32 rounded" style={{ background: `linear-gradient(90deg, ${mix(NEUTRAL, ORANGE, 1)}, ${mix(NEUTRAL, INDIGO, 0)}, ${mix(NEUTRAL, INDIGO, 1)})` }} />
          +1 (correlation, no unit)
        </div>
      )}
    </div>
  );
}

// ─── Scatter: actual vs predicted ────────────────────────────────────────────

export function Scatter({ points, xLabel, yLabel, height = 280 }: {
  points: { x: number; y: number }[];
  xLabel: string;
  yLabel: string;
  height?: number;
}) {
  const [ref, width] = useWidth();
  const [tip, setTip] = React.useState<Tip | null>(null);
  const m = { top: 10, right: 20, bottom: 42, left: 60 };
  const all = points.flatMap((p) => [p.x, p.y]);
  const ticks = niceTicks(Math.min(...all), Math.max(...all), 5);
  const lo = ticks[0];
  const hi = ticks[ticks.length - 1];
  const X = (v: number) => m.left + ((v - lo) / (hi - lo)) * (width - m.left - m.right);
  const Y = (v: number) => height - m.bottom - ((v - lo) / (hi - lo)) * (height - m.top - m.bottom);
  const at = (p: { x: number; y: number }) =>
    setTip({ x: X(p.x), y: Y(p.y), title: "", lines: [{ label: yLabel.toLowerCase(), value: formatNumber(p.y) }, { label: xLabel.toLowerCase(), value: formatNumber(p.x) }] });
  // The nearest point within 24 px, so small dots are easy to hit.
  const onMove = (event: React.MouseEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const mx = event.clientX - box.left;
    const my = event.clientY - box.top;
    let best: { x: number; y: number } | null = null;
    let distance = 24;
    for (const p of points) {
      const d = Math.hypot(X(p.x) - mx, Y(p.y) - my);
      if (d < distance) { best = p; distance = d; }
    }
    if (best) at(best);
    else setTip(null);
  };
  const [active, setActive] = React.useState(0);
  const onKey = (event: React.KeyboardEvent) => {
    const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    event.preventDefault();
    const next = (active + step + points.length) % points.length;
    setActive(next);
    at(points[next]);
  };
  return (
    <div ref={ref} className="relative" onMouseLeave={() => setTip(null)}>
      <svg
        width="100%" height={height} viewBox={`0 0 ${width} ${height}`} tabIndex={0} role="group"
        aria-label={`${yLabel} against ${xLabel}, ${points.length} points. Use the left and right arrow keys to read them.`}
        onMouseMove={onMove} onKeyDown={onKey} onFocus={() => at(points[active])} onBlur={() => setTip(null)}
        className="rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5]"
      >
        {ticks.map((t) => (
          <g key={t}>
            <line x1={m.left} x2={width - m.right} y1={Y(t)} y2={Y(t)} className={t === lo ? BASE : GRID} />
            <text x={m.left - 8} y={Y(t) + 4} textAnchor="end" className={AXIS_TEXT}>{compact(t)}</text>
            <text x={X(t)} y={height - m.bottom + 16} textAnchor="middle" className={AXIS_TEXT}>{compact(t)}</text>
          </g>
        ))}
        <line x1={X(lo)} y1={Y(lo)} x2={X(hi)} y2={Y(hi)} strokeDasharray="5 4" strokeWidth={1.5} className={BASE} />
        <text x={X(lo + (hi - lo) * 0.8) - 10} y={Y(lo + (hi - lo) * 0.8) - 8} textAnchor="end" className={AXIS_TEXT}>perfect prediction</text>
        {points.map((p, i) => (
          <circle key={i} cx={X(p.x)} cy={Y(p.y)} r={4} fillOpacity={0.65} className={SERIES.first.fill} />
        ))}
        <text x={(m.left + width - m.right) / 2} y={height - 6} textAnchor="middle" className={AXIS_TEXT}>{xLabel}</text>
        <text transform={`translate(12 ${(m.top + height - m.bottom) / 2}) rotate(-90)`} textAnchor="middle" className={AXIS_TEXT}>{yLabel}</text>
      </svg>
      <Tooltip tip={tip} width={width} />
    </div>
  );
}

// ─── Observed and forecast lines ─────────────────────────────────────────────

export function ForecastChart({ observed, forecast, yLabel, height = 300 }: {
  observed: { date: string; value: number }[];
  forecast: { date: string; value: number; lower: number | null; upper: number | null }[];
  yLabel: string;
  height?: number;
}) {
  const [ref, width] = useWidth();
  const [index, setIndex] = React.useState<number | null>(null);
  const m = { top: 12, right: 16, bottom: 42, left: 60 };
  const all = [
    ...observed.map((p) => ({ ...p, lower: null as number | null, upper: null as number | null, series: "first" as SeriesKey })),
    ...forecast.map((p) => ({ ...p, series: "second" as SeriesKey })),
  ];
  const times = all.map((p) => new Date(p.date).getTime());
  const start = Math.min(...times);
  const range = Math.max(...times) - start || 1;
  const values = all.flatMap((p) => [p.value, p.lower ?? p.value, p.upper ?? p.value]);
  const ticks = niceTicks(Math.min(...values), Math.max(...values), 5);
  const lo = ticks[0];
  const hi = ticks[ticks.length - 1];
  const X = (i: number) => m.left + ((times[i] - start) / range) * (width - m.left - m.right);
  const Y = (v: number) => height - m.bottom - ((v - lo) / (hi - lo)) * (height - m.top - m.bottom);
  const line = (from: number, to: number) => all.slice(from, to).map((p, k) => `${k ? "L" : "M"}${X(from + k)},${Y(p.value)}`).join("");
  const n = observed.length;
  const banded = forecast.every((p) => p.lower !== null && p.upper !== null);
  const band = banded && forecast.length > 0
    ? `M${forecast.map((p, k) => `${X(n + k)},${Y(p.upper as number)}`).join("L")}L${forecast.map((p, k) => `${X(n + k)},${Y(p.lower as number)}`).reverse().join("L")}Z`
    : null;
  const labels = Math.max(2, Math.min(6, Math.floor((width - m.left - m.right) / 95)));
  const labelIndexes = Array.from(new Set(Array.from({ length: labels }, (_, i) => Math.round((i * (all.length - 1)) / (labels - 1)))));

  const onMove = (event: React.MouseEvent<SVGSVGElement>) => {
    const x = event.clientX - event.currentTarget.getBoundingClientRect().left;
    let best = 0;
    for (let i = 1; i < all.length; i++) if (Math.abs(X(i) - x) < Math.abs(X(best) - x)) best = i;
    setIndex(best);
  };
  const onKey = (event: React.KeyboardEvent) => {
    const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    event.preventDefault();
    setIndex((i) => Math.min(all.length - 1, Math.max(0, (i ?? n) + step)));
  };
  const point = index === null ? null : all[index];
  const tip: Tip | null = point && index !== null ? {
    x: X(index), y: Y(point.upper ?? point.value), title: point.date.slice(0, 10),
    lines: [
      { label: point.series === "first" ? "observed" : "forecast", value: formatNumber(point.value), series: point.series },
      ...(point.lower !== null && point.upper !== null ? [{ label: "95% interval", value: `${formatNumber(point.lower)} – ${formatNumber(point.upper)}` }] : []),
    ],
  } : null;
  return (
    <div ref={ref} className="relative" onMouseLeave={() => setIndex(null)}>
      <svg
        width="100%" height={height} viewBox={`0 0 ${width} ${height}`} tabIndex={0} role="group"
        aria-label={`${yLabel}: ${n} observed and ${forecast.length} forecast values. Use the left and right arrow keys to read them.`}
        onMouseMove={onMove} onKeyDown={onKey} onFocus={() => setIndex(n)} onBlur={() => setIndex(null)}
        className="rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5]"
      >
        {ticks.map((t) => (
          <g key={t}>
            <line x1={m.left} x2={width - m.right} y1={Y(t)} y2={Y(t)} className={t === lo ? BASE : GRID} />
            <text x={m.left - 8} y={Y(t) + 4} textAnchor="end" className={AXIS_TEXT}>{compact(t)}</text>
          </g>
        ))}
        {labelIndexes.map((i, k) => (
          <text key={i} x={X(i)} y={height - m.bottom + 16} textAnchor={k === 0 ? "start" : k === labelIndexes.length - 1 ? "end" : "middle"} className={AXIS_TEXT}>
            {all[i].date.slice(0, 10)}
          </text>
        ))}
        {band && <path d={band} className={cn(SERIES.second.fill, "opacity-15")} />}
        <path d={line(0, n)} fill="none" strokeWidth={2} strokeLinejoin="round" className={SERIES.first.stroke} />
        {/* The forecast starts at the last observed point, so the line has no gap. */}
        <path d={line(Math.max(0, n - 1), all.length)} fill="none" strokeWidth={2} strokeLinejoin="round" className={SERIES.second.stroke} />
        {point && index !== null && (
          <>
            <line x1={X(index)} x2={X(index)} y1={m.top} y2={height - m.bottom} className={BASE} />
            <circle cx={X(index)} cy={Y(point.value)} r={4.5} strokeWidth={2} className={cn(SERIES[point.series].fill, "stroke-white dark:stroke-[#111827]")} />
          </>
        )}
        <text x={(m.left + width - m.right) / 2} y={height - 6} textAnchor="middle" className={AXIS_TEXT}>Date</text>
        <text transform={`translate(12 ${(m.top + height - m.bottom) / 2}) rotate(-90)`} textAnchor="middle" className={AXIS_TEXT}>{yLabel}</text>
      </svg>
      <Tooltip tip={tip} width={width} />
    </div>
  );
}
