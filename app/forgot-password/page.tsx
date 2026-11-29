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
      brandSubtext="Password reset tokens are cryptographically signed, single-use, and expire automatically after 15 minutes to safeguard enterprise lakehouse data."
    >
      <ForgotPasswordForm />
    </AuthLayout>
  );
}
