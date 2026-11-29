"use client";

import * as React from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";

interface AccordionItemData {
  id: string;
  question: string;
  answer: string;
  badge?: string;
}

interface AccordionProps {
  items: AccordionItemData[];
  defaultOpenId?: string;
  className?: string;
}

export function Accordion({ items, defaultOpenId, className }: AccordionProps) {
  const [openId, setOpenId] = React.useState<string | null>(
    defaultOpenId || items[0]?.id || null
  );

  const toggle = (id: string) => {
    setOpenId((prev) => (prev === id ? null : id));
  };

  return (
    <div className={cn("space-y-3", className)} role="region" aria-label="Frequently Asked Questions">
      {items.map((item) => {
        const isOpen = openId === item.id;
        const buttonId = `accordion-button-${item.id}`;
        const panelId = `accordion-panel-${item.id}`;

        return (
          <div
            key={item.id}
            className={cn(
              "rounded-xl border transition-all duration-150 overflow-hidden bg-white dark:bg-[#111827]",
              isOpen
                ? "border-[#4F46E5]/40 shadow-[0_2px_8px_rgba(79,70,229,0.06)]"
                : "border-[#E7EAF0] hover:border-[#D0D5DD] dark:border-[#1F2937]"
            )}
          >
            <button
              id={buttonId}
              type="button"
              aria-expanded={isOpen}
              aria-controls={panelId}
              onClick={() => toggle(item.id)}
              className="w-full flex items-center justify-between gap-4 p-5 text-left text-sm font-medium text-[#111827] hover:text-[#4F46E5] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5] dark:text-white min-h-[52px]"
            >
              <div className="flex items-center gap-3">
                {item.badge && (
                  <span className="text-[11px] font-mono tracking-wider uppercase px-2 py-0.5 rounded bg-[#F1F4F9] text-[#4F46E5] border border-[#E7EAF0] hidden sm:inline-block dark:bg-[#1A2234] dark:border-[#374151]">
                    {item.badge}
                  </span>
                )}
                <span className="font-semibold text-[#111827] dark:text-white">{item.question}</span>
              </div>
              <ChevronDown
                className={cn(
                  "h-4 w-4 shrink-0 text-[#667085] transition-transform duration-150",
                  isOpen && "rotate-180 text-[#4F46E5]"
                )}
                aria-hidden="true"
              />
            </button>

            <div
              id={panelId}
              role="region"
              aria-labelledby={buttonId}
              hidden={!isOpen}
              className={cn("px-5 pb-5 text-sm text-[#667085] dark:text-[#9CA3AF] leading-relaxed", !isOpen && "hidden")}
            >
              <div className="pt-3 border-t border-[#E7EAF0] dark:border-[#1F2937]">
                {item.answer}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
