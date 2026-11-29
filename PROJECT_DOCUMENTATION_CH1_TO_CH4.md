# Lumina Analytics: An AI-Powered Multi-Tenant SaaS Platform for Big Data Intelligence

---

**Submitted By**

- **Student 1:** [Student 1 Name] ([Registration No. 1])
- **Student 2:** [Student 2 Name] ([Registration No. 2])

**Session:** 2022–2026 (2025 Format)  
**Degree Program:** Bachelor of Science in Data Science / Artificial Intelligence  
**Department:** Department of Data Science & Artificial Intelligence  
**Institution:** Khwaja Fareed University of Engineering & Information Technology (KFUEIT), Rahim Yar Khan  

**Supervised By:** [Supervisor Name]

---

## DECLARATION

I/We hereby declare that this project report is based on my/our original work except for citations and quotations which have been duly acknowledged. I/We also declare that it has not been previously and concurrently submitted for any other degree or award at Khwaja Fareed University of Engineering & Information Technology or other institutions.

| Field | Student 1 | Student 2 |
|---|---|---|
| **Reg No** | \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_ | \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_ |
| **Name** | \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_ | \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_ |
| **Signature** | \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_ | \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_ |
| **Date** | \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_ | \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_ |

---

## APPROVAL FOR SUBMISSION

I certify that this project report entitled **"Lumina Analytics: An AI-Powered Multi-Tenant SaaS Platform for Big Data Intelligence"** prepared by **[Student 1 Name]** and **[Student 2 Name]** has met the required standard for submission in partial fulfilment of the requirements for the award of Bachelor of Science in Data Science / Artificial Intelligence at Khwaja Fareed University of Engineering & Information Technology.

**Approved by:**

- **Signature:** \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_
- **Supervisor:** [Supervisor Name]
- **Date:** \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_

---

## MEETING LOG

| Meeting # | Date | Agenda / Discussion Summary | Supervisor Remarks & Action Items | Supervisor Signature |
|---|---|---|---|---|
| 01 | [DD/MM/YYYY] | Finalization of project title, problem scope, and multi-tenant SaaS lakehouse goals | Approved problem statement and technology stack | \_\_\_\_\_\_\_\_\_\_\_ |
| 02 | [DD/MM/YYYY] | Literature review of existing BI/Lakehouse platforms and SRS formulation | Refine functional requirements and RBAC matrix | \_\_\_\_\_\_\_\_\_\_\_ |
| 03 | [DD/MM/YYYY] | System architecture, PostgreSQL schema ERD, and Medallion Lakehouse pipeline design | Verify UML diagrams and multi-tenant isolation rules | \_\_\_\_\_\_\_\_\_\_\_ |
| 04 | [DD/MM/YYYY] | Review of Chapters 1–4 documentation, analytical engines, and verification strategy | Approved Chapters 1–4 draft for progression | \_\_\_\_\_\_\_\_\_\_\_ |

---

## ACKNOWLEDGEMENT

I/We would like to thank everyone who contributed to the successful conceptualization, design, and engineering of **Lumina Analytics**. First and foremost, we express our deepest gratitude to our project supervisor, **[Supervisor Name]**, for invaluable technical guidance, constructive feedback, and continuous encouragement throughout every phase of system analysis and architectural design.

We also extend sincere thanks to the faculty of the **Department of Data Science & Artificial Intelligence**, Khwaja Fareed University of Engineering & Information Technology (KFUEIT), Rahim Yar Khan, for cultivating the analytical and engineering foundation that enabled this work. Finally, we thank our parents, families, and peers for their unwavering support and motivation.

---

## ABSTRACT

Modern organizations generate vast volumes of heterogeneous tabular datasets, yet small and medium enterprises frequently struggle to transition from raw, fragmented files to trustworthy predictive insights and executive reports. Traditional business intelligence tools require costly enterprise licenses and manual ETL engineering, while standalone notebook workflows lack multi-tenant isolation, role-based access control, persistent audit trails, and non-technical accessibility.

**Lumina Analytics** addresses these limitations by providing an AI-powered, multi-tenant Software-as-a-Service (SaaS) platform for Big Data Analytics and Data Intelligence built on a decoupled **Next.js (TypeScript)** frontend, **FastAPI (Python)** backend, **PostgreSQL** metadata store, and **Bronze-Silver-Gold Medallion Lakehouse** architecture backed by Apache Parquet storage. The platform enables authenticated workspace members to securely ingest CSV, JSON, Parquet, and Excel datasets with magic-byte validation; automatically standardize data into query-ready Silver Parquet artifacts; perform automated profiling, data quality auditing, exploratory data analysis (EDA), and configurable visual ETL transformations; run statistical hypothesis testing, regression, and automated machine learning (AutoML) training/prediction; detect multivariate anomalies; generate time-series forecasts; query datasets using natural language via **Ask Data** grounded in deterministic computational evidence; compile downloadable multi-format reports (PDF, Excel, Word, CSV, JSON, HTML); enforce plan-based SaaS quotas and billing; and deliver real-time notifications under hardened production security controls (HttpOnly sessions, CSRF protection, rate limiting, brute-force lockouts, structured redacting logs, and container readiness probes).

---

## TABLE OF CONTENTS

- **Preliminary Pages**
  - Declaration
  - Approval for Submission
  - Meeting Log
  - Acknowledgement
  - Abstract
  - List of Figures
  - List of Tables
- **Chapter 1: INTRODUCTION**
  - 1.1. Background
  - 1.2. Introduction
  - 1.3. Problem Statement
  - 1.4. Objective
  - 1.5. Project Scope
  - 1.6. Advantages of the System
  - 1.7. Relevance to the Study Program
  - 1.8. Chapter Summary
- **Chapter 2: EXISTING SYSTEMS**
  - 2.1. Existing Systems
  - 2.2. Drawbacks in Existing Systems
  - 2.3. Examples of Existing Systems
  - 2.4. Need to Replace Existing Systems
  - 2.5. Chapter Summary
- **Chapter 3: REQUIREMENT ENGINEERING**
  - 3.1. Proposed System
  - 3.2. Understanding the System
    - 3.2.1. User Involvement
    - 3.2.2. Stakeholders
    - 3.2.3. Domain
    - 3.2.4. Needs of System
  - 3.3. Requirement Engineering
    - 3.3.1. Functional Requirements
    - 3.3.2. Non-Functional Requirements
    - 3.3.3. Requirements Baseline
    - 3.3.4. Need to Feature Mapping
  - 3.4. Gantt Chart
  - 3.5. Hurdles in Optimizing the Current System
  - 3.6. Chapter Summary
- **Chapter 4: DESIGN**
  - 4.1. Software Process Model
    - 4.1.1. Benefits of Selected Model
    - 4.1.2. Limitations of Selected Model
  - 4.2. Design
    - 4.2.1. Methodology of the Proposed System
    - 4.2.2. Entity Relationship Diagram
    - 4.2.3. UML Diagrams
      - 4.2.3.1. Use Case Diagram of the System
      - 4.2.3.2. Class Diagram of the System
      - 4.2.3.3. Activity Diagram of the System
      - 4.2.3.4. Sequence Diagram of the System
      - 4.2.3.5. Component Diagram of the System
  - 4.3. Chapter Summary
- **References**

---

## LIST OF FIGURES

- **Figure 1.1:** High-Level Architecture Overview of Lumina Analytics
- **Figure 3.1:** Project Development Timeline and Phased Execution Flow (Gantt Representation)
- **Figure 4.1:** Iterative Incremental Agile Process Model Adopted for Lumina Analytics
- **Figure 4.2:** Entity Relationship Diagram (ERD) of Lumina Analytics PostgreSQL Metadata Schema
- **Figure 4.3:** UML Use Case Diagram of Lumina Analytics
- **Figure 4.4:** UML Class Diagram of Core Domain Entities, Services, and Provider Abstractions
- **Figure 4.5:** UML Activity Diagram for End-to-End Ingestion, Analytics, AI Querying, and Reporting
- **Figure 4.6:** UML Sequence Diagram for Authenticated Ask Data & Quota-Metered Execution Flow
- **Figure 4.7:** UML Component Diagram of Lumina Analytics Multi-Tenant Platform

---

## LIST OF TABLES

- **Table 1.1:** Technology Stack Summary of Lumina Analytics
- **Table 2.1:** Comparative Analysis of Existing Analytics Systems vs. Lumina Analytics
- **Table 3.1:** User Needs of System
- **Table 3.2:** Functional Requirement 01 (FR-01) — Authentication, Multi-Tenant Workspaces & RBAC
- **Table 3.3:** Functional Requirement 02 (FR-02) — Dataset Ingestion & Medallion Lakehouse Management
- **Table 3.4:** Functional Requirement 03 (FR-03) — Data Profiling, Data Quality & Exploratory Analysis
- **Table 3.5:** Functional Requirement 04 (FR-04) — Visual ETL & Data Transformation Pipelines
- **Table 3.6:** Functional Requirement 05 (FR-05) — Statistical Modeling & Hypothesis Testing
- **Table 3.7:** Functional Requirement 06 (FR-06) — Automated Machine Learning (AutoML) & Inference
- **Table 3.8:** Functional Requirement 07 (FR-07) — Anomaly Detection Engine
- **Table 3.9:** Functional Requirement 08 (FR-08) — Time-Series Forecasting
- **Table 3.10:** Functional Requirement 09 (FR-09) — AI Insights & Evidence-Grounded Ask Data
- **Table 3.11:** Functional Requirement 10 (FR-10) — Executive Reporting, Scheduling & Exports
- **Table 3.12:** Functional Requirement 11 (FR-11) — SaaS Subscriptions, Usage Metering & Billing
- **Table 3.13:** Functional Requirement 12 (FR-12) — Centralized Notifications & Security Hardening
- **Table 3.14:** Requirements Baseline Specification
- **Table 3.15:** Need-to-Feature Traceability Matrix
- **Table 3.16:** Phased Development Schedule Breakdown (Phases 1–12)
- **Table 4.1:** Workspace Role-Based Access Control (RBAC) Capability Matrix

