# Lumina Analytics — System Architecture & Blueprint

**Version:** 1.0 (Phase 1 Foundation)  
**Author:** Software Architect & Frontend Specialist  
**Status:** Approved & Implemented  

---

## 1. System Context & Overview

Lumina Analytics is an AI-powered, cloud-native, offline-capable Big Data Intelligence and Medallion Lakehouse platform. It delivers automated data quality profiling, Bronze → Silver → Gold ETL processing, statistical analysis, interactive exploratory visualizations, machine learning (regression, classification, clustering, time-series forecasting), anomaly detection, and evidence-grounded AI explanations.

```
┌─────────────────────────────────────────────────────────────┐
│                      Web Browser Client                     │
│                (Desktop, Tablet, Mobile)                   │
└──────────────────────────────┬──────────────────────────────┘
                               │ HTTPS / JSON
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                 Next.js App Router (Frontend)               │
│  - Presentation layer, layout, responsive design tokens    │
│  - Static & Server Components by default                    │
│  - Client Components for interactive UI (Accordions, Nav)   │
│  - Typed contracts for config, navigation, and API schemas  │
└──────────────────────────────┬──────────────────────────────┘
                               │ REST / OpenAPI (/api/v1)
                               ▼
┌─────────────────────────────────────────────────────────────┐
│             FastAPI Backend Services (Python Core)          │
│  - Authentication & RBAC (OWNER, ADMIN, MEMBER, VIEWER)     │
│  - Tenant isolation and workspace management                │
│  - Deterministic analytics engines (NumPy, SciPy, scikit)   │
│  - PySpark runtime for distributed big-data operations      │
│  - Optional Google Gemini AI service with evidence audit   │
└──────────────────────────────┬──────────────────────────────┘
                               │
            ┌──────────────────┴──────────────────┐
            ▼                                     ▼
┌───────────────────────────┐         ┌───────────────────────────┐
│     Metadata Database     │         │   Lakehouse Data Store    │
│  PostgreSQL (Production)  │         │  Local FS / MinIO / S3    │
│  SQLite (Local Dev)       │         │  Bronze / Silver / Gold   │
└───────────────────────────┘         └───────────────────────────┘
```

---

## 2. Component Organization (Frontend Phase 1)

