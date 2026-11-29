import * as React from "react";
import Link from "next/link";
import { Check, ArrowRight, Info } from "lucide-react";
import { pricingPlans } from "@/lib/constants/pricing";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

export function PricingSection() {
  return (
    <section
      id="pricing"
      className="py-20 md:py-24 border-t border-[#E7EAF0] bg-white scroll-mt-20 dark:border-[#1F2937] dark:bg-[#111827]"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center mb-14">
          <Badge variant="teal" className="mb-3">
            Transparent Pricing &amp; Quotas
          </Badge>
          <h2 className="text-3xl font-semibold tracking-tight text-[#111827] dark:text-white sm:text-4xl">
            Predictable Plans for Any Data Scale
          </h2>
          <p className="mt-3 text-base text-[#667085] dark:text-[#9CA3AF]">
            Enforced server-side with transparent quotas across storage, upload limits, ETL compute jobs, and AI queries.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 items-stretch">
          {pricingPlans.map((plan) => (
            <div
              key={plan.id}
              className={`relative flex flex-col justify-between rounded-xl border p-6 sm:p-7 transition-all ${
                plan.isPopular
                  ? "border-[#4F46E5] bg-white shadow-[0_10px_30px_rgba(79,70,229,0.08)] ring-1 ring-[#4F46E5]/20 dark:bg-[#0B0F19]"
                  : "border-[#E7EAF0] bg-[#F7F8FC]/60 hover:border-[#D0D5DD] hover:bg-white dark:border-[#1F2937] dark:bg-[#0B0F19]"
              }`}
            >
              {plan.isPopular && (
                <div className="absolute -top-3 left-1/2 -translate-x-1/2">
                  <span className="rounded-full bg-[#4F46E5] px-3 py-0.5 text-[11px] font-semibold uppercase tracking-wider text-white shadow-xs">
                    Recommended
                  </span>
                </div>
              )}

              <div>
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-lg font-semibold text-[#111827] dark:text-white">{plan.name}</h3>
                  {plan.badge && (
                    <Badge variant={plan.isPopular ? "indigo" : "default"}>{plan.badge}</Badge>
                  )}
                </div>

                <p className="text-xs text-[#667085] dark:text-[#9CA3AF] leading-relaxed mb-5 min-h-[36px]">
                  {plan.description}
                </p>

                <div className="mb-5 pb-5 border-b border-[#E7EAF0] dark:border-[#1F2937]">
                  <div className="flex items-baseline gap-1">
                    <span className="text-4xl font-semibold font-mono text-[#111827] dark:text-white">
                      ${plan.priceMonthly}
                    </span>
                    <span className="text-sm text-[#667085]">/ month</span>
                  </div>
                  <span className="text-xs text-[#667085] block mt-1 font-mono">
                    {plan.billingFrequency}
                  </span>
                </div>

                <div className="space-y-3 mb-7">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-[#0EA5A4]">
                    Enforced Limits &amp; Resources
                  </div>
                  <ul className="space-y-2.5 text-xs text-[#344054] dark:text-[#D1D5DB]">
                    {plan.highlights.map((highlight) => (
                      <li key={highlight} className="flex items-start gap-2">
                        <Check className="h-4 w-4 shrink-0 text-[#16A34A] mt-0.5" />
                        <span>{highlight}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              <div className="pt-4 border-t border-[#E7EAF0] dark:border-[#1F2937] space-y-2.5">
                <Link href={plan.ctaHref} className="block w-full">
                  <Button variant={plan.isPopular ? "primary" : "outline"} className="w-full gap-2">
                    <span>{plan.ctaText}</span>
                    <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
                <p className="text-[11px] text-center text-[#667085] flex items-center justify-center gap-1">
                  <Info className="h-3 w-3 shrink-0" />
                  <span>{plan.honestNote}</span>
                </p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