---

# Chapter 1
# INTRODUCTION

## 1.1. Background

Data-driven decision making has become the cornerstone of operational efficiency, financial risk management, customer retention, and strategic forecasting across modern enterprises [1]. With the rapid proliferation of operational databases, spreadsheet exports, IoT telemetry logs, and SaaS transaction histories, organizations routinely accumulate raw datasets in heterogeneous formats including Comma-Separated Values (CSV), JavaScript Object Notation (JSON), Microsoft Excel (XLSX/XLS), and Apache Parquet. However, raw files rarely arrive in analysis-ready condition: schemas drift, missing values skew aggregations, duplicate records distort KPIs, and statistical outliers remain hidden inside millions of rows [2].

Historically, transforming raw datasets into predictive models and boardroom-ready executive summaries required assembling a fragmented toolchain across multiple specialized platforms: an object storage bucket for raw dumps, a separate extraction-transformation-loading (ETL) orchestrator, Python or R notebooks for exploratory statistics and machine learning, an isolated business intelligence dashboard for visualization, and ad-hoc large language model (LLM) chat interfaces that frequently hallucinate metrics when detached from underlying computations [3]. For academic institutions, startups, analytics teams, and growing SaaS enterprises, managing, securing, and governing such disconnected workflows introduces excessive infrastructure overhead, inconsistent security policies, and steep technical barriers for non-programmer decision makers.

To bridge this gap, modern data engineering increasingly adopts the **Lakehouse architecture**, specifically the **Medallion data refinement pattern (Bronze -> Silver -> Gold)**, combining the low-cost flexibility of schema-on-read columnar object storage with ACID metadata governance, deterministic lineage tracking, and automated analytical workflows [2], [4]. Simultaneously, advances in Automated Machine Learning (AutoML), statistical anomaly detection, classical time-series forecasting, and retrieval/evidence-grounded Generative AI make it feasible to unify end-to-end intelligence inside a single collaborative multi-tenant web platform.

## 1.2. Introduction

**Lumina Analytics** is an AI-powered, multi-tenant Software-as-a-Service (SaaS) platform engineered for end-to-end Big Data Analytics, Lakehouse refinement, Predictive Intelligence, and Executive Reporting. Originally evolved beyond single-user prototype workflows, the rebuilt Lumina Analytics platform utilizes a decoupled, production-hardened client-server architecture comprising a responsive **Next.js (React 19, TypeScript, Tailwind CSS)** frontend and an asynchronous, high-throughput **FastAPI (Python 3.11)** REST backend backed by **PostgreSQL** and **SQLAlchemy 2.x** with **Alembic** schema migrations.

At its architectural core, Lumina Analytics implements a structured **Medallion Lakehouse** backed by Apache Parquet (`pyarrow`) and an interchangeable storage abstraction layer supporting local filesystem storage and S3-compatible object storage (such as MinIO or AWS S3). Every uploaded dataset passes through strict security sanitization and magic-byte signature validation before entering the **Bronze** layer, undergoes automatic schema normalization and Parquet conversion into the **Silver** layer, and feeds downstream **Gold** refined outputs produced by configurable multi-step visual ETL pipelines.

Built natively for collaborative organizations, Lumina Analytics enforces workspace-scoped multi-tenancy with granular four-tier Role-Based Access Control (**OWNER, ADMIN, MEMBER, VIEWER**), cryptographic HttpOnly session management, Double-Submit Cookie CSRF protection, sliding-window rate limiting, brute-force account lockout safeguards, concurrency-safe SaaS quota metering (`starter`, `professional`, `enterprise` plans), centralized in-app and email notifications, and evidence-grounded conversational AI (**Ask Data** and **Executive Summaries**) capable of operating both online via **Google Gemini / Groq** providers and offline via deterministic analytical fallbacks.

```mermaid
flowchart LR
    UI["Next.js 16 Dashboard UI (React + TypeScript)"] -->|HTTPS / REST + CSRF + Cookie Session| API["FastAPI REST Gateway + Security Middleware Stack"]
    API --> AUTH["Multi-Tenant Auth, RBAC & SaaS Billing Engine"]
    API --> LAKE["Medallion Lakehouse Engine (Bronze -> Silver -> Gold Parquet)"]
    LAKE --> ANALYTICS["Profiling, Quality, EDA, ETL & SciPy Statistics"]
    ANALYTICS --> ML["AutoML, Anomaly Detection & Time-Series Forecasting"]
    ML --> AI["Ask Data & Evidence-Grounded AI (Gemini / Groq / Fallback)"]
    AI --> REPORT["Multi-Format Report Generator & Scheduled Exports"]
    AUTH --> PG["PostgreSQL Metadata & Audit Store"]
    LAKE --> OBJ["Local / S3-Compatible Object Storage"]
    API --> NOTIF["Notification Center & Email Dispatch (Mock / SMTP / Resend)"]
```

**Figure 1.1:** High-Level Architecture Overview of Lumina Analytics

**Table 1.1:** Technology Stack Summary of Lumina Analytics

| Architectural Layer | Technologies & Libraries Selected | Core Responsibility |
|---|---|---|
| **Frontend Presentation** | Next.js 16.4 (App Router), React 19, TypeScript, Tailwind CSS, Lucide Icons | Responsive SaaS dashboards, interactive explorers, billing & settings |
| **Backend API Gateway** | FastAPI, Python 3.11, Pydantic v2, Starlette Middleware | Versioned REST endpoints (`/api/v1`), OpenAPI schema, validation |
| **Database & Migrations** | PostgreSQL 16, SQLAlchemy 2.x, Alembic | Multi-tenant relational metadata, RBAC, jobs, billing, notifications |
| **Data Engineering & ETL** | Pandas, NumPy, PyArrow, Apache Parquet, PySpark (configurable) | Streaming ingestion, Bronze-Silver-Gold transformations, lineage |
| **Statistics, ML & Forecasting** | SciPy, scikit-learn, joblib | Hypothesis tests, AutoML pipelines, outlier detection, time-series |
| **AI & Natural Language** | Google Gemini API, Groq API, Programmatic Fallbacks | Evidence-grounded Ask Data queries, automated insights, summaries |
| **Reporting & Export** | ReportLab, openpyxl, python-docx, JSON/CSV/HTML renderers | Multi-format executive reports, versioning, scheduled generation |
| **Security & Operations** | HttpOnly Sessions, Double-Submit CSRF, Docker, Nginx, GitHub Actions | Rate limiting, brute-force guard, redacting JSON logs, health probes |

## 1.3. Problem Statement

Despite widespread availability of standalone data libraries and enterprise cloud platforms, teams handling medium-to-large tabular data face four interconnected problems:

1. **Tool Fragmentation and High Technical Barrier:** Non-technical stakeholders cannot write PySpark scripts or scikit-learn pipelines, while data scientists waste significant effort switching between notebooks, SQL consoles, visualization tools, and document editors to produce a single executive deliverable.
2. **Absence of Multi-Tenant Security and Governance in Rapid Prototypes:** Prototype analytical apps (such as single-session Streamlit tools) lack tenant isolation, cryptographic session rotation, RBAC boundaries, CSRF defense, rate limiting, audit trails, and quota enforcement—creating severe cross-tenant data leakage risks when exposed to multiple teams.
3. **Unreliable "Black-Box" AI Hallucinations:** Feeding raw prompts directly into commercial LLMs without deterministic statistical computation causes fabricated averages, misquoted correlations, and unverifiable business claims, alongside vulnerability to prompt injection and unintended data exfiltration.
4. **Lack of Lineage, Reproducibility, and Production Hardening:** Without structured Bronze-Silver-Gold dataset versioning, report artifact snapshots, secret-redacted logging, and dependency health probes, organizations cannot trace which dataset state produced a trained model or compliance report.

## 1.4. Objective

The primary objectives of designing and developing **Lumina Analytics** are:

1. **Architect a Multi-Tenant SaaS Analytics Platform:** Build an isolated workspace system supporting user registration, secure cookie authentication, invitations, four-tier RBAC, and complete tenant separation at both API and storage key levels.
2. **Automate the Medallion Lakehouse Lifecycle:** Provide memory-safe streaming upload with format/signature verification, automated Bronze raw preservation, Silver Parquet standardization, and configurable Gold visual ETL pipelines with step-by-step execution lineage.
3. **Deliver Unified Statistical, Predictive, and Anomaly Intelligence:** Integrate data profiling, 6-dimension data quality scoring, EDA, parametric/non-parametric statistics, AutoML classification/regression training and scoring, multi-algorithm anomaly detection, and time-series forecasting with prediction intervals.
4. **Provide Evidence-Grounded Conversational AI:** Implement **Ask Data**, automated AI insights, and executive narrative synthesis backed exclusively by allowlisted analytical computations, resistant to prompt injection, and functional with deterministic offline fallbacks.
5. **Enable Enterprise Reporting, SaaS Billing, and Production Hardening:** Provide asynchronous multi-format report generation and scheduling, transactional subscription/quota metering (`with_for_update`), real-time notifications, Prometheus/JSON metrics, structured security logging, and containerized deployment configurations.

## 1.5. Project Scope

The scope of **Lumina Analytics** encompasses both full-stack application engineering and production operational readiness across twelve integrated functional domains:

- **Included within Scope:**
  - Secure user authentication (`register`, `login`, `logout`, `me`) using HttpOnly session cookies and CSRF tokens, plus temporary brute-force lockouts.
  - Multi-tenant workspace creation, membership governance, invitation workflows, ownership transfer, and immutable audit event logging.
  - Streaming ingestion and validation of CSV, JSON/JSONL, Excel (`.xlsx`/`.xls`), and Parquet files up to configurable quota limits, plus Lakehouse layer inspection.
  - Automated schema profiling, quality scoring, univariate/bivariate EDA, and multi-step visual ETL transformation pipelines.
  - Statistical testing suite, AutoML multi-candidate model training/evaluation/prediction, multi-method anomaly detection, and multi-horizon time-series forecasting.
  - Natural-language Ask Data chat threads, automated insights, executive summaries, and multi-format versioned reports (`PDF`, `XLSX`, `DOCX`, `CSV`, `JSON`, `HTML`).
  - SaaS subscription management (`Starter`, `Professional`, `Enterprise`), usage metering, webhook processing (`Mock` and `Stripe` adapters), notification center/email dispatch (`Mock`, `SMTP`, `Resend`), and Docker/CI deployment tooling.
