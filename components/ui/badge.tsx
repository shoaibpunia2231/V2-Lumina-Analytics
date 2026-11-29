import * as React from "react";
import { cn } from "@/lib/utils";

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: "default" | "indigo" | "teal" | "success" | "warning" | "danger" | "outline" | "cyan" | "emerald" | "amber" | "violet";
}

export function Badge({
  className,
  variant = "default",
  ...props
}: BadgeProps) {
  const baseStyles =
    "inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium tracking-tight transition-colors";

  const variantStyles: Record<NonNullable<BadgeProps["variant"]>, string> = {
    default: "bg-[#F1F4F9] text-[#475467] border border-[#E7EAF0] dark:bg-[#1A2234] dark:text-[#D1D5DB] dark:border-[#374151]",
    indigo: "bg-[#4F46E5]/10 text-[#4F46E5] border border-[#4F46E5]/20",
    teal: "bg-[#0EA5A4]/10 text-[#0EA5A4] border border-[#0EA5A4]/20",
    success: "bg-[#16A34A]/10 text-[#16A34A] border border-[#16A34A]/20",
    warning: "bg-[#D97706]/10 text-[#D97706] border border-[#D97706]/20",
    danger: "bg-[#DC2626]/10 text-[#DC2626] border border-[#DC2626]/20",
    outline: "text-[#667085] border border-[#E7EAF0] dark:text-[#9CA3AF] dark:border-[#374151]",
    // Backward-compatible aliases mapped to Lumina palette
    cyan: "bg-[#0EA5A4]/10 text-[#0EA5A4] border border-[#0EA5A4]/20",
    emerald: "bg-[#16A34A]/10 text-[#16A34A] border border-[#16A34A]/20",
    amber: "bg-[#D97706]/10 text-[#D97706] border border-[#D97706]/20",
    violet: "bg-[#4F46E5]/10 text-[#4F46E5] border border-[#4F46E5]/20",
  };

  return (
    <span
      className={cn(baseStyles, variantStyles[variant], className)}
      {...props}
    />
  );
}
