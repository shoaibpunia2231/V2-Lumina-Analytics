"use client";

import * as React from "react";
import Link from "next/link";
import { AlertTriangle, RotateCcw, LayoutDashboard } from "lucide-react";

export default function DashboardError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  React.useEffect(() => {
    console.error("Dashboard route error boundary:", error?.digest || "unknown");
  }, [error]);

  return (
    <div className="min-h-[60vh] flex items-center justify-center p-6">
      <div className="max-w-md w-full rounded-xl border border-[#E7EAF0] bg-white p-6 text-center space-y-4 shadow-xs dark:border-[#1F2937] dark:bg-[#111827]">
        <div className="mx-auto h-11 w-11 rounded-full bg-[#D97706]/10 flex items-center justify-center">
          <AlertTriangle className="h-5 w-5 text-[#D97706]" />
        </div>
        <h2 className="text-base font-semibold text-[#111827] dark:text-white">
          Unable to load dashboard module
        </h2>
        <p className="text-xs text-[#667085] dark:text-[#9CA3AF] leading-relaxed">
          We ran into an unexpected error loading this workspace section. Please retry or return to the dashboard overview.
        </p>
        {error?.digest && (
          <p className="text-[11px] font-mono text-[#667085]">Error Digest: {error.digest}</p>
        )}
        <div className="flex items-center justify-center gap-3 pt-1">
          <button
            type="button"
            onClick={() => reset()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] text-white px-3.5 py-2 text-xs font-medium transition-colors"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Retry View
          </button>
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7EAF0] hover:bg-[#F7F8FC] text-[#111827] px-3.5 py-2 text-xs font-medium transition-colors dark:border-[#374151] dark:text-white"
          >
            <LayoutDashboard className="h-3.5 w-3.5" />
            Overview
          </Link>
        </div>
      </div>
    </div>
  );
}