- **Explicitly Out of Scope for Current Release:**
  - Unstructured multimedia analytics (computer vision on raw video streams or audio signal transcription).
  - Real-time sub-millisecond Kafka/Flink streaming event ingestion (the platform focuses on batch and micro-batch tabular Lakehouse analytics).
  - Direct arbitrary user-submitted Python code execution in untrusted shared runtime sandboxes (all AI operations are restricted to allowlisted deterministic analytical operators for security).

## 1.6. Advantages of the System

- **Unified End-to-End Pipeline:** Eliminates context switching by uniting ingestion, cleaning, statistics, machine learning, forecasting, AI chat, and reporting in a single workspace.
- **Zero-Hallucination AI Grounding:** Separates intent parsing and narrative phrasing from Python/Pandas/SciPy numerical computation so reported numbers match verified analytical evidence.
- **Defense-in-Depth Multi-Tenant Isolation:** Every database lookup, storage path resolution, notification query, ML prediction, and AI conversation validates active workspace membership and role capabilities.
- **Offline-Resilient Operation:** Core data engineering, ML, forecasting, statistics, reporting, mock billing, and deterministic Ask Data summaries work reliably even without external LLM or payment gateway credentials.
- **Production Readiness:** Incorporates request correlation IDs, secret-redacted JSON logging, liveness/readiness probes, rate limiting, and non-root Docker containers.

## 1.7. Relevance to the Study Program

Lumina Analytics directly synthesizes core competencies from the **Bachelor of Science in Data Science & Artificial Intelligence** curriculum at KFUEIT:

- **Data Engineering & Big Data Systems:** Demonstrates practical implementation of the Bronze-Silver-Gold Medallion Lakehouse, Apache Parquet columnar storage, schema evolution, and PySpark-compatible transformation pipelines.
- **Statistical Inference & Applied Machine Learning:** Operationalizes descriptive/inferential statistics (t-tests, ANOVA, chi-square, Pearson/Spearman correlations, OLS regression), AutoML cross-validation, scikit-learn classification/regression model benchmarking, and residual diagnostics.
- **Time-Series & Unsupervised Learning:** Applies Isolation Forest, Local Outlier Factor, One-Class SVM, DBSCAN, Z-score/IQR detectors, and forecasting horizons with confidence bounds.
- **Artificial Intelligence & Responsible LLM Engineering:** Integrates Google Gemini and Groq APIs using structured evidence synthesis, prompt-injection safeguards, and deterministic fallback engineering.
- **Software Engineering, Cloud SaaS & Cybersecurity:** Combines formal requirement engineering, UML modeling, PostgreSQL relational design, RBAC authorization, CSRF/rate-limit protection, and CI/CD automation.

## 1.8. Chapter Summary

Chapter 1 introduced **Lumina Analytics**, establishing the industrial motivation behind unifying Medallion Lakehouse refinement, automated predictive intelligence, and grounded Generative AI inside a secure multi-tenant SaaS architecture. It formally stated the technical challenges in fragmented analytical tools, outlined five core project objectives, bounded system scope, highlighted architectural advantages, and mapped system components directly to the Data Science and AI degree domain. Chapter 2 evaluates existing systems and justifies why a modern replacement architecture is essential.

---

# Chapter 2
# EXISTING SYSTEMS

## 2.1. Existing Systems

Organizations seeking to extract intelligence from structured datasets currently rely on three main categories of existing software systems:

1. **Legacy Desktop Spreadsheets & Ad-Hoc Scripts (Microsoft Excel, standalone Python/Jupyter scripts):** Small businesses and academic analysts frequently load raw CSV or workbook exports directly into Excel or local Jupyter notebooks, performing manual column cleanup, ad-hoc plots, and manual copy-paste reporting into slide decks or Word documents.
2. **Enterprise Cloud BI & Warehouse Stacks (Tableau, Microsoft Power BI, Looker paired with Snowflake/Databricks):** Large enterprises subscribe to dedicated cloud warehouses and separate visualization platforms connected through external ETL orchestrators (such as Fivetran or dbt) to build curated executive dashboards.
3. **Single-User Python Analytical Prototypes (Monolithic Streamlit Dashboards):** Early prototypes of automated analytics portals—including the legacy Streamlit version that preceded this Next.js + FastAPI rebuild—bundle file upload, Pandas profiling, ML demos, and raw LLM prompts inside single-process Python scripts [5].

## 2.2. Drawbacks in Existing Systems

Evaluating the three prevailing approaches reveals substantial structural, operational, and security deficiencies:

- **Lack of Unified Predictive & Lakehouse Capabilities in BI Tools:** Conventional BI tools (Power BI, Tableau) excel at descriptive dashboards over pre-cleaned SQL tables, yet require third-party extensions or separate cloud notebooks to train AutoML models, compute statistical hypothesis tests, or isolate raw Bronze vs. curated Gold datasets.
- **Prohibitive Cost & Integration Complexity:** Combining Snowflake, dbt, Fivetran, SageMaker, and Tableau demands dedicated DevOps and Data Engineering teams as well as multi-vendor licensing that exceeds typical small-enterprise budgets [4].
- **Severe Concurrency, State, and Multi-Tenancy Limits in Monolithic Prototypes:** Single-process Streamlit prototypes re-execute top-to-bottom Python scripts on user interactions, rely on fragile in-memory session state, lack native HttpOnly authentication and workspace RBAC, lack concurrency-safe database quota locks, and cannot scale horizontally behind stateless REST gateways.
- **Unverified LLM Fabrications and Security Exposure:** Standalone AI chatbots or naive LLM wrappers send raw schema snippets or uncontrolled data rows without deterministic evidence validation, risking hallucinated metrics, SQL/prompt injection vulnerabilities, and leakage of tenant data across external prompts.
- **Absence of Governance & Audit Compliance:** Spreadsheets and notebooks maintain no immutable record of who uploaded, modified, exported, or deleted analytical artifacts, failing organizational governance standards.

## 2.3. Examples of Existing Systems

Representative real-world platforms illustrate the trade-offs across current market solutions:

1. **Microsoft Power BI / Tableau:** Industry-leading self-service BI visualization suites offering drag-and-drop visual charts and DAX/calculated fields. However, automated data quality scoring across ingestion formats, built-in scikit-learn AutoML leaderboards, multi-step visual Parquet ETL, and natural-language analytical audit trails require separate external tooling.
2. **Databricks Lakehouse Platform:** Pioneered the Bronze-Silver-Gold Medallion architecture over Delta Lake with collaborative notebooks and MLflow tracking [2]. While tremendously powerful for large engineering organizations with cluster budgets, it imposes high operational complexity and lacks an out-of-the-box lightweight SaaS tenant portal with integrated subscription quotas, automated multi-format PDF/DOCX executive report scheduling, and simplified zero-code UI for non-technical business managers.
3. **Legacy Lumina Streamlit Monolith:** Provided initial functional proof-of-concepts across EDA, PySpark/Pandas transformations, and Gemini prompts, but was constrained by single-tenant local execution, lack of PostgreSQL transaction control, absence of CSRF/rate-limit middleware, and tight UI-backend coupling.

**Table 2.1:** Comparative Analysis of Existing Analytics Systems vs. Lumina Analytics

| Evaluation Dimension | Desktop Spreadsheets / Notebooks | Traditional BI (Power BI / Tableau) | Monolithic Streamlit Prototype | **Lumina Analytics (Proposed)** |
|---|---|---|---|---|
| **Multi-Tenant Workspaces & RBAC** | None | Workspace-level (Enterprise tiers) | None / Single-user | Built-in (4 Roles: Owner/Admin/Member/Viewer) |
| **Medallion Lakehouse (Bronze/Silver/Gold)** | Manual folders | Requires external DWH / dbt | Partial local files | Native automated Parquet lineage tracking |
| **Zero-Code Visual ETL & Quality Audit** | Manual formulas / code | PowerQuery (no ML lineage) | Limited | Multi-step pipeline builder + 6D quality score |
| **AutoML, Anomalies & Forecasting** | Manual Python coding | External Python/R scripts | Basic single-run | Integrated multi-model AutoML, ensemble anomalies & forecasting |
| **AI Natural Language Grounding** | External copy-paste | Copilot (vendor lock-in) | Unstructured prompts | Allowlisted computational registry + deterministic fallback |
| **SaaS Quotas, Audit Logs & Hardening** | None | Enterprise license required | None | Native PostgreSQL locks, audit logs, CSRF, rate limits |

## 2.4. Need to Replace Existing Systems

Replacing fragmented spreadsheets, costly multi-vendor toolchains, and monolithic prototypes with **Lumina Analytics** is necessary for the following concrete reasons:

1. **Architectural Decoupling for Production Scale:** Separating the Next.js TypeScript client from a FastAPI REST API allows independent scaling, strict schema contracts via Pydantic, clean automated pytest regression testing, and seamless CI/CD deployment.
2. **Built-In Security & Compliance by Default:** Organizations cannot deploy multi-user analytical portals without double-submit CSRF tokens, HttpOnly cookies, brute-force account throttling, sanitized error envelopes, path-traversal guards, and audit logging.
3. **Bridging Technical and Non-Technical Users:** Data teams require quantitative rigor (p-values, F1-scores, ROC diagnostics, prediction intervals), while executives require one-click AI executive summaries, scheduled PDF/Excel reports, and natural-language Q&A—all grounded in the exact same verified Parquet artifacts.
4. **Cost-Predictable SaaS Metering & Offline Autonomy:** Integrated entitlement plans, storage/AI usage metering, and deterministic offline fallbacks protect resource budgets while eliminating mandatory external API lock-in during local or air-gapped operation.

