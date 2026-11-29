import * as React from "react";
import Link from "next/link";
import { BrandLogo } from "@/components/layout/brand-logo";
import { AuthBrandPanel } from "./auth-brand-panel";

interface AuthLayoutProps {
  children: React.ReactNode;
  brandHeadline?: string;
  brandSubtext?: string;
}

export function AuthLayout({
  children,
  brandHeadline,
  brandSubtext,
}: AuthLayoutProps) {
  return (
    <div className="h-screen max-h-screen w-full flex flex-col justify-center bg-[#F7F8FC] text-[#111827] dark:bg-[#0B0F19] dark:text-[#F9FAFB] overflow-y-auto lg:overflow-hidden">
      <div className="w-full flex-1 grid grid-cols-1 lg:grid-cols-2 h-full max-h-screen lg:overflow-hidden">
        <AuthBrandPanel headline={brandHeadline} subtext={brandSubtext} />

        <div className="relative flex flex-col justify-between p-4 sm:p-6 lg:p-8 h-full max-h-screen overflow-y-auto bg-white dark:bg-[#111827]">
          <div className="lg:hidden flex items-center justify-between mb-4 pb-3 border-b border-[#E7EAF0] dark:border-[#1F2937] shrink-0">
            <BrandLogo size="sm" />
            <Link
              href="/"
              className="text-xs text-[#667085] hover:text-[#4F46E5] transition-colors font-medium"
            >
              ← Back to Home
            </Link>
          </div>

          <div className="hidden lg:flex justify-end mb-2 shrink-0">
            <Link
              href="/"
              className="text-xs text-[#667085] hover:text-[#4F46E5] transition-colors font-medium"
            >
              ← Back to Platform
            </Link>
          </div>

          <div className="my-auto mx-auto w-full max-w-md">
            {children}
          </div>

          <div className="mt-4 pt-3 border-t border-[#E7EAF0] dark:border-[#1F2937] text-center text-[11px] text-[#667085] flex flex-wrap items-center justify-between gap-2 shrink-0">
            <span>© {new Date().getFullYear()} Lumina Analytics</span>
            <div className="flex gap-4">
              <Link href="/terms" className="hover:text-[#111827]">Terms</Link>
              <Link href="/privacy" className="hover:text-[#111827]">Privacy</Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
