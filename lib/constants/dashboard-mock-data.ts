/**
 * Lumina Analytics - Lakehouse & Big Data Mock Data Repository
 * Realistic enterprise data structures reflecting PySpark lakehouse metadata,
 * Delta tables, ML pipelines, and real statistics.
 */

export interface Dataset {
  id: string;
  name: string;
  tier: "Bronze" | "Silver" | "Gold";
  format: "Parquet" | "Delta" | "CSV" | "JSON";
  rows: number;
  columns: number;
  sizeBytes: number;
  qualityScore: number;
  lastUpdated: string;
  owner: string;
  description: string;
  schema: { name: string; type: string; nullable: boolean; nullCount: number; distinctCount: number }[];
}

export const MOCK_DATASETS: Dataset[] = [];

export interface QualityMetric {
  dimension: string;
  score: number;
  target: number;
  status: "Passed" | "Warning" | "Critical";
  detectedAnomalies: number;
  description: string;
}

export const MOCK_QUALITY_METRICS: QualityMetric[] = [];

export interface Pipeline {
  id: string;
  name: string;
  source: string;
  target: string;
  tierTransition: "Bronze → Silver" | "Silver → Gold" | "Raw → Bronze";
  status: "Running" | "Success" | "Failed" | "Scheduled";
  lastRun: string;
  duration: string;
  recordsProcessed: number;
  cluster: string;
}

export const MOCK_PIPELINES: Pipeline[] = [];

export interface BackgroundJob {
  id: string;
  name: string;
  type: "PySpark ETL" | "Model Training" | "Quality Check" | "Report Export" | "Forecast Inference";
  status: "Running" | "Success" | "Failed" | "Queued";
  startedAt: string;
  duration: string;
  initiator: string;
  dataset: string;
  logSummary: string;
}

export const MOCK_JOBS: BackgroundJob[] = [];