## 2.5. Chapter Summary

Chapter 2 examined the landscape of existing analytics systems—including desktop spreadsheets/notebooks, commercial cloud BI/Lakehouse platforms, and monolithic Streamlit prototypes—identifying core gaps in multi-tenancy, unified ML/statistical workflows, security governance, and AI factual grounding. Table 2.1 summarized why replacing these fragmented approaches with a decoupled Next.js + FastAPI Lakehouse SaaS platform is required. Chapter 3 formally specifies the functional and non-functional requirements of the proposed system.

---

# Chapter 3
# REQUIREMENT ENGINEERING

## 3.1. Proposed System

The proposed system, **Lumina Analytics**, is a decoupled, multi-tenant cloud-ready SaaS Data Intelligence platform organized across twelve functional subsystems:

1. Cookie-authenticated identity management with brute-force lockouts and session rotation.
2. Workspace multi-tenancy, team invitations, and four-role capability-based RBAC.
3. Secure streaming dataset ingestion with Bronze preservation and automated Silver Apache Parquet standardization.
4. Automated profiling, 6-dimension data quality assessment, and interactive exploratory data analysis (EDA).
5. Visual configurable multi-step ETL transformation engine producing Silver/Gold lineage artifacts.
6. Comprehensive descriptive, correlation, hypothesis-testing, ANOVA, and OLS statistical engine.
7. Multi-candidate Automated Machine Learning (AutoML) training, evaluation diagnostics, and inference.
8. Multi-algorithm anomaly and multivariate outlier detection.
9. Time-series decomposition and multi-horizon forecasting.
10. Evidence-grounded **Ask Data** conversational Q&A, automated insights, and executive summaries backed by Google Gemini, Groq, and programmatic fallbacks.
11. Customizable, versioned multi-format executive report generation, exports, and recurring schedule configuration.
12. Concurrency-safe SaaS plan entitlements, usage metering, billing webhooks, centralized notifications, telemetry probes, and production security hardening.

## 3.2. Understanding the System

### 3.2.1. User Involvement

Requirements were derived by mapping realistic end-to-end analytical workflows across academic research teams, data analysts, business managers, and platform engineers. User involvement centered on identifying pain points during dataset onboarding, validating interpretable error messages upon schema/format errors, ensuring non-technical stakeholders can trigger one-click executive summaries and scheduled reports, and empowering administrators with transparent usage quotas and audit logs.

### 3.2.2. Stakeholders

- **Workspace Owner (`OWNER`):** Creates and administers workspaces, manages subscription plans and billing portals, transfers ownership, configures workspace settings, and holds all analytical and governance capabilities.
- **Workspace Administrator (`ADMIN`):** Manages team memberships, sends/revokes invitations, views workspace audit trails, and supervises datasets, pipelines, models, and schedules (restricted from workspace deletion or billing mutations).
- **Data Analyst / Scientist (`MEMBER`):** Uploads datasets, designs and runs ETL pipelines, performs statistics, trains and scores AutoML models, runs anomaly detection and forecasting, interacts with Ask Data, and creates reports.
- **Business Stakeholder (`VIEWER`):** Views dashboards, dataset profiles, model leaderboards, predictions, AI summaries, Ask Data answers, notifications, and downloads reports without altering workspace datasets or resources.
- **Platform / DevOps Operator:** Deploys containers, monitors liveness/readiness health endpoints, collects operational metrics, configures SMTP/Resend/Stripe/AI environment keys, and maintains PostgreSQL and Lakehouse storage backups.

### 3.2.3. Domain

The system operates within the **Enterprise SaaS Big Data Intelligence, Medallion Lakehouse Engineering, Applied Machine Learning, and Grounded Generative AI** domain. All domain artifacts—uploaded files, transformed Parquet tables, trained scikit-learn models, statistical summaries, forecasts, anomalies, AI conversations, notifications, and executive reports—are strictly scoped to tenant **Workspaces** under enforceable subscription quotas.

### 3.2.4. Needs of System

**Table 3.1:** User Needs of System

| SR # | Needs | Need ID |
|---|---|---|
| 1 | Secure user sign-up, login, session management, and tenant workspace switching | N-01 |
| 2 | Granular team collaboration with strict role permissions and audit logging | N-02 |
| 3 | Safe multi-format dataset upload with automatic clean storage in Lakehouse layers | N-03 |
| 4 | Automated visibility into column schemas, missing values, distributions, and quality issues | N-04 |
| 5 | Reproducible no-code data cleaning and transformation pipelines with execution history | N-05 |
| 6 | Rigorous hypothesis testing, confidence intervals, and correlation analysis | N-06 |
| 7 | Automated machine learning benchmarking and real-time prediction without manual coding | N-07 |
| 8 | Early detection of unusual spikes, fraud candidates, and multivariate outliers | N-08 |
| 9 | Future time-series trend forecasting with upper and lower confidence bounds | N-09 |
| 10 | Natural-language data Q&A and executive summaries backed by verified facts, never hallucinations | N-10 |
| 11 | Professional downloadable PDF, Excel, Word, CSV, and JSON executive reports | N-11 |
| 12 | Transparent SaaS quota limits, real-time notifications, email alerts, and system reliability monitoring | N-12 |

## 3.3. Requirement Engineering

### 3.3.1. Functional Requirements

**Table 3.2:** Functional Requirement 01 (FR-01)

| Field | Specification |
|---|---|
| **Functional Requirement ID** | FR-01 |
| **Name** | Authentication, Multi-Tenant Workspaces & RBAC |
| **Description** | The system shall authenticate users via hashed passwords and HttpOnly session cookies, prevent CSRF via double-submit tokens, enforce temporary brute-force lockouts, and restrict every API resource by workspace membership and role capabilities. |
| **Input** | Registration credentials, login credentials, session/CSRF cookies, workspace ID, role assignment requests, invitation tokens. |
| **Output** | Authenticated session cookies, workspace list, member roster, invitation status, audit log records, or HTTP 401/403/404/429 error responses. |
| **Precondition** | PostgreSQL database initialized with user, workspace, membership, session, and invitation tables. |
| **Postcondition** | Active session recorded cleanly; workspace isolation and RBAC capability matrix enforced across all routes. |

**Table 3.3:** Functional Requirement 02 (FR-02)

| Field | Specification |
|---|---|
| **Functional Requirement ID** | FR-02 |
| **Name** | Dataset Ingestion & Medallion Lakehouse Management |
| **Description** | The system shall stream-upload CSV, JSON, XLSX, XLS, and Parquet files, inspect magic bytes, reject path traversal and quota overages, persist raw Bronze files, standardize clean Silver Apache Parquet artifacts, and track SHA-256 checksums and lineage. |
| **Input** | Multipart file upload stream, target `workspace_id`, user credentials. |
| **Output** | Persisted `Dataset` metadata, Bronze & Silver `LakehouseArtifact` records, updated storage usage, dataset processing notification. |
| **Precondition** | Authenticated member with `DATASET_CREATE` capability and sufficient storage/upload quota. |
| **Postcondition** | Raw Bronze artifact and queryable Silver Parquet artifact stored safely in workspace-scoped storage. |

**Table 3.4:** Functional Requirement 03 (FR-03)

| Field | Specification |
|---|---|
| **Functional Requirement ID** | FR-03 |
| **Name** | Data Profiling, Quality Auditing & Exploratory Data Analysis |
| **Description** | The system shall compute column-level types, cardinality, percentiles, histograms, correlations, and 6-dimension data quality checks (completeness, validity, uniqueness, consistency, accuracy indicators) over Silver Parquet datasets. |
| **Input** | Valid `workspace_id`, `dataset_id`, optional column/chart configuration parameters. |
| **Output** | Structured profiling report, quality score breakdown, and persisted `AnalysisResult` JSON summaries. |
| **Precondition** | Dataset exists in workspace with a READY Silver Parquet artifact; user holds `ANALYTICS_RUN`/`ANALYTICS_VIEW`. |
| **Postcondition** | Profiling/EDA findings persisted in PostgreSQL for UI rendering and downstream report synthesis. |

**Table 3.5:** Functional Requirement 04 (FR-04)

| Field | Specification |
|---|---|
| **Functional Requirement ID** | FR-04 |
| **Name** | Visual ETL & Data Transformation Pipelines |
| **Description** | The system shall allow analysts to compose ordered transformation steps (drop nulls, impute, filter, normalize, deduplicate, rename, type-cast, derive columns), preview outputs, execute runs asynchronously/synchronously, and register output Gold/Silver datasets with lineage. |
| **Input** | Source `dataset_id`, ordered list of pipeline transformation step specs, target layer (`silver`/`gold`). |
| **Output** | Executed `EtlPipelineRun` status/metrics, new derived `Dataset` and Gold `LakehouseArtifact`, ETL completion/failure notification. |
| **Precondition** | User holds `PIPELINE_CREATE`/`PIPELINE_EXECUTE`; workspace has remaining `etl_jobs` quota. |
| **Postcondition** | Transformed Parquet output written atomically with parent lineage pointer recorded. |

**Table 3.6:** Functional Requirement 05 (FR-05)

| Field | Specification |
|---|---|
| **Functional Requirement ID** | FR-05 |
| **Name** | Statistical Modeling & Hypothesis Testing |
| **Description** | The system shall execute descriptive statistics, confidence intervals, t-tests, ANOVA, chi-square independence tests, correlation matrices, and OLS linear regressions using SciPy/NumPy over workspace datasets. |
| **Input** | Target `dataset_id`, test/model type, numeric/categorical column selections, significance alpha. |
| **Output** | Computed test statistics, p-values, degrees of freedom, regression coefficients, diagnostic metrics persisted as `AnalysisResult`. |
| **Precondition** | Dataset contains valid numeric/categorical features matching selected statistical test constraints. |
| **Postcondition** | Verified statistical evidence stored in database for dashboard inspection and executive reporting. |

**Table 3.7:** Functional Requirement 06 (FR-06)

