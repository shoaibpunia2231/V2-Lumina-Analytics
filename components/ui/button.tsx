import * as React from "react";
import { cn } from "@/lib/utils";

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "outline" | "ghost" | "danger" | "link";
  size?: "sm" | "md" | "lg" | "icon";
  asChild?: boolean;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "primary", size = "md", type = "button", disabled, ...props }, ref) => {
    const baseStyles =
      "inline-flex items-center justify-center font-medium transition-all duration-150 select-none rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5] focus-visible:ring-offset-2 focus-visible:ring-offset-white dark:focus-visible:ring-offset-[#111827] disabled:pointer-events-none disabled:opacity-50 active:scale-[0.99]";

    const variantStyles = {
      primary:
        "bg-[#4F46E5] hover:bg-[#4338CA] text-white shadow-xs",
      secondary:
        "bg-[#F1F4F9] hover:bg-[#E7EAF0] text-[#111827] border border-[#E7EAF0] dark:bg-[#1A2234] dark:hover:bg-[#1F2937] dark:text-[#F9FAFB] dark:border-[#374151]",
      outline:
        "bg-white hover:bg-[#F7F8FC] text-[#111827] border border-[#E7EAF0] hover:border-[#D0D5DD] dark:bg-[#111827] dark:hover:bg-[#1A2234] dark:text-[#F9FAFB] dark:border-[#374151]",
      ghost:
        "text-[#667085] hover:text-[#111827] hover:bg-[#F1F4F9] dark:text-[#9CA3AF] dark:hover:text-[#F9FAFB] dark:hover:bg-[#1A2234]",
      danger:
        "bg-[#DC2626] hover:bg-[#B91C1C] text-white shadow-xs",
      link:
        "text-[#4F46E5] underline-offset-4 hover:underline p-0 h-auto font-medium",
    };

    const sizeStyles = {
      sm: "h-8 px-3 text-xs gap-1.5",
      md: "h-9 px-4 text-sm gap-2",
      lg: "h-11 px-5 text-sm gap-2",
      icon: "h-9 w-9 p-0",
    };

    return (
      <button
        ref={ref}
        type={type}
        disabled={disabled}
        className={cn(baseStyles, variantStyles[variant], sizeStyles[size], className)}
        {...props}
      />
    );
  }
);
Button.displayName = "Button";
