"use client";

import * as React from "react";
import Link from "next/link";
import { AuthFormField } from "./auth-form-field";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { authService } from "@/lib/auth/auth-service";
import { validateEmail } from "@/lib/auth/auth-schemas";
import { AlertCircle, Loader2, ArrowLeft, KeyRound } from "lucide-react";

export function ForgotPasswordForm() {
  const [email, setEmail] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [serverError, setServerError] = React.useState<string | null>(null);
  const [emailEnabled, setEmailEnabled] = React.useState(true);
  const [isSuccess, setIsSuccess] = React.useState(false);
  const [isLoading, setIsLoading] = React.useState(false);

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setServerError(null);

    const emailErr = validateEmail(email);
    if (emailErr) {
      setError(emailErr);
      return;
    }

    setIsLoading(true);
    try {
      const result = await authService.forgotPassword({ email });
      if (!result.success) {
        setServerError(
          result.error?.message || "Unable to send password recovery instructions."
        );
        return;
      }

      setEmailEnabled(result.data?.email_delivery_enabled !== false);
      setIsSuccess(true);
    } catch {
      setServerError("An unexpected error occurred. Please try again later.");
    } finally {
      setIsLoading(false);
    }
  };

  if (isSuccess) {
    return (
      <div className="space-y-4 text-center animate-in fade-in duration-300">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-[#4F46E5]/10 border border-[#4F46E5]/30 text-[#4F46E5]">
          <KeyRound className="h-6 w-6" aria-hidden="true" />
        </div>

        <div className="space-y-1">
          <h1 className="text-xl font-semibold text-[#111827] dark:text-white tracking-tight">
            {emailEnabled ? "Check your email" : "Email is not set up on this server"}
          </h1>
          <p className="text-xs text-[#667085] dark:text-[#9CA3AF] leading-relaxed max-w-sm mx-auto">
            {emailEnabled ? (
              <>
                If an account is associated with <strong className="text-[#4F46E5] font-mono">{email}</strong>, you will receive password reset instructions shortly.
              </>
            ) : (
              "Reset emails cannot be delivered until an administrator configures an email provider. No message was sent."
            )}
          </p>
        </div>

        <div className="pt-2">
          <Link href="/sign-in">
            <Button variant="secondary" size="sm" className="w-full gap-2 h-9">
              <ArrowLeft className="h-4 w-4" />
              <span>Back to Sign In</span>
            </Button>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="space-y-1 text-left">
        <h1 className="text-2xl font-semibold text-[#111827] dark:text-white tracking-tight">
          Reset your password
        </h1>
        <p className="text-xs text-[#667085] dark:text-[#9CA3AF]">
          Enter your registered email address and we&apos;ll send you instructions to reset your password.
        </p>
      </div>

      {/* Global Server Error Banner */}
      {serverError && (
        <div
          role="alert"
          aria-live="assertive"
          className="rounded-lg border border-[#DC2626]/30 bg-[#DC2626]/8 p-2.5 text-xs text-[#DC2626] flex items-start gap-2 animate-in fade-in duration-200"
        >
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
          <p className="leading-snug">{serverError}</p>
        </div>
      )}

      {/* Form */}
      <form onSubmit={handleSubmit} noValidate className="space-y-3 text-left">
        <AuthFormField
          id="reset-email"
          label="Email address"
          required
          error={error}
        >
          <Input
            id="reset-email"
            type="email"
            name="email"
            autoComplete="email"
            placeholder="you@company.com"
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
              if (error) setError(null);
            }}
            error={Boolean(error)}
            disabled={isLoading}
            required
            aria-required="true"
            aria-invalid={Boolean(error)}
          />
        </AuthFormField>

        <div className="pt-1">
          <Button
            type="submit"
            variant="primary"
            disabled={isLoading}
            className="w-full gap-2 text-sm font-semibold h-10"
          >
            {isLoading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Sending Instructions...</span>
              </>
            ) : (
              <span>Send Reset Instructions</span>
            )}
          </Button>
        </div>
      </form>

      {/* Return to Sign In */}
      <div className="pt-2 text-center text-xs text-slate-400">
        <Link
          href="/sign-in"
          className="text-[#4F46E5] hover:text-[#4338CA] font-semibold hover:underline transition-colors inline-flex items-center gap-1.5"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Back to Sign In</span>
        </Link>
      </div>
    </div>
  );
}
