/** Shapes the dashboard pages use for data from the API. */

export interface Dataset {
  id: string;
  name: string;
  tier: "Bronze" | "Silver" | "Gold";
  format: "Parquet" | "Delta" | "CSV" | "JSON";
  rows: number;
  columns: number;
  sizeBytes: number;
  /** null until a quality check has run on the current version */
  qualityScore: number | null;
  lastUpdated: string;
  owner: string;
  description: string;
  schema: { name: string; type: string; nullable: boolean; nullCount: number; distinctCount: number }[];
}

export interface QualityMetric {
  dimension: string;
  score: number;
  status: "Passed" | "Warning" | "Critical";
  detectedAnomalies: number;
  description: string;
}

export interface BackgroundJob {
  id: string;
  name: string;
  type: string;
  status: "Running" | "Success" | "Failed" | "Queued" | "Cancelled";
  startedAt: string;
  duration: string;
  dataset: string;
  logSummary: string;
}
