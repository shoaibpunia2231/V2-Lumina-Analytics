import * as React from "react";
import type { Metadata } from "next";
import { AuthLayout } from "@/components/auth/auth-layout";
import { SignInForm } from "@/components/auth/sign-in-form";
import { Loader2 } from "lucide-react";

export const metadata: Metadata = {
  title: "Sign In | Lumina Analytics",
  description:
    "Sign in to your Lumina Analytics workspace to access lakehouse intelligence, automated ETL pipelines, and AI-powered insights.",
};

function SignInFormFallback() {
  return (
    <div className="flex flex-col items-center justify-center py-20 space-y-4">
      <Loader2 className="h-8 w-8 text-cyan-400 animate-spin" />
      <p className="text-xs text-slate-400 font-mono">Loading authentication portal...</p>
    </div>
  );
}

export default function SignInPage() {
  return (
    <AuthLayout
      brandHeadline="Welcome back to better data decisions."
      brandSubtext="Access your unified lakehouse workspace, monitor automated medallion ETL pipelines, and generate trusted executive reports in seconds."
    >
      <React.Suspense fallback={<SignInFormFallback />}>
        <SignInForm />
      </React.Suspense>
    </AuthLayout>
  );
}
