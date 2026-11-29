import * as React from "react";
import Link from "next/link";
import { cn } from "@/lib/utils";

interface BrandLogoProps {
  className?: string;
  showText?: boolean;
  size?: "sm" | "md" | "lg";
  href?: string;
}

export function BrandLogo({
  className,
  showText = true,
  size = "md",
  href = "/",
}: BrandLogoProps) {
  const sizeMap = {
    sm: {
      wrapper: "w-8 h-8 min-w-[32px] min-h-[32px]",
      svg: 18,
      text: "text-[15px]",
      sub: "text-[10px]",
    },
    md: {
      wrapper: "w-9 h-9 min-w-[36px] min-h-[36px]",
      svg: 20,
      text: "text-base",
      sub: "text-[11px]",
    },
    lg: {
      wrapper: "w-11 h-11 min-w-[44px] min-h-[44px]",
      svg: 24,
      text: "text-lg",
      sub: "text-xs",
    },
  };

  const currentSize = sizeMap[size];

  return (
    <Link
      href={href}
      className={cn(
        "group inline-flex items-center gap-2.5 transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5] rounded-lg p-0.5 shrink-0",
        className
      )}
      aria-label="Lumina Analytics Home"
    >
      <div
        className={cn(
          "flex shrink-0 items-center justify-center rounded-lg bg-[#4F46E5] text-white shadow-xs",
          currentSize.wrapper
        )}
      >
        <svg
          width={currentSize.svg}
          height={currentSize.svg}
          viewBox="0 0 24 24"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          className="shrink-0"
          aria-hidden="true"
        >
          <path
            d="M12 2.5L20.2 7.25V16.75L12 21.5L3.8 16.75V7.25L12 2.5Z"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M12 7L16.33 9.5V14.5L12 17L7.67 14.5V9.5L12 7Z"
            fill="#0EA5A4"
          />
          <circle cx="12" cy="12" r="2" fill="white" />
        </svg>
      </div>

      {showText && (
        <div className="flex flex-col text-left">
          <span
            className={cn(
              "font-semibold tracking-tight text-[#111827] dark:text-[#F9FAFB] flex items-center gap-1 leading-tight",
              currentSize.text
            )}
          >
            <span>Lumina</span>
            <span className="text-[#4F46E5] dark:text-[#818CF8]">Analytics</span>
          </span>
          <span
            className={cn(
              "uppercase tracking-wider text-[#667085] dark:text-[#9CA3AF] font-medium leading-none mt-0.5",
              currentSize.sub
            )}
          >
            Data Intelligence
          </span>
        </div>
      )}
    </Link>
  );
}