| Field | Specification |
|---|---|
| **Functional Requirement ID** | FR-06 |
| **Name** | Automated Machine Learning (AutoML) & Inference |
| **Description** | The system shall inspect dataset targets, validate supervised classification or regression tasks, train and benchmark multiple candidate scikit-learn algorithms, store serialized model artifacts (`joblib`) with SHA-256 verification, and serve predictions on new payloads. |
| **Input** | `dataset_id`, `target_column`, optional feature list, task type, or JSON inference feature payload. |
| **Output** | `ModelTrainingRun` progress, ranked `TrainedModel` leaderboard, `ModelEvaluation` metrics/feature importance, and live predictions. |
| **Precondition** | User holds `MODEL_TRAIN` / `MODEL_PREDICT`; target column has sufficient non-null rows and valid cardinality. |
| **Postcondition** | Trained model artifact persisted cleanly; completion/failure notification and audit log emitted. |

**Table 3.8:** Functional Requirement 07 (FR-07)

| Field | Specification |
|---|---|
| **Functional Requirement ID** | FR-07 |
| **Name** | Anomaly Detection Engine |
| **Description** | The system shall support statistical (Z-Score, Modified Z-Score, IQR, Rolling Window) and ML-based (Isolation Forest, LOF, One-Class SVM, DBSCAN, Ensemble) anomaly detection with severity scoring across numeric features. |
| **Input** | `dataset_id`, selected feature columns, detector algorithm, sensitivity/contamination threshold. |
| **Output** | `AnomalyDetectionRun` summary, anomaly percentage, and ranked `AnomalyResultRecord` items with row indices and severity levels. |
| **Precondition** | User holds `ANOMALY_RUN`; dataset has at least one non-constant numeric column. |
| **Postcondition** | Outlier records persisted cleanly for investigation, Ask Data retrieval, and report compilation. |

**Table 3.9:** Functional Requirement 08 (FR-08)

| Field | Specification |
|---|---|
| **Functional Requirement ID** | FR-08 |
| **Name** | Time-Series Forecasting |
| **Description** | The system shall validate temporal columns, resample time-series data at configurable frequencies, evaluate historical backtest accuracy, and generate multi-step future point forecasts with upper and lower prediction bounds. |
| **Input** | `dataset_id`, datetime column, target numeric metric column, frequency (`D`/`W`/`M`), forecast horizon, algorithm selection. |
| **Output** | `ForecastRun` evaluation metrics (MAE, RMSE, MAPE) and `ForecastResultRecord` series of historical vs. predicted bounds. |
| **Precondition** | User holds `FORECAST_RUN`; dataset contains parseable timestamps and sufficient chronological observations. |
| **Postcondition** | Forecast horizon projections stored and accessible for chart visualization and reports. |

**Table 3.10:** Functional Requirement 09 (FR-09)

| Field | Specification |
|---|---|
| **Functional Requirement ID** | FR-09 |
| **Name** | AI Insights & Evidence-Grounded Ask Data |
| **Description** | The system shall parse natural-language questions into allowlisted analytical operations, compute exact evidence over Silver Parquet or stored ML/anomaly/forecast results, enforce prompt-injection filtering, and synthesize responses via Gemini, Groq, or deterministic fallbacks. |
| **Input** | Natural-language question, `dataset_id`, optional `conversation_id`, preferred AI provider. |
| **Output** | Grounded answer narrative, supporting facts/tabular preview, follow-up suggestions, and persisted `AIConversationMessage` history. |
| **Precondition** | User holds `AI_CHAT` / `AI_INSIGHT_GENERATE`; workspace within monthly `ai_requests` quota. |
| **Postcondition** | Conversation turn persisted; AI usage counter incremented; 80% quota warning notification triggered when threshold reached. |

**Table 3.11:** Functional Requirement 10 (FR-10)

| Field | Specification |
|---|---|
| **Functional Requirement ID** | FR-10 |
| **Name** | Executive Reporting, Scheduling & Exports |
| **Description** | The system shall compile customizable multi-section analytical reports into downloadable artifacts (`PDF`, `XLSX`, `DOCX`, `CSV`, `JSON`, `HTML`), maintain immutable `ReportVersion` snapshots, and manage recurring schedule configurations. |
| **Input** | `dataset_id`, report title, selected visible sections, output format, or schedule cron/frequency settings. |
| **Output** | Downloadable formatted artifact file, preview payload, immutable version checksum, and ready/failed notification. |
| **Precondition** | User holds `REPORT_CREATE` / `REPORT_GENERATE` / `REPORT_SCHEDULE`. |
| **Postcondition** | Versioned artifact persisted to workspace storage and logged cleanly. |

**Table 3.12:** Functional Requirement 11 (FR-11)

| Field | Specification |
|---|---|
| **Functional Requirement ID** | FR-11 |
| **Name** | SaaS Subscriptions, Usage Metering & Billing |
| **Description** | The system shall provision plan subscriptions (`Starter`, `Professional`, `Enterprise`), meter resource usage safely under PostgreSQL row locks (`SELECT ... FOR UPDATE`), enforce hard quotas, support plan changes/cancellations, and idempotently process signed billing webhooks. |
| **Input** | `workspace_id`, target `plan_slug`, billing provider payloads (`Mock` or `Stripe` webhook events with signature header). |
| **Output** | Subscription state, usage percentage breakdown, checkout/portal session URL, reconciled usage counters, immutable `BillingEvent`. |
| **Precondition** | Owner capability (`BILLING_MANAGE`) for plan mutations; cryptographic webhook verification for external events. |
| **Postcondition** | Workspace entitlements updated atomically; billing/payment notifications emitted. |

**Table 3.13:** Functional Requirement 12 (FR-12)

| Field | Specification |
|---|---|
| **Functional Requirement ID** | FR-12 |
| **Name** | Centralized Notifications & Production Hardening |
| **Description** | The system shall deliver workspace/user in-app notifications and HTML-escaped emails (with mandatory security alerts), enforce global CSRF/CORS/security headers/rate limits, expose `/health/live`, `/health/ready`, and `/api/v1/metrics`, redact secrets from structured logs, and provide expired session/temp storage cleanup. |
| **Input** | Platform event triggers, user notification preferences, HTTP requests, health/metrics probes. |
| **Output** | Notification records, unread badge counts, redacted JSON logs, Prometheus/JSON metrics, safe standardized error envelopes. |
| **Precondition** | Validated runtime environment (`validate_production_config()` passes in production mode). |
| **Postcondition** | Users alerted cleanly; operational state observable without leaking PII or credentials. |

### 3.3.2. Non-Functional Requirements

1. **Security & Tenant Isolation:** Zero cross-tenant read or mutation access (foreign workspace/resource identifiers return HTTP 404/403). Session cookies enforce `HttpOnly`, `SameSite=Lax`, and `Secure=True` in production HTTPS. All mutating routes require CSRF validation (except public auth entry endpoints and signature-verified webhooks). Sensitive tokens/passwords are scrubbed before logging.
2. **Performance & Resource Bounds:** Uploads stream cleanly without exhausting server RAM; large CSV/Parquet aggregations sample cleanly where bounded; list APIs enforce pagination (`page`, `page_size` <= 100); PostgreSQL queries utilize indexed workspace foreign keys and connection pooling (`pool_pre_ping=True`).
3. **Reliability & Fault Tolerance:** Email/notification failures never roll back or break upstream business transactions; unhandled exceptions return sanitized JSON envelopes with `request_id` correlation rather than crashing workers or leaking stack traces; AI orchestration automatically falls back from Gemini -> Groq -> Programmatic deterministic synthesis on provider outage.
4. **Maintainability & Modularity:** Clean separation of concerns across `api/v1` routers, `schemas` contracts, `services` domain logic, `db/models`, and provider abstractions (`BaseStorageService`, `BaseBillingProvider`, `BaseEmailProvider`, `BaseAIProvider`).
5. **Observability & Deployability:** Containerized non-root Docker builds, Kubernetes-compatible liveness/readiness HTTP probes, zero-secret `.env.example` templates, automated Alembic migrations, and automated CI checks (`pytest`, `tsc`, `eslint`, `next build`).

### 3.3.3. Requirements Baseline

**Table 3.14:** Requirements Baseline Specification

| Baseline ID | Subsystem Scope | Core Deliverables & Acceptance Criterion | Target Priority |
|---|---|---|---|
| **BL-01** | Core Platform & Multi-Tenancy (Phases 1–2) | Session cookies, CSRF, 4-role RBAC, Workspace/Member/Invite/Audit models | Critical (P0) |
| **BL-02** | Lakehouse & Ingestion (Phases 3–5) | Streaming upload, Bronze/Silver/Gold Parquet, Profiling, Quality, EDA, ETL | Critical (P0) |
| **BL-03** | Predictive Intelligence (Phases 6–8) | SciPy Statistics, scikit-learn AutoML, Anomaly Detection, Forecasting | High (P1) |
| **BL-04** | Grounded AI & Reporting (Phases 9–10) | Allowlisted Ask Data, Gemini/Groq/Fallback, Multi-format Reports & Schedules | High (P1) |
| **BL-05** | SaaS Monetization & Hardening (Phases 11–12) | Plans, Quotas (`FOR UPDATE`), Billing, Notifications, Rate Limit, Health/CI | Critical (P0) |

### 3.3.4. Need to Feature Mapping

**Table 3.15:** Need-to-Feature Traceability Matrix

