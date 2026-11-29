import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, Shield, Lock } from "lucide-react";
import { BrandLogo } from "@/components/layout/brand-logo";
import { Button } from "@/components/ui/button";

export const metadata: Metadata = {
  title: "Privacy Policy | Lumina Analytics",
  description: "Privacy policy, data retention, and tenant encryption standards for Lumina Analytics.",
};

export default function PrivacyPage() {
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
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-mono font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
            <Shield className="h-3.5 w-3.5" />
            <span>Privacy & Zero-Knowledge Architecture</span>
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
            Privacy Policy
          </h1>
          <p className="text-sm text-slate-400 font-mono">
            Last Updated: October 2026 • Compliant with SOC2 & GDPR Principles
          </p>
        </div>

        <div className="prose prose-invert prose-slate max-w-none space-y-6 text-sm text-slate-300 leading-relaxed">
          <section className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900/40 p-6">
            <h2 className="text-lg font-semibold text-white">1. Data Ingestion & Storage Isolation</h2>
            <p>
              When you upload tabular files (CSV, Parquet, JSON, Excel) or connect database sources, your data is written directly to your dedicated tenant lakehouse volume (MinIO / S3 bucket). Data is encrypted at rest using AES-256 and in transit via TLS 1.3.
            </p>
          </section>

          <section className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900/40 p-6">
            <h2 className="text-lg font-semibold text-white">2. AI Model Invocations</h2>
            <p>
              When you request AI insights or SQL code generation, only relevant schema definitions and aggregated statistical profiles are passed to model endpoints. Raw customer rows and PII are never transmitted to external model providers.
            </p>
          </section>

          <section className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900/40 p-6">
            <h2 className="text-lg font-semibold text-white">3. Authentication Credentials & Sessions</h2>
            <p>
              Passwords are salted and hashed using modern cryptographic algorithms (Argon2 / bcrypt) before database storage. Session authentication uses secure, HttpOnly, SameSite cookies to protect against cross-site scripting (XSS) and token theft.
            </p>
          </section>

          <section className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900/40 p-6">
            <h2 className="text-lg font-semibold text-white">4. Your Data Rights</h2>
            <p>
              You have the right to export all raw, silver, and gold datasets, or request total purging of your tenant lakehouse volume and user profile upon workspace termination.
            </p>
          </section>
        </div>

        <div className="pt-6 border-t border-slate-900 flex justify-between items-center text-xs text-slate-500">
          <span>© {new Date().getFullYear()} Lumina Analytics. All rights reserved.</span>
          <Link href="/terms" className="text-cyan-400 hover:underline">
            View Terms of Service →
          </Link>
        </div>
      </div>
    </div>
  );
}
