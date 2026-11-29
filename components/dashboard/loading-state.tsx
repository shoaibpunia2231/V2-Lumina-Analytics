"use client";

import * as React from "react";
import { Loader2 } from "lucide-react";

interface LoadingStateProps {
  message?: string;
  rows?: number;
}

export function LoadingState({
  message = "Loading workspace data...",
  rows = 4,
}: LoadingStateProps) {
  return (
    <div className="space-y-4 rounded-xl border border-[#E7EAF0] bg-white p-6 dark:border-[#1F2937] dark:bg-[#111827]">
      <div className="flex items-center gap-2.5">
        <Loader2 className="h-4 w-4 animate-spin text-[#4F46E5]" />
        <span className="text-sm font-medium text-[#667085] dark:text-[#9CA3AF]">{message}</span>
      </div>

      <div className="space-y-2.5 pt-1">
        {Array.from({ length: rows }).map((_, i) => (
          <div
            key={i}
            className="h-9 w-full rounded-lg bg-[#F1F4F9] animate-pulse dark:bg-[#1A2234]"
          />
        ))}
      </div>
    </div>
  );
}