| Need ID | User Need Summary | Mapped Requirement | Implemented Software Component |
|---|---|---|---|
| N-01 | Secure authentication & workspace access | FR-01 | `app/api/v1/auth.py`, `app/core/security.py`, `app/api/deps.py` |
| N-02 | Team RBAC governance & audit trail | FR-01 | `app/core/permissions.py`, `app/services/audit_service.py` |
| N-03 | Safe dataset ingestion & Lakehouse layers | FR-02 | `app/services/dataset_service.py`, `app/services/lakehouse/` |
| N-04 | Automated profiling, quality & EDA | FR-03 | `app/services/profiling_service.py`, `quality_service.py`, `eda_service.py` |
| N-05 | Reproducible visual ETL pipelines | FR-04 | `app/services/etl/engine.py`, `executor.py`, `/dashboard/etl` |
| N-06 | Statistical inference & regression | FR-05 | `app/services/statistics_service.py`, `/dashboard/statistics` |
| N-07 | Automated ML training & scoring | FR-06 | `app/services/ml/trainer.py`, `/dashboard/machine-learning` |
| N-08 | Multivariate outlier & anomaly detection | FR-07 | `app/services/anomaly_service.py`, `/dashboard/anomalies` |
| N-09 | Multi-horizon time-series forecasting | FR-08 | `app/services/forecast_service.py`, `/dashboard/forecasting` |
| N-10 | Grounded Ask Data & AI insights | FR-09 | `app/services/ai/ask_data_service.py`, `intent_parser.py` |
| N-11 | Executive multi-format reporting & export | FR-10 | `app/services/reports/report_service.py`, `/dashboard/reports` |
| N-12 | Quotas, billing, notifications & hardening | FR-11, FR-12 | `billing_service.py`, `notification_service.py`, `core/middleware/` |

## 3.4. Gantt Chart

The development of **Lumina Analytics** was structured across twelve sequential engineering sprints/phases transitioning cleanly from infrastructure foundations to analytics, AI, billing, and production hardening.

```mermaid
flowchart LR
    P1["Phase 1-2: Auth, Tenancy & RBAC (Weeks 1-3)"] --> P2["Phase 3-4: Ingestion, Lakehouse, Quality & EDA (Weeks 4-6)"]
    P2 --> P3["Phase 5-6: Visual ETL & Statistical Engine (Weeks 7-9)"]
    P3 --> P4["Phase 7-8: AutoML, Anomalies & Forecasting (Weeks 10-12)"]
    P4 --> P5["Phase 9-10: AI Ask Data & Reports (Weeks 13-15)"]
    P5 --> P6["Phase 11-12: SaaS Billing, Notifications & Hardening (Weeks 16-18)"]
```

**Figure 3.1:** Project Development Timeline and Phased Execution Flow (Gantt Representation)

**Table 3.16:** Phased Development Schedule Breakdown (Phases 1–12)

| Phase Group | Timeline Window | Key Milestones Delivered | Verification Gate |
|---|---|---|---|
| **Phase 1–2** | Weeks 1–3 | FastAPI + Next.js scaffold, PostgreSQL, Auth cookies, Workspaces, RBAC | Auth & Tenancy pytest suite |
| **Phase 3–4** | Weeks 4–6 | Streaming Upload, Bronze->Silver Parquet, Profiling, Quality, EDA | Ingestion & Quality tests |
| **Phase 5–6** | Weeks 7–9 | Visual ETL Pipeline Engine, Gold artifacts, SciPy Statistical Analysis | ETL & Statistics API tests |
| **Phase 7–8** | Weeks 10–12 | AutoML Training/Prediction, 9 Anomaly Detectors, Forecasting Horizon | ML, Anomaly & Forecast tests |
| **Phase 9–10** | Weeks 13–15 | Ask Data Intent/Registry, Gemini/Groq Providers, Multi-Format Reports | Phase 9 & 10 integration suites |
| **Phase 11–12** | Weeks 16–18 | Plans/Quotas/Billing, Notifications, Security Middleware, Health/CI/Docker | Full 250-test suite & Next build |

## 3.5. Hurdles in Optimizing the Current System

1. **Memory Bottlenecks on Large Uploads and Transformations:** Loading entire user files into Python memory risks worker OOM crashes; mitigated via chunked streaming ingestion (`save_stream`), strict `max_upload_bytes` limits per plan, and lazy/bounded DataFrame sampling during profiling and Ask Data execution.
2. **Preventing AI Hallucinations While Preserving Natural Language Flexibility:** Free-form LLM code generation poses execution security risks (`eval`/`exec`) and arithmetic drift; solved by separating natural-language parsing (`IntentParser`) from deterministic allowlisted DataFrame execution (`AnalyticalOperationRegistry`).
3. **Concurrent Quota Race Conditions:** Parallel API requests can bypass naive integer quota checks; addressed via transactional PostgreSQL `SELECT ... FOR UPDATE` row locks inside `UsageMeteringService`.
4. **Maintaining Backward Compatibility Across Additive Hardening:** Introducing global CSRF, rate limiting, and standardized error envelopes (`code`, `message`, `request_id`) across an existing 11-phase API risked breaking existing clients; resolved by preserving `detail` fields, exempting public credential entry routes (`/auth/login`, `/auth/register`) and signed webhooks, and running full end-to-end regression testing.

## 3.6. Chapter Summary

Chapter 3 detailed the requirements engineering process for **Lumina Analytics**, identifying five primary stakeholder groups, cataloging twelve core user needs (Table 3.1), formally specifying Functional Requirements FR-01 through FR-12 (Tables 3.2–3.13), defining five non-functional quality dimensions, establishing a traceability matrix (Table 3.15), presenting the 12-phase schedule (Figure 3.1 and Table 3.16), and summarizing key engineering optimization hurdles. Chapter 4 translates these requirements into formal system, database, and UML object-oriented designs.

---

# Chapter 4
# DESIGN

## 4.1. Software Process Model

**Lumina Analytics** follows an **Iterative and Incremental Agile Software Process Model** structured across twelve vertically deliverable engineering increments (Phases 1–12). Rather than deferring backend-frontend integration or database migrations until the end of the project (as in rigid Waterfall models), each phase delivers:

1. Incremental **Alembic PostgreSQL schema migrations** (`0001` through `0012`).
2. Domain **SQLAlchemy models**, **Pydantic v2 validation schemas**, and **Service-layer business logic**.
3. Versioned **FastAPI `/api/v1` REST endpoints** with RBAC and tenant checks.
4. Corresponding **Next.js TypeScript frontend modules** and **typed API client bindings**.
5. Automated **unit, RBAC, cross-tenant security, and integration tests** executed via `pytest`.

```mermaid
flowchart LR
    REQ["Phase Requirements & Audit"] --> DB["Alembic Schema & Models"]
    DB --> SVC["Backend Services & API Routes"]
    SVC --> FE["Next.js Frontend UI & Client"]
    FE --> TEST["Pytest Cross-Tenant & Build Verification"]
    TEST -->|"Next Phase Increment"| REQ
```

**Figure 4.1:** Iterative Incremental Agile Process Model Adopted for Lumina Analytics

### 4.1.1. Benefits of Selected Model

- **Early Risk Elimination:** Multi-tenant isolation, authentication cookies, and storage security boundaries were implemented and tested in Phases 1–3 before any AI or ML layer was built atop them.
- **Additive Schema Evolution:** Forward-only Alembic migrations allowed seamless expansion from core auth tables to Lakehouse, ML, AI, Billing, and Notification schemas without data loss.
- **Continuous Regression Confidence:** Each completed phase contributed persistent test suites (`250` total tests by Phase 12), catching unintended side effects immediately when global middleware or hooks were added.
- **Modular Parallelism:** Provider abstractions (Storage, AI, Billing, Email) enabled offline deterministic testing first while keeping production adapters (`S3`, `Gemini`, `Stripe`, `SMTP/Resend`) cleanly pluggable.

### 4.1.2. Limitations of Selected Model

- **Interface Refactoring Overhead:** Adding cross-cutting concerns in late phases (such as Phase 11 quota hooks and Phase 12 global CSRF middleware, notification hooks, and standardized error envelopes) required auditing and retrofitting routers built during earlier phases.
- **Documentation Maintenance:** Frequent incremental expansions across 12 phases demand disciplined synchronization of OpenAPI specifications, `ARCHITECTURE.md`, `.env.example` templates, and requirement traceability matrices.

## 4.2. Design

### 4.2.1. Methodology of the Proposed System

The architectural methodology combines **Clean Layered Modular Monolith Design**, the **Bronze-Silver-Gold Medallion Pattern**, and a **Zero-Trust Request Pipeline**:

1. **Incoming Request Hardening Pipeline (`app/main.py`):** Every HTTP request enters `RequestIDMiddleware` (assigning/propagating UUID `X-Request-ID` and timing latency), passes strict explicit `CORSMiddleware`, receives defense-in-depth HTTP security headers via `SecurityHeadersMiddleware`, undergoes sliding-window throttling in `RateLimitMiddleware`, and passes `CSRFMiddleware` (Double-Submit Cookie enforcement on cookie-authenticated mutations).
2. **Dependency-Injected Tenant & RBAC Enforcement (`app/api/deps.py`, `app/core/permissions.py`):** Protected endpoints resolve `get_current_user` from SHA-256 hashed session tokens in PostgreSQL, verify workspace membership via `get_workspace_context`, and assert `require_capability(WorkspaceCapability)` against the matrix below.

**Table 4.1:** Workspace Role-Based Access Control (RBAC) Capability Matrix

| Capability Domain | `OWNER` | `ADMIN` | `MEMBER` | `VIEWER` |
|---|---|---|---|---|
| Workspace Delete / Archive / Ownership Transfer / Billing Manage | Allowed | Denied | Denied | Denied |
| Workspace Update / Member Role Update / Invitations / Audit View | Allowed | Allowed | Denied | Denied |
| Dataset Upload / Delete / ETL Create & Execute / ML Train / Anomaly Run / Forecast Run / AI Generate / Report Create & Schedule | Allowed | Allowed | Allowed | Denied |
| Dataset View & Download / Pipeline View / Model View & Predict / Ask Data Chat / AI View / Report View / Billing View / Notifications | Allowed | Allowed | Allowed | Allowed |

3. **Medallion Lakehouse Processing Methodology:**
   - **Bronze Layer:** Raw uploaded CSV/JSON/Excel/Parquet bytes verified for magic signatures and safely written via `BaseStorageService` with SHA-256 checksums.
   - **Silver Layer:** Normalized tabular schema converted to compressed Apache Parquet (`pyarrow`), powering Profiling, Quality, EDA, Statistics, AutoML, Anomaly Detection, Forecasting, and Ask Data.
   - **Gold Layer:** Curated transformation outputs produced by Visual ETL pipelines with parent artifact lineage pointers.

