/** Analytics workflow and executive summary, as returned by /api/v1/datasets/{id}/workflow. */

export interface WorkflowOptions {
  targets: { column: string; task_type: "classification" | "regression"; distinct: number }[];
  date_columns: string[];
  value_columns: string[];
  frequencies: { code: string; label: string }[];
  suggested_frequency: string | null;
  rows: number;
}

export interface WorkflowConfig {
  target_column?: string;
  task_type?: "classification" | "regression";
  cv_folds?: number;
  contamination?: number;
  forecast?: { timestamp_column: string; target_column: string; frequency?: string; horizon: number };
}

export interface WorkflowCheck {
  name: string;
  passed: boolean;
  blocking: boolean;
  detail: string;
}

export interface WorkflowPhase {
  phase: string;
  label: string;
  position: number;
  required: boolean;
  status: "not_started" | "in_progress" | "passed" | "failed" | "skipped";
  attempt: number;
  started_at: string | null;
  completed_at: string | null;
  checks: WorkflowCheck[];
  error_message: string | null;
  skip_reason: string | null;
  can_retry: boolean;
}

export interface WorkflowRun {
  id: string;
  dataset_id: string;
  dataset_version: number;
  status: "queued" | "running" | "completed" | "failed";
  is_current: boolean;
  config: WorkflowConfig;
  error_message: string | null;
  summary_available: boolean;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  phases: WorkflowPhase[];
}

export interface WorkflowSummaryResult {
  available: boolean;
  reason: string | null;
  blocking: { phase: string; label: string; status: string; message: string; action: string }[];
  summary: ExecutiveSummary | null;
}

export interface QualityResult {
  scores: { completeness: number; uniqueness: number; validity: number; consistency: number; overall: number };
  row_count: number;
  missing_cells: number;
  missing_pct: number;
  duplicate_rows: number;
  duplicate_pct: number;
  invalid_values: number;
  inconsistent_values: number;
  outlier_values: number;
  outlier_pct: number;
  columns: { column: string; missing_count: number; missing_pct: number; invalid_count: number; inconsistent_count: number; outlier_count: number }[];
  formulas: Record<string, string>;
}

export interface ForecastErrors {
  mae: number | null;
  rmse: number | null;
  mape: number | null;
  smape: number | null;
}

export interface ExecutiveSummary {
  title: string;
  generated_at: string;
  execution: { id: string; dataset_id: string; dataset_version: number; dataset_fingerprint: string; started_at: string; config: WorkflowConfig };
  kpis: {
    rows: number;
    columns: number;
    quality: number;
    missing_pct: number;
    model: { name: string; value: number; format: "percent" | "number" } | null;
    anomalies: number | null;
  };
  overview: string[];
  dataset: {
    name: string;
    file_name: string;
    file_format: string;
    file_size_bytes: number;
    uploaded_at: string;
    rows: number;
    columns: number;
    column_kinds: Record<string, number>;
    column_list: { column: string; kind: string; distinct: number }[];
    missing_cells: number;
    duplicate_rows: number;
    date_ranges: { column: string; start: string; end: string }[];
  };
  quality: { before: QualityResult; after: QualityResult };
  cleaning: {
    steps: { operation: string; count: number; unit: string; detail: string }[];
    rows_before: number;
    rows_after: number;
    columns_before: number;
    columns_after: number;
    note: string | null;
  };
  eda: {
    histograms: { column: string; mean: number; median: number; counts: number[]; edges: number[] }[];
    categories: { column: string; unique_count: number; top_values: { value: string; count: number; percentage: number }[] }[];
    correlation: { columns: string[]; matrix: (number | null)[][] } | null;
  };
  statistics: {
    descriptive: ({ column: string; count: number; missing: number } & Record<"mean" | "median" | "std" | "min" | "p25" | "p75" | "max", number | null>)[];
    correlations: { column_1: string; column_2: string; r: number; p_adjusted: number; lower: number; upper: number; count: number }[];
    correlations_total: number;
    tests: { value_column: string; group_column: string; test: string; statistic: number; p_adjusted: number; effect_name: string; effect_size: number | null; hypothesis: string }[];
    significance_level: number;
    note: string | null;
  };
  features: { target_column: string; numeric: string[]; categorical: string[]; input_count: number; excluded: unknown[]; warnings: string[]; steps: string[] } | null;
  machine_learning: {
    task_type: "classification" | "regression";
    target_column: string;
    cv_metric: string;
    models: { algorithm: string; name: string; cv_score: number | null; cv_std: number | null; seconds: number | null; selected: boolean }[];
    importance: { feature: string; importance: number; percentage: number }[];
  } | null;
  evaluation: {
    name: string;
    task_type: string;
    metrics: Record<string, number | null>;
    warnings: string[];
    baseline: { name: string; metric: string; value: number } | null;
    better_than_baseline: boolean | null;
    test_rows: number;
    confusion_matrix?: number[][];
    classes?: string[];
    actual_vs_predicted?: { actual: number; predicted: number }[];
  } | null;
  anomalies: {
    algorithm: string;
    features: string[];
    contamination: number;
    checked: number;
    count: number;
    percentage: number;
    severity: { high: number; medium: number; low: number };
    score_histogram: { bin_start: number; bin_end: number; count: number }[];
    top: { row: number; score: number; severity: string; why: string }[];
    note: string | null;
  } | null;
  forecast: {
    algorithm: string;
    timestamp_column: string;
    target_column: string;
    frequency: string;
    horizon: number;
    test_metrics: ForecastErrors | null;
    baseline_metrics: ForecastErrors | null;
    observed: { date: string; value: number }[];
    forecast: { date: string; value: number; lower: number | null; upper: number | null }[];
    warnings: string[];
  } | null;
  insights: {
    source: string;
    providers: string[];
    items: { category: string; title: string; summary: string; details: string; business_implications: string | null; recommended_action: string | null; evidence_strength: string }[];
  };
  recommendations: Record<"data_quality" | "analytical" | "business" | "further_investigation", string[]>;
  phases: { phase: string; label: string; status: string; started_at: string | null; completed_at: string | null; attempt: number; checks_passed: number; checks_total: number; skip_reason: string | null }[];
  skipped: { phase: string; label: string; reason: string }[];
  methodology: string[];
  limitations: string[];
}
