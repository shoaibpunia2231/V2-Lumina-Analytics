"use client";

import * as React from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";

interface ErrorStateProps {
  title?: string;
  message?: string;
  onRetry?: () => void;
  details?: string;
}

export function ErrorState({
  title = "Unable to load data",
  message = "An error occurred while communicating with the backend service.",
  onRetry,
  details,
}: ErrorStateProps) {
  return (
    <div className="rounded-xl border border-[#DC2626]/25 bg-[#DC2626]/5 p-5 space-y-4">
      <div className="flex items-start gap-3">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#DC2626]/10 text-[#DC2626]">
          <AlertTriangle className="h-5 w-5" />
        </div>
        <div className="flex-1 space-y-1">
          <h4 className="text-sm font-semibold text-[#111827] dark:text-white">{title}</h4>
          <p className="text-sm text-[#667085] dark:text-[#9CA3AF] leading-relaxed">{message}</p>
          {details && (
            <p className="mt-2 font-mono text-xs text-[#667085] bg-white dark:bg-[#111827] p-2.5 rounded-lg border border-[#E7EAF0] dark:border-[#374151]">
              {details}
            </p>
          )}
        </div>
      </div>

      {onRetry && (
        <div className="flex justify-end pt-3 border-t border-[#DC2626]/15">
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#DC2626] hover:bg-[#B91C1C] px-3.5 py-1.5 text-xs font-medium text-white transition-colors"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </button>
        </div>
      )}
    </div>
  );
}