### 4.2.2. Entity Relationship Diagram

Figure 4.2 models the authoritative PostgreSQL relational entities implemented in `backend/app/db/models/` and versioned through Alembic `0012_notifications_and_hardening`.

```mermaid
erDiagram
    User ||--o{ Membership : "belongs_via"
    User ||--o{ UserSession : "holds"
    User ||--o| UserNotificationPreferences : "configures"
    User ||--o{ Workspace : "owns"
    Workspace ||--o{ Membership : "has_members"
    Workspace ||--o{ Invitation : "issues"
    Workspace ||--o{ AuditEvent : "records"
    Workspace ||--o{ Dataset : "contains"
    Workspace ||--o{ EtlPipeline : "defines"
    Workspace ||--o{ ModelTrainingRun : "runs_ml"
    Workspace ||--o{ AnomalyDetectionRun : "runs_anomaly"
    Workspace ||--o{ ForecastRun : "runs_forecast"
    Workspace ||--o{ AIConversation : "hosts_ai"
    Workspace ||--o{ Report : "produces"
    Workspace ||--o| WorkspaceSubscription : "subscribes"
    Workspace ||--o{ WorkspaceUsage : "meters"
    Workspace ||--o{ Notification : "emits"

    Dataset ||--o{ LakehouseArtifact : "stores_layers"
    Dataset ||--o{ AnalysisResult : "stores_eda_stats"
    Dataset ||--o{ EtlPipeline : "feeds"
    Dataset ||--o{ ModelTrainingRun : "trains_on"
    Dataset ||--o{ AnomalyDetectionRun : "scanned_by"
    Dataset ||--o{ ForecastRun : "forecasted_by"
    Dataset ||--o{ AIConversation : "queried_in"
    Dataset ||--o{ AIInsight : "summarized_by"
    Dataset ||--o{ AIExecutiveSummary : "narrated_in"
    Dataset ||--o{ Report : "compiled_into"

    EtlPipeline ||--o{ EtlPipelineRun : "executes"
    ModelTrainingRun ||--o{ TrainedModel : "produces"
    TrainedModel ||--o{ ModelEvaluation : "evaluated_by"
    AnomalyDetectionRun ||--o{ AnomalyResultRecord : "flags"
    ForecastRun ||--o{ ForecastResultRecord : "projects"
    AIConversation ||--o{ AIConversationMessage : "contains"
    Report ||--o{ ReportVersion : "snapshots"
    Report ||--o{ ReportSchedule : "schedules"
    Plan ||--o{ PlanEntitlement : "grants"
    Plan ||--o{ WorkspaceSubscription : "defines_tier"

    User {
        uuid id PK
        string email UK
        string full_name
        string hashed_password
        string account_status
    }
    Workspace {
        uuid id PK
        uuid owner_id FK
        string name
        string slug UK
        string status
    }
    Membership {
        uuid id PK
        uuid user_id FK
        uuid workspace_id FK
        string role
        string status
    }
    Dataset {
        uuid id PK
        uuid workspace_id FK
        string display_name
        string file_format
        string storage_key
        string checksum_sha256
        bigint file_size_bytes
        string status
    }
    LakehouseArtifact {
        uuid id PK
        uuid dataset_id FK
        uuid workspace_id FK
        string layer
        string storage_key
        uuid lineage_parent_artifact_id
    }
    TrainedModel {
        uuid id PK
        uuid training_run_id FK
        uuid workspace_id FK
        string algorithm
        string artifact_storage_key
        jsonb validation_metrics
    }
    Report {
        uuid id PK
        uuid workspace_id FK
        uuid dataset_id FK
        string title
        string artifact_format
        string status
        int current_version
    }
    WorkspaceSubscription {
        uuid id PK
        uuid workspace_id FK
        uuid plan_id FK
        string status
        boolean cancel_at_period_end
    }
    Notification {
        uuid id PK
        uuid workspace_id FK
        uuid user_id FK
        string type
        string severity
        boolean is_read
    }
```

**Figure 4.2:** Entity Relationship Diagram (ERD) of Lumina Analytics PostgreSQL Metadata Schema

### 4.2.3. UML Diagrams

#### 4.2.3.1. Use Case Diagram of the System

Figure 4.3 illustrates the UML Use Case view defining actor interactions with the **Lumina Analytics** system boundary across authentication, governance, data engineering, predictive analytics, conversational AI, reporting, billing, and notifications.

```mermaid
flowchart LR
    Viewer(["<<actor>> Viewer"])
    Member(["<<actor>> Analyst / Member"])
    Admin(["<<actor>> Workspace Admin"])
    Owner(["<<actor>> Workspace Owner"])
    ExtProviders(["<<actor>> External AI / Billing / Email"])

    subgraph Boundary["Lumina Analytics SaaS Platform"]
        UC_Auth(["UC-01: Register, Sign In & Rotate Session"])
        UC_Ingest(["UC-02: Upload Dataset & Silver Standardization"])
        UC_Explore(["UC-03: Profile, Quality Audit, EDA & Statistics"])
        UC_ETL(["UC-04: Design & Execute Visual ETL Pipelines"])
        UC_Pred(["UC-05: Train AutoML, Detect Anomalies & Forecast"])
        UC_AI(["UC-06: Ask Data Q&A & AI Executive Summary"])
        UC_Rep(["UC-07: Generate, Download & Schedule Reports"])
        UC_Team(["UC-08: Manage Members, Invites & Audit Logs"])
        UC_Bill(["UC-09: Manage Subscriptions, Quotas & Webhooks"])
        UC_Notif(["UC-10: View Notifications & Configure Preferences"])
    end

    Viewer --> UC_Auth
    Viewer --> UC_Explore
    Viewer --> UC_AI
    Viewer --> UC_Rep
    Viewer --> UC_Notif

    Member --> UC_Ingest
    Member --> UC_Explore
    Member --> UC_ETL
    Member --> UC_Pred
    Member --> UC_AI
    Member --> UC_Rep

    Admin --> UC_Team
    Admin --> UC_Notif

    Owner --> UC_Team
    Owner --> UC_Bill

    UC_AI -.->|"<<include>>"| ExtProviders
    UC_Bill -.->|"<<include>>"| ExtProviders
    UC_Notif -.->|"<<extend>>"| ExtProviders
```

**Figure 4.3:** UML Use Case Diagram of Lumina Analytics

#### 4.2.3.2. Class Diagram of the System

Figure 4.4 models the core backend object-oriented architecture using UML Class notation, highlighting entity relationships, service orchestrators, and strategy-pattern provider interfaces (`BaseStorageService`, `BaseBillingProvider`, `BaseEmailProvider`, `AIProviderManager`).

```mermaid
classDiagram
    class User {
        +UUID id
        +String email
        +String full_name
        +String account_status
        +verify_password(plain) bool
    }

    class Workspace {
        +UUID id
        +String name
        +String slug
        +UUID owner_id
        +String status
    }

    class Membership {
        +UUID id
        +UUID user_id
        +UUID workspace_id
        +String role
        +String status
    }

    class Dataset {
        +UUID id
        +UUID workspace_id
        +String file_format
        +String storage_key
        +String checksum_sha256
        +int row_count
        +String status
    }

    class EtlExecutor {
        +execute_pipeline(db, pipeline, run) EtlPipelineRun
        +preview_pipeline(db, dataset, steps) Dict
    }

    class AutoMLTrainer {
        +execute_automl_training(db, run, dataset) ModelTrainingRun
        +predict_with_model(model_artifact, payload) Dict
    }

    class AskDataService {
        +process_question(db, dataset, question, ws_id) Dict
        -validate_safety(question) str
    }

    class ReportService {
        +generate_report(db, report) Report
        +get_report_preview(db, report) ReportPreviewResponse
    }

    class NotificationService {
        +notify_user(db, ws_id, user_id, type, title) Notification
        +notify_workspace(db, ws_id, type, title) Notification
        +mark_all_as_read(db, user_id, ws_id) int
        +update_preferences(db, user_id, updates) UserNotificationPreferences
    }

    class UsageMeteringService {
        +require_quota(db, ws_id, metric, amount) void
        +record_usage(db, ws_id, metric, amount) void
        +reconcile_storage_usage(db, ws_id) int
    }

    class BaseStorageService {
        <<abstract>>
        +save_stream(stream, key, max_bytes)* Tuple
        +save_bytes(data, key)* Tuple
        +delete(key)* void
        +get_local_path(key)* Path
    }

    class LocalStorageService {
        +Path root_dir
        +save_stream(stream, key, max_bytes) Tuple
        +get_local_path(key) Path
    }

    class BaseEmailProvider {
        <<abstract>>
        +String provider_name
        +send_email(message)* EmailSendResult
    }

    class MockEmailProvider {
        +send_email(message) EmailSendResult
    }

    class SMTPEmailProvider {
        +send_email(message) EmailSendResult
    }

    class ResendEmailProvider {
        +send_email(message) EmailSendResult
    }

    class BaseBillingProvider {
        <<abstract>>
        +create_checkout_session(...)* Dict
        +verify_webhook(payload, sig)* Dict
    }

    class StripeBillingProvider {
        +verify_webhook(payload, sig) Dict
    }

    class MockBillingProvider {
        +verify_webhook(payload, sig) Dict
    }

    User "1" --> "*" Membership
    Workspace "1" --> "*" Membership
    Workspace "1" --> "*" Dataset
    Dataset "1" <-- "*" EtlExecutor : transforms
    Dataset "1" <-- "*" AutoMLTrainer : trains_on
    Dataset "1" <-- "*" AskDataService : queries
    Dataset "1" <-- "*" ReportService : compiles
    BaseStorageService <|.. LocalStorageService
    BaseEmailProvider <|.. MockEmailProvider
    BaseEmailProvider <|.. SMTPEmailProvider
    BaseEmailProvider <|.. ResendEmailProvider
    BaseBillingProvider <|.. StripeBillingProvider
    BaseBillingProvider <|.. MockBillingProvider
    NotificationService ..> BaseEmailProvider : dispatches
    Dataset <-- UsageMeteringService : meters
```

