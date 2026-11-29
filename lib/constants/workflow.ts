export interface WorkflowStep {
  stepNumber: number;
  title: string;
  shortDescription: string;
  details: string;
  tag: string;
  iconName: "UploadCloud" | "Sparkles" | "Sliders" | "Search" | "FileSpreadsheet";
}

export const workflowSteps: WorkflowStep[] = [
  {
    stepNumber: 1,
    title: "Upload Dataset",
    shortDescription: "Ingest CSV, Excel, JSON, or Parquet files into your tenant's secure Bronze storage layer.",
    details: "Safe MIME type validation, path-traversal protection, and immutable raw file storage.",
    tag: "Bronze Ingestion",
    iconName: "UploadCloud",
  },
  {
    stepNumber: 2,
    title: "Profile & Clean",
    shortDescription: "Run automated quality profiling across missingness, type mismatches, and outliers.",
    details: "Deterministic quality score from 0–100 with actionable data remediation guidance.",
    tag: "Quality Audit",
    iconName: "Sparkles",
  },
  {
    stepNumber: 3,
    title: "Transform & Model",
    shortDescription: "Execute ETL transformations and train scikit-learn models for regression or classification.",
    details: "Automated feature engineering, silver/gold dataset materialization, and cross-validation.",
    tag: "ETL & Modeling",
    iconName: "Sliders",
  },
  {
    stepNumber: 4,
    title: "Explore & Explain",
    shortDescription: "Inspect visual correlations, anomaly detection flags, and evidence-grounded AI insights.",
    details: "Clear distinction between deterministic computations and AI natural-language explanations.",
    tag: "AI Grounding",
    iconName: "Search",
  },
  {
    stepNumber: 5,
    title: "Export & Share",
    shortDescription: "Generate professional executive reports in Excel, Word, and PowerPoint formats.",
    details: "Complete provenance metadata, audit logs, and workspace collaboration permissions.",
    tag: "Executive Reporting",
    iconName: "FileSpreadsheet",
  },
];