```
d:/Projects/V 2 Lumina/
├── app/
│   ├── layout.tsx             # Root layout with fonts, metadata, and LayoutShell
│   ├── page.tsx               # Landing page aggregating all 7 sections
│   ├── globals.css            # Centralized design tokens and accessibility styles
│   ├── sign-in/page.tsx       # Sign In page (two-column desktop, single-column mobile)
│   ├── sign-up/page.tsx       # Sign Up page (account creation, plan param, strength meter)
│   ├── forgot-password/page.tsx # Password recovery page
│   ├── terms/page.tsx         # Platform governance terms of service
│   ├── privacy/page.tsx       # Platform privacy policy & tenant isolation standards
│   ├── auth/                  # Backward-compatible redirects (/signin -> /sign-in, /register -> /sign-up)
│   └── dashboard/page.tsx     # Honest Phase 3 workspace placeholder
├── components/
│   ├── layout/
│   │   ├── brand-logo.tsx     # Reusable vector brand mark
│   │   ├── site-header.tsx    # Sticky accessible header with desktop nav & CTAs
│   │   ├── site-footer.tsx    # Honest platform footer with navigation & badges
│   │   └── mobile-navigation.tsx # Keyboard & touch accessible mobile slide-over
│   ├── landing/
│   │   ├── hero-section.tsx   # Headline, CTAs, capability proof, dashboard preview
│   │   ├── dashboard-preview.tsx # Authentic analytics preview (KPIs, Chart, Lakehouse)
│   │   ├── feature-grid.tsx   # 6 platform capabilities with typed cards
│   │   ├── workflow-section.tsx # 5-step pipeline lifecycle (horizontal/stacked)
│   │   ├── lakehouse-section.tsx # Bronze -> Silver -> Gold medallion architecture
│   │   ├── ai-trust-section.tsx # Analytical integrity (math engine vs AI narrator)
│   │   ├── pricing-section.tsx # Starter, Professional, Enterprise plans with quotas
│   │   └── faq-section.tsx    # Accessible accordion FAQ
│   ├── auth/
│   │   ├── auth-layout.tsx    # Two-column desktop / single-column mobile auth wrapper
│   │   ├── auth-brand-panel.tsx # Left visual panel with medallion architecture preview
│   │   ├── auth-form-field.tsx # Accessible field container with aria-live error announcer
│   │   ├── password-input.tsx # Accessible password field with show/hide toggle (44px tap target)
│   │   ├── password-strength.tsx # 4-level visual strength indicator & requirement checklist
│   │   ├── sign-in-form.tsx   # Sign-in form with validation, remember me, & FastAPI integration
│   │   ├── sign-up-form.tsx   # Sign-up form with name, email, password, plan detection, & terms
│   │   └── forgot-password-form.tsx # Password recovery form with email instructions
│   └── ui/
│       ├── button.tsx         # Accessible button with 44px min tap targets & focus rings
│       ├── badge.tsx          # Status badges with color-contrast compliance
│       ├── card.tsx           # Reusable enterprise glass card container
│       ├── accordion.tsx      # Accessible keyboard-operable accordion
│       ├── input.tsx          # Accessible form input with focus ring & error border
│       ├── label.tsx          # Form label with optional required asterisk
│       └── checkbox.tsx       # Custom accessible checkbox with check icon
├── lib/
│   ├── auth/
│   │   ├── auth-types.ts      # Typed user profiles, auth credentials, and responses
│   │   ├── auth-schemas.ts    # Client-side input validation and strength scoring
│   │   └── auth-service.ts    # Production client targeting FastAPI /api/v1/auth/* endpoints
│   ├── constants/
│   │   ├── site-config.ts     # Navigation links, metadata, brand details
│   │   ├── features.ts        # Typed feature specs (no hardcoded JSX)
│   │   ├── pricing.ts         # Centralized typed plan limits & quotas
│   │   ├── workflow.ts        # 5-step pipeline sequence
│   │   ├── lakehouse.ts       # Bronze, Silver, Gold stage definitions
│   │   └── faq.ts             # Grounded FAQ Q&As
│   └── utils.ts               # Class merging (clsx + tailwind-merge)
└── types/
    └── next-shims.d.ts        # TypeScript typings
```

---

## 3. Technology Stack & Tradeoff Justifications

1. **Next.js App Router (16.4 / React 19):** Modern React Server Components architecture eliminating unnecessary client JavaScript payload while enabling instantaneous static pre-rendering.
2. **Tailwind CSS v4:** Modern utility CSS system using centralized CSS variables and modern tokens.
3. **Lucide React:** Consistent, lightweight, accessible icon set with explicit `aria-hidden` attributes for decorative icons.
4. **TypeScript (Strict Mode):** Type safety across all data structures, constants, and component interfaces.

---

## 4. Grounding & Anti-Hallucination Guarantees

- **No Fabricated Data:** Illustrative values in dashboard previews are explicitly marked as "Sample Interactive Data" or "Demo Model".
- **Deterministic Math Engine:** Explicitly documented that numerical values, p-values, R², and correlations are computed by NumPy/SciPy/PySpark, not invented by an LLM.
- **Offline Capable:** Clarified that core local analytics operate without requiring a third-party AI API key.
- **Real Authentication Contracts:** Forms validate real input rules (format, strength, terms acceptance) and dispatch to real FastAPI endpoints (`/api/v1/auth/*`) with `credentials: "include"`. If the backend is offline, an informative network notice is rendered—no fake token fabrication or unauthorized redirects to protected dashboards occur.
- **Accessible & Tested:** All routes compile cleanly (code 0), meet WCAG AA standards, support keyboard navigation, announce errors via `aria-live`, and maintain 44px min touch targets.

---

## 5. Backend Phase 5: ETL & Data Transformation Engine

