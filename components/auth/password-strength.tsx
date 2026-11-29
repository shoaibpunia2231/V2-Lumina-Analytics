import * as React from "react";
import { calculatePasswordStrength } from "@/lib/auth/auth-schemas";
import { cn } from "@/lib/utils";

interface PasswordStrengthProps {
  password?: string;
  className?: string;
}

export function PasswordStrength({ password = "", className }: PasswordStrengthProps) {
  if (!password) return null;

  const { score, label, checks } = calculatePasswordStrength(password);

  const colors = [
    "bg-[#E7EAF0]",
    "bg-[#DC2626]",
    "bg-[#D97706]",
    "bg-[#0EA5A4]",
    "bg-[#16A34A]",
  ];

  return (
    <div className={cn("space-y-1 pt-0.5", className)}>
      <div className="flex items-center gap-1.5">
        {[1, 2, 3, 4].map((step) => (
          <div
            key={step}
            className={cn(
              "h-1 flex-1 rounded-full transition-all duration-200",
              score >= step ? colors[score] : "bg-[#E7EAF0] dark:bg-[#1F2937]"
            )}
          />
        ))}
        <span className="text-[10px] font-mono text-[#667085] pl-1 shrink-0 font-medium">
          {label}
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[10px] font-mono">
        <span className={checks.length ? "text-[#16A34A]" : "text-[#98A2B3]"}>
          {checks.length ? "✓" : "○"} 8+ chars
        </span>
        <span className={checks.hasMixedCase ? "text-[#16A34A]" : "text-[#98A2B3]"}>
          {checks.hasMixedCase ? "✓" : "○"} Aa
        </span>
        <span className={checks.hasNumber ? "text-[#16A34A]" : "text-[#98A2B3]"}>
          {checks.hasNumber ? "✓" : "○"} 0-9
        </span>
        <span className={checks.hasSpecial ? "text-[#16A34A]" : "text-[#98A2B3]"}>
          {checks.hasSpecial ? "✓" : "○"} #$&amp;
        </span>
      </div>
    </div>
  );
}
