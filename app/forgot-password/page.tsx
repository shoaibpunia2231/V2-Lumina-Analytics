import type { Metadata } from "next";
import { AuthLayout } from "@/components/auth/auth-layout";
import { ForgotPasswordForm } from "@/components/auth/forgot-password-form";

export const metadata: Metadata = {
  title: "Reset Password | Lumina Analytics",
  description:
    "Reset your password and recover access to your Lumina Analytics tenant workspace.",
};

export default function ForgotPasswordPage() {
  return (
    <AuthLayout
      brandHeadline="Secure Access Recovery for Enterprise Workspaces."
      brandSubtext="Password reset links are random, work once, and expire automatically."
    >
      <ForgotPasswordForm />
    </AuthLayout>
  );
}