```
┌─────────────────────────────────────────────────────────────┐
│                       Client Request                        │
│          (/api/v1/etl/pipelines, /validate, /preview, /runs)│
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                 FastAPI ETL Routing & RBAC                  │
│  - Multi-tenant workspace validation & RBAC capabilities    │
│  - Input Pydantic schema validation                         │
└──────────────────────────────┬──────────────────────────────┘
                               │
        ┌──────────────────────┼──────────────────────┐
        ▼                      ▼                      ▼
┌──────────────┐       ┌──────────────┐       ┌──────────────┐
│  Validation  │       │   Preview    │       │ Job Executor │
│    Engine    │       │    Engine    │       │ (Background) │
│ - Dry-run    │       │ - Bounded    │       │ - Queue/Run  │
│ - Schema sim │       │   sample (N) │       │ - Step track │
│ - Security   │       │ - Non-persist│       │ - Atomic pub │
└──────────────┘       └──────────────┘       └───────┬──────┘
                                                      │
                                                      ▼
                                       ┌──────────────────────────────┐
                                       │     Transformation Core      │
                                       │  - Columns: select/rename/   │
                                       │    drop/reorder/derived(AST) │
                                       │  - Cleaning: missing values, │
                                       │    type casting, dedup, text │
                                       │  - Numeric: scale, clip, bin │
                                       │  - Filter, Sort, Aggregation │
                                       │  - Tenant-safe Joins (same WS│
                                       └──────────────┬───────────────┘
                                                      │
                                                      ▼
                                       ┌──────────────────────────────┐
                                       │  Medallion Lakehouse Store   │
                                       │  - Bronze: Immutable Source  │
                                       │  - Silver/Gold: Standardized │
                                       │    Parquet + Parent Lineage  │
                                       └──────────────────────────────┘
```

### Non-Functional Requirements & Safeguards (NFRs)
- **Max Steps per Pipeline:** 50 steps (`ETL_MAX_STEPS`).
- **Max Preview Rows:** 100 rows (`ETL_MAX_PREVIEW_ROWS`).
- **In-Memory Size Limit:** 512 MB (`ETL_MAX_MEMORY_MB`).
- **Execution Timeout:** 300 seconds (`ETL_TIMEOUT_SECONDS`).
- **Max Grouping Cardinality:** 100,000 distinct groups (`ETL_MAX_GROUPING_CARDINALITY`).
- **Max Join Expansion Ratio:** 10.0x row expansion ceiling (`ETL_MAX_JOIN_EXPANSION_RATIO`).
- **Code Execution Defense:** Strictly prohibited `eval`, `exec`, or dynamic imports. Derived column calculation uses a restricted AST parsing tree with an allowed operator whitelist.
- **Tenant Isolation:** Every dataset read or join must belong to the active workspace. Cross-workspace attempts return HTTP 404 to eliminate cross-tenant resource enumeration.

---

## 6. Backend Phase 8: Anomaly Detection & Time-Series Forecasting Subsystems

Phase 8 introduces enterprise-grade anomaly detection and chronological time-series forecasting engines designed for big data datasets adhering to the Medallion Lakehouse architecture.

### A. Anomaly Detection Engine

```
┌─────────────────────────────────────────────────────────────┐
│                    Client Request / UI                      │
│     (/api/v1/datasets/{id}/anomaly-detection/schema, run)   │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│               FastAPI Anomaly Routing & RBAC                │
│  - Workspace ownership and tenant isolation                 │
│  - RBAC capabilities: ANOMALY_RUN, ANOMALY_VIEW             │
│  - Pydantic schema validation & eligible feature filter     │
└──────────────────────────────┬──────────────────────────────┘
                               │
        ┌──────────────────────┴──────────────────────┐
        ▼                                             ▼
┌──────────────────────────────┐       ┌──────────────────────────────┐
│       Dataset Validator      │       │     Algorithm Selector       │
│ - Numerical column discovery │       │ - Statistical: Z-Score,      │
│ - Constant & zero-std filter │       │   Modified Z (MAD), IQR,     │
│ - Timestamp identification   │       │   Rolling Preceding Window   │
│ - Missing value handling     │       │ - ML: Isolation Forest,      │
└──────────────┬───────────────┘       │   Local Outlier Factor (LOF),│
               │                       │   One-Class SVM              │
               │                       │ - Advanced: DBSCAN, Ensemble │
               │                       └──────────────┬───────────────┘
               ▼                                      ▼
┌─────────────────────────────────────────────────────────────┐
│                     Execution Engine                        │
│  - Standardized feature scaling (StandardScaler / Robust)   │
│  - Normalized Anomaly Scores [0.0, 1.0]                     │
│  - Feature contribution decomposition via deviation ratios  │
│  - Documented severity scoring (high >= 0.8, med >= 0.5)    │
│  - Synchronous or Background Job dispatch                   │
└──────────────────────────────┬──────────────────────────────┘
                               │
        ┌──────────────────────┴──────────────────────┐
        ▼                                             ▼
┌──────────────────────────────┐       ┌──────────────────────────────┐
│  Lakehouse Storage (Parquet) │       │   PostgreSQL Metadata & DB   │
│ - Complete scored dataset    │       │ - AnomalyDetectionRun record │
│ - Partitioned artifact path  │       │ - Top 500 flagged records    │
│   workspace/anomalies/{run}  │       │ - AnomalyResultRecord rows   │
└──────────────────────────────┘       └──────────────────────────────┘
```

