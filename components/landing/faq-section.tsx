import * as React from "react";
import { faqItems } from "@/lib/constants/faq";
import { Accordion } from "@/components/ui/accordion";
import { Badge } from "@/components/ui/badge";

export function FaqSection() {
  return (
    <section
      id="faq"
      className="py-20 md:py-24 border-t border-[#E7EAF0] bg-[#F7F8FC] scroll-mt-20 dark:border-[#1F2937] dark:bg-[#0B0F19]"
    >
      <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        <div className="text-center mb-12">
          <Badge variant="indigo" className="mb-3">
            Common Questions
          </Badge>
          <h2 className="text-3xl font-semibold tracking-tight text-[#111827] dark:text-white sm:text-4xl">
            Frequently Asked Questions
          </h2>
          <p className="mt-3 text-base text-[#667085] dark:text-[#9CA3AF]">
            Clear architectural details regarding Lumina Analytics, local processing, and data governance.
          </p>
        </div>

        <Accordion items={faqItems} defaultOpenId="faq-what-is-lumina" />
      </div>
    </section>
  );
}
