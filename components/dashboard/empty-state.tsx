import * as React from "react";
import Link from "next/link";

interface EmptyStateProps {
  icon: React.ReactNode;
  title: string;
  description: string;
  actionLabel?: string;
  actionHref?: string;
  onAction?: () => void;
}

export function EmptyState({
  icon,
  title,
  description,
  actionLabel,
  actionHref,
  onAction,
}: EmptyStateProps) {
  return (
    <div className="rounded-xl border border-dashed border-[#D0D5DD] bg-white p-12 text-center dark:border-[#374151] dark:bg-[#111827]">
      <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-[#F1F4F9] text-[#667085] dark:bg-[#1A2234] dark:text-[#9CA3AF]">
        {icon}
      </div>
      <h3 className="text-base font-semibold text-[#111827] dark:text-[#F9FAFB]">{title}</h3>
      <p className="mt-1 text-sm text-[#667085] dark:text-[#9CA3AF] max-w-md mx-auto leading-relaxed">
        {description}
      </p>
      {actionLabel && (actionHref || onAction) && (
        <div className="mt-5">
          {actionHref ? (
            <Link
              href={actionHref}
              className="inline-flex items-center gap-2 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-4 py-2 text-sm font-medium text-white transition-colors shadow-xs"
            >
              {actionLabel}
            </Link>
          ) : (
            <button
              type="button"
              onClick={onAction}
              className="inline-flex items-center gap-2 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-4 py-2 text-sm font-medium text-white transition-colors shadow-xs"
            >
              {actionLabel}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
