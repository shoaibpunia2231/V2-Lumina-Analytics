import * as React from "react";
import {
  CheckCircle2,
  Brain,
  Calculator,
  Compass,
  Lock,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";

export function AiTrustSection() {
  const steps = [
    {
      num: "01",
      title: "Dataset Ingestion",
      engine: "Validation & Quarantine",
      desc: "Schema check, missingness profiling, and type coercion. Data is isolated in your tenant workspace.",
      icon: Lock,
      color: "text-[#D97706] bg-[#D97706]/10",
    },
    {
      num: "02",
      title: "Verified Calculations",
      engine: "Deterministic Python & PySpark",
      desc: "All sums, medians, p-values, R² metrics, and outlier bounds are computed by deterministic mathematical engines.",
      icon: Calculator,
      color: "text-[#0EA5A4] bg-[#0EA5A4]/10",
    },
    {
      num: "03",
      title: "Evidence-Grounded AI",
      engine: "Audited Prompt Context",
      desc: "Only computed outputs and verified evidence are passed to the AI to generate plain-language explanations.",
      icon: Brain,
      color: "text-[#4F46E5] bg-[#4F46E5]/10",
    },
    {
      num: "04",
      title: "Decision Support",
      engine: "Executive Reporting",
      desc: "Analysts review findings with full traceability back to raw rows, pipeline transformations, and statistical tests.",
      icon: Compass,
      color: "text-[#16A34A] bg-[#16A34A]/10",
    },
  ];

  return (
    <section
      id="ai-trust"
      className="py-20 md:py-24 border-t border-[#E7EAF0] bg-[#F7F8FC] scroll-mt-20 dark:border-[#1F2937] dark:bg-[#0B0F19]"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center mb-14">
          <Badge variant="indigo" className="mb-3">
            Analytical Integrity
          </Badge>
          <h2 className="text-3xl font-semibold tracking-tight text-[#111827] dark:text-white sm:text-4xl">
            Never Let an LLM Invent Your Numbers
          </h2>
          <p className="mt-3 text-base text-[#667085] dark:text-[#9CA3AF]">
            Lumina enforces a strict architectural boundary: mathematical and analytical calculations are executed deterministically. AI acts as an interpreter of evidence, not a calculator.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
          {steps.map((step) => {
            const Icon = step.icon;
            return (
              <div
                key={step.num}
                className="flex flex-col justify-between rounded-xl border border-[#E7EAF0] bg-white p-5 shadow-[0_1px_2px_rgba(16,24,40,0.04)] dark:border-[#1F2937] dark:bg-[#111827]"
              >
                <div>
                  <div className="flex items-center justify-between mb-4">
                    <span className="font-mono text-xs font-semibold text-[#667085]">
                      STEP {step.num}
                    </span>
                    <div className={`p-2 rounded-lg ${step.color}`}>
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </div>
                  </div>

                  <h3 className="text-base font-semibold text-[#111827] dark:text-white mb-1">
                    {step.title}
                  </h3>
                  <div className="text-[11px] font-medium text-[#0EA5A4] mb-2.5">
                    {step.engine}
                  </div>
                  <p className="text-xs text-[#667085] dark:text-[#9CA3AF] leading-relaxed">
                    {step.desc}
                  </p>
                </div>
              </div>
            );
          })}
        </div>

        <div className="mt-10 rounded-xl border border-[#E7EAF0] bg-white p-6 sm:p-8 dark:border-[#1F2937] dark:bg-[#111827]">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-center">
            <div className="lg:col-span-2 space-y-2.5">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-5 w-5 text-[#16A34A]" />
                <h4 className="text-base font-semibold text-[#111827] dark:text-white">
                  Deterministic Math + Grounded Explanation Guarantee
                </h4>
              </div>
              <p className="text-xs sm:text-sm text-[#667085] dark:text-[#9CA3AF] leading-relaxed">
                Rather than asking a language model to perform arithmetic or parse huge raw CSVs in context tokens, Lumina uses NumPy, SciPy, scikit-learn, and PySpark. When an AI provider is called, it receives structured summaries of verified computations. If no external AI key is active, core analytics continue functioning offline.
              </p>
            </div>

            <div className="rounded-xl border border-[#E7EAF0] bg-[#F7F8FC] p-4 space-y-2 text-xs text-[#667085] font-mono dark:border-[#1F2937] dark:bg-[#0B0F19]">
              <div className="flex justify-between">
                <span>LLM Arithmetic:</span>
                <span className="text-[#DC2626] font-semibold">Disallowed ✗</span>
              </div>
              <div className="flex justify-between">
                <span>Deterministic Engine:</span>
                <span className="text-[#16A34A] font-semibold">Enforced ✓</span>
              </div>
              <div className="flex justify-between">
                <span>Evidence Provenance:</span>
                <span className="text-[#0EA5A4] font-semibold">Audited ✓</span>
              </div>
              <div className="flex justify-between">
                <span>Offline Capability:</span>
                <span className="text-[#16A34A] font-semibold">Native ✓</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