#### Supported Anomaly Detection Algorithms
1. **Z-Score (Standardized Residual)**: Assumes normal distribution; flags $|z| > \tau$ (default: 3.0); handles $\sigma = 0$ safely.
2. **Modified Z-Score (MAD)**: Robust to extreme outliers; uses median and median absolute deviation $0.6745 \cdot |x - \text{median}| / \text{MAD}$; threshold defaults to 3.5.
3. **Interquartile Range (IQR)**: Non-parametric; bounds $[Q_1 - k \cdot \text{IQR}, Q_3 + k \cdot \text{IQR}]$ with multiplier $k=1.5$.
4. **Rolling Statistical Thresholds**: Time-aware anomaly detection; rolling mean and standard deviation shifted by 1 ($t-1$) to prevent spike self-masking in the rolling window.
5. **Isolation Forest**: Tree ensemble isolating observations; anomaly score derived from average path length; configurable contamination parameter.
6. **Local Outlier Factor (LOF)**: Density-based local reachability distance; detects anomalies relative to neighborhood density (`novelty=False` for dataset scans).
7. **One-Class SVM**: Non-linear kernel boundary via RBF; detects boundary points in high-dimensional feature spaces.
8. **DBSCAN**: Core-distance clustering identifying noise cluster points (label -1) as anomalies.
9. **Ensemble Detection**: Combines normalized scores from multiple methods (Isolation Forest, LOF, Robust Z-Score) using average or maximum voting.

---

### B. Time-Series Forecasting Engine

```
┌─────────────────────────────────────────────────────────────┐
│                    Client Request / UI                      │
│       (/api/v1/datasets/{id}/forecasting/schema, run)       │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│              FastAPI Forecasting Routing & RBAC             │
│  - Workspace tenant isolation and permission check          │
│  - RBAC capabilities: FORECAST_RUN, FORECAST_VIEW           │
│  - Parameter & horizon validation                           │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│               Time-Series Preprocessing Pipeline            │
│  - Chronological timestamp sorting                          │
│  - Frequency inference: Hourly (H), Daily (D), Weekly (W),  │
│    Monthly (M), Quarterly (Q)                               │
│  - Duplicate timestamp resolution (mean / sum / last)       │
│  - Regular frequency resampling                             │
│  - Missing value imputation: Linear, forward fill, median   │
│  - Zero lookahead leakage: transforms fit on training only  │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│              Chronological Evaluation Split                 │
│  - Preserves sequence: Train (70%) → Val (15%) → Test (15%) │
│  - Zero shuffling to guarantee realistic temporal validation│
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                   Forecasting Model Core                    │
│  - Baseline Models: Naive, Seasonal Naive, Moving Average   │
│  - Statistical Models: Exponential Smoothing (Holt-Winters),│
│    ARIMA / SARIMA (via statsmodels)                         │
│  - Machine Learning: Random Forest & Gradient Boosting      │
│    * Leak-free lags (t-1, t-2, t-7, t-30)                   │
│    * Shifted rolling stats (mean, std, min, max)            │
│    * Calendar features (dayofweek, month, quarter, day)     │
│    * Iterative recursive multi-step autoregressive rollout  │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│               Evaluation & Prediction Intervals             │
│  - Metrics: MAE, MSE, RMSE, R², sMAPE, safe MAPE            │
│  - Naive baseline benchmark comparison                      │
│  - 95% Prediction Intervals (expanding empirical residual   │
│    variance envelope or model-native standard errors)       │
└──────────────────────────────┬──────────────────────────────┘
                               │
        ┌──────────────────────┴──────────────────────┐
        ▼                                             ▼
┌──────────────────────────────┐       ┌──────────────────────────────┐
│  Lakehouse Storage (Parquet) │       │   PostgreSQL Metadata & DB   │
│ - Historical + Forecast rows │       │ - ForecastRun record         │
│ - Lower & upper bounds       │       │ - ForecastResultRecord rows  │
│ - Point type tags            │       │ - Evaluation metrics & meta  │
└──────────────────────────────┘       └──────────────────────────────┘
```

