export interface LakehouseStage {
  id: "bronze" | "silver" | "gold";
  name: string;
  tagline: string;
  badge: string;
  colorScheme: {
    border: string;
    bg: string;
    accent: string;
    pill: string;
  };
  characteristics: string[];
  formats: string[];
  role: string;
}

export const lakehouseStages: LakehouseStage[] = [
  {
    id: "bronze",
    name: "Bronze Layer",
    tagline: "Raw Source Ingestion",
    badge: "Raw & Immutable",
    colorScheme: {
      border: "border-amber-500/30 hover:border-amber-500/60",
      bg: "bg-amber-950/10",
      accent: "text-amber-400",
      pill: "bg-amber-500/10 text-amber-300 border-amber-500/30",
    },
    characteristics: [
      "Exact copy of source datasets as uploaded",
      "Immutable audit record preserved per workspace",
      "Original schema preservation with validation hashes",
      "Isolation per organization and tenant path",
    ],
    formats: ["CSV", "Excel (.xlsx)", "JSON", "Raw Parquet"],
    role: "Preserves pristine source data so transformations are reproducible and auditable at any point in the future.",
  },
  {
    id: "silver",
    name: "Silver Layer",
    tagline: "Validated & Cleaned",
    badge: "Structured & Enriched",
    colorScheme: {
      border: "border-cyan-500/30 hover:border-cyan-500/60",
      bg: "bg-cyan-950/10",
      accent: "text-cyan-400",
      pill: "bg-cyan-500/10 text-cyan-300 border-cyan-500/30",
    },
    characteristics: [
      "Deduplicated and missing-value remediated",
      "Coerced strict data types with schema contracts",
      "Feature engineering and date hierarchy expansions",
      "Stored in columnar Apache Parquet format",
    ],
    formats: ["Apache Parquet", "PyArrow Datasets"],
    role: "Provides high-performance, validated tables optimized for exploratory data analysis, statistics, and ML training.",
  },
  {
    id: "gold",
    name: "Gold Layer",
    tagline: "Aggregated & Business-Ready",
    badge: "Curated & Optimized",
    colorScheme: {
      border: "border-emerald-500/30 hover:border-emerald-500/60",
      bg: "bg-emerald-950/10",
      accent: "text-emerald-400",
      pill: "bg-emerald-500/10 text-emerald-300 border-emerald-500/30",
    },
    characteristics: [
      "Pre-aggregated business metrics and KPI rollups",
      "Optimized dimensional views for executive reporting",
      "Ready for PySpark cluster analytics & BI export",
      "Input for grounded AI summaries & forecasting",
    ],
    formats: ["Aggregated Parquet", "Curated Views"],
    role: "Powers instant visual dashboards, executive briefing reports, and fast evidence-backed decision queries.",
  },
];
