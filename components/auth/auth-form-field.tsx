import * as React from "react";
import { Label } from "@/components/ui/label";
import { AlertCircle } from "lucide-react";
import { cn } from "@/lib/utils";

interface AuthFormFieldProps {
  id: string;
  label: string;
  required?: boolean;
  error?: string | null;
  helperText?: string;
  children: React.ReactNode;
  className?: string;
}

export function AuthFormField({
  id,
  label,
  required,
  error,
  helperText,
  children,
  className,
}: AuthFormFieldProps) {
  const errorId = `${id}-error`;
  const helperId = `${id}-helper`;

  return (
    <div className={cn("space-y-1.5 text-left", className)}>
      <Label htmlFor={id} required={required}>
        {label}
      </Label>

      <div className="relative">{children}</div>

      {/* Accessible error announcement */}
      {error && (
        <div
          id={errorId}
          role="alert"
          aria-live="polite"
          className="flex items-center gap-1.5 text-xs text-[#DC2626] font-medium pt-0.5"
        >
          <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {/* Optional helper text */}
      {!error && helperText && (
        <p id={helperId} className="text-[11px] text-slate-500 pt-0.5">
          {helperText}
        </p>
      )}
    </div>
  );
}