#### Non-Functional Safeguards & Resource Limits
- **Max Forecast Horizon:** 365 periods (prevent runaway compute or unrealistic projections).
- **Max Anomaly Observations In-Memory:** 500,000 observations per run.
- **Top Flagged Relational Records:** Maximum 500 records saved to relational DB table for instantaneous dashboard responsiveness; complete 100% anomaly dataset persisted to Silver/Gold Parquet Lakehouse artifact.
- **Zero Lookahead Leakage:** Preprocessors and scalers fit strictly on historical training splits before generating validation/test transformations or recursive rolling forecasts.
- **Zero/Near-Zero Variance Protection:** Algorithms fall back safely when feature standard deviation is 0 without zero-division exceptions.

---

## 7. Backend Phase 9: AI Insights, Ask Data, and Evidence-Grounded AI Intelligence

Phase 9 introduces a hybrid AI architecture that couples deterministic programmatic analytics with an evidence-grounded AI explanation layer.

### A. Hybrid AI Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Client User Request                    │
│     (/api/v1/datasets/{id}/ask, /ai-insights, /summary)     │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                 FastAPI AI Routing & Security               │
│  - Workspace ownership verification & tenant isolation      │
│  - RBAC capabilities: AI_CHAT, AI_INSIGHT_*, AI_SUMMARY_*   │
│  - Prompt sanitization & untrusted input defense            │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│          Controlled Intent Parser & Query Planner           │
│  - Natural language intent extraction (keyword/regex/LLM)   │
│  - Strictly allowlisted analytical operations:              │
│    * describe_dataset, column_summary, aggregate, filter,   │
│      correlation, ranking, get_ml/anomaly/forecast_summary  │
│  - Schema & Column Validation (reject unverified fields)    │
│  - ZERO raw code execution (no eval, no exec, no raw SQL)   │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│          Layer 1: Programmatic Analytics Engine             │
│  - Executes verified calculations on Parquet/DataFrame      │
│  - Aggregations, correlations, distributions, summaries     │
│  - Extracts metrics from Phase 3-8 Lakehouse & DB records   │
│  - Core rule: "Programmatic analytics produces the facts"   │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                Grounded Evidence Bundle                     │
│  - Structured JSON of verified numerical facts and tables   │
│  - Strict data minimization: Max 100 sample rows            │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│           Layer 2: AI Interpretation Engine                 │
│  - Provider Manager: Google Gemini / Groq Cloud / Offline   │
│  - Strict Grounding Prompt: Never invent unverified stats   │
│  - Causal Guard: Never claim correlation implies causation  │
│  - Deterministic Math Engine fallback when offline          │
│  - Core rule: "AI explains the facts"                       │
└──────────────────────────────┬──────────────────────────────┘
                               │
        ┌──────────────────────┴──────────────────────┐
        ▼                                             ▼
