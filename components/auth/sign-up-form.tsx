"use client";

import * as React from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { AuthFormField } from "./auth-form-field";
import { PasswordInput } from "./password-input";
import { PasswordStrength } from "./password-strength";
import { Input } from "@/components/ui/input";
import { Checkbox } from "@/components/ui/checkbox";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { authService } from "@/lib/auth/auth-service";
import {
  validateEmail,
  validatePassword,
  validateFullName,
} from "@/lib/auth/auth-schemas";
import { AlertCircle, Loader2, ArrowRight, Mail } from "lucide-react";

export function SignUpForm() {
  const searchParams = useSearchParams();
  const rawPlan = searchParams.get("plan");
  const selectedPlan =
    rawPlan === "professional" || rawPlan === "enterprise"
      ? rawPlan
      : "starter";

  const [fullName, setFullName] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [confirmPassword, setConfirmPassword] = React.useState("");
  const [agreedToTerms, setAgreedToTerms] = React.useState(false);

  const [errors, setErrors] = React.useState<{
    fullName?: string;
    email?: string;
    password?: string;
    confirmPassword?: string;
    terms?: string;
  }>({});
  const [serverError, setServerError] = React.useState<string | null>(null);
  const [isSuccess, setIsSuccess] = React.useState(false);
  const [isLoading, setIsLoading] = React.useState(false);

  // Restore fields if user previously submitted via native GET or has query params
  React.useEffect(() => {
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      const urlName = params.get("name") || params.get("full_name");
      const urlEmail = params.get("email");
      const urlPassword = params.get("new_password") || params.get("password");
      const urlConfirm = params.get("confirm_password");
      const urlTerms = params.get("terms");

      if (urlName) setFullName(urlName);
      if (urlEmail) setEmail(urlEmail);
      if (urlPassword) setPassword(urlPassword);
      if (urlConfirm) setConfirmPassword(urlConfirm);
      if (urlTerms === "on" || urlTerms === "true") setAgreedToTerms(true);

      // Clean sensitive password from URL query string while preserving plan
      if (urlPassword || urlConfirm || urlEmail) {
        const planParam = params.get("plan");
        const cleanUrl = planParam
          ? `${window.location.pathname}?plan=${encodeURIComponent(planParam)}`
          : window.location.pathname;
        window.history.replaceState({}, document.title, cleanUrl);
      }
    }
  }, []);

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setServerError(null);

    // Client-side validations
    const nameErr = validateFullName(fullName);
    const emailErr = validateEmail(email);
    const passwordErr = validatePassword(password, true);

    let confirmErr: string | undefined;
    if (!confirmPassword) {
      confirmErr = "Please confirm your password.";
    } else if (password !== confirmPassword) {
      confirmErr = "Passwords do not match.";
    }

    let termsErr: string | undefined;
    if (!agreedToTerms) {
      termsErr = "You must agree to the Terms of Service.";
    }

    const newErrors: typeof errors = {};
    if (nameErr) newErrors.fullName = nameErr;
    if (emailErr) newErrors.email = emailErr;
    if (passwordErr) newErrors.password = passwordErr;
    if (confirmErr) newErrors.confirmPassword = confirmErr;
    if (termsErr) newErrors.terms = termsErr;

    setErrors(newErrors);
    if (Object.keys(newErrors).length > 0) {
      return;
    }

    setIsLoading(true);
    try {
      const result = await authService.signUp({
        fullName,
        email,
        password,
        confirmPassword,
        agreedToTerms,
        selectedPlan,
      });

      if (!result.success) {
        setServerError(
          result.error?.message || "Unable to complete account registration."
        );
        return;
      }

      setIsSuccess(true);
    } catch (err: unknown) {
      setServerError("An unexpected error occurred during registration.");
    } finally {
      setIsLoading(false);
    }
  };

  // If successfully registered, show clear verification / welcome step
  if (isSuccess) {
    return (
      <div className="space-y-4 text-center animate-in fade-in duration-300">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400">
          <Mail className="h-6 w-6" aria-hidden="true" />
        </div>

        <div className="space-y-1">
          <h1 className="text-xl font-semibold text-[#111827] dark:text-white tracking-tight">
            Account Provisioned
          </h1>
          <p className="text-xs text-[#667085] dark:text-[#9CA3AF] leading-relaxed max-w-sm mx-auto">
            Verification link sent to <strong className="text-[#4F46E5] font-mono">{email}</strong>. Check your inbox to activate your workspace.
          </p>
        </div>

        <div className="rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] p-3 text-[11px] text-[#667085] font-mono space-y-1 text-left dark:border-[#1F2937] dark:bg-[#0B0F19]">
          <div className="flex justify-between">
            <span>Workspace Tier:</span>
            <span className="text-[#4F46E5] font-bold capitalize">{selectedPlan} Plan</span>
          </div>
          <div className="flex justify-between">
            <span>Role Assigned:</span>
            <span className="text-[#16A34A] font-bold">OWNER (Tenant Isolated)</span>
          </div>
          <div className="flex justify-between">
            <span>Storage:</span>
            <span className="text-[#111827] dark:text-white">Bronze Bucket Allocated</span>
          </div>
        </div>

        <div className="pt-2 space-y-2">
          <Button
            variant="primary"
            size="sm"
            className="w-full h-9 gap-1.5"
            onClick={() => {
              window.location.href = "/dashboard";
            }}
          >
            <span>Proceed to Dashboard</span>
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Button>
          <Link href="/sign-in" className="block">
            <Button variant="ghost" size="sm" className="w-full h-8 text-xs">
              Go to Sign In
            </Button>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {/* Header */}
      <div className="space-y-1 text-left">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-semibold text-[#111827] dark:text-white tracking-tight">
            Create your account
          </h1>
          {selectedPlan !== "starter" && (
            <Badge variant="indigo" className="font-mono text-[10px] uppercase py-0">
              {selectedPlan} Plan
            </Badge>
          )}
        </div>
        <p className="text-xs text-[#667085] dark:text-[#9CA3AF]">
          Get started with your personal offline-capable data intelligence workspace.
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
        className="space-y-2.5 text-left"
      >
        {/* Full Name */}
        <AuthFormField
          id="signup-name"
          label="Full name"
          required
          error={errors.fullName}
        >
          <Input
            id="signup-name"
            type="text"
            name="name"
            autoComplete="name"
            placeholder="Jane Doe"
            value={fullName}
            onChange={(e) => {
              setFullName(e.target.value);
              if (errors.fullName) {
                setErrors((prev) => ({ ...prev, fullName: undefined }));
              }
            }}
            error={Boolean(errors.fullName)}
            disabled={isLoading}
            required
            aria-required="true"
            aria-invalid={Boolean(errors.fullName)}
          />
        </AuthFormField>

        {/* Email */}
        <AuthFormField
          id="signup-email"
          label="Work or personal email"
          required
          error={errors.email}
        >
          <Input
            id="signup-email"
            type="email"
            name="email"
            autoComplete="email"
            placeholder="jane@company.com"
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

        {/* Password & Confirm Password side by side */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          <AuthFormField
            id="signup-password"
            label="Password"
            required
            error={errors.password}
          >
            <PasswordInput
              id="signup-password"
              name="new_password"
              autoComplete="new-password"
              placeholder="Min 8 chars"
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

          <AuthFormField
            id="signup-confirm-password"
            label="Confirm password"
            required
            error={errors.confirmPassword}
          >
            <PasswordInput
              id="signup-confirm-password"
              name="confirm_password"
              autoComplete="new-password"
              placeholder="Re-enter password"
              value={confirmPassword}
              onChange={(e) => {
                setConfirmPassword(e.target.value);
                if (errors.confirmPassword) {
                  setErrors((prev) => ({ ...prev, confirmPassword: undefined }));
                }
              }}
              error={Boolean(errors.confirmPassword)}
              disabled={isLoading}
              required
              aria-required="true"
              aria-invalid={Boolean(errors.confirmPassword)}
            />
          </AuthFormField>
        </div>

        {/* Compact Password Strength Indicator */}
        <PasswordStrength password={password} />

        {/* Terms Agreement Checkbox */}
        <div className="pt-0.5">
          <Checkbox
            id="signup-terms"
            name="terms"
            checked={agreedToTerms}
            onCheckedChange={(checked) => {
              setAgreedToTerms(checked);
              if (errors.terms) {
                setErrors((prev) => ({ ...prev, terms: undefined }));
              }
            }}
            disabled={isLoading}
            label={
              <span className="text-xs">
                I agree to the{" "}
                <Link
                  href="/terms"
                  target="_blank"
                  className="text-[#4F46E5] hover:underline font-medium"
                >
                  Terms
                </Link>{" "}
                and{" "}
                <Link
                  href="/privacy"
                  target="_blank"
                  className="text-[#4F46E5] hover:underline font-medium"
                >
                  Privacy Policy
                </Link>
                .
              </span>
            }
          />
          {errors.terms && (
            <p className="text-[11px] text-[#DC2626] font-medium pt-1 flex items-center gap-1">
              <AlertCircle className="h-3 w-3" aria-hidden="true" />
              <span>{errors.terms}</span>
            </p>
          )}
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
                <span>Creating Account...</span>
              </>
            ) : (
              <>
                <span>Create Account</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </>
            )}
          </Button>
        </div>
      </form>

      {/* Switch to Sign In */}
      <div className="pt-2 text-center text-xs text-[#667085] dark:text-[#9CA3AF]">
        <span>Already have an account? </span>
        <Link
          href="/sign-in"
          className="text-[#4F46E5] hover:text-[#4338CA] font-semibold hover:underline transition-colors"
        >
          Sign in
        </Link>
      </div>
    </div>
  );
}
