"use client";

import * as React from "react";
import { createPortal } from "react-dom";
import Link from "next/link";
import { Menu, X, ArrowRight } from "lucide-react";
import { siteConfig } from "@/lib/constants/site-config";
import { Button } from "@/components/ui/button";

export function MobileNavigation() {
  const [isOpen, setIsOpen] = React.useState(false);
  const [mounted, setMounted] = React.useState(false);

  React.useEffect(() => {
    setMounted(true);
  }, []);

  React.useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isOpen) {
        setIsOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen]);

  React.useEffect(() => {
    if (isOpen) {
      document.body.style.overflow = "hidden";
    } else {
      document.body.style.overflow = "";
    }
    return () => {
      document.body.style.overflow = "";
    };
  }, [isOpen]);

  return (
    <div className="md:hidden">
      <Button
        variant="ghost"
        size="icon"
        onClick={() => setIsOpen(!isOpen)}
        aria-expanded={isOpen}
        aria-label={isOpen ? "Close main menu" : "Open main menu"}
        className="text-[#344054] hover:text-[#111827] dark:text-[#D1D5DB]"
      >
        {isOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
      </Button>

      {isOpen &&
        mounted &&
        createPortal(
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Mobile Navigation"
            className="fixed inset-x-0 top-[65px] bottom-0 z-[999] bg-white border-t border-[#E7EAF0] p-6 flex flex-col justify-between overflow-y-auto dark:bg-[#111827] dark:border-[#1F2937]"
          >
            <nav className="flex flex-col space-y-3 pt-2" aria-label="Mobile Navigation Links">
              {siteConfig.mainNav.map((item) => (
                <a
                  key={item.href}
                  href={item.href}
                  onClick={() => setIsOpen(false)}
                  className="flex items-center justify-between text-base font-medium text-[#111827] hover:text-[#4F46E5] py-3 border-b border-[#E7EAF0] transition-colors dark:text-white dark:border-[#1F2937]"
                >
                  <span>{item.title}</span>
                  <ArrowRight className="h-4 w-4 text-[#4F46E5]" />
                </a>
              ))}
            </nav>

            <div className="pt-6 pb-8 space-y-3 border-t border-[#E7EAF0] dark:border-[#1F2937]">
              <Link
                href={siteConfig.links.signIn}
                onClick={() => setIsOpen(false)}
                className="block w-full"
              >
                <Button variant="outline" className="w-full">
                  Sign In
                </Button>
              </Link>
              <Link
                href={siteConfig.links.getStarted}
                onClick={() => setIsOpen(false)}
                className="block w-full"
              >
                <Button variant="primary" className="w-full">
                  Get Started
                </Button>
              </Link>
            </div>
          </div>,
          document.body
        )}
    </div>
  );
}