┌──────────────────────────────┐       ┌──────────────────────────────┐
│  Conversational Stream & UI  │       │   PostgreSQL Metadata & DB   │
│ - Chat turn & cited facts    │       │ - AIConversation & Messages  │
│ - Structured table & charts  │       │ - AIInsight records          │
│ - Suggested follow-up pills  │       │ - AIExecutiveSummary records │
└──────────────────────────────┘       └──────────────────────────────┘
```

#### Non-Functional Safeguards & Privacy Defenses
- **Data Minimization:** Full datasets are never transmitted to external LLM providers. Prompts strictly receive aggregated summaries, schemas, and bounded preview samples ($\le 100$ rows).
- **Zero Arbitrary Execution:** LLM cannot generate or execute Python, shell scripts, or raw SQL queries. All operations route through allowlisted methods in `AnalyticalOperationRegistry`.
- **Causal Epistemic Guardrail:** System instructions explicitly prevent attributing causation to observed statistical correlations.
- **Offline Resiliency:** When external AI APIs are offline or unconfigured, the system automatically reverts to deterministic mathematical narratives without service interruption.
- **Multi-Tenant Isolation:** Every conversation, insight, and summary is partitioned by `workspace_id`. Cross-workspace queries strictly return HTTP 404.

---

## 8. Backend Phase 10: Reports, Exports, and Scheduled Reporting Architecture

Phase 10 delivers an enterprise-grade report generation, multi-format export, and automated recurring scheduling architecture that transforms cross-phase Lakehouse analytics, statistical calculations, AutoML runs, anomaly detections, and AI interpretations into professional artifacts.

### A. Report Generation Pipeline & Multi-Module Aggregator

```
┌─────────────────────────────────────────────────────────────┐
│                      Client User Request                    │
│      (/api/v1/workspaces/{id}/reports/{id}/generate)        │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                 FastAPI Background Task Router              │
│  - Workspace ownership verification & tenant isolation      │
│  - RBAC check (REPORT_GENERATE, REPORT_VIEW, REPORT_CREATE) │
│  - Transition report status to RUNNING (progress 5%)        │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│               ReportDataCollector (Multi-Module)            │
│  - Extracts Profiling, Quality, & Schema (Phase 4)          │
│  - Extracts Statistical Tests & Correlations (Phase 6)      │
│  - Extracts AutoML Models & Leaderboard (Phase 7)           │
│  - Extracts Anomaly Contamination Rates & Scores (Phase 8)  │
│  - Extracts Forecast Points & Prediction Intervals (Phase 8)│
│  - Extracts AI Insights & Executive Summaries (Phase 9)     │
│  - Computes Cryptographic Data Lineage Hash                 │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                Format Generators (Streaming/File)           │
│  ┌───────────────────────┬───────────────────────┐          │
│  │   ReportLab PDF Engine│   OpenPyXL XLSX Engine│          │
│  │ - Cover page & header │ - Multi-tab workbook  │          │
│  │ - NumberedCanvas (X/Y)│ - Frozen header panes │          │
│  │ - Vector chart drawing│ - Auto-filter ranges  │          │
│  │ - Dynamic table styles│ - Alternating fills   │          │
│  └───────────────────────┴───────────────────────┘          │
│  ┌───────────────────────────────────────────────┐          │
│  │   RFC 4180 Streaming CSV Exporter             │          │
│  │ - UTF-8 encoded with memory-bounded streaming │          │
│  └───────────────────────────────────────────────┘          │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│               Storage Service & Immutability Engine         │
│  - Persists file: `reports/{workspace_id}/{id}/v{version}.*`│
│  - Inserts immutable `ReportVersion` record with file size, │
│    checksum, configuration snapshot, and data lineage       │
│  - Transitions report status to COMPLETED (progress 100%)   │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│         ReportSchedule Automation (zoneinfo Engine)         │
│  - Evaluates daily / weekly / monthly cron-equivalent triggers│
│  - Timezone-aware timestamp projection with wall-clock math │
│  - Automatic iteration & background execution enqueueing    │
└─────────────────────────────────────────────────────────────┘
```

#### Non-Functional Safeguards & Governance Controls
- **Resource Constraints:** `REPORT_MAX_FILE_SIZE_BYTES` capped at 50 MB; `REPORT_MAX_CHARTS` capped at 20; `REPORT_MAX_EXPORT_ROWS_XLSX` capped at 100,000; `REPORT_MAX_EXPORT_ROWS_CSV` capped at 500,000 rows.
- **Tenant Isolation:** Enforced on every report, version snapshot, schedule, and direct dataset download. Cross-tenant access strictly returns HTTP 404.
- **Audit Lineage:** Every report compilation records a structured data lineage manifest linking exact source dataset versions, models evaluated, and timestamp of analysis execution.
- **Zero Mock Policy:** All metrics, summaries, tables, and charts reflect actual database and Lakehouse values stored from previous analytical executions.

---

## 11. Phase 11 — SaaS Subscriptions, Usage Metering & Billing Architecture

Phase 11 introduces authoritative, multi-tenant subscription lifecycle management, fine-grained quota enforcement, real-time usage metering, and provider-agnostic billing integration into Lumina Analytics.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       FastAPI Application & API Gateway                     │
│  - Dataset Uploads (max_upload_bytes, storage_bytes)                       │
│  - Natural Language AI & Insights (ai_requests)                             │
│  - Lakehouse Medallion ETL Pipeline Runs (etl_jobs)                         │
│  - Team Collaborator Invitations (members)                                  │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                  UsageMeteringService & EntitlementService                  │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ 1. Plan Resolution: Active Subscription -> Entitlements Cache         │  │
│  │ 2. Row-Level Atomic Locking: `with_for_update()` on WorkspaceUsage    │  │
│  │ 3. Period Alignment: [current_period_start, current_period_end]       │  │
│  │ 4. Hard Quota Assertion: Raises HTTP 402/400 upon quota exhaustion   │  │
│  │ 5. Atomic Usage Increment & Transaction Commit                        │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                    Provider-Agnostic Billing Orchestrator                   │
│  ┌───────────────────────┬───────────────────────┬───────────────────────┐  │
│  │   BaseBillingProvider │  MockBillingProvider  │ StripeBillingProvider │  │
│  │      (Abstract ABC)   │  (Local Dev / Offline)│  (Production Stripe)  │  │
│  │ - create_customer()   │ - deterministic IDs   │ - stripe-python SDK   │  │
│  │ - checkout_session()  │ - instant activation  │ - Hosted Checkout URL │  │
│  │ - customer_portal()   │ - sandbox simulation  │ - Hosted Portal URL   │  │
│  │ - cancel_sub()        │ - cancel at period end│ - prorated schedules  │  │
│  └───────────────────────┴───────────────────────┴───────────────────────┘  │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                     PostgreSQL Authoritative Storage                        │
│  - `plans` & `plan_entitlements`: authoritative tier quotas & pricing       │
│  - `billing_customers`: workspace ↔ provider customer mappings             │
│  - `workspace_subscriptions`: active tier, period dates, cancel flags       │
│  - `workspace_usage`: unique (workspace_id, metric, period_start, end)     │
│  - `billing_events`: idempotency key on provider_event_id                   │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Core Architecture Components

1. **Authoritative Database Schema (`backend/app/db/models/billing.py`):**
   - **`Plan` & `PlanEntitlement`**: Configurable SaaS tiers (`starter`, `professional`, `enterprise`) storing prices, currencies, intervals, and strict entitlement limits across metrics: `storage_bytes`, `max_upload_bytes`, `ai_requests`, `etl_jobs`, and `members`.
   - **`WorkspaceSubscription`**: Tracks authoritative workspace subscription states (`active`, `trialing`, `past_due`, `canceled`), current billing period boundaries, and cancellation flags (`cancel_at_period_end`).
   - **`WorkspaceUsage`**: Tracks aggregated consumption with an explicit database-level unique constraint on `(workspace_id, metric, period_start, period_end)`.
   - **`BillingEvent`**: Provides auditability and idempotency for external webhook payloads, with a database-level unique constraint on `provider_event_id` to guarantee at-most-once processing.

2. **Provider Abstraction Layer (`backend/app/services/billing/`):**
   - **`BaseBillingProvider`**: Standardized abstract interface decoupling Lumina's business logic from payment gateways.
   - **`MockBillingProvider`**: Default provider allowing full local development, offline operation, and deterministic integration testing without external credentials.
   - **`StripeBillingProvider`**: Production adapter communicating with Stripe API via official SDK, handling customers, checkout sessions, customer portal sessions, and webhook signature verification.

3. **Concurrency-Safe Usage Metering & Quota Enforcement:**
   - Row-level database locking using SQLAlchemy `with_for_update()` prevents race conditions during concurrent file uploads, parallel ETL jobs, or rapid AI queries.
   - Quota checks execute before resource-intensive operations commence.
   - Storage usage and workspace member counts are automatically reconciled on dataset ingest, dataset deletion, and member mutations.

4. **Role-Based Access Control (RBAC):**
   - `BILLING_VIEW`: Granted to `OWNER`, `ADMIN`, `MEMBER`, and `VIEWER` for transparent usage monitoring.
   - `BILLING_MANAGE`: Restricted strictly to `OWNER` for plan upgrades, downgrades, cancellations, and customer billing portal access.

5. **Frontend Experience (`/dashboard/billing` & `/dashboard/settings`):**
   - Real-time progress indicators for storage, AI requests, ETL pipeline runs, and member seats with dynamic color thresholds (emerald, amber, rose).
   - Plan comparison matrix with seamless one-click tier changes.
   - Customer portal redirection for payment method updates.
   - Automated usage reconciliation trigger.





---

## Phase 12 — Notifications, Production Hardening, Security, Monitoring & Deployment

### Implemented Components

1. **Centralized Notification & Email Subsystem (`backend/app/db/models/notification.py`, `backend/app/services/notification_service.py`, `backend/app/services/email/`):**
   - Authoritative PostgreSQL tables `notifications` and `user_notification_preferences` added cleanly in Alembic revision `0012_notifications_and_hardening`.
   - `NotificationService` manages workspace-scoped and targeted user notifications, unread counters, paginated queries, mark-read / mark-all-read operations, and user alert channel/category preferences (while enforcing mandatory `security_event` delivery).
   - `BaseEmailProvider` abstraction with `MockEmailProvider`, `SMTPEmailProvider`, and `ResendEmailProvider`, plus HTML-escaped responsive templates (`welcome`, `password_reset`, `payment_failed`, `quota_warning`, `report_ready`, `job_failed`, `base`).
   - Non-blocking notification hooks wired into dataset uploads/quotas, ETL pipeline completions/failures, AutoML training runs, report generation, billing subscription/payment events, AI quota warnings, and login lockout security alerts.

2. **Global Security & Middleware Stack (`backend/app/main.py`, `backend/app/core/middleware/`, `backend/app/core/csrf.py`, `backend/app/core/exceptions.py`):**
   - `RequestIDMiddleware` (outermost) generates/validates `X-Request-ID`, binds correlation context into structured JSON logs, tracks HTTP metrics (`MetricsRegistry`), and emits `X-Process-Time-Ms`.
   - `SecurityHeadersMiddleware` & `next.config.ts` enforce defense-in-depth HTTP headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Strict-Transport-Security`, CSP).
   - `RateLimitMiddleware` applies sliding-window rate limits across auth, AI, upload, and general API endpoints returning `429` + `Retry-After`.
   - `BruteForceGuard` applies temporary IP+email lockouts on failed logins, emitting `security:login_lockout` audit logs and `security_event` notifications.
   - `CSRFMiddleware` enforces Double Submit Cookie CSRF checks across all cookie-authenticated mutating routes while exempting credential entry points (`/api/v1/auth/login`, `/api/v1/auth/register`) and webhook receivers (`/api/v1/billing/webhooks`).
   - Centralized exception handlers (`register_exception_handlers`) return standardized JSON error envelopes (`code`, `message`, `detail`, `request_id`) without exposing stack traces, SQL details, or internal paths.

3. **Observability, Cleanup & Frontend Integration:**
   - Dedicated liveness (`/health/live`), dependency readiness (`/health/ready`), and internal telemetry (`/api/v1/metrics`) endpoints.
   - Structured JSON logging with regex/key secret & password redaction (`SecretRedactionFilter`).
   - `CleanupService` for expired session pruning and safe orphaned `.tmp_*` file retention cleanup.
   - Interactive Header Notification Center, wired Sign Out, Settings -> Notification Preferences toggles, and Next.js Error/Loading Boundaries (`app/error.tsx`, `app/dashboard/error.tsx`, `app/dashboard/loading.tsx`).
