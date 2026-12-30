import * as React from "react";
import { Check } from "lucide-react";
import { cn } from "@/lib/utils";

export interface CheckboxProps
  extends Omit<React.InputHTMLAttributes<HTMLInputElement>, "type"> {
  checked?: boolean;
  onCheckedChange?: (checked: boolean) => void;
  label?: React.ReactNode;
}

export const Checkbox = React.forwardRef<HTMLInputElement, CheckboxProps>(
  ({ className, checked, onCheckedChange, onChange, label, id, disabled, ...props }, ref) => {
    const generatedId = React.useId();
    const inputId = id || generatedId;

    return (
      <div className="flex items-center gap-2.5">
        <div className="relative flex items-center justify-center">
          <input
            ref={ref}
            type="checkbox"
            id={inputId}
            checked={checked}
            disabled={disabled}
            onChange={(e) => {
              if (onChange) onChange(e);
              if (onCheckedChange) onCheckedChange(e.target.checked);
            }}
            className={cn(
              "peer h-4 w-4 shrink-0 appearance-none rounded border border-[#D0D5DD] bg-white transition-all dark:border-[#4B5563] dark:bg-[#111827]",
              "checked:border-[#4F46E5] checked:bg-[#4F46E5]",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5] focus-visible:ring-offset-2",
              "disabled:cursor-not-allowed disabled:opacity-50",
              className
            )}
            {...props}
          />
          <Check
            className="pointer-events-none absolute h-3 w-3 text-white stroke-[3] opacity-0 transition-opacity peer-checked:opacity-100"
            aria-hidden="true"
          />
        </div>
        {label && (
          <label
            htmlFor={inputId}
            className={cn(
              "text-xs text-[#344054] dark:text-[#D1D5DB] leading-normal select-none cursor-pointer",
              disabled && "cursor-not-allowed opacity-50"
            )}
          >
            {label}
          </label>
        )}
      </div>
    );
  }
);
Checkbox.displayName = "Checkbox";
