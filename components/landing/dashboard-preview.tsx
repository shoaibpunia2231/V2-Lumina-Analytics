import * as React from "react";
import {
  Activity,
  CheckCircle2,
  Database,
  Layers,
  Sparkles,
  TrendingUp,
  FileCheck,
  ShieldCheck,
  Cpu,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";

export function DashboardPreview() {
  return (
    <div className="relative mx-auto w-full max-w-5xl rounded-2xl border border-[#E7EAF0] bg-white shadow-[0_12px_36px_rgba(16,24,40,0.08)] overflow-hidden text-left dark:border-[#1F2937] dark:bg-[#111827]">
      {/* Window Titlebar */}
      <div className="flex items-center justify-between border-b border-[#E7EAF0] bg-[#F7F8FC] px-4 py-2.5 dark:border-[#1F2937] dark:bg-[#0B0F19]">
        <div className="flex items-center gap-2 min-w-0">
          <div className="flex items-center gap-1.5 shrink-0">
            <div className="h-2.5 w-2.5 rounded-full bg-[#E7EAF0] dark:bg-[#374151]" />
            <div className="h-2.5 w-2.5 rounded-full bg-[#E7EAF0] dark:bg-[#374151]" />
            <div className="h-2.5 w-2.5 rounded-full bg-[#E7EAF0] dark:bg-[#374151]" />
          </div>
          <span className="ml-2 font-mono text-[11px] text-[#667085] truncate flex items-center gap-1.5">
            <span>workspace:</span>
            <span className="text-[#4F46E5] font-semibold">telemetry-lakehouse-demo</span>
            <span className="text-[#98A2B3]">/</span>
            <span className="text-[#111827] dark:text-[#F9FAFB]">v1.4_gold_curated.parquet</span>
          </span>
        </div>
        <div className="flex items-center gap-2.5 shrink-0">
          <Badge variant="indigo" className="text-[10px] font-medium">
            Sample Preview
          </Badge>
          <span className="hidden sm:inline-flex items-center gap-1.5 text-[11px] text-[#16A34A] font-medium">
            <span className="h-1.5 w-1.5 rounded-full bg-[#16A34A]" />
            Engine Ready
          </span>
        </div>
      </div>

      <div className="p-4 sm:p-6 space-y-5 bg-white dark:bg-[#111827]">
        {/* KPI Summary Cards */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 sm:gap-4">
          <div className="rounded-xl border border-[#E7EAF0] bg-[#F7F8FC] p-3.5 dark:border-[#1F2937] dark:bg-[#0B0F19]">
            <div className="flex items-center justify-between text-xs text-[#667085]">
              <span>Ingested Rows</span>
              <Database className="h-4 w-4 text-[#4F46E5]" />
            </div>
            <div className="mt-1.5 text-xl font-semibold font-mono text-[#111827] dark:text-white">
              1,248,500
            </div>
            <div className="mt-1 text-[11px] text-[#667085]">
              Apache Parquet · 42.1 MB
            </div>
          </div>

          <div className="rounded-xl border border-[#E7EAF0] bg-[#F7F8FC] p-3.5 dark:border-[#1F2937] dark:bg-[#0B0F19]">
            <div className="flex items-center justify-between text-xs text-[#667085]">
              <span>Quality Score</span>
              <ShieldCheck className="h-4 w-4 text-[#16A34A]" />
            </div>
            <div className="mt-1.5 text-xl font-semibold font-mono text-[#16A34A]">
              96.4 <span className="text-xs font-normal text-[#667085]">/ 100</span>
            </div>
            <div className="mt-1 text-[11px] text-[#667085]">
              6 Dimensions Evaluated
            </div>
          </div>

          <div className="rounded-xl border border-[#E7EAF0] bg-[#F7F8FC] p-3.5 dark:border-[#1F2937] dark:bg-[#0B0F19]">
            <div className="flex items-center justify-between text-xs text-[#667085]">
              <span>Random Forest</span>
              <Cpu className="h-4 w-4 text-[#4F46E5]" />
            </div>
            <div className="mt-1.5 text-xl font-semibold font-mono text-[#111827] dark:text-white">
              R² = 0.942
            </div>
            <div className="mt-1 text-[11px] text-[#4F46E5]">
              RMSE: 0.048 · 5-fold CV
            </div>
          </div>

          <div className="rounded-xl border border-[#E7EAF0] bg-[#F7F8FC] p-3.5 dark:border-[#1F2937] dark:bg-[#0B0F19]">
            <div className="flex items-center justify-between text-xs text-[#667085]">
              <span>Anomalies</span>
              <Activity className="h-4 w-4 text-[#D97706]" />
            </div>
            <div className="mt-1.5 text-xl font-semibold font-mono text-[#D97706]">
              14 Flags
            </div>
            <div className="mt-1 text-[11px] text-[#667085]">
              Isolation Forest (0.011%)
            </div>
          </div>
        </div>

        {/* Medallion Pipeline Track */}
        <div className="rounded-xl border border-[#E7EAF0] bg-[#F7F8FC] p-4 dark:border-[#1F2937] dark:bg-[#0B0F19]">
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 mb-3">
            <div className="flex items-center gap-2">
              <Layers className="h-4 w-4 text-[#4F46E5]" />
              <span className="text-xs font-semibold uppercase tracking-wider text-[#111827] dark:text-white">
                Medallion Lifecycle: Bronze → Silver → Gold
              </span>
            </div>
            <span className="text-[11px] font-mono text-[#667085]">
              Verified Stage Execution
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div className="flex items-center gap-3 rounded-lg border border-[#E7EAF0] bg-white px-3 py-2.5 dark:border-[#1F2937] dark:bg-[#111827]">
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-[#D97706]/10 text-[#D97706] font-bold font-mono text-xs">
                B
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-[#111827] dark:text-white">Bronze Raw</span>
                  <CheckCircle2 className="h-3.5 w-3.5 text-[#D97706]" />
                </div>
                <p className="truncate text-[11px] text-[#667085]">raw_events.csv (immutable)</p>
              </div>
            </div>

            <div className="flex items-center gap-3 rounded-lg border border-[#E7EAF0] bg-white px-3 py-2.5 dark:border-[#1F2937] dark:bg-[#111827]">
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-[#0EA5A4]/10 text-[#0EA5A4] font-bold font-mono text-xs">
                S
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-[#111827] dark:text-white">Silver Cleaned</span>
                  <CheckCircle2 className="h-3.5 w-3.5 text-[#0EA5A4]" />
                </div>
                <p className="truncate text-[11px] text-[#667085]">deduped_types_cast.parquet</p>
              </div>
            </div>

            <div className="flex items-center gap-3 rounded-lg border border-[#E7EAF0] bg-white px-3 py-2.5 dark:border-[#1F2937] dark:bg-[#111827]">
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-[#16A34A]/10 text-[#16A34A] font-bold font-mono text-xs">
                G
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-[#111827] dark:text-white">Gold Curated</span>
                  <CheckCircle2 className="h-3.5 w-3.5 text-[#16A34A]" />
                </div>
                <p className="truncate text-[11px] text-[#667085]">kpi_aggregate_daily.parquet</p>
              </div>
            </div>
          </div>
        </div>

        {/* Chart & Grounded AI Explanation */}
        <div className="grid grid-cols-1 lg:grid-cols-5 gap-4">
          <div className="lg:col-span-3 rounded-xl border border-[#E7EAF0] bg-white p-4 flex flex-col justify-between dark:border-[#1F2937] dark:bg-[#0B0F19]">
            <div className="flex items-center justify-between mb-3">
              <div>
                <h4 className="text-sm font-semibold text-[#111827] dark:text-white flex items-center gap-2">
                  <TrendingUp className="h-4 w-4 text-[#0EA5A4]" />
                  Time-Series Metric Projection &amp; Confidence Intervals
                </h4>
                <p className="text-[11px] text-[#667085]">
                  Sample telemetry trend: Observed vs GradientBoost forecast
                </p>
              </div>
              <Badge variant="outline" className="text-[10px]">
                Demo Model
              </Badge>
            </div>

            <div className="h-40 w-full flex items-end">
              <svg
                viewBox="0 0 500 160"
                className="w-full h-full overflow-visible"
                aria-label="Demonstration chart showing time series values and confidence bands"
              >
                <defs>
                  <linearGradient id="chartGradientLight" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#0EA5A4" stopOpacity="0.22" />
                    <stop offset="100%" stopColor="#0EA5A4" stopOpacity="0.0" />
                  </linearGradient>
                  <linearGradient id="bandGradientLight" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#4F46E5" stopOpacity="0.14" />
                    <stop offset="100%" stopColor="#4F46E5" stopOpacity="0.02" />
                  </linearGradient>
                </defs>

                <line x1="0" y1="30" x2="500" y2="30" stroke="#E7EAF0" strokeDasharray="3 3" />
                <line x1="0" y1="70" x2="500" y2="70" stroke="#E7EAF0" strokeDasharray="3 3" />
                <line x1="0" y1="110" x2="500" y2="110" stroke="#E7EAF0" strokeDasharray="3 3" />
                <line x1="0" y1="150" x2="500" y2="150" stroke="#D0D5DD" />

                <path
                  d="M260 65 Q330 40 400 45 T500 25 L500 95 Q400 115 330 110 T260 95 Z"
                  fill="url(#bandGradientLight)"
                />
                <path
                  d="M0 130 Q60 110 120 115 T260 80 L260 150 L0 150 Z"
                  fill="url(#chartGradientLight)"
                />
                <path
                  d="M0 130 Q60 110 120 115 T260 80"
                  fill="none"
                  stroke="#0EA5A4"
                  strokeWidth="2.5"
                />
                <path
                  d="M260 80 Q330 60 400 65 T500 45"
                  fill="none"
                  stroke="#4F46E5"
                  strokeWidth="2.5"
                  strokeDasharray="4 4"
                />

                <line x1="260" y1="10" x2="260" y2="150" stroke="#D97706" strokeWidth="1.5" strokeDasharray="2 2" />
                <text x="266" y="24" fill="#D97706" fontSize="10" fontFamily="monospace">
                  Forecast Split
                </text>

                <circle cx="120" cy="115" r="4" fill="#0EA5A4" />
                <circle cx="260" cy="80" r="4.5" fill="#4F46E5" stroke="#FFFFFF" strokeWidth="2" />
                <circle cx="400" cy="65" r="4" fill="#4F46E5" />
              </svg>
            </div>

            <div className="mt-3 pt-3 border-t border-[#E7EAF0] flex items-center justify-between text-[11px] text-[#667085] dark:border-[#1F2937]">
              <span className="flex items-center gap-2">
                <span className="h-2 w-2 rounded-full bg-[#0EA5A4]" />
                Historical Ingested (Bronze/Silver)
              </span>
              <span className="flex items-center gap-2">
                <span className="h-2 w-2 rounded-full bg-[#4F46E5]" />
                Statistical Forecast (95% CI)
              </span>
            </div>
          </div>

          <div className="lg:col-span-2 rounded-xl border border-[#4F46E5]/20 bg-[#F7F8FC] p-4 flex flex-col justify-between dark:border-[#374151] dark:bg-[#0B0F19]">
            <div>
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-[#4F46E5]" />
                  <span className="text-xs font-semibold text-[#111827] dark:text-white">
                    Grounded AI Explanation
                  </span>
                </div>
                <Badge variant="teal" className="text-[10px]">
                  Verified Evidence
                </Badge>
              </div>

              <div className="rounded-lg bg-white border border-[#E7EAF0] p-3 mt-3 text-xs text-[#344054] space-y-2 dark:bg-[#111827] dark:border-[#1F2937] dark:text-[#D1D5DB]">
                <div className="flex items-center gap-1.5 text-[#4F46E5] font-mono text-[11px] font-medium">
                  <FileCheck className="h-3.5 w-3.5" />
                  <span>Computed Fact: +18.4% Variance</span>
                </div>
                <p className="text-xs text-[#475467] dark:text-[#D1D5DB] leading-relaxed">
                  &ldquo;Deterministic regression identified an 18.4% velocity increase over the 30-day baseline (p &lt; 0.001). Seasonal autocorrelation peaks at t=7 days.&rdquo;
                </p>
                <div className="pt-2 border-t border-[#E7EAF0] dark:border-[#1F2937] flex items-center justify-between text-[10px] text-[#667085] font-mono">
                  <span>Engine: NumPy + SciPy</span>
                  <span className="text-[#16A34A] font-semibold">Math Validated ✓</span>
                </div>
              </div>
            </div>

            <div className="mt-4 pt-3 border-t border-[#E7EAF0] dark:border-[#1F2937] flex items-center justify-between text-xs text-[#667085]">
              <span className="font-mono text-[11px]">Provenance: 9f8a...c32</span>
              <span className="text-[#4F46E5] text-xs font-medium">
                Full Audit Lineage →
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
