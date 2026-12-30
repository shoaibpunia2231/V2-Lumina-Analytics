/**
 * Lumina Analytics - Central Backend API Client
 * 
 * Enforces Rule 1: Connect each page to real APIs and backend analytics services.
 * Enforces Rule 2: The dashboard is the interface; Python, PySpark, ML, and data
 *                  processing logic remain on the FastAPI backend.
 * Follows DEVOPS.md: Secure request handling and timeout budgets.
 *
 * A failed request always returns success: false and an empty value. It never returns
 * sample data, so nothing on screen can be mistaken for a real result.
 */

import { ENV } from "@/lib/config/env";
import {
  type Dataset,
  type QualityMetric,
  type BackgroundJob,
} from "@/lib/api/types";

import type { WorkflowConfig, WorkflowOptions, WorkflowRun, WorkflowSummaryResult } from "@/lib/api/workflow-types";

export type { Dataset, QualityMetric };

export interface AIConversationItem {
  id: string;
  workspace_id: string;
  user_id: string;
  dataset_id?: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface AIInsightItem {
  id: string;
  dataset_id: string;
  dataset_version: number;
  category: "data_quality" | "statistical" | "business" | "machine_learning" | "anomaly" | "forecasting" | string;
  title: string;
  summary: string;
  details: string;
  grounded_facts: Array<{ fact?: string; metric?: string; value?: any }>;
  business_implications?: string;
  recommended_action?: string;
  evidence_strength: "high" | "medium" | "low" | string;
  provider?: string;
  model?: string;
  created_at: string;
}

export interface ReportItem {
  id: string;
  workspace_id: string;
  created_by_id?: string;
  dataset_id?: string;
  dataset_version?: number;
  title: string;
  description?: string;
  report_type: string;
  output_format: "pdf" | "xlsx" | "csv" | string;
  configuration: {
    report_types?: string[];
    sections?: Array<{
      section_id: string;
      title: string;
      order: number;
      visible: boolean;
      custom_notes?: string;
    }>;
    include_ai_summary?: boolean;
    include_ai_insights?: boolean;
    include_charts?: boolean;
    summary_type?: string;
    theme?: string;
  };
  status: "draft" | "queued" | "running" | "completed" | "failed" | "cancelled" | string;
  progress_stage?: string;
  progress_percent: number;
  current_version: number;
  artifact_location?: string;
  artifact_format?: string;
  file_size_bytes?: number;
  checksum_sha256?: string;
  lineage: Record<string, any>;
  error_message?: string;
  started_at?: string;
  completed_at?: string;
  created_at: string;
  updated_at: string;
}

export interface ReportVersionItem {
  id: string;
  report_id: string;
  workspace_id: string;
  version: number;
  title: string;
  artifact_location: string;
  artifact_format: string;
  file_size_bytes: number;
  checksum_sha256?: string;
  configuration_snapshot: Record<string, any>;
  lineage_snapshot: Record<string, any>;
  created_at: string;
}

export interface ReportScheduleItem {
  id: string;
  workspace_id: string;
  report_id: string;
  created_by_id?: string;
  frequency: "daily" | "weekly" | "monthly" | string;
  schedule_configuration: Record<string, any>;
  timezone: string;
  enabled: boolean;
  output_format: string;
  start_at?: string;
  end_at?: string;
  last_run_at?: string;
  next_run_at?: string;
  last_status?: string;
  created_at: string;
  updated_at: string;
}

export interface ReportStatusData {
  id: string;
  status: string;
  progress_stage?: string;
  progress_percent: number;
  artifact_format?: string;
  file_size_bytes?: number;
  completed_at?: string;
  error_message?: string;
}

export interface ReportPreviewData {
  report_id: string;
  title: string;
  report_type: string;
  output_format: string;
  dataset_id?: string;
  dataset_name?: string;
  sections: Array<{
    section_id: string;
    title: string;
    summary: string;
    table_preview?: any[];
    metrics_preview?: Record<string, any>;
    chart_available: boolean;
  }>;
  lineage_sources: Record<string, any>;
}

export interface ExecutiveSummaryItem {
  id: string;
  dataset_id: string;
  dataset_version: number;
  summary_type: string;
  title: string;
  content: string;
  key_findings: Array<{ finding: string; metric?: string; value?: any }>;
  evidence_references: Array<any>;
  limitations?: string;
  provider?: string;
  model?: string;
  created_at: string;
}

// ─── Phase 11: Billing & Usage Metering Types ───────────────────

export interface PlanEntitlementItem {
  metric: string;
  limit_value: number;
  unit: string;
}

export interface BillingPlanItem {
  id: string;
  name: string;
  slug: string;
  description?: string;
  price_cents: number;
  currency: string;
  billing_interval: string;
  is_active: boolean;
  features: Record<string, any>;
  entitlements: PlanEntitlementItem[];
}

export interface BillingSubscriptionItem {
  id: string;
  workspace_id: string;
  plan_id: string;
  plan_slug: string;
  plan_name: string;
  status: "active" | "trialing" | "past_due" | "canceled" | "unpaid" | "incomplete" | string;
  provider: string;
  current_period_start: string;
  current_period_end: string;
  cancel_at_period_end: boolean;
  trial_start?: string;
  trial_end?: string;
}

export interface UsageMetricDetail {
  used: number;
  limit: number;
  remaining: number;
  percentage: number;
  unit: string;
}

export interface WorkspaceUsageData {
  workspace_id: string;
  period_start: string;
  period_end: string;
  storage: UsageMetricDetail;
  max_upload: UsageMetricDetail;
  ai_requests: UsageMetricDetail;
  etl_jobs: UsageMetricDetail;
  members: UsageMetricDetail;
}

export interface BillingSummaryData {
  plan: BillingPlanItem;
  subscription: BillingSubscriptionItem;
  usage: WorkspaceUsageData;
  provider: string;
}

export interface CheckoutSessionResult {
  session_id: string;
  url: string;
}

export interface PortalSessionResult {
  url: string;
}

// ─── Phase 12: Notifications & Preferences ──────────────────────────────────

export interface NotificationItem {
  id: string;
  workspace_id: string;
  user_id?: string | null;
  type: string;
  title: string;
  message: string;
  severity: "info" | "success" | "warning" | "error" | string;
  link_url?: string | null;
  is_read: boolean;
  read_at?: string | null;
  metadata_json?: Record<string, unknown>;
  created_at: string;
}

export interface NotificationListData {
  items: NotificationItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  unread_count: number;
}

export interface NotificationPreferencesItem {
  user_id: string;
  email_notifications: boolean;
  in_app_notifications: boolean;
  security_notifications: boolean;
  billing_notifications: boolean;
  job_notifications: boolean;
  report_notifications: boolean;
  updated_at: string;
}

export interface AuthUserProfile {
  user: {
    id: string;
    full_name: string;
    email: string;
    account_status: string;
    is_email_verified: boolean;
  };
  workspaces: Array<{ id: string; name: string; slug: string; role?: string }>;
  active_workspace?: { id: string; name: string; slug: string; role?: string } | null;
}

export interface ApiResponse<T> {
  success: boolean;
  data: T;
  isLive: boolean;
  message?: string;
  latencyMs?: number;
  /** HTTP status; 0 when the server could not be reached. */
  status?: number;
}

/** Window events the dashboard shell listens to. */
export const SESSION_EXPIRED_EVENT = "lumina:session-expired";
export const API_REACHABLE_EVENT = "lumina:api-reachable";

/** Responses whose shape is not described in TypeScript yet. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Untyped = any;

/** Analyses that run within the request can take longer than an ordinary call. */
const LONG_TIMEOUT_MS = 300000;

const UNREACHABLE = "The server cannot be reached right now. Please try again in a moment.";

function announce(name: string, detail?: unknown) {
  if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent(name, { detail }));
}

