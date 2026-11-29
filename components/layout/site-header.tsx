import * as React from "react";
import Link from "next/link";
import { siteConfig } from "@/lib/constants/site-config";
import { BrandLogo } from "@/components/layout/brand-logo";
import { MobileNavigation } from "@/components/layout/mobile-navigation";
import { Button } from "@/components/ui/button";

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-40 w-full border-b border-[#E7EAF0] bg-white/90 backdrop-blur-md transition-all dark:border-[#1F2937] dark:bg-[#111827]/90">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <div className="flex items-center">
          <BrandLogo size="md" />
        </div>

        <nav
          className="hidden md:flex items-center gap-1 lg:gap-2 text-sm font-medium"
          aria-label="Primary Navigation"
        >
          {siteConfig.mainNav.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="rounded-md px-3 py-2 text-[#667085] transition-colors hover:bg-[#F1F4F9] hover:text-[#111827] dark:text-[#9CA3AF] dark:hover:bg-[#1A2234] dark:hover:text-white"
            >
              {item.title}
            </a>
          ))}
        </nav>

        <div className="hidden md:flex items-center gap-2.5">
          <Link href={siteConfig.links.signIn}>
            <Button variant="ghost" size="sm">
              Sign In
            </Button>
          </Link>
          <Link href={siteConfig.links.getStarted}>
            <Button variant="primary" size="sm">
              Get Started
            </Button>
          </Link>
        </div>

        <MobileNavigation />
      </div>
    </header>
  );
}
