export interface FeatureItem {
  id: string;
  title: string;
  category: string;
  description: string;
  iconName: "ShieldCheck" | "Database" | "BarChart3" | "TrendingUp" | "AlertCircle" | "BrainCircuit";
  badge: string;
  specs: string[];
}

export const platformFeatures: FeatureItem[] = [
  {
    id: "data-quality",
    title: "Data Quality & Profiling",
    category: "Foundation",
    description:
      "Automated inspection across 6 configurable dimensions: completeness, validity, uniqueness, consistency, timeliness, and accuracy.",
    iconName: "ShieldCheck",
    badge: "Deterministic",
    specs: ["0–100 Health Score", "Rule Recommendations", "Missingness Maps"],
  },
  {
    id: "automated-etl",
    title: "Automated ETL & Lakehouse",
    category: "Data Pipeline",
    description:
      "Structured Bronze → Silver → Gold medallion processing with Apache Parquet storage and verifiable transformation lineage tracking.",
    iconName: "Database",
    badge: "Parquet & PySpark",
    specs: ["Schema Enforcement", "Lineage Graph", "Stage Auditing"],
  },
  {
    id: "exploratory-eda",
    title: "Exploratory Data Analysis",
    category: "Exploration",
    description:
      "Interactive multi-dimensional statistical summaries, distribution modeling, correlation heatmaps, and raw-vs-processed comparisons.",
    iconName: "BarChart3",
    badge: "Interactive EDA",
    specs: ["Correlation Matrices", "Box & Scatter Plots", "KPI Detection"],
  },
  {
    id: "ml-forecasting",
    title: "Machine Learning & Forecasting",
    category: "Predictive",
    description:
      "Deterministic regression, classification, clustering, and time-series forecasting with rigorous validation metrics and reproducible splits.",
    iconName: "TrendingUp",
    badge: "scikit-learn Engine",
    specs: ["R² / RMSE / F1 Metrics", "Uncertainty Intervals", "Feature Importance"],
  },
  {
    id: "anomaly-detection",
    title: "Anomaly Detection & Root-Cause",
    category: "Diagnostic",
    description:
      "Multi-method outlier identification using Z-scores, IQR, Isolation Forest, and Local Outlier Factor with explainable factor hints.",
    iconName: "AlertCircle",
    badge: "Multi-Method",
    specs: ["Isolation Forest", "IQR / Z-Score", "Contributing Factors"],
  },
  {
    id: "ai-insights",
    title: "Evidence-Grounded AI Insights",
    category: "Intelligence",
    description:
      "Natural-language explanations strictly grounded in verified statistical calculations. Core computations run locally without requiring an API key.",
    iconName: "BrainCircuit",
    badge: "Evidence-Backed",
    specs: ["Math Verification First", "Audit Provenance", "Optional Gemini API"],
  },
];
