export interface PricingPlan {
  id: "starter" | "professional" | "enterprise";
  name: string;
  badge?: string;
  isPopular?: boolean;
  priceMonthly: number;
  billingFrequency: string;
  description: string;
  limits: {
    storage: string;
    maxFileSize: string;
    aiRequestsMonthly: number;
    etlJobsMonthly: number;
    teamMembers: number;
  };
  highlights: string[];
  ctaText: string;
  ctaHref: string;
  honestNote: string;
}

export const pricingPlans: PricingPlan[] = [
  {
    id: "starter",
    name: "Starter",
    badge: "Free Tier",
    isPopular: false,
    priceMonthly: 0,
    billingFrequency: "Forever free",
    description: "Ideal for individual data practitioners exploring local analytics and automated profiling.",
    limits: {
      storage: "100 MB",
      maxFileSize: "50 MB",
      aiRequestsMonthly: 150,
      etlJobsMonthly: 50,
      teamMembers: 1,
    },
    highlights: [
      "100 MB isolated workspace storage",
      "50 MB max single file upload",
      "50 ETL pipeline jobs / month",
      "150 AI requests / month",
      "Single user workspace",
      "Full local offline analytics engine",
    ],
    ctaText: "Get Started Free",
    ctaHref: "/sign-up?plan=starter",
    honestNote: "No credit card required. Free account provisioning.",
  },
  {
    id: "professional",
    name: "Professional",
    badge: "Most Popular",
    isPopular: true,
    priceMonthly: 49,
    billingFrequency: "Billed monthly",
    description: "For analysts and small teams needing higher processing quotas and team collaboration.",
    limits: {
      storage: "5 GB",
      maxFileSize: "500 MB",
      aiRequestsMonthly: 2000,
      etlJobsMonthly: 500,
      teamMembers: 5,
    },
    highlights: [
      "5 GB workspace storage",
      "500 MB max single file upload",
      "500 ETL pipeline jobs / month",
      "2,000 AI requests / month",
      "Up to 5 collaborative team members",
      "Advanced ML & forecasting modules",
      "Export executive Word/Excel/PPT reports",
    ],
    ctaText: "Select Professional",
    ctaHref: "/sign-up?plan=professional",
    honestNote: "Checkout integration point ready; activate during onboarding.",
  },
  {
    id: "enterprise",
    name: "Business / Enterprise",
    badge: "Scale & Teams",
    isPopular: false,
    priceMonthly: 199,
    billingFrequency: "Billed monthly",
    description: "For organizations demanding large-scale lakehouse processing and centralized governance.",
    limits: {
      storage: "50 GB",
      maxFileSize: "2 GB",
      aiRequestsMonthly: 10000,
      etlJobsMonthly: 5000,
      teamMembers: 50,
    },
    highlights: [
      "50 GB storage with S3/MinIO adapter",
      "2 GB max single file upload",
      "5,000 ETL pipeline jobs / month",
      "10,000 AI requests / month",
      "Up to 50 members with RBAC roles",
      "PySpark distributed execution support",
      "Audit logging & enterprise tenant isolation",
    ],
    ctaText: "Select Enterprise",
    ctaHref: "/sign-up?plan=enterprise",
    honestNote: "Custom enterprise quotes and invoice billing available.",
  },
];
