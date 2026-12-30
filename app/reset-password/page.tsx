import type { Metadata } from "next";
import { AuthLayout } from "@/components/auth/auth-layout";
import { ResetPasswordForm } from "@/components/auth/reset-password-form";

export const metadata: Metadata = {
  title: "Choose a New Password | Lumina Analytics",
  description: "Set a new password for your Lumina Analytics account.",
  robots: { index: false },
};

export default function ResetPasswordPage() {
  return (
    <AuthLayout
      brandHeadline="Secure Access Recovery for Your Workspace."
      brandSubtext="Reset links work once and expire. Setting a new password signs you out on every device."
    >
      <ResetPasswordForm />
    </AuthLayout>
  );
}
