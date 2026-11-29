"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { AuthFormField } from "./auth-form-field";
import { PasswordInput } from "./password-input";
import { Input } from "@/components/ui/input";
import { Checkbox } from "@/components/ui/checkbox";
import { Button } from "@/components/ui/button";
import { authService } from "@/lib/auth/auth-service";
import { validateEmail, validatePassword } from "@/lib/auth/auth-schemas";
import { AlertCircle, Loader2, ArrowRight } from "lucide-react";

export function SignInForm() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [rememberMe, setRememberMe] = React.useState(false);

  const [errors, setErrors] = React.useState<{ email?: string; password?: string }>({});
  const [serverError, setServerError] = React.useState<string | null>(null);
  const [isLoading, setIsLoading] = React.useState(false);

  // Restore fields if user previously submitted via native GET or has query params
  React.useEffect(() => {
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      const urlEmail = params.get("email");
      const urlPassword = params.get("password");
      const urlRemember = params.get("remember_me");

      if (urlEmail) setEmail(urlEmail);
      if (urlPassword) setPassword(urlPassword);
      if (urlRemember === "on" || urlRemember === "true") setRememberMe(true);

      // Clean sensitive credentials from browser address bar
      if (urlPassword || urlEmail) {
        window.history.replaceState({}, document.title, window.location.pathname);
      }
    }
  }, []);

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setServerError(null);

    // 1. Client-side field validations
    const emailError = validateEmail(email);
    const passwordError = validatePassword(password, false);

    const newErrors: { email?: string; password?: string } = {};
    if (emailError) newErrors.email = emailError;
    if (passwordError) newErrors.password = passwordError;

    setErrors(newErrors);
    if (emailError || passwordError) {
      return;
    }

    // 2. Submit to authService
    setIsLoading(true);
    try {
      const result = await authService.signIn({
        email,
        password,
        rememberMe,
      });

      if (!result.success) {
        setServerError(
          result.error?.message || "Invalid credentials. Please verify your email and password."
        );
        return;
      }

      // Successful verified authentication: hard navigate to ensure fresh session cookies are loaded
      window.location.href = "/dashboard";
    } catch (err: unknown) {
      setServerError("An unexpected error occurred while communicating with the server.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="space-y-1 text-left">
        <h1 className="text-2xl font-semibold text-[#111827] dark:text-white tracking-tight">
          Welcome back
        </h1>
        <p className="text-xs text-[#667085] dark:text-[#9CA3AF]">
          Enter your credentials to access your tenant analytics workspace.
        </p>
      </div>

      {/* Global Server Error Banner */}
      {serverError && (
        <div
          role="alert"
          aria-live="assertive"
          className="rounded-lg border border-[#DC2626]/30 bg-[#DC2626]/8 p-3 text-xs text-[#DC2626] flex items-start gap-2"
        >
          <AlertCircle className="h-4 w-4 text-[#DC2626] shrink-0 mt-0.5" aria-hidden="true" />
          <p className="leading-snug font-medium">{serverError}</p>
        </div>
      )}

      {/* Form */}
      <form
        action="#"
        method="POST"
        onSubmit={handleSubmit}
        noValidate
        className="space-y-3 text-left"
      >
        {/* Email Field */}
        <AuthFormField
          id="signin-email"
          label="Email address"
          required
          error={errors.email}
        >
          <Input
            id="signin-email"
            type="email"
            name="email"
            autoComplete="email"
            placeholder="you@company.com"
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
              if (errors.email) {
                setErrors((prev) => ({ ...prev, email: undefined }));
              }
            }}
            error={Boolean(errors.email)}
            disabled={isLoading}
            required
            aria-required="true"
            aria-invalid={Boolean(errors.email)}
          />
        </AuthFormField>

        {/* Password Field */}
        <AuthFormField
          id="signin-password"
          label="Password"
          required
          error={errors.password}
        >
          <PasswordInput
            id="signin-password"
            name="password"
            autoComplete="current-password"
            placeholder="••••••••••••"
            value={password}
            onChange={(e) => {
              setPassword(e.target.value);
              if (errors.password) {
                setErrors((prev) => ({ ...prev, password: undefined }));
              }
            }}
            error={Boolean(errors.password)}
            disabled={isLoading}
            required
            aria-required="true"
            aria-invalid={Boolean(errors.password)}
          />
        </AuthFormField>

        {/* Remember Me & Forgot Password Row */}
        <div className="flex items-center justify-between pt-0.5">
          <Checkbox
            id="remember-me"
            name="remember_me"
            checked={rememberMe}
            onCheckedChange={setRememberMe}
            disabled={isLoading}
            label={<span className="text-xs">Remember me</span>}
          />

          <Link
            href="/forgot-password"
            className="text-xs text-[#4F46E5] hover:text-[#4338CA] transition-colors font-medium hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#4F46E5] rounded"
          >
            Forgot password?
          </Link>
        </div>

        {/* Submit Button */}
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
                <span>Signing In...</span>
              </>
            ) : (
              <>
                <span>Sign In</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </>
            )}
          </Button>
        </div>
      </form>

      {/* Switch to Sign Up */}
      <div className="pt-2 text-center text-xs text-[#667085] dark:text-[#9CA3AF]">
        <span>Don&apos;t have an account? </span>
        <Link
          href="/sign-up"
          className="text-[#4F46E5] hover:text-[#4338CA] font-semibold hover:underline transition-colors"
        >
          Create an account
        </Link>
      </div>
    </div>
  );
}
