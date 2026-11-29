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

      setIsSuccess(true);
    } catch (err: unknown) {
      setServerError("An unexpected error occurred. Please try again later.");
    } finally {
      setIsLoading(false);
    }
  };

  if (isSuccess) {
    return (
      <div className="space-y-4 text-center animate-in fade-in duration-300">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-cyan-500/10 border border-cyan-500/30 text-cyan-400">
          <KeyRound className="h-6 w-6" aria-hidden="true" />
        </div>

        <div className="space-y-1">
          <h1 className="text-xl font-semibold text-[#111827] dark:text-white tracking-tight">
            Check your email
          </h1>
          <p className="text-xs text-[#667085] dark:text-[#9CA3AF] leading-relaxed max-w-sm mx-auto">
            If an account is associated with <strong className="text-[#4F46E5] font-mono">{email}</strong>, you will receive password reset instructions shortly.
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
          Enter your registered email address and we'll send you instructions to reset your password.
        </p>
      </div>

      {/* Global Server Error Banner */}
      {serverError && (
        <div
          role="alert"
          aria-live="assertive"
          className="rounded-lg border border-rose-500/40 bg-rose-950/30 p-2.5 text-xs text-rose-200 flex items-start gap-2 animate-in fade-in duration-200"
        >
          <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" aria-hidden="true" />
          <p className="leading-snug text-rose-200/90">{serverError}</p>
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
          className="text-cyan-400 hover:text-cyan-300 font-semibold hover:underline transition-colors inline-flex items-center gap-1.5"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Back to Sign In</span>
        </Link>
      </div>
    </div>
  );
}
