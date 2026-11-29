import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, Shield, FileText } from "lucide-react";
import { BrandLogo } from "@/components/layout/brand-logo";
import { Button } from "@/components/ui/button";

export const metadata: Metadata = {
  title: "Terms of Service | Lumina Analytics",
  description: "Terms of Service and data governance commitments for Lumina Analytics.",
};

export default function TermsPage() {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 py-16 px-4 sm:px-6 lg:px-8">
      <div className="max-w-3xl mx-auto space-y-8">
        <div className="flex items-center justify-between pb-6 border-b border-slate-900">
          <BrandLogo size="md" />
          <Link href="/sign-up">
            <Button variant="ghost" size="sm" className="gap-2">
              <ArrowLeft className="h-4 w-4" />
              <span>Back to Sign Up</span>
            </Button>
          </Link>
        </div>

        <div className="space-y-3">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-mono font-medium bg-cyan-500/10 text-cyan-400 border border-cyan-500/20">
            <FileText className="h-3.5 w-3.5" />
            <span>Platform Governance Agreement</span>
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
            Terms of Service
          </h1>
          <p className="text-sm text-slate-400 font-mono">
            Last Updated: October 2026 • Lumina Analytics Engine v2.0
          </p>
        </div>

        <div className="prose prose-invert prose-slate max-w-none space-y-6 text-sm text-slate-300 leading-relaxed">
          <section className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900/40 p-6">
            <h2 className="text-lg font-semibold text-white">1. Platform Services & Multi-Tenancy</h2>
            <p>
              Lumina Analytics provides cloud-native and offline-capable data intelligence, lakehouse ETL (bronze, silver, gold stages), and AI-driven predictive modeling. Each provisioned account belongs to an isolated tenant namespace with strict data boundary partitioning.
            </p>
          </section>

          <section className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900/40 p-6">
            <h2 className="text-lg font-semibold text-white">2. User Accounts & Responsibilities</h2>
            <p>
              Users are responsible for maintaining the confidentiality of their credentials and session tokens. You agree not to attempt unauthorized access to other tenant storage volumes or reverse engineer tenant isolation barriers.
            </p>
          </section>

          <section className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900/40 p-6">
            <h2 className="text-lg font-semibold text-white">3. Data Ownership & Security</h2>
            <p>
              You retain all ownership rights to your ingested datasets, schemas, and analytical outputs. Lumina Analytics does not use customer datasets to train foundational models across tenants. All pipeline computations occur within your designated environment.
            </p>
          </section>

          <section className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900/40 p-6">
            <h2 className="text-lg font-semibold text-white">4. Quotas and Service Limits</h2>
            <p>
              Storage quotas, max file size thresholds, AI API credits, and distributed PySpark execution limits depend on your selected subscription tier (Starter, Professional, or Enterprise) as published in our platform pricing schedule.
            </p>
          </section>
        </div>

        <div className="pt-6 border-t border-slate-900 flex justify-between items-center text-xs text-slate-500">
          <span>© {new Date().getFullYear()} Lumina Analytics. All rights reserved.</span>
          <Link href="/privacy" className="text-cyan-400 hover:underline">
            View Privacy Policy →
          </Link>
        </div>
      </div>
    </div>
  );
}
