import * as React from "react";
import {
  ShieldCheck,
  Database,
  BarChart3,
  TrendingUp,
  AlertCircle,
  BrainCircuit,
  type LucideIcon,
} from "lucide-react";
import { platformFeatures, type FeatureItem } from "@/lib/constants/features";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

const iconMap: Record<FeatureItem["iconName"], LucideIcon> = {
  ShieldCheck,
  Database,
  BarChart3,
  TrendingUp,
  AlertCircle,
  BrainCircuit,
};

export function FeatureGrid() {
  return (
    <section
      id="features"
      className="py-20 md:py-24 border-t border-[#E7EAF0] bg-white scroll-mt-20 dark:border-[#1F2937] dark:bg-[#111827]"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center mb-14">
          <Badge variant="indigo" className="mb-3">
            Platform Capabilities
          </Badge>
          <h2 className="text-3xl font-semibold tracking-tight text-[#111827] dark:text-white sm:text-4xl">
            Everything Required For End-to-End Data Intelligence
          </h2>
          <p className="mt-3 text-base text-[#667085] dark:text-[#9CA3AF]">
            Engineered as deterministic, high-throughput analytics modules backed by PySpark, Pandas, and scikit-learn, explained through grounded AI.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {platformFeatures.map((feature) => {
            const Icon = iconMap[feature.iconName];

            return (
              <Card
                key={feature.id}
                className="group relative flex flex-col justify-between bg-[#F7F8FC]/60 hover:bg-white hover:border-[#4F46E5]/30 transition-all duration-200 dark:bg-[#0B0F19] dark:hover:bg-[#1A2234]"
              >
                <div>
                  <CardHeader>
                    <div className="flex items-center justify-between mb-4">
                      <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#4F46E5]/10 text-[#4F46E5] transition-colors group-hover:bg-[#4F46E5] group-hover:text-white">
                        <Icon className="h-5 w-5" aria-hidden="true" />
                      </div>
                      <Badge variant="default" className="text-[11px] font-mono">
                        {feature.badge}
                      </Badge>
                    </div>
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-[#0EA5A4] mb-1">
                      {feature.category}
                    </div>
                    <CardTitle className="text-lg font-semibold text-[#111827] dark:text-white group-hover:text-[#4F46E5] transition-colors">
                      {feature.title}
                    </CardTitle>
                    <CardDescription className="pt-1.5 text-sm text-[#667085] dark:text-[#9CA3AF]">
                      {feature.description}
                    </CardDescription>
                  </CardHeader>
                </div>

                <CardContent className="pt-4 border-t border-[#E7EAF0] dark:border-[#1F2937]">
                  <div className="flex flex-wrap gap-1.5">
                    {feature.specs.map((spec) => (
                      <span
                        key={spec}
                        className="text-[11px] font-mono px-2 py-0.5 rounded-md bg-white text-[#475467] border border-[#E7EAF0] dark:bg-[#111827] dark:text-[#D1D5DB] dark:border-[#374151]"
                      >
                        {spec}
                      </span>
                    ))}
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </div>
    </section>
  );
}
