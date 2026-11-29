import * as React from "react";
import Link from "next/link";
import { BrandLogo } from "@/components/layout/brand-logo";
import { siteConfig } from "@/lib/constants/site-config";
import { Badge } from "@/components/ui/badge";

export function SiteFooter() {
  const currentYear = new Date().getFullYear();

  return (
    <footer className="border-t border-[#E7EAF0] bg-white text-[#667085] dark:border-[#1F2937] dark:bg-[#111827] dark:text-[#9CA3AF]">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8 lg:py-16">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8 lg:gap-12">
          <div className="md:col-span-2 space-y-4">
            <BrandLogo size="md" />
            <p className="text-sm text-[#667085] dark:text-[#9CA3AF] leading-relaxed max-w-md">
              {siteConfig.description}
            </p>
            <div className="flex flex-wrap gap-2 pt-2">
              <Badge variant="indigo">Next.js App Router</Badge>
              <Badge variant="teal">FastAPI &amp; PySpark</Badge>
              <Badge variant="default">Medallion Lakehouse</Badge>
              <Badge variant="success">Offline Analytics Core</Badge>
            </div>
          </div>

          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-[#111827] dark:text-white mb-4">
              Platform
            </h4>
            <ul className="space-y-2.5 text-sm" role="list">
              <li>
                <a href="#features" className="hover:text-[#4F46E5] transition-colors">
                  Capabilities
                </a>
              </li>
              <li>
                <a href="#lakehouse" className="hover:text-[#4F46E5] transition-colors">
                  Medallion Architecture
                </a>
              </li>
              <li>
                <a href="#how-it-works" className="hover:text-[#4F46E5] transition-colors">
                  How It Works
                </a>
              </li>
              <li>
                <a href="#pricing" className="hover:text-[#4F46E5] transition-colors">
                  Pricing
                </a>
              </li>
            </ul>
          </div>

          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-[#111827] dark:text-white mb-4">
              Access
            </h4>
            <ul className="space-y-2.5 text-sm" role="list">
              <li>
                <Link href="/sign-in" className="hover:text-[#4F46E5] transition-colors">
                  Sign In
                </Link>
              </li>
              <li>
                <Link href="/sign-up" className="hover:text-[#4F46E5] transition-colors">
                  Create Account
                </Link>
              </li>
              <li>
                <Link href="/terms" className="hover:text-[#4F46E5] transition-colors">
                  Terms of Service
                </Link>
              </li>
              <li>
                <Link href="/privacy" className="hover:text-[#4F46E5] transition-colors">
                  Privacy Policy
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-10 pt-6 border-t border-[#E7EAF0] dark:border-[#1F2937] flex flex-col sm:flex-row items-center justify-between gap-4 text-xs">
          <p>© {currentYear} Lumina Analytics. All rights reserved.</p>
          <p>Enterprise Data Intelligence &amp; Medallion Lakehouse</p>
        </div>
      </div>
    </footer>
  );
}