**Figure 4.4:** UML Class Diagram of Core Domain Entities, Services, and Provider Abstractions

#### 4.2.3.3. Activity Diagram of the System

Figure 4.5 presents the UML Activity flow from user authentication and RBAC authorization through dataset ingestion, Medallion storage, downstream analytics/AI execution, report export, and asynchronous user notification.

```mermaid
flowchart TD
    Start(("Start")) --> Login["User Submits Sign-In Credentials"]
    Login --> Lockout{"Brute-Force Lockout Active?"}
    Lockout -->|"Yes"| Return429["Return HTTP 429 + Retry-After + Log Security Event"]
    Lockout -->|"No"| VerifyPwd{"Password Valid?"}
    VerifyPwd -->|"No"| RecordFail["Increment Failure Counter & Return HTTP 401"]
    VerifyPwd -->|"Yes"| IssueCookies["Rotate Session & Set HttpOnly + CSRF Cookies"]

    IssueCookies --> Action["User Initiates Workspace Mutation (Upload / ETL / ML / Ask / Report)"]
    Action --> SecCheck{"CSRF, Rate Limit, Membership & RBAC Valid?"}
    SecCheck -->|"No"| RejectReq["Return Safe JSON Error Envelope (403/404/429)"]
    SecCheck -->|"Yes"| QuotaCheck{"Workspace Plan Quota Available (FOR UPDATE)?"}
    QuotaCheck -->|"No"| RejectQuota["Emit Quota Exceeded Notification & Reject (402/413)"]
    QuotaCheck -->|"Yes"| ForkBranch["Select Analytical Workflow"]

    ForkBranch --> Ingest["Stream Upload -> Magic Bytes -> Bronze & Silver Parquet"]
    ForkBranch --> ETL_ML["Run Visual ETL / Statistics / AutoML / Anomaly / Forecast"]
    ForkBranch --> Ask["Ask Data: Safety Filter -> IntentParser -> OperationRegistry -> AI Narrative"]
    ForkBranch --> Rep["Generate Multi-Format Report Artifact & ReportVersion"]

    Ingest --> Persist["Persist Metadata, AuditEvent & Reconcile Usage in PostgreSQL"]
    ETL_ML --> Persist
    Ask --> Persist
    Rep --> Persist

    Persist --> Notify["Dispatch Non-Blocking Notification & Optional Escaped Email"]
    Notify --> End(("End"))
    Return429 --> End
    RecordFail --> End
    RejectReq --> End
    RejectQuota --> End
```

**Figure 4.5:** UML Activity Diagram for End-to-End Ingestion, Analytics, AI Querying, and Reporting

#### 4.2.3.4. Sequence Diagram of the System

Figure 4.6 illustrates the exact runtime interaction sequence between the Next.js frontend, security middleware stack, FastAPI routers, PostgreSQL transactional quota locks, analytical engine, AI providers, and notification subsystem during an **Ask Data** query.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant NextJS as "Next.js Dashboard Client"
    participant MW as "FastAPI Middleware (RequestID/Rate/CSRF)"
    participant API as "AI Router (/api/v1/datasets/{id}/ask)"
    participant Guard as "RBAC & UsageMeteringService"
    participant Engine as "AskDataService & IntentParser"
    participant AI as "AIProviderManager (Gemini/Groq/Fallback)"
    participant DB as "PostgreSQL & Parquet Storage"
    participant Notif as "NotificationService & EmailProvider"

    User->>NextJS: Submit natural-language question
    NextJS->>MW: POST /datasets/{id}/ask (Session Cookie + X-CSRF-Token)
    MW->>MW: Assign X-Request-ID, verify Rate Limit & Double-Submit CSRF
    MW->>API: Forward validated request
    API->>Guard: Verify UserSession, Workspace Membership & AI_CHAT capability
    Guard->>DB: SELECT ... FOR UPDATE on WorkspaceUsage (ai_requests)
    DB-->>Guard: Quota verified
    API->>Engine: process_question(dataset, question, workspace_id)
    Engine->>Engine: Check prompt-injection policy & sanitize input
    Engine->>DB: Load Silver Parquet DataFrame
    Engine->>Engine: Parse intent & compute deterministic evidence via Registry
    Engine->>AI: generate(grounded_evidence_prompt)
    AI-->>Engine: Grounded narrative (or programmatic fallback)
    Engine->>DB: Persist AIConversation & AIConversationMessage
    Engine-->>API: Structured answer + evidence facts + latency
    API->>Guard: record_usage(ai_requests + 1)
    alt AI quota >= 80%
        API->>Notif: notify_workspace(AI_QUOTA_WARNING, send_email=True)
        Notif->>DB: Insert Notification record
        Notif->>Notif: Render escaped HTML template & send via EmailProvider
    end
    API-->>MW: 200 OK JSON Response
    MW-->>NextJS: Return JSON + X-Request-ID + Security Headers
    NextJS-->>User: Render verified narrative, table preview & badge update
```

**Figure 4.6:** UML Sequence Diagram for Authenticated Ask Data & Quota-Metered Execution Flow

#### 4.2.3.5. Component Diagram of the System

Figure 4.7 represents the physical and logical UML Component Diagram decomposing **Lumina Analytics** into modular deployable components and dependencies.

```mermaid
flowchart TB
    subgraph ClientTier["Client & Edge Layer"]
        FE_Comp["<<component>> Next.js App Router Frontend"]
        Proxy_Comp["<<component>> Nginx TLS Reverse Proxy"]
    end

    subgraph GatewayTier["FastAPI Security & API Gateway"]
        MW_Comp["<<component>> Middleware Stack (RequestID, CORS, SecurityHeaders, RateLimit, CSRF)"]
        API_Comp["<<component>> REST API v1 Routers (Auth, Datasets, ETL, ML, AI, Reports, Billing, Notifications)"]
        Obs_Comp["<<component>> Health Probes, MetricsRegistry & Redacting Logger"]
    end

    subgraph DomainTier["Analytical & Business Services"]
        Lake_Comp["<<component>> Ingestion & Medallion Lakehouse Service"]
        Analytics_Comp["<<component>> Profiling, Quality, EDA, ETL & Statistics Engine"]
        ML_Comp["<<component>> AutoML, Anomaly Detection & Forecasting Engine"]
        AI_Comp["<<component>> Ask Data, Insights & Prompt Guard Service"]
        Gov_Comp["<<component>> Billing, Quota Metering, Notifications & Cleanup Service"]
    end

    subgraph AdapterTier["External & Storage Adapters"]
        Storage_Adp["<<component>> Storage Adapter (Local / S3)"]
        AI_Adp["<<component>> AI Providers (Gemini / Groq / Fallback)"]
        Bill_Adp["<<component>> Billing Providers (Mock / Stripe)"]
        Mail_Adp["<<component>> Email Providers (Mock / SMTP / Resend)"]
    end

    subgraph InfraTier["Persistent Infrastructure"]
        PG_DB[("<<database>> PostgreSQL 16")]
        Obj_FS[("<<storage>> Bronze / Silver / Gold Parquet & Artifacts")]
    end

    FE_Comp -->|HTTPS| Proxy_Comp
    Proxy_Comp -->|HTTP/REST| MW_Comp
    MW_Comp --> API_Comp
    MW_Comp --> Obs_Comp
    API_Comp --> Lake_Comp
    API_Comp --> Analytics_Comp
    API_Comp --> ML_Comp
    API_Comp --> AI_Comp
    API_Comp --> Gov_Comp

    Lake_Comp --> Storage_Adp
    Analytics_Comp --> Storage_Adp
    ML_Comp --> Storage_Adp
    AI_Comp --> AI_Adp
    Gov_Comp --> Bill_Adp
    Gov_Comp --> Mail_Adp

    API_Comp --> PG_DB
    Gov_Comp --> PG_DB
    Storage_Adp --> Obj_FS
```

**Figure 4.7:** UML Component Diagram of Lumina Analytics Multi-Tenant Platform

## 4.3. Chapter Summary

Chapter 4 presented the complete software engineering and system design of **Lumina Analytics**. Section 4.1 justified adopting the Iterative and Incremental Agile Model, analyzing its governance advantages and refactoring trade-offs. Section 4.2 detailed the multi-tenant request hardening methodology, role capability matrix (Table 4.1), authoritative PostgreSQL Entity Relationship Diagram (Figure 4.2), and full suite of standard UML diagrams: Use Case (Figure 4.3), Class (Figure 4.4), Activity (Figure 4.5), Sequence (Figure 4.6), and Component (Figure 4.7).

---

## REFERENCES

- **[1]** F. Provost and T. Fawcett, *Data Science for Business: What You Need to Know about Data Mining and Data-Analytic Thinking*. Sebastopol, CA, USA: O'Reilly Media, 2013.
- **[2]** M. Armbrust, A. Ghodsi, R. Xin, and M. Zaharia, "Lakehouse: A New Generation of Open Platforms that Unify Data Warehousing and Advanced Analytics," in *Proc. 11th Conf. on Innovative Data Systems Research (CIDR)*, 2021.
- **[3]** Y. Bang et al., "A Multitask, Multilingual, Multimodal Evaluation of ChatGPT on Reasoning, Hallucination, and Interactivity," in *Proc. 13th Int. Joint Conf. Natural Language Processing (IJCNLP)*, 2023, pp. 675–718.
- **[4]** J. Reis and M. Housley, *Fundamentals of Data Engineering: Plan and Build Robust Data Systems*. Sebastopol, CA, USA: O'Reilly Media, 2022.
- **[5]** S. Ramirez, *FastAPI: High Performance Web Framework for Python APIs*. Available: https://fastapi.tiangolo.com/, Accessed: 2026.
- **[6]** OWASP Foundation, "OWASP Cross-Site Request Forgery (CSRF) Prevention Cheat Sheet & Top Ten Web Application Security Risks," 2024. [Online]. Available: https://owasp.org/.

