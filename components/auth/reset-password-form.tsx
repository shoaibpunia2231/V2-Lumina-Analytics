"use client";

import * as React from "react";
import Link from "next/link";
import { AlertCircle, ArrowLeft, CheckCircle2, Loader2 } from "lucide-react";
import { AuthFormField } from "./auth-form-field";
import { PasswordInput } from "./password-input";
import { PasswordStrength } from "./password-strength";
import { Button } from "@/components/ui/button";
import { authService } from "@/lib/auth/auth-service";
import { validatePassword } from "@/lib/auth/auth-schemas";

export function ResetPasswordForm() {
  // undefined until the address has been read, null when the link has no token
  const [token, setToken] = React.useState<string | null | undefined>(undefined);
  const [password, setPassword] = React.useState("");
  const [confirm, setConfirm] = React.useState("");
  const [errors, setErrors] = React.useState<{ password?: string; confirm?: string }>({});
  const [serverError, setServerError] = React.useState<string | null>(null);
  const [isLoading, setIsLoading] = React.useState(false);
  const [done, setDone] = React.useState(false);

  React.useEffect(() => {
    // The token is in the URL fragment, which is never sent to a server. Remove it from the
    // address bar and history as soon as it is read.
    const value = new URLSearchParams(window.location.hash.slice(1)).get("token");
    if (value) window.history.replaceState(null, "", window.location.pathname);
    // The address exists only in the browser, so it cannot be read while rendering. In development
    // React runs effects twice; keep the value of the first run.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setToken((current) => current || value);
  }, []);

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!token) return;
    setServerError(null);
    const next = {
      password: validatePassword(password, true) ?? undefined,
      confirm: !confirm ? "Please confirm your password." : confirm !== password ? "Passwords do not match." : undefined,
    };
    setErrors(next);
    if (next.password || next.confirm) return;

    setIsLoading(true);
    const result = await authService.resetPassword(token, password);
    setIsLoading(false);
    if (result.success) setDone(true);
    else setServerError(result.error?.message || "The password could not be changed. Please try again.");
  };

  if (done || token === null) {
    return (
      <div className="space-y-4 text-center" role="status">
        {done ? (
          <CheckCircle2 className="mx-auto h-10 w-10 text-[#16A34A]" aria-hidden="true" />
        ) : (
          <AlertCircle className="mx-auto h-10 w-10 text-[#D97706]" aria-hidden="true" />
        )}
        <h1 className="text-xl font-semibold tracking-tight text-[#111827] dark:text-white">
          {done ? "Password updated" : "This link is incomplete"}
        </h1>
        <p className="mx-auto max-w-sm text-sm text-[#667085] dark:text-[#9CA3AF]">
          {done
            ? "You have been signed out on every device. Sign in with your new password."
            : "Open the full link from your email, or request a new one."}
        </p>
        <Link
          href={done ? "/sign-in" : "/forgot-password"}
          className="inline-flex h-10 w-full items-center justify-center rounded-lg bg-[#4F46E5] text-sm font-semibold text-white hover:bg-[#4338CA]"
        >
          {done ? "Sign in" : "Request a new link"}
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="space-y-1 text-left">
        <h1 className="text-2xl font-semibold tracking-tight text-[#111827] dark:text-white">Choose a new password</h1>
        <p className="text-xs text-[#667085] dark:text-[#9CA3AF]">Use at least 12 characters. A few unrelated words work well.</p>
      </div>

      {serverError && (
        <div role="alert" className="flex items-start gap-2 rounded-lg border border-[#DC2626]/30 bg-[#DC2626]/8 p-3 text-xs text-[#DC2626]">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <p className="font-medium leading-snug">
            {serverError}{" "}
            <Link href="/forgot-password" className="underline">Request a new link</Link>
          </p>
        </div>
      )}

      <form action="#" method="POST" onSubmit={handleSubmit} noValidate className="space-y-3 text-left">
        <AuthFormField id="reset-password" label="New password" required error={errors.password}>
          <PasswordInput
            id="reset-password"
            name="new_password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            error={Boolean(errors.password)}
            aria-invalid={Boolean(errors.password)}
            disabled={isLoading}
            required
          />
        </AuthFormField>
        <PasswordStrength password={password} />
        <AuthFormField id="reset-confirm" label="Confirm new password" required error={errors.confirm}>
          <PasswordInput
            id="reset-confirm"
            name="confirm_password"
            autoComplete="new-password"
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            error={Boolean(errors.confirm)}
            aria-invalid={Boolean(errors.confirm)}
            disabled={isLoading}
            required
          />
        </AuthFormField>
        <Button type="submit" variant="primary" disabled={isLoading || !token} className="h-10 w-full gap-2 text-sm font-semibold">
          {isLoading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
          <span>{isLoading ? "Saving..." : "Save new password"}</span>
        </Button>
      </form>

      <div className="pt-2 text-center text-xs">
        <Link href="/sign-in" className="inline-flex items-center gap-1.5 font-semibold text-[#4F46E5] hover:underline">
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" /> Back to sign in
        </Link>
      </div>
    </div>
  );
}
