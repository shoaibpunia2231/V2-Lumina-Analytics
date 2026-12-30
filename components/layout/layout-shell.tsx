"use client";

import * as React from "react";
import { usePathname } from "next/navigation";
import { SiteHeader } from "@/components/layout/site-header";
import { SiteFooter } from "@/components/layout/site-footer";

const BARE_ROUTES = ["/sign-in", "/sign-up", "/forgot-password", "/reset-password", "/dashboard"];

export function LayoutShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isBareRoute = BARE_ROUTES.some((route) => pathname?.startsWith(route));

  if (isBareRoute) {
    return (
      <main id="main-content" className="flex-1 w-full min-h-screen">
        {children}
      </main>
    );
  }

  return (
    <>
      <SiteHeader />
      <main id="main-content" className="flex-1">
        {children}
      </main>
      <SiteFooter />
    </>
  );
}
