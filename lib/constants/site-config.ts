export interface NavItem {
  title: string;
  href: string;
  isExternal?: boolean;
}

export interface SiteConfig {
  name: string;
  shortName: string;
  description: string;
  tagline: string;
  url: string;
  mainNav: NavItem[];
  links: {
    signIn: string;
    getStarted: string;
    documentation: string;
    status: string;
  };
}

export const siteConfig: SiteConfig = {
  name: "Lumina Analytics",
  shortName: "Lumina",
  description:
    "An AI-powered, cloud-native, offline-capable Big Data Intelligence and Medallion Lakehouse Platform.",
  tagline: "Turn Complex Data Into Clear Decisions.",
  url: "https://lumina-analytics.local",
  mainNav: [
    { title: "Features", href: "#features" },
    { title: "Lakehouse", href: "#lakehouse" },
    { title: "How It Works", href: "#how-it-works" },
    { title: "AI Trust", href: "#ai-trust" },
    { title: "Pricing", href: "#pricing" },
    { title: "FAQ", href: "#faq" },
  ],
  links: {
    signIn: "/sign-in",
    getStarted: "/sign-up",
    documentation: "#how-it-works",
    status: "#platform",
  },
};
