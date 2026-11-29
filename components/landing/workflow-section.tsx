import * as React from "react";
import {
  UploadCloud,
  Sparkles,
  Sliders,
  Search,
  FileSpreadsheet,
  type LucideIcon,
} from "lucide-react";
import { workflowSteps, type WorkflowStep } from "@/lib/constants/workflow";
import { Badge } from "@/components/ui/badge";

const iconMap: Record<WorkflowStep["iconName"], LucideIcon> = {
  UploadCloud,
  Sparkles,
  Sliders,
  Search,
  FileSpreadsheet,
};

export function WorkflowSection() {
  return (
    <section
      id="how-it-works"
      className="py-20 md:py-24 border-t border-[#E7EAF0] bg-[#F7F8FC] scroll-mt-20 dark:border-[#1F2937] dark:bg-[#0B0F19]"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center mb-14">
          <Badge variant="teal" className="mb-3">
            Workflow Architecture
          </Badge>
          <h2 className="text-3xl font-semibold tracking-tight text-[#111827] dark:text-white sm:text-4xl">
            From Raw File to Executive Intelligence
          </h2>
          <p className="mt-3 text-base text-[#667085] dark:text-[#9CA3AF]">
            A clear 5-step lifecycle designed for analysts, data teams, and decision-makers.
          </p>
        </div>

        <div className="relative">
          <div
            className="hidden lg:block absolute top-1/2 left-8 right-8 -translate-y-1/2 h-px bg-[#E7EAF0] dark:bg-[#1F2937] -z-0"
            aria-hidden="true"
          />

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-5 relative z-10">
            {workflowSteps.map((step) => {
              const Icon = iconMap[step.iconName];

              return (
                <div
                  key={step.stepNumber}
                  className="flex flex-col rounded-xl border border-[#E7EAF0] bg-white p-5 shadow-[0_1px_2px_rgba(16,24,40,0.04)] transition-all hover:border-[#4F46E5]/40 group dark:border-[#1F2937] dark:bg-[#111827]"
                >
                  <div className="flex items-center justify-between mb-4">
                    <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#4F46E5]/10 font-mono text-xs font-semibold text-[#4F46E5]">
                      0{step.stepNumber}
                    </span>
                    <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#F7F8FC] border border-[#E7EAF0] text-[#667085] group-hover:text-[#4F46E5] transition-colors dark:bg-[#0B0F19] dark:border-[#374151]">
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </div>
                  </div>

                  <div className="text-[11px] font-semibold uppercase tracking-wider text-[#0EA5A4] mb-1">
                    {step.tag}
                  </div>

                  <h3 className="text-base font-semibold text-[#111827] dark:text-white mb-1.5 group-hover:text-[#4F46E5] transition-colors">
                    {step.title}
                  </h3>

                  <p className="text-xs text-[#667085] dark:text-[#9CA3AF] leading-relaxed mb-3">
                    {step.shortDescription}
                  </p>

                  <div className="mt-auto pt-3 border-t border-[#E7EAF0] dark:border-[#1F2937] text-[11px] text-[#667085] leading-snug">
                    {step.details}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
