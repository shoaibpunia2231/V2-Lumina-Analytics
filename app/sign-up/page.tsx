import * as React from "react";
import type { Metadata } from "next";
import { AuthLayout } from "@/components/auth/auth-layout";
import { SignUpForm } from "@/components/auth/sign-up-form";
import { Loader2 } from "lucide-react";

export const metadata: Metadata = {
  title: "Create Account | Lumina Analytics",
  description:
    "Provision your Lumina Analytics workspace with isolated medallion storage, local offline intelligence, and transparent AI governance.",
};

function SignUpFormFallback() {
  return (
    <div className="flex flex-col items-center justify-center py-20 space-y-4">
      <Loader2 className="h-8 w-8 text-cyan-400 animate-spin" />
      <p className="text-xs text-slate-400 font-mono">Initializing registration workspace...</p>
    </div>
  );
}

export default function SignUpPage() {
  return (
    <AuthLayout
      brandHeadline="Transform Raw Big Data into Verifiable Intelligence."
      brandSubtext="Provision your secure, tenant-isolated lakehouse workspace with automated bronze-to-gold refinement and enterprise-grade role-based access control."
    >
      <React.Suspense fallback={<SignUpFormFallback />}>
        <SignUpForm />
      </React.Suspense>
    </AuthLayout>
  );
}
