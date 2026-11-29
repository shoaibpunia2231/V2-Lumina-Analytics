import * as React from "react";
import Link from "next/link";
import { ArrowRight, Sparkles, CheckCircle2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { DashboardPreview } from "@/components/landing/dashboard-preview";

export function HeroSection() {
  return (
    <section className="relative overflow-hidden pt-12 pb-20 md:pt-20 md:pb-28 bg-[#F7F8FC] dark:bg-[#0B0F19]">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 text-center">
        {/* Top Product Category Pill */}
        <div className="inline-flex items-center gap-2 mb-6">
          <Badge variant="indigo" className="py-1 px-3.5 text-xs font-medium">
            <Sparkles className="h-3.5 w-3.5 text-[#4F46E5]" />
            Enterprise Data Intelligence &amp; Medallion Lakehouse
          </Badge>
        </div>

        {/* Main Headline */}
        <h1 className="text-4xl font-semibold tracking-tight text-[#111827] dark:text-white sm:text-5xl md:text-6xl max-w-4xl mx-auto leading-[1.12]">
          Turn Complex Data Into{" "}
          <span className="text-[#4F46E5] dark:text-[#818CF8]">
            Clear Decisions.
          </span>
        </h1>

        {/* Supporting Copy */}
        <p className="mt-6 text-base sm:text-lg text-[#667085] dark:text-[#9CA3AF] max-w-2xl mx-auto leading-relaxed">
          Lumina Analytics brings data preparation, big-data processing, machine learning, and evidence-grounded AI insights into one intelligent analytics workspace.
        </p>

        {/* Action CTAs */}
        <div className="mt-8 flex flex-col sm:flex-row items-center justify-center gap-3">
          <Link href="/sign-up" className="w-full sm:w-auto">
            <Button size="lg" className="w-full sm:w-auto gap-2">
              <span>Get Started</span>
              <ArrowRight className="h-4 w-4" />
            </Button>
          </Link>
          <a href="#features" className="w-full sm:w-auto">
            <Button variant="outline" size="lg" className="w-full sm:w-auto">
              Explore the Platform
            </Button>
          </a>
        </div>

        {/* Compact Capability Proof Line */}
        <div className="mt-8 pt-6 border-t border-[#E7EAF0] dark:border-[#1F2937] max-w-2xl mx-auto flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-xs sm:text-sm text-[#667085]">
          <span className="flex items-center gap-1.5">
            <CheckCircle2 className="h-4 w-4 text-[#0EA5A4]" />
            Data Quality &amp; Profiling
          </span>
          <span className="flex items-center gap-1.5">
            <CheckCircle2 className="h-4 w-4 text-[#0EA5A4]" />
            Bronze → Silver → Gold ETL
          </span>
          <span className="flex items-center gap-1.5">
            <CheckCircle2 className="h-4 w-4 text-[#0EA5A4]" />
            scikit-learn ML &amp; Forecasting
          </span>
          <span className="flex items-center gap-1.5">
            <CheckCircle2 className="h-4 w-4 text-[#0EA5A4]" />
            Offline-Capable Analytics Core
          </span>
        </div>

        {/* Genuine Analytics Product Preview */}
        <div className="mt-14 sm:mt-16">
          <DashboardPreview />
        </div>
      </div>
    </section>
  );
}
