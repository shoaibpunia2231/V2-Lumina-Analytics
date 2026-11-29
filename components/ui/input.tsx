import * as React from "react";
import { cn } from "@/lib/utils";

export interface InputProps
  extends React.InputHTMLAttributes<HTMLInputElement> {
  error?: boolean;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ className, type = "text", error, disabled, ...props }, ref) => {
    return (
      <input
        ref={ref}
        type={type}
        disabled={disabled}
        className={cn(
          "flex h-9 w-full rounded-lg border bg-white px-3 py-1.5 text-sm text-[#111827] placeholder:text-[#98A2B3] transition-colors duration-150 dark:bg-[#111827] dark:text-[#F9FAFB] dark:placeholder:text-[#6B7280]",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5]/20 focus-visible:border-[#4F46E5]",
          "disabled:cursor-not-allowed disabled:opacity-50",
          error
            ? "border-[#DC2626] focus-visible:ring-[#DC2626]/20 focus-visible:border-[#DC2626]"
            : "border-[#E7EAF0] hover:border-[#D0D5DD] dark:border-[#374151] dark:hover:border-[#4B5563]",
          className
        )}
        {...props}
      />
    );
  }
);
Input.displayName = "Input";
