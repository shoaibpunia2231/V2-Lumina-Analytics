export interface FAQItem {
  id: string;
  question: string;
  answer: string;
  badge?: string;
}

export const faqItems: FAQItem[] = [
  {
    id: "faq-what-is-lumina",
    question: "What is Lumina Analytics?",
    answer:
      "Lumina Analytics is an AI-powered, cloud-native, offline-capable Big Data Intelligence and Medallion Lakehouse platform. It unifies automated data quality profiling, Bronze-Silver-Gold pipeline transformations, statistical modeling, machine learning, and evidence-grounded AI explanations in a single multi-tenant workspace.",
    badge: "Platform Overview",
  },
  {
    id: "faq-supported-formats",
    question: "Which data formats are supported?",
    answer:
      "Lumina natively ingests tabular datasets in CSV, Microsoft Excel (.xlsx, .xls), JSON, and Apache Parquet formats. File uploads undergo content inspection, MIME validation, and path-traversal defenses before ingestion into the isolated Bronze layer.",
    badge: "Ingestion",
  },
  {
    id: "faq-machine-learning",
    question: "Does Lumina Analytics support machine learning?",
    answer:
      "Yes. The platform provides scikit-learn backed models for regression (Linear Regression, Decision Trees, Random Forest, Gradient Boosting), classification (Logistic Regression, Random Forest, SVM, Gradient Boosting), clustering (K-Means, DBSCAN with silhouette metrics), anomaly detection (Isolation Forest, LOF, IQR, Z-score), and time-series forecasting.",
    badge: "Machine Learning",
  },
  {
    id: "faq-ai-explanations",
    question: "How does AI explain analytical results?",
    answer:
      "Lumina strictly separates deterministic calculation from generative narrative. All numerical metrics, distributions, correlations, and model evaluations are calculated by deterministic Python and PySpark engines first. The AI (such as Gemini) is only fed verified calculation evidence to synthesize readable explanations with visible audit trails. We never rely on an LLM to invent numbers.",
    badge: "Evidence-Grounded AI",
  },
  {
    id: "faq-offline-capability",
    question: "Can I use core analytics without an AI API key?",
    answer:
      "Yes. Core local analytics—including automated data profiling, quality scoring (0–100), ETL pipeline transformations, descriptive statistics, chart rendering, and machine learning models—run fully offline without requiring any external AI API key or third-party service.",
    badge: "Offline Capable",
  },
  {
    id: "faq-team-workspaces",
    question: "Does Lumina Analytics support team workspaces?",
    answer:
      "Yes. The platform supports both personal and collaborative multi-tenant workspaces with role-based access control (OWNER, ADMIN, MEMBER, VIEWER). Each workspace maintains strict tenant isolation across datasets, pipeline jobs, models, reports, and AI contexts.",
    badge: "Tenancy & RBAC",
  },
];
