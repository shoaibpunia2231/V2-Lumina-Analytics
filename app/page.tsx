import * as React from "react";
import { HeroSection } from "@/components/landing/hero-section";
import { FeatureGrid } from "@/components/landing/feature-grid";
import { WorkflowSection } from "@/components/landing/workflow-section";
import { LakehouseSection } from "@/components/landing/lakehouse-section";
import { AiTrustSection } from "@/components/landing/ai-trust-section";
import { PricingSection } from "@/components/landing/pricing-section";
import { FaqSection } from "@/components/landing/faq-section";

export default function LandingPage() {
  return (
    <div className="flex flex-col w-full">
      {/* 1. Hero Section with Dashboard Preview */}
      <HeroSection />

      {/* 2. Platform Capabilities (6 Core Engines) */}
      <FeatureGrid />

      {/* 3. How It Works (5-Step Pipeline Lifecycle) */}
      <WorkflowSection />

      {/* 4. Medallion Lakehouse (Bronze -> Silver -> Gold) */}
      <LakehouseSection />

      {/* 5. AI & Analytical Trust (Deterministic Math vs AI Explanation) */}
      <AiTrustSection />

      {/* 6. Pricing Preview (Starter, Professional, Enterprise Quotas) */}
      <PricingSection />

      {/* 7. Frequently Asked Questions Accordion */}
      <FaqSection />
    </div>
  );
}
