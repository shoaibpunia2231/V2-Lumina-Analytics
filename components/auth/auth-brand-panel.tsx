import * as React from "react";
import { BrandLogo } from "@/components/layout/brand-logo";
import { ShieldCheck, Database, Sparkles } from "lucide-react";

interface AuthBrandPanelProps {
  headline?: string;
  subtext?: string;
}

export function AuthBrandPanel({
  headline = "Turn Complex Data Into Clear Decisions.",
  subtext = "Unify automated profiling, Bronze-Silver-Gold pipelines, machine learning, and evidence-grounded AI insights in one multi-tenant workspace.",
}: AuthBrandPanelProps) {
  return (
    <div className="relative hidden lg:flex flex-col justify-between p-8 xl:p-10 bg-[#F7F8FC] border-r border-[#E7EAF0] overflow-hidden h-full dark:bg-[#0B0F19] dark:border-[#1F2937]">
      <div className="relative z-10 shrink-0">
        <BrandLogo size="lg" />
      </div>

      <div className="relative z-10 my-auto py-4 space-y-6 w-full max-w-lg">
        <div className="space-y-2.5">
          <span className="inline-flex items-center rounded-full bg-[#4F46E5]/10 text-[#4F46E5] px-3 py-1 text-xs font-medium">
            Enterprise Data Intelligence
          </span>
          <h2 className="text-3xl font-semibold text-[#111827] dark:text-white tracking-tight leading-tight">
            {headline}
          </h2>
          <p className="text-sm text-[#667085] dark:text-[#9CA3AF] leading-relaxed">
            {subtext}
          </p>
        </div>

        <div className="rounded-xl border border-[#E7EAF0] bg-white p-5 shadow-xs space-y-4 dark:border-[#1F2937] dark:bg-[#111827]">
          <div className="flex items-center justify-between text-xs border-b border-[#E7EAF0] pb-2.5 dark:border-[#1F2937]">
            <span className="font-semibold text-[#111827] dark:text-white flex items-center gap-2">
              <Database className="h-4 w-4 text-[#4F46E5]" />
              Medallion Lakehouse Engine
            </span>
            <span className="text-[#16A34A] font-medium">Lineage Verified</span>
          </div>

          <div className="grid grid-cols-3 gap-2.5 text-center">
            <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
              <div className="text-[10px] font-semibold text-[#D97706] tracking-wider">BRONZE</div>
              <div className="text-xs font-semibold text-[#111827] dark:text-white mt-0.5">Raw Source</div>
            </div>
            <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
              <div className="text-[10px] font-semibold text-[#0EA5A4] tracking-wider">SILVER</div>
              <div className="text-xs font-semibold text-[#111827] dark:text-white mt-0.5">Validated</div>
            </div>
            <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 dark:border-[#1F2937] dark:bg-[#0B0F19]">
              <div className="text-[10px] font-semibold text-[#4F46E5] tracking-wider">GOLD</div>
              <div className="text-xs font-semibold text-[#111827] dark:text-white mt-0.5">Curated</div>
            </div>
          </div>

          <div className="flex items-center justify-between text-xs text-[#667085] pt-1 border-t border-[#E7EAF0] dark:border-[#1F2937]">
            <span className="flex items-center gap-1.5">
              <ShieldCheck className="h-4 w-4 text-[#0EA5A4]" />
              Deterministic analytics
            </span>
            <span className="flex items-center gap-1.5">
              <Sparkles className="h-4 w-4 text-[#4F46E5]" />
              Evidence-grounded AI
            </span>
          </div>
        </div>
      </div>

      <div className="relative z-10 pt-3 border-t border-[#E7EAF0] dark:border-[#1F2937] flex items-center justify-between text-xs text-[#667085]">
        <span>Multi-Tenant RBAC</span>
        <span>Offline-First Core Engine</span>
      </div>
    </div>
  );
}
