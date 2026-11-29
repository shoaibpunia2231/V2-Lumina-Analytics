import * as React from "react";
import Link from "next/link";
import { ChevronRight } from "lucide-react";

interface BreadcrumbItem {
  label: string;
  href?: string;
}

interface PageHeaderProps {
  title: string;
  description?: string;
  breadcrumbs?: BreadcrumbItem[];
  actions?: React.ReactNode;
  badge?: React.ReactNode;
}

export function PageHeader({
  title,
  description,
  breadcrumbs,
  actions,
  badge,
}: PageHeaderProps) {
  return (
    <div className="mb-6 space-y-1.5">
      {breadcrumbs && breadcrumbs.length > 0 && (
        <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs text-[#667085] dark:text-[#9CA3AF]">
          <Link
            href="/dashboard"
            className="hover:text-[#111827] dark:hover:text-white transition-colors"
          >
            Workspace
          </Link>
          {breadcrumbs.map((crumb) => (
            <React.Fragment key={crumb.label}>
              <ChevronRight className="h-3.5 w-3.5 text-[#98A2B3]" aria-hidden="true" />
              {crumb.href ? (
                <Link
                  href={crumb.href}
                  className="hover:text-[#111827] dark:hover:text-white transition-colors"
                >
                  {crumb.label}
                </Link>
              ) : (
                <span className="text-[#111827] dark:text-[#F9FAFB] font-medium" aria-current="page">
                  {crumb.label}
                </span>
              )}
            </React.Fragment>
          ))}
        </nav>
      )}

      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="min-w-0">
          <div className="flex items-center gap-2.5 flex-wrap">
            <h1 className="text-[28px] leading-[1.2] font-semibold tracking-tight text-[#111827] dark:text-[#F9FAFB]">
              {title}
            </h1>
            {badge}
          </div>
          {description && (
            <p className="mt-1 text-sm text-[#667085] dark:text-[#9CA3AF] max-w-3xl leading-relaxed">
              {description}
            </p>
          )}
        </div>
        {actions && <div className="flex items-center gap-2.5 shrink-0 flex-wrap">{actions}</div>}
      </div>
    </div>
  );
}