function errorMessage(body: Untyped, status: number): string {
  if (Array.isArray(body?.errors) && body.errors.length > 0) {
    const messages = body.errors.map((e: Untyped) => String(e?.msg || "").replace(/^Value error, /, "")).filter(Boolean);
    if (messages.length > 0) return messages.join(" ");
  }
  if (typeof body?.detail === "string") return body.detail;
  if (typeof body?.message === "string") return body.message;
  return `The request failed (HTTP ${status}). Please try again.`;
}

class AnalyticsApiClient {
  private get baseUrl(): string {
    return ENV.API_BASE_URL;
  }
  private timeoutMs: number;

  constructor() {
    this.timeoutMs = ENV.API_TIMEOUT_MS;
  }

  /**
   * Generic fetch with timeout, cookies and CSRF header. `emptyValue` is returned when it fails.
   */
  private async request<T>(
    endpoint: string,
    options: RequestInit = {},
    emptyValue: T,
    timeoutMs: number = this.timeoutMs
  ): Promise<ApiResponse<T>> {
    const start = Date.now();

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);

    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      Accept: "application/json",
      ...((options.headers as Record<string, string>) || {}),
    };

    if (
      typeof document !== "undefined" &&
      ["POST", "PUT", "PATCH", "DELETE"].includes((options.method || "GET").toUpperCase())
    ) {
      const match = document.cookie.match(/(?:^|;\s*)lumina_csrf=([^;]+)/);
      if (match) {
        headers["X-CSRF-Token"] = decodeURIComponent(match[1]);
      }
    }

    try {
      const res = await fetch(`${this.baseUrl}${endpoint}`, {
        ...options,
        signal: controller.signal,
        credentials: "include",
        headers,
      });
      clearTimeout(timer);

      // The API answers errors with JSON; a 5xx without it comes from the proxy in front of a stopped API.
      const unreachable = res.status >= 500 && !res.headers.get("content-type")?.includes("json");
      announce(API_REACHABLE_EVENT, !unreachable);
      if (res.ok) {
        const json = await res.json();
        return {
          success: true,
          data: json.data !== undefined ? json.data : json,
          isLive: true,
          latencyMs: Date.now() - start,
          status: res.status,
        };
      }

      if (res.status === 401) announce(SESSION_EXPIRED_EVENT);
      return {
        success: false,
        data: emptyValue,
        isLive: !unreachable,
        message: unreachable ? UNREACHABLE : errorMessage(await res.json().catch(() => null), res.status),
        latencyMs: Date.now() - start,
        status: res.status,
      };
    } catch (error: unknown) {
      clearTimeout(timer);
      const timedOut = error instanceof DOMException && error.name === "AbortError";
      if (!timedOut) announce(API_REACHABLE_EVENT, false);
      return {
        success: false,
        data: emptyValue,
        isLive: false,
        message: timedOut ? "The server took too long to answer. Please try again." : UNREACHABLE,
        latencyMs: Date.now() - start,
        status: 0,
      };
    }
  }

  // ─── Workspaces ───────────────────────────────────────────────

  async getWorkspaces(): Promise<ApiResponse<Array<{ id: string; name: string; slug: string; role: string }>>> {
    return this.request<Array<{ id: string; name: string; slug: string; role: string }>>(
      "/api/v1/workspaces",
      { method: "GET" },
      []
    );
  }

  // ─── Module A: Datasets ─────────────────────────────────────────

  async getDatasets(workspaceId?: string): Promise<ApiResponse<Dataset[]>> {
    const endpoint = workspaceId ? `/api/v1/datasets?workspace_id=${workspaceId}` : "/api/v1/datasets";
    const res = await this.request<Untyped>(endpoint, { method: "GET" }, []);
    let rawList: any[] = [];
    if (res.success && res.data) {
      rawList = Array.isArray(res.data)
        ? res.data
        : Array.isArray(res.data.items)
        ? res.data.items
        : [];
    }
    const normalized: Dataset[] = rawList.map((item: any) => ({
      id: String(item.id),
      name: item.display_name || item.original_filename || item.name || "Untitled Dataset",
      tier: (item.tier as any) || (item.file_format === "parquet" ? "Silver" : "Bronze"),
      format: (item.file_format ? item.file_format.toUpperCase() : "CSV") as any,
      rows: item.row_count || item.rows || 0,
      columns: item.column_count || item.columns || 0,
      sizeBytes: item.file_size_bytes || item.sizeBytes || 0,
      qualityScore: item.quality_score ?? null,
      lastUpdated: item.updated_at ? new Date(item.updated_at).toLocaleDateString() : (item.lastUpdated || "Recently"),
      owner: item.owner || "—",
      description: item.description || `Uploaded ${item.file_format || 'data'} dataset`,
      schema: (item.schema || item.schema_metadata || []).map((col: Untyped) => ({
        name: col.name,
        type: col.type || "unknown",
        nullable: Boolean(col.nullable ?? true),
        nullCount: col.nullCount ?? col.null_count ?? 0,
        distinctCount: col.distinctCount ?? col.distinct_count ?? 0,
      })),
    }));

    return { ...res, data: normalized };
  }

  async uploadDataset(formData: FormData): Promise<ApiResponse<{ id: string; name: string }>> {
    const start = Date.now();
    const headers: Record<string, string> = {};
    if (typeof document !== "undefined") {
      const match = document.cookie.match(/(?:^|;\s*)lumina_csrf=([^;]+)/);
      if (match) {
        headers["X-CSRF-Token"] = decodeURIComponent(match[1]);
      }
    }
    const controller = new AbortController();
    // Large files are uploaded and profiled in one request.
    const timer = setTimeout(() => controller.abort(), 300000);

    try {
      const res = await fetch(`${this.baseUrl}/api/v1/datasets/upload`, {
        method: "POST",
        body: formData,
        credentials: "include",
        headers,
        signal: controller.signal,
      });
      clearTimeout(timer);

      if (res.ok) {
        const json = await res.json();
        return { success: true, data: json, isLive: true, latencyMs: Date.now() - start };
      }

      if (res.status === 401) announce(SESSION_EXPIRED_EVENT);
      return {
        success: false,
        data: null as any,
        isLive: true,
        message: errorMessage(await res.json().catch(() => null), res.status),
        latencyMs: Date.now() - start,
        status: res.status,
      };
    } catch (error: unknown) {
      clearTimeout(timer);
      const timedOut = error instanceof DOMException && error.name === "AbortError";
      return {
        success: false,
        data: null as any,
        isLive: false,
        message: timedOut ? "The upload took too long and was stopped." : `Upload failed. ${UNREACHABLE}`,
        latencyMs: Date.now() - start,
        status: 0,
      };
    }
  }

  async deleteDataset(datasetId: string): Promise<ApiResponse<{ message: string } | null>> {
    return this.request<{ message: string } | null>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}`,
      { method: "DELETE" },
      null
    );
  }

  async getDatasetPreview(
    datasetId: string,
    offset: number = 0,
    limit: number = 20
  ): Promise<ApiResponse<{ columns: string[]; rows: Record<string, any>[]; total_rows: number }>> {
    const res = await this.request<Untyped>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}/preview?offset=${offset}&limit=${limit}`,
      { method: "GET" },
      { columns: [], rows: [], total_rows: 0 }
    );
    const columns = (res.data.columns || []).map((col: Untyped) => (typeof col === "string" ? col : String(col.name)));
    return { ...res, data: { ...res.data, columns } };
  }

  async getDatasetSchema(datasetId: string, workspaceId?: string): Promise<ApiResponse<Untyped>> {
    const query = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : "";
    return this.request<Untyped>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}/schema${query}`,
      { method: "GET" },
      null
    );
  }

  async runDatasetProfile(datasetId: string): Promise<ApiResponse<Untyped>> {
    return this.request<Untyped>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}/profile`,
      { method: "POST", body: JSON.stringify({}) },
      null
    );
  }

  // ─── Module B: Data Quality ────────────────────────────────────

  async runQualityAudit(datasetId: string): Promise<ApiResponse<QualityMetric[]>> {
    const res = await this.request<Untyped>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}/quality/checks`,
      { method: "POST", body: JSON.stringify({ force_refresh: true }) },
      null,
      LONG_TIMEOUT_MS
    );
    return { ...res, data: res.success ? this.parseQualityAssessment(res.data) : [] };
  }

  /** Scores computed by the backend (formulas: quality_scoring.py), or [] when they are not available. */
  private parseQualityAssessment(data: Untyped): QualityMetric[] {
    const scores = data?.quality?.scores;
    if (!scores) return [];
    const checks: Untyped[] = data.checks || [];
    const formulas = data.quality.formulas || {};
    return (["completeness", "uniqueness", "validity", "consistency"] as const).map((key) => {
      const own = checks.filter((check) => check.category === key);
      const issues = own.filter((check) => check.status === "fail" || check.status === "warning").length;
      return {
        dimension: key[0].toUpperCase() + key.slice(1),
        score: scores[key],
        status: own.some((check) => check.status === "fail") ? "Critical" : issues > 0 ? "Warning" : "Passed",
        detectedAnomalies: issues,
        description: formulas[key] || "",
      };
    });
  }

  /** The stored assessment. Runs the checks first when the dataset has none yet. */
  async getQualityMetrics(datasetId: string): Promise<ApiResponse<QualityMetric[]>> {
    const url = `/api/v1/datasets/${encodeURIComponent(datasetId)}/quality`;
    const stored = await this.request<Untyped>(url, { method: "GET" }, null);
    if (stored.success && stored.data?.quality) return { ...stored, data: this.parseQualityAssessment(stored.data) };
    if (!stored.success && stored.status !== 404) return { ...stored, data: [] };
    return this.runQualityAudit(datasetId);
  }

  async getQualityChecksList(datasetId: string): Promise<ApiResponse<any[]>> {
    return this.request<any[]>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}/quality/checks`,
      { method: "GET" },
      []
    );
  }

  // ─── Module C: ETL Pipelines ───────────────────────────────────

  async getPipelines(workspaceId?: string): Promise<ApiResponse<any[]>> {
    if (!workspaceId) {
      return { success: true, data: [], isLive: false, latencyMs: 0 };
    }
    const qs = `?workspace_id=${encodeURIComponent(workspaceId)}`;
    const res = await this.request<Untyped>(`/api/v1/etl/pipelines${qs}`, { method: "GET" }, null);
    if (res.success && res.data) {
      const items = Array.isArray(res.data)
        ? res.data
        : res.data.pipelines || res.data.items || [];
      return { ...res, data: items };
    }
    return { ...res, data: [] };
  }

  async createEtlPipeline(payload: {
    workspace_id: string;
    source_dataset_id: string;
    name: string;
    description?: string;
    destination_layer?: "silver" | "gold";
    output_dataset_name?: string;
    steps: Array<{ type: string; parameters: Record<string, any> }>;
  }): Promise<ApiResponse<Untyped>> {
    return this.request<Untyped>(
      `/api/v1/etl/pipelines`,
      { method: "POST", body: JSON.stringify(payload) },
      null
    );
  }

  async updateEtlPipeline(pipelineId: string, payload: any): Promise<ApiResponse<Untyped>> {
    return this.request<Untyped>(
      `/api/v1/etl/pipelines/${encodeURIComponent(pipelineId)}`,
      { method: "PATCH", body: JSON.stringify(payload) },
      null
    );
  }

  async validateEtlPipeline(pipelineId: string): Promise<ApiResponse<Untyped>> {
    return this.request<Untyped>(
      `/api/v1/etl/pipelines/${encodeURIComponent(pipelineId)}/validate`,
      { method: "POST" },
      null
    );
  }

  async previewEtlPipeline(pipelineId: string): Promise<ApiResponse<Untyped>> {
    return this.request<Untyped>(
      `/api/v1/etl/pipelines/${encodeURIComponent(pipelineId)}/preview`,
      { method: "POST", body: JSON.stringify({ sample_size: 50 }) },
      null
    );
  }

  async triggerPipeline(pipelineId: string): Promise<ApiResponse<Untyped>> {
    return this.request<Untyped>(
      `/api/v1/etl/pipelines/${encodeURIComponent(pipelineId)}/runs`,
      { method: "POST" },
      null
    );
  }

  async getEtlPipelineRuns(pipelineId: string): Promise<ApiResponse<any[]>> {
    const res = await this.request<Untyped>(
      `/api/v1/etl/pipelines/${encodeURIComponent(pipelineId)}/runs`,
      { method: "GET" },
      null
    );
    if (res.success && res.data) {
      const items = Array.isArray(res.data) ? res.data : res.data.runs || res.data.items || [];
      return { ...res, data: items };
    }
    return { ...res, data: [] };
  }

  async cancelEtlRun(runId: string): Promise<ApiResponse<Untyped>> {
    return this.request<Untyped>(
      `/api/v1/etl/runs/${encodeURIComponent(runId)}/cancel`,
      { method: "POST" },
      null
    );
  }

  async retryEtlRun(runId: string): Promise<ApiResponse<Untyped>> {
    return this.request<Untyped>(
      `/api/v1/etl/runs/${encodeURIComponent(runId)}/retry`,
      { method: "POST" },
      null
    );
  }

  // ─── Module D: Exploration ─────────────────────────────────────

  async getExplorationSummary(datasetId: string, feature: string): Promise<ApiResponse<Untyped>> {
    const res = await this.request<Untyped>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}/eda/distribution`,
      {
        method: "POST",
        body: JSON.stringify({ column: feature, bins: 10 }),
      },
      null
    );
    if (!res.success || !res.data) return res;

    const charts: any[] = Array.isArray(res.data.charts) ? res.data.charts : [];
    const histChart = charts.find((c) => c.chart_type === "histogram");
    const barChart = charts.find((c) => c.chart_type === "bar");
    const lineChart = charts.find((c) => c.chart_type === "line");
    const boxChart = charts.find((c) => c.chart_type === "boxplot");

    const formatNum = (n: number) =>
      Number.isInteger(n) ? String(n) : Math.abs(n) >= 100 ? n.toFixed(1) : n.toFixed(2);

    const rawBins: any[] = histChart?.data?.bins || res.data.bins || [];
    const bins = rawBins.map((b: any) => ({
      ...b,
      label:
        b.label ||
        (b.bin_start !== undefined && b.bin_end !== undefined
          ? `${formatNum(Number(b.bin_start))} – ${formatNum(Number(b.bin_end))}`
          : String(b.bin_center ?? "")),
    }));

    return {
      ...res,
      data: {
        ...res.data,
        bins,
        categories: barChart?.data?.categories || res.data.categories,
        total_distinct: barChart?.data?.total_distinct,
        points: lineChart?.data?.points,
        frequency: lineChart?.data?.frequency,
        stats: histChart?.data?.summary || res.data.stats,
        boxplot: boxChart?.data,
      },
    };
  }

  async getEdaCorrelation(datasetId: string, columns?: string[]): Promise<ApiResponse<Untyped>> {
    const res = await this.request<Untyped>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}/eda/correlation`,
      {
        method: "POST",
        body: JSON.stringify({ columns: columns && columns.length >= 2 ? columns : undefined, method: "pearson" }),
      },
      null
    );
    if (!res.success || !res.data) return res;

    const charts: any[] = Array.isArray(res.data.charts) ? res.data.charts : [];
    const heatmap = charts.find((c) => c.chart_type === "heatmap");
    const chartData = heatmap?.data || {};

    return {
      ...res,
      data: {
        ...res.data,
        columns: chartData.columns || res.data.columns || res.data.summary?.columns || [],
        matrix: chartData.matrix || res.data.matrix || [],
        top_correlated_pairs: chartData.top_correlated_pairs || [],
        warnings: res.data.warnings || [],
      },
    };
  }

  async getEdaRelationship(datasetId: string, xColumn: string, yColumn: string): Promise<ApiResponse<Untyped>> {
    const res = await this.request<Untyped>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}/eda/relationship`,
      {
        method: "POST",
        body: JSON.stringify({ column_x: xColumn, column_y: yColumn }),
      },
      null
    );
    if (!res.success || !res.data) return res;

    const charts: any[] = Array.isArray(res.data.charts) ? res.data.charts : [];
    const chart = charts[0] || {};
    const summary = res.data.summary || {};

    return {
      ...res,
      data: {
        ...res.data,
        relationship_type: summary.relationship_type || chart.chart_type,
        correlation: summary.pearson ?? chart.metadata?.pearson_correlation,
        spearman: summary.spearman ?? chart.metadata?.spearman_correlation,
        regression: summary.regression ?? chart.data?.regression,
        chart_type: chart.chart_type,
        chart_data: chart.data || {},
        x_label: chart.x_label || xColumn,
        y_label: chart.y_label || yColumn,
        summary,
      },
    };
  }

  // ─── Module E: Statistics ──────────────────────────────────────

  async runDescriptiveStats(datasetId: string, columns?: string[]) {
    return this.request<Untyped>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}/statistics`,
      {
        method: "POST",
        body: JSON.stringify({
          analysis_category: "descriptive",
          columns: columns?.length ? columns : undefined,
        }),
      },
      null
    );
  }

  async runNormalityAnalysis(datasetId: string, column: string, bins = 15) {
    return this.request<Untyped>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}/statistics`,
      {
        method: "POST",
        body: JSON.stringify({
          analysis_category: "distribution",
          column,
          bins,
        }),
      },
      null
    );
  }

  async runStatisticalHypothesis(datasetId: string, testType: string, params?: Record<string, any>) {
    return this.request<Untyped>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}/statistics/hypothesis-tests`,
      {
        method: "POST",
        body: JSON.stringify({ test_type: testType, ...(params || {}) }),
      },
      null
    );
  }

  async runGroupComparison(
    datasetId: string,
    valueColumn: string,
    groupColumn: string,
    testType: "auto" | "anova" | "kruskal" = "auto"
  ) {
    return this.request<Untyped>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}/statistics/group-comparisons`,
      {
        method: "POST",
        body: JSON.stringify({
          value_column: valueColumn,
          group_column: groupColumn,
          test_type: testType,
          run_post_hoc: true,
        }),
      },
      null
    );
  }

  async runStatisticalCorrelation(datasetId: string, columns?: string[]) {
    return this.request<Untyped>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}/statistics/correlation`,
      {
        method: "POST",
        body: JSON.stringify({ columns: columns?.length ? columns : undefined, method: "pearson" }),
      },
      null
    );
  }

  async runConfidenceIntervals(datasetId: string, column: string, confidenceLevel = 0.95) {
    return this.request<Untyped>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}/statistics/confidence-intervals`,
      {
        method: "POST",
        body: JSON.stringify({
          ci_type: "mean",
          column,
          confidence_level: confidenceLevel,
          method: "t",
        }),
      },
      null
    );
  }

  // ─── Module F: Machine Learning & AutoML (Phase 7) ────────────

  async getMlSchema(datasetId: string, targetCol?: string) {
    const query = targetCol ? `?target_column=${encodeURIComponent(targetCol)}` : "";
    return this.request<Untyped>(
      `/api/v1/datasets/${datasetId}/ml/schema${query}`,
      { method: "GET" },
      null
    );
  }

  async validateMlConfig(datasetId: string, config: { target_column: string; task_type?: string; test_size?: number; cv_folds?: number }) {
    return this.request<Untyped>(
      `/api/v1/datasets/${datasetId}/ml/validate`,
      {
        method: "POST",
        body: JSON.stringify(config),
      },
      null
    );
  }

  async trainAutoML(datasetId: string, payload: {
    target_column: string;
    task_type?: string;
    test_size?: number;
    cv_folds?: number;
    algorithms?: string[];
    enable_tuning?: boolean;
    run_async?: boolean;
  }) {
    return this.request<Untyped>(
      `/api/v1/datasets/${datasetId}/ml/train`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      null,
      LONG_TIMEOUT_MS
    );
  }

  async getMlRuns(datasetId: string) {
    return this.request<any[]>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}/ml/runs`,
      { method: "GET" },
      []
    );
  }

  async getMlRunResults(runId: string) {
    return this.request<Untyped>(
      `/api/v1/ml/runs/${runId}/results`,
      { method: "GET" },
      null
    );
  }

  /** Models of the newest completed training run, or null when nothing has been trained. */
  async getLatestMlResults(datasetId: string): Promise<ApiResponse<Untyped>> {
    const runs = await this.getMlRuns(datasetId);
    const list: Untyped[] = Array.isArray(runs.data) ? runs.data : [];
    const latest = list
      .filter((run) => run.status === "completed")
      .sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)))[0];
    return latest ? this.getMlRunResults(latest.id) : { ...runs, data: null };
  }

  async getTrainedModels(workspaceId?: string) {
    const query = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : "";
    return this.request(
      `/api/v1/models${query}`,
      { method: "GET" },
      []
    );
  }

  async getTrainedModel(modelId: string) {
    return this.request(
      `/api/v1/models/${modelId}`,
      { method: "GET" },
      null
    );
  }

  async getModelEvaluations(modelId: string) {
    return this.request(
      `/api/v1/models/${modelId}/evaluations`,
      { method: "GET" },
      []
    );
  }

  async predictWithModel(modelId: string, records: Record<string, any>[]) {
    return this.request<Untyped>(
      `/api/v1/models/${modelId}/predict`,
      {
        method: "POST",
        body: JSON.stringify({ records }),
      },
      null,
      LONG_TIMEOUT_MS
    );
  }

  async trainModel(params: { datasetId: string; targetCol: string; algorithm: string }) {
    return this.trainAutoML(params.datasetId, {
      target_column: params.targetCol,
      algorithms: [params.algorithm],
    });
  }

  // ─── Module G: Anomaly Detection (Phase 8) ────────────────────

  async getAnomalySchema(datasetId: string) {
    return this.request<Untyped>(
      `/api/v1/datasets/${datasetId}/anomaly-detection/schema`,
      { method: "GET" },
      null
    );
  }

  async validateAnomalyConfig(datasetId: string, payload: {
    algorithm: string;
    selected_features?: string[];
    timestamp_column?: string;
    configuration?: Record<string, any>;
  }) {
    return this.request<Untyped>(
      `/api/v1/datasets/${datasetId}/anomaly-detection/validate`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      null
    );
  }

  async runAnomalyDetection(datasetId: string, payload: {
    algorithm: string;
    selected_features?: string[];
    timestamp_column?: string;
    configuration?: Record<string, any>;
    run_async?: boolean;
  }) {
    return this.request<Untyped>(
      `/api/v1/datasets/${datasetId}/anomaly-detection/run`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      null,
      LONG_TIMEOUT_MS
    );
  }

  async getAnomalyRuns(datasetId?: string, workspaceId?: string) {
    const params = new URLSearchParams();
    if (datasetId) params.append("dataset_id", datasetId);
    if (workspaceId) params.append("workspace_id", workspaceId);
    const query = params.toString() ? `?${params.toString()}` : "";
    return this.request(`/api/v1/anomaly-detection/runs${query}`, { method: "GET" }, []);
  }

  async getAnomalyRun(runId: string) {
    return this.request(`/api/v1/anomaly-detection/runs/${runId}`, { method: "GET" }, null);
  }

  async getAnomalyResults(runId: string, severity?: string, page = 1, pageSize = 50) {
    const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (severity && severity !== "all") params.append("severity", severity);
    return this.request(
      `/api/v1/anomaly-detection/runs/${runId}/results?${params.toString()}`,
      { method: "GET" },
      { run_id: runId, total_records: 0, page, page_size: pageSize, results: [] }
    );
  }

  async getAnomalyVisualization(runId: string) {
    return this.request<Untyped>(
      `/api/v1/anomaly-detection/runs/${runId}/visualization-data`,
      { method: "GET" },
      null
    );
  }

  async scanAnomalies(datasetId: string, method: string, contamination: number) {
    return this.runAnomalyDetection(datasetId, {
      algorithm: method.toLowerCase().replace(/ /g, "_"),
      configuration: { contamination },
      run_async: false,
    });
  }

  // ─── Module H: Forecasting (Phase 8) ───────────────────────────

  async getForecastingSchema(datasetId: string) {
    return this.request<Untyped>(
      `/api/v1/datasets/${datasetId}/forecasting/schema`,
      { method: "GET" },
      null
    );
  }

  async validateForecastingConfig(datasetId: string, payload: {
    timestamp_column: string;
    target_column: string;
    algorithm: string;
    frequency?: string;
    forecast_horizon?: number;
    explanatory_columns?: string[];
    configuration?: Record<string, any>;
  }) {
    return this.request<Untyped>(
      `/api/v1/datasets/${datasetId}/forecasting/validate`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      null
    );
  }

  async runForecasting(datasetId: string, payload: {
    timestamp_column: string;
    target_column: string;
    algorithm: string;
    frequency?: string;
    forecast_horizon?: number;
    explanatory_columns?: string[];
    configuration?: Record<string, any>;
    run_async?: boolean;
  }) {
    return this.request<Untyped>(
      `/api/v1/datasets/${datasetId}/forecasting/run`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      null,
      LONG_TIMEOUT_MS
    );
  }

  async getForecastingRuns(datasetId?: string, workspaceId?: string) {
    const params = new URLSearchParams();
    if (datasetId) params.append("dataset_id", datasetId);
    if (workspaceId) params.append("workspace_id", workspaceId);
    const query = params.toString() ? `?${params.toString()}` : "";
    return this.request(`/api/v1/forecasting/runs${query}`, { method: "GET" }, []);
  }

  async getForecastingRun(runId: string) {
    return this.request(`/api/v1/forecasting/runs/${runId}`, { method: "GET" }, null);
  }

  async getForecastingResults(runId: string, pointType?: string, page = 1, pageSize = 100) {
    const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (pointType) params.append("point_type", pointType);
    return this.request(
      `/api/v1/forecasting/runs/${runId}/results?${params.toString()}`,
      { method: "GET" },
      { run_id: runId, total_points: 0, page, page_size: pageSize, results: [] }
    );
  }

  async getForecastingMetrics(runId: string) {
    return this.request(
      `/api/v1/forecasting/runs/${runId}/metrics`,
      { method: "GET" },
      { evaluation_metrics: {}, model_metadata: {} }
    );
  }

  async getForecastingVisualization(runId: string) {
    return this.request<Untyped>(
      `/api/v1/forecasting/runs/${runId}/visualization-data`,
      { method: "GET" },
      null
    );
  }

  async generateForecast(datasetId: string, horizonDays: number, model: string) {
    return this.runForecasting(datasetId, {
      timestamp_column: "date",
      target_column: "value",
      algorithm: model.toLowerCase().includes("arima") ? "arima" : "naive",
      forecast_horizon: horizonDays,
      run_async: false,
    });
  }

  // ─── Module I: AI Insights & Ask Data (Phase 9) ──────────────

  async getAiProviderStatus() {
    return this.request<Untyped>(
      "/api/v1/ai/providers/status",
      { method: "GET" },
      null
    );
  }

  async getAiConfiguration() {
    return this.request<Untyped>(
      "/api/v1/ai/configuration",
      { method: "GET" },
      null
    );
  }

  async askData(
    question: string,
    datasetId: string,
    conversationId?: string,
    preferredProvider?: string
  ) {
    return this.request<Untyped>(
      `/api/v1/datasets/${datasetId}/ask`,
      {
        method: "POST",
        body: JSON.stringify({
          question,
          conversation_id: conversationId,
          preferred_provider: preferredProvider,
        }),
      },
      null,
      LONG_TIMEOUT_MS
    );
  }

  async getConversations(workspaceId: string, datasetId?: string) {
    const params = new URLSearchParams({ workspace_id: workspaceId });
    if (datasetId) params.append("dataset_id", datasetId);
    return this.request(
      `/api/v1/ai/conversations?${params.toString()}`,
      { method: "GET" },
      []
    );
  }

  async getConversation(conversationId: string): Promise<ApiResponse<Untyped>> {
    return this.request(
      `/api/v1/ai/conversations/${conversationId}`,
      { method: "GET" },
      null
    );
  }

  async createConversation(workspaceId: string, datasetId?: string, title?: string) {
    return this.request<Untyped>(
      `/api/v1/ai/conversations?workspace_id=${workspaceId}`,
      {
        method: "POST",
        body: JSON.stringify({ dataset_id: datasetId, title }),
      },
      null
    );
  }

  async deleteConversation(conversationId: string) {
    return this.request(
      `/api/v1/ai/conversations/${conversationId}`,
      { method: "DELETE" },
      null
    );
  }

  async generateDatasetInsights(datasetId: string, preferredProvider?: string) {
    return this.request<AIInsightItem[]>(
      `/api/v1/datasets/${datasetId}/ai-insights/generate`,
      {
        method: "POST",
        body: JSON.stringify({ preferred_provider: preferredProvider }),
      },
      [],
      LONG_TIMEOUT_MS
    );
  }

  async getDatasetInsights(datasetId: string, category?: string) {
    const params = category ? `?category=${category}` : "";
    return this.request(
      `/api/v1/datasets/${datasetId}/ai-insights${params}`,
      { method: "GET" },
      []
    );
  }

  async generateExecutiveSummary(datasetId: string, summaryType = "executive", preferredProvider?: string) {
    return this.request<Untyped>(
      `/api/v1/datasets/${datasetId}/executive-summary/generate`,
      {
        method: "POST",
        body: JSON.stringify({ summary_type: summaryType, preferred_provider: preferredProvider }),
      },
      null,
      LONG_TIMEOUT_MS
    );
  }

  async getLatestExecutiveSummary(datasetId: string, summaryType?: string) {
    const params = summaryType ? `?summary_type=${summaryType}` : "";
    return this.request(
      `/api/v1/datasets/${datasetId}/executive-summary${params}`,
      { method: "GET" },
      null
    );
  }

  // ─── Module J: Jobs ────────────────────────────────────────────

  async getJobs(workspaceId?: string): Promise<ApiResponse<BackgroundJob[]>> {
    const query = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : "";
    const res = await this.request<Untyped>(`/api/v1/jobs${query}`, { method: "GET" }, { items: [] });
    const statuses: Record<string, BackgroundJob["status"]> = {
      queued: "Queued", running: "Running", completed: "Success", failed: "Failed", cancelled: "Cancelled",
    };
    const types: Record<string, string> = {
      workflow: "Workflow", machine_learning: "Model training", anomaly_detection: "Anomaly detection",
      forecasting: "Forecasting", report: "Report", etl: "ETL",
    };
    const data = (res.data.items || []).map((job: Untyped) => ({
      id: job.id,
      name: job.name,
      type: types[job.kind] || job.kind,
      status: statuses[job.status] || job.status,
      startedAt: new Date(job.started_at || job.created_at).toLocaleString(),
      duration: job.duration_seconds == null ? "" : `${Number(job.duration_seconds).toFixed(1)} s`,
      dataset: job.dataset_name || "",
      logSummary: job.error || "",
    }));
    return { ...res, data };
  }

  // ─── Module K: Reports, Exports & Scheduled Reporting (Phase 10) ───

  async getReports(workspaceId: string, params?: { report_type?: string; status?: string; page?: number; page_size?: number }) {
    const q = new URLSearchParams();
    if (params?.report_type) q.set("report_type", params.report_type);
    if (params?.status) q.set("status", params.status);
    if (params?.page) q.set("page", String(params.page));
    if (params?.page_size) q.set("page_size", String(params.page_size));
    const qs = q.toString() ? `?${q.toString()}` : "";

    return this.request<{ items: ReportItem[]; total: number; page: number; page_size: number }>(
      `/api/v1/workspaces/${workspaceId}/reports${qs}`,
      { method: "GET" },
      { items: [], total: 0, page: 1, page_size: 20 }
    );
  }

  async getReport(workspaceId: string, reportId: string) {
    return this.request<ReportItem>(
      `/api/v1/workspaces/${workspaceId}/reports/${reportId}`,
      { method: "GET" },
      null as any
    );
  }

  async createReport(workspaceId: string, payload: any) {
    return this.request<ReportItem>(
      `/api/v1/workspaces/${workspaceId}/reports`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      null as any
    );
  }

  async updateReport(workspaceId: string, reportId: string, payload: any) {
    return this.request<ReportItem>(
      `/api/v1/workspaces/${workspaceId}/reports/${reportId}`,
      {
        method: "PATCH",
        body: JSON.stringify(payload),
      },
      null as any
    );
  }

  async deleteReport(workspaceId: string, reportId: string) {
    return this.request<null>(
      `/api/v1/workspaces/${workspaceId}/reports/${reportId}`,
      { method: "DELETE" },
      null
    );
  }

  async generateReport(workspaceId: string, reportId: string, outputFormat?: string) {
    return this.request<ReportStatusData>(
      `/api/v1/workspaces/${workspaceId}/reports/${reportId}/generate`,
      {
        method: "POST",
        body: JSON.stringify(outputFormat ? { output_format: outputFormat } : {}),
      },
      null as any
    );
  }

  async getReportStatus(workspaceId: string, reportId: string) {
    return this.request<ReportStatusData>(
      `/api/v1/workspaces/${workspaceId}/reports/${reportId}/status`,
      { method: "GET" },
      null as any
    );
  }

  async getReportPreview(workspaceId: string, reportId: string) {
    return this.request<ReportPreviewData>(
      `/api/v1/workspaces/${workspaceId}/reports/${reportId}/preview`,
      { method: "GET" },
      null as any
    );
  }

  getReportDownloadUrl(workspaceId: string, reportId: string): string {
    return `${this.baseUrl}/api/v1/workspaces/${workspaceId}/reports/${reportId}/download`;
  }

  /** Several finished reports as one ZIP file. */
  getReportsArchiveUrl(workspaceId: string, reportIds: string[]): string {
    const query = reportIds.map((id) => `ids=${encodeURIComponent(id)}`).join("&");
    return `${this.baseUrl}/api/v1/workspaces/${workspaceId}/reports/archive?${query}`;
  }

  async getReportVersions(workspaceId: string, reportId: string) {
    return this.request<{ items: ReportVersionItem[]; total: number }>(
      `/api/v1/workspaces/${workspaceId}/reports/${reportId}/versions`,
      { method: "GET" },
      { items: [], total: 0 }
    );
  }

  getReportVersionDownloadUrl(workspaceId: string, reportId: string, version: number): string {
    return `${this.baseUrl}/api/v1/workspaces/${workspaceId}/reports/${reportId}/versions/${version}/download`;
  }

  async getReportSchedules(workspaceId: string, reportId: string) {
    return this.request<{ items: ReportScheduleItem[]; total: number }>(
      `/api/v1/workspaces/${workspaceId}/reports/${reportId}/schedules`,
      { method: "GET" },
      { items: [], total: 0 }
    );
  }

  async createReportSchedule(workspaceId: string, reportId: string, payload: any) {
    return this.request<ReportScheduleItem>(
      `/api/v1/workspaces/${workspaceId}/reports/${reportId}/schedules`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      null as any
    );
  }

  async updateReportSchedule(workspaceId: string, scheduleId: string, payload: any) {
    return this.request<ReportScheduleItem>(
      `/api/v1/workspaces/${workspaceId}/schedules/${scheduleId}`,
      {
        method: "PATCH",
        body: JSON.stringify(payload),
      },
      null as any
    );
  }

  async deleteReportSchedule(workspaceId: string, scheduleId: string) {
    return this.request<null>(
      `/api/v1/workspaces/${workspaceId}/schedules/${scheduleId}`,
      { method: "DELETE" },
      null
    );
  }

  async triggerReportSchedule(workspaceId: string, scheduleId: string) {
    return this.request<ReportStatusData>(
      `/api/v1/workspaces/${workspaceId}/schedules/${scheduleId}/trigger`,
      { method: "POST" },
      null as any
    );
  }

  // ─── Phase 11: SaaS Subscriptions, Usage Metering & Billing ────

  async getBillingPlans(): Promise<ApiResponse<{ items: BillingPlanItem[] }>> {
    return this.request<{ items: BillingPlanItem[] }>(
      "/api/v1/billing/plans",
      { method: "GET" },
      { items: [] }
    );
  }

  async getWorkspaceBilling(workspaceId: string): Promise<ApiResponse<BillingSummaryData>> {
    return this.request<BillingSummaryData>(
      `/api/v1/workspaces/${workspaceId}/billing`,
      { method: "GET" },
      null as any
    );
  }

  async getWorkspaceUsage(workspaceId: string): Promise<ApiResponse<WorkspaceUsageData>> {
    return this.request<WorkspaceUsageData>(
      `/api/v1/workspaces/${workspaceId}/billing/usage`,
      { method: "GET" },
      null as any
    );
  }

  async createCheckoutSession(
    workspaceId: string,
    planSlug: string,
    successUrl?: string,
    cancelUrl?: string
  ): Promise<ApiResponse<CheckoutSessionResult>> {
    return this.request<CheckoutSessionResult>(
      `/api/v1/workspaces/${workspaceId}/billing/checkout`,
      {
        method: "POST",
        body: JSON.stringify({
          plan_slug: planSlug,
          success_url: successUrl,
          cancel_url: cancelUrl,
        }),
      },
      null as any
    );
  }

  async createPortalSession(
    workspaceId: string,
    returnUrl?: string
  ): Promise<ApiResponse<PortalSessionResult>> {
    return this.request<PortalSessionResult>(
      `/api/v1/workspaces/${workspaceId}/billing/portal`,
      {
        method: "POST",
        body: JSON.stringify({
          return_url: returnUrl,
        }),
      },
      null as any
    );
  }

  async changeSubscriptionPlan(
    workspaceId: string,
    planSlug: string
  ): Promise<ApiResponse<BillingSubscriptionItem>> {
    return this.request<BillingSubscriptionItem>(
      `/api/v1/workspaces/${workspaceId}/billing/change-plan`,
      {
        method: "POST",
        body: JSON.stringify({
          plan_slug: planSlug,
        }),
      },
      null as any
    );
  }

  async cancelSubscription(workspaceId: string): Promise<ApiResponse<BillingSubscriptionItem>> {
    return this.request<BillingSubscriptionItem>(
      `/api/v1/workspaces/${workspaceId}/billing/cancel`,
      {
        method: "POST",
      },
      null as any
    );
  }

  async reconcileUsage(
    workspaceId: string
  ): Promise<ApiResponse<{ status: string; reconciled: Record<string, number> }>> {
    return this.request<{ status: string; reconciled: Record<string, number> }>(
      `/api/v1/workspaces/${workspaceId}/billing/reconcile`,
      {
        method: "POST",
      },
      null as any
    );
  }

  getDatasetExportCsvUrl(workspaceId: string, datasetId: string): string {
    return `${this.baseUrl}/api/v1/workspaces/${workspaceId}/datasets/${datasetId}/export/csv`;
  }

  async downloadFile(url: string, fallbackFilename: string): Promise<{ success: boolean; message?: string }> {
    try {
      const res = await fetch(url, {
        method: "GET",
        credentials: "include",
      });
      if (!res.ok) {
        let message = `Download failed (HTTP ${res.status})`;
        try {
          const errJson = await res.json();
          if (errJson?.detail) {
            message = typeof errJson.detail === "string" ? errJson.detail : message;
          }
        } catch {
          // ignore non-JSON error body
        }
        return { success: false, message };
      }

      const blob = await res.blob();
      let filename = fallbackFilename;
      const disp = res.headers.get("Content-Disposition") || res.headers.get("content-disposition");
      if (disp) {
        const utf8Match = disp.match(/filename\*=UTF-8''([^;\s]+)/i);
        const plainMatch = disp.match(/filename="?([^";\n]+)"?/i);
        if (utf8Match?.[1]) {
          filename = decodeURIComponent(utf8Match[1]);
        } else if (plainMatch?.[1]) {
          filename = plainMatch[1];
        }
      }

      const blobUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = blobUrl;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
      return { success: true };
    } catch {
      return {
        success: false,
        message: UNREACHABLE,
      };
    }
  }

  // ─── Analytics workflow & executive summary ─────────────────────────────────

  private workflowUrl(datasetId: string, path: string): string {
    return `/api/v1/datasets/${encodeURIComponent(datasetId)}/workflow/${path}`;
  }

  async getWorkflowOptions(datasetId: string) {
    return this.request<WorkflowOptions | null>(this.workflowUrl(datasetId, "options"), { method: "GET" }, null, LONG_TIMEOUT_MS);
  }

  async getWorkflowRuns(datasetId: string) {
    return this.request<WorkflowRun[]>(this.workflowUrl(datasetId, "executions"), { method: "GET" }, []);
  }

  async getWorkflowRun(datasetId: string, runId: string) {
    return this.request<WorkflowRun | null>(this.workflowUrl(datasetId, `executions/${runId}`), { method: "GET" }, null);
  }

  async startWorkflow(datasetId: string, config: WorkflowConfig) {
    return this.request<WorkflowRun | null>(
      this.workflowUrl(datasetId, "executions"), { method: "POST", body: JSON.stringify(config) }, null, LONG_TIMEOUT_MS
    );
  }

  async retryWorkflowPhase(datasetId: string, runId: string, phase: string) {
    return this.request<WorkflowRun | null>(
      this.workflowUrl(datasetId, `executions/${runId}/phases/${phase}/retry`), { method: "POST" }, null
    );
  }

  async getWorkflowSummary(datasetId: string, runId: string) {
    return this.request<WorkflowSummaryResult | null>(
      this.workflowUrl(datasetId, `executions/${runId}/summary`), { method: "GET" }, null
    );
  }

  getWorkflowSummaryExportUrl(datasetId: string, runId: string, format: "pdf" | "xlsx"): string {
    return this.baseUrl + this.workflowUrl(datasetId, `executions/${runId}/summary/export?format=${format}`);
  }

  // ─── Phase 12: Auth Session & Notifications ─────────────────────────────────

  async getCurrentProfile(): Promise<ApiResponse<AuthUserProfile | null>> {
    return this.request<AuthUserProfile | null>("/api/v1/auth/me", { method: "GET" }, null);
  }

  async logout(): Promise<ApiResponse<{ message: string } | null>> {
    return this.request<{ message: string } | null>(
      "/api/v1/auth/logout",
      { method: "POST" },
      null
    );
  }

  async getNotifications(params?: {
    workspaceId?: string;
    unreadOnly?: boolean;
    page?: number;
    pageSize?: number;
  }): Promise<ApiResponse<NotificationListData>> {
    const query = new URLSearchParams();
    if (params?.unreadOnly) query.set("unread_only", "true");
    if (params?.page) query.set("page", String(params.page));
    if (params?.pageSize) query.set("page_size", String(params.pageSize));
    const qs = query.toString();
    const base = params?.workspaceId
      ? `/api/v1/workspaces/${params.workspaceId}/notifications`
      : "/api/v1/notifications";
    const endpoint = qs ? `${base}?${qs}` : base;

    return this.request<NotificationListData>(
      endpoint,
      { method: "GET" },
      { items: [], total: 0, page: 1, page_size: 20, total_pages: 1, unread_count: 0 }
    );
  }

  async getUnreadNotificationCount(
    workspaceId?: string
  ): Promise<ApiResponse<{ unread_count: number }>> {
    const endpoint = workspaceId
      ? `/api/v1/workspaces/${workspaceId}/notifications/unread-count`
      : "/api/v1/notifications/unread-count";
    return this.request<{ unread_count: number }>(
      endpoint,
      { method: "GET" },
      { unread_count: 0 }
    );
  }

  async markNotificationRead(
    notificationId: string,
    workspaceId?: string
  ): Promise<ApiResponse<{ updated_count: number; notification?: NotificationItem | null } | null>> {
    const endpoint = workspaceId
      ? `/api/v1/workspaces/${workspaceId}/notifications/${notificationId}/read`
      : `/api/v1/notifications/${notificationId}/read`;
    return this.request<{ updated_count: number; notification?: NotificationItem | null } | null>(
      endpoint,
      { method: "PATCH" },
      null
    );
  }

  async markAllNotificationsRead(
    workspaceId?: string
  ): Promise<ApiResponse<{ updated_count: number } | null>> {
    const endpoint = workspaceId
      ? `/api/v1/workspaces/${workspaceId}/notifications/read-all`
      : "/api/v1/notifications/read-all";
    return this.request<{ updated_count: number } | null>(
      endpoint,
      { method: "POST" },
      null
    );
  }

  async getNotificationPreferences(): Promise<ApiResponse<NotificationPreferencesItem | null>> {
    return this.request<NotificationPreferencesItem | null>(
      "/api/v1/notifications/preferences",
      { method: "GET" },
      null
    );
  }

  async updateNotificationPreferences(
    updates: Partial<
      Pick<
        NotificationPreferencesItem,
        | "email_notifications"
        | "in_app_notifications"
        | "billing_notifications"
        | "job_notifications"
        | "report_notifications"
      >
    >
  ): Promise<ApiResponse<NotificationPreferencesItem | null>> {
    return this.request<NotificationPreferencesItem | null>(
      "/api/v1/notifications/preferences",
      {
        method: "PATCH",
        body: JSON.stringify(updates),
      },
      null
    );
  }
}

export const analyticsApi = new AnalyticsApiClient();
