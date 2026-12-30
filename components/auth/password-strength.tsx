import * as React from "react";
import { PASSWORD_MIN_LENGTH, calculatePasswordStrength } from "@/lib/auth/auth-schemas";
import { cn } from "@/lib/utils";

interface PasswordStrengthProps {
  password?: string;
  className?: string;
}

export function PasswordStrength({ password = "", className }: PasswordStrengthProps) {
  if (!password) return null;

  const { score, label } = calculatePasswordStrength(password);
  const longEnough = password.length >= PASSWORD_MIN_LENGTH;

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

      <p className={cn("text-[11px]", longEnough ? "text-[#667085] dark:text-[#9CA3AF]" : "text-[#B45309] dark:text-[#FBBF24]")}>
        {longEnough
          ? "Longer is stronger. Avoid passwords you use elsewhere."
          : `${password.length} of at least ${PASSWORD_MIN_LENGTH} characters`}
      </p>
    </div>
  );
}
