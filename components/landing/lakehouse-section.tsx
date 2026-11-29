import * as React from "react";
import { CheckCircle2, Cpu } from "lucide-react";
import { lakehouseStages } from "@/lib/constants/lakehouse";
import { Badge } from "@/components/ui/badge";

const STAGE_STYLES: Record<
  "bronze" | "silver" | "gold",
  { badgeVariant: "warning" | "teal" | "success"; accentText: string; topBar: string }
> = {
  bronze: {
    badgeVariant: "warning",
    accentText: "text-[#D97706]",
    topBar: "bg-[#D97706]",
  },
  silver: {
    badgeVariant: "teal",
    accentText: "text-[#0EA5A4]",
    topBar: "bg-[#0EA5A4]",
  },
  gold: {
    badgeVariant: "success",
    accentText: "text-[#16A34A]",
    topBar: "bg-[#16A34A]",
  },
};

export function LakehouseSection() {
  return (
    <section
      id="lakehouse"
      className="py-20 md:py-24 border-t border-[#E7EAF0] bg-white scroll-mt-20 dark:border-[#1F2937] dark:bg-[#111827]"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center mb-14">
          <Badge variant="indigo" className="mb-3">
            Medallion Architecture
          </Badge>
          <h2 className="text-3xl font-semibold tracking-tight text-[#111827] dark:text-white sm:text-4xl">
            Bronze → Silver → Gold Data Lifecycle
          </h2>
          <p className="mt-3 text-base text-[#667085] dark:text-[#9CA3AF]">
            A battle-tested lakehouse pattern that separates raw ingestion from certified business aggregations. Formats transition to columnar Apache Parquet for high-speed PySpark and Pandas processing.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {lakehouseStages.map((stage, idx) => {
            const style = STAGE_STYLES[stage.id];
            return (
              <div
                key={stage.id}
                className="relative flex flex-col justify-between rounded-xl border border-[#E7EAF0] bg-[#F7F8FC]/60 p-6 overflow-hidden transition-all hover:border-[#D0D5DD] hover:bg-white dark:border-[#1F2937] dark:bg-[#0B0F19]"
              >
                <div className={`absolute top-0 left-0 right-0 h-1 ${style.topBar}`} />

                <div>
                  <div className="flex items-center justify-between mb-4 pt-1">
                    <Badge variant={style.badgeVariant}>{stage.badge}</Badge>
                    <span className="text-xs font-mono text-[#667085]">Stage 0{idx + 1}</span>
                  </div>

                  <h3 className={`text-xl font-semibold ${style.accentText} mb-1`}>
                    {stage.name}
                  </h3>
                  <p className="text-sm font-medium text-[#111827] dark:text-white mb-3">
                    {stage.tagline}
                  </p>

                  <p className="text-xs text-[#667085] dark:text-[#9CA3AF] leading-relaxed mb-5">
                    {stage.role}
                  </p>

                  <div className="space-y-2.5 mb-6">
                    <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[#667085]">
                      Key Guarantees
                    </h4>
                    <ul className="space-y-2 text-xs text-[#344054] dark:text-[#D1D5DB]">
                      {stage.characteristics.map((char) => (
                        <li key={char} className="flex items-start gap-2">
                          <CheckCircle2 className={`h-4 w-4 shrink-0 mt-0.5 ${style.accentText}`} />
                          <span>{char}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>

                <div className="pt-4 border-t border-[#E7EAF0] dark:border-[#1F2937]">
                  <span className="text-[11px] font-medium text-[#667085] block mb-2">
                    Storage Formats
                  </span>
                  <div className="flex flex-wrap gap-1.5">
                    {stage.formats.map((fmt) => (
                      <span
                        key={fmt}
                        className="text-[11px] font-mono px-2 py-0.5 rounded-md bg-white border border-[#E7EAF0] text-[#344054] dark:bg-[#111827] dark:border-[#374151] dark:text-[#D1D5DB]"
                      >
                        {fmt}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            );
          })}
        </div>

        <div className="mt-10 rounded-xl border border-[#E7EAF0] bg-[#F7F8FC] p-4 sm:p-5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 text-xs text-[#667085] dark:border-[#1F2937] dark:bg-[#0B0F19]">
          <div className="flex items-center gap-3">
            <Cpu className="h-5 w-5 text-[#4F46E5] shrink-0" />
            <span>
              <strong className="text-[#111827] dark:text-white">Processing Engine:</strong> PySpark runtime for distributed operations; in-memory Pandas and PyArrow for rapid single-node transformations.
            </span>
          </div>
          <Badge variant="outline" className="shrink-0 font-mono text-[10px]">
            Tenant-Isolated Storage
          </Badge>
        </div>
      </div>
    </section>
  );
}
