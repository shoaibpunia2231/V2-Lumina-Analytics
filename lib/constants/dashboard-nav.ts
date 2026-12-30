/**
 * Dashboard Navigation Configuration
 * Single source of truth for sidebar navigation rail and Command Center.
 */

export interface NavItem {
  label: string;
  href: string;
  icon: string;
  badge?: string;
  description?: string;
}

export interface NavGroup {
  label: string;
  items: NavItem[];
}

export const DASHBOARD_NAV: NavGroup[] = [
  {
    label: "Workspace",
    items: [
      {
        label: "Overview",
        href: "/dashboard",
        icon: "LayoutDashboard",
        description: "Workspace intelligence, data health, and activity",
      },
      {
        label: "Datasets",
        href: "/dashboard/datasets",
        icon: "Database",
        description: "Upload, inspect schema, preview, and analyze datasets",
      },
      {
        label: "Data Quality",
        href: "/dashboard/data-quality",
        icon: "ShieldCheck",
        description: "Completeness, uniqueness, validity, and issue profiling",
      },
      {
        label: "ETL",
        href: "/dashboard/etl",
        icon: "GitBranch",
        description: "Bronze → Silver → Gold Medallion transformations",
      },
    ],
  },
  {
    label: "Analytics",
    items: [
      {
        label: "EDA",
        href: "/dashboard/exploration",
        icon: "Search",
        description: "Interactive exploratory analysis and distributions",
      },
      {
        label: "Statistics",
        href: "/dashboard/statistics",
        icon: "BarChart3",
        description: "Descriptive statistics, correlations, and hypothesis tests",
      },
      {
        label: "Anomaly Detection",
        href: "/dashboard/anomalies",
        icon: "AlertTriangle",
        description: "Outlier detection and feature contribution analysis",
      },
      {
        label: "Machine Learning",
        href: "/dashboard/machine-learning",
        icon: "Brain",
        description: "Model Lab — train, evaluate, and compare models",
      },
      {
        label: "Forecasting",
        href: "/dashboard/forecasting",
        icon: "TrendingUp",
        description: "Time-series forecasting with confidence intervals",
      },
    ],
  },
  {
    label: "Intelligence",
    items: [
      {
        label: "AI Insights",
        href: "/dashboard/ai-insights",
        icon: "Sparkles",
        description: "Evidence-grounded findings",
      },
      {
        label: "Executive Summary",
        href: "/dashboard/executive-summary",
        icon: "ClipboardList",
        description: "Run the full analysis and read or export its validated summary",
      },
      {
        label: "Ask Data",
        href: "/dashboard/ask-data",
        icon: "MessageSquare",
        description: "Natural language analytical querying",
      },
      {
        label: "Reports",
        href: "/dashboard/reports",
        icon: "FileText",
        description: "Generate, preview, schedule, and export reports",
      },
    ],
  },
  {
    label: "System",
    items: [
      {
        label: "Jobs",
        href: "/dashboard/jobs",
        icon: "Activity",
        description: "Recent background runs of all modules",
      },
      {
        label: "Members",
        href: "/dashboard/members",
        icon: "Users",
        badge: "Soon",
        description: "Team members, invitations, and RBAC roles (Future Plan)",
      },
      {
        label: "Usage",
        href: "/dashboard/billing",
        icon: "CreditCard",
        badge: "Soon",
        description: "Plan quotas, usage metering, and upgrades (Future Plan)",
      },
      {
        label: "Audit Logs",
        href: "/dashboard/audit-logs",
        icon: "FileCheck",
        description: "Workspace security and compliance event trail",
      },
      {
        label: "Settings",
        href: "/dashboard/settings",
        icon: "Settings",
        description: "Workspace, profile, AI, storage, and notifications",
      },
    ],
  },
];

export const ALL_NAV_ITEMS: NavItem[] = DASHBOARD_NAV.flatMap(
  (group) => group.items
);
