# Lumina Analytics Backend — Comprehensive Data Intelligence & Analytics Platform (Phases 1–11)

This repository contains the backend service for **Lumina Analytics**, an enterprise AI-powered Big Data Intelligence and Medallion Lakehouse Platform.

---

## Architecture Overview

- **Framework**: FastAPI (Python 3.10+ / 3.11+)
- **Database**: PostgreSQL 18 (Local instance on `localhost:5432`)
- **ORM & Migrations**: SQLAlchemy 2.x & Alembic
- **Validation & Settings**: Pydantic v2 & Pydantic Settings
- **Authentication**: Stateful, server-managed opaque session tokens stored in PostgreSQL with SHA-256 token hashing
- **Session Transport**: `HttpOnly`, `SameSite=Lax` cookies with session rotation upon login and revocation upon logout
- **CSRF Protection**: Double Submit Cookie pattern (`lumina_csrf` cookie + `X-CSRF-Token` header for state-changing requests)
- **Multi-Tenancy & Tenant Isolation**: Every workspace-scoped request strictly validates authenticated membership and isolates all data/analyses by `workspace_id`. Cross-tenant probes return 404 to avoid leaking tenant resource existence.
- **Role-Based Access Control (RBAC)**: Centralized capability matrix enforcing least privilege for `OWNER`, `ADMIN`, `MEMBER`, and `VIEWER`.
- **Phase 11 Billing & SaaS Subscriptions**: Authoritative plan entitlements, atomic row-level locked usage metering (`with_for_update()`), hard quota enforcement across storage, AI requests, ETL jobs, and workspace seats. Decoupled provider layer supporting deterministic `MockBillingProvider` and production `StripeBillingProvider`. Idempotent webhook event ingestion.
- **Storage Abstraction**: Clean `BaseStorageService` interface with `LocalStorageService` (atomic temporary file replacement, safe path resolution, and traversal protection) and `S3StorageService` adapter ready for cloud deployment (AWS S3 / MinIO).
- **Medallion Lakehouse Architecture**:
  - **Bronze Layer**: Preserves raw immutable uploaded files with SHA-256 checksums, byte counts, and timestamps.
  - **Silver Layer**: Standardized tabular data stored as Apache Parquet (`.parquet`) with deterministic column normalization (lowercase, snake_case), type inference, null counts, and Data Quality metrics (completeness %, missing cells, memory usage).
  - **Gold Layer**: Foundational metadata and storage support for curated analytical tables with parent lineage tracking.
- **High-Performance Tabular Processing**: Apache Arrow (PyArrow) and OpenPyXL for fast columnar parsing without heavy or blocked native C-runtime dependencies.
- **Defensive Ingestion Security**:
  - Magic byte and content signature inspection (does not rely on user-supplied file extensions or MIME types).
  - Decompression ratio protection against zip-bomb and archive expansion attacks on Excel spreadsheets.
  - Path traversal neutralization and filename sanitization.
  - Streaming writes with size checks preventing memory exhaustion attacks.
  - Duplicate detection within tenant workspace without leaking cross-tenant file existence.
- **Storage Quota & Plan Management**: Workspace-level storage tracking and quota enforcement on streaming uploads.
- **Immutable Audit Logging**: Security and data events captured (`dataset:upload`, `dataset:update`, `dataset:delete`, `dataset:download`) with actor telemetry, correlation IDs, and automated secrets sanitization.
- **Testing**: Automated PyTest security and regression suite (47 passed tests against isolated `lumina_test` PostgreSQL database).

---

## Directory Structure

```text
backend/
├── app/
│   ├── api/
│   │   ├── deps.py               # Database session, get_current_user, get_workspace_context, require_capability
│   │   └── v1/
│   │       ├── auth.py           # /register, /login, /logout, /me endpoints
│   │       ├── health.py         # /health liveness & readiness probes
│   │       ├── workspaces.py     # Workspace CRUD, members, roles, ownership, audit, analytics endpoints
│   │       ├── invitations.py    # Workspace invitation creation, listing, revocation, preview, accept
│   │       ├── datasets.py       # Dataset upload, listing, preview, schema, download, status, lineage, deletion
│   │       └── router.py         # API v1 aggregator
│   ├── core/
│   │   ├── config.py             # Pydantic BaseSettings loading .env, storage root & quotas
│   │   ├── csrf.py               # Double Submit Cookie CSRF validator
│   │   ├── logging.py            # Structured logging setup
│   │   ├── permissions.py        # Centralized RBAC capability matrix & dataset capabilities
│   │   └── security.py           # Bcrypt hashing, token generation, SHA-256 hashing
│   ├── db/
│   │   ├── base.py               # DeclarativeBase & TimestampMixin
│   │   ├── session.py            # Engine, SessionLocal, get_db generator
│   │   └── models/
│   │       ├── user.py           # User model
│   │       ├── workspace.py      # Workspace model (description, status, relationships)
│   │       ├── membership.py     # Membership & roles (OWNER, ADMIN, MEMBER, VIEWER, status)
│   │       ├── session.py        # UserSession model (token hash, expiry, revocation)
│   │       ├── invitation.py     # Invitation model (SHA-256 token hash, expiry, status)
│   │       ├── audit_event.py    # AuditEvent model (actor, action, correlation, sanitized metadata)
│   │       ├── resource.py       # AnalysisResource model (tenant-isolated data resources)
│   │       ├── dataset.py        # Dataset model (metadata, schema, preview, quality summary, soft-deletion)
│   │       └── lakehouse.py      # LakehouseArtifact model (Bronze/Silver/Gold stages & lineage)
│   ├── schemas/
│   │   ├── auth.py               # Pydantic schemas for auth & profiles
│   │   ├── workspace.py          # Workspace, membership, and resource schemas
│   │   ├── invitation.py         # Invitation creation, preview, and acceptance schemas
│   │   ├── audit.py              # Audit log schemas and pagination
│   │   ├── dataset.py            # Dataset upload, preview, schema, lineage, and quota schemas
│   │   └── common.py             # Common responses & health check schemas
│   ├── services/
│   │   ├── auth_service.py       # User registration, login, session lifecycle
│   │   ├── workspace_service.py  # Workspace lifecycle, RBAC, ownership transfer, resources
│   │   ├── invitation_service.py # Secure invitation creation, preview, and atomic acceptance
│   │   ├── audit_service.py      # Secrets sanitization & audit logging queries
│   │   ├── dataset_service.py    # Dataset ingestion, quota accounting, previews, deletion
│   │   ├── storage/
│   │   │   ├── base.py           # BaseStorageService abstract class
│   │   │   ├── local.py          # LocalStorageService (atomic replace, path traversal defense)
│   │   │   └── s3.py             # S3StorageService adapter stub (AWS S3 / MinIO)
│   │   └── lakehouse/
│   │       ├── inspect.py        # Magic byte detection, zip-bomb & formula injection defense
│   │       ├── silver.py         # Silver Parquet standardization, column normalization, quality profiling
│   │       ├── gold.py           # Gold curated artifact registration and lineage linking
│   │       └── preview.py        # Bounded preview serialization (handling NaNs, dates, infinities)
│   └── main.py                   # FastAPI app, CORS, error handlers, lifespan
├── alembic/
│   ├── env.py                    # Alembic migration runner
│   ├── script.py.mako            # Migration file template
│   └── versions/
│       ├── 0001_initial_auth_and_workspaces.py
│       ├── 0002_multi_tenancy_rbac_audit.py
│       └── 0003_datasets_and_lakehouse.py
├── migrations/
│   └── 0001_initial_schema.sql
├── tests/
│   ├── conftest.py               # TestClient & isolated test DB fixture (automated alembic head sync)
│   ├── test_auth.py              # Phase 1 auth & session regression tests (12 tests)
│   ├── test_health.py            # Health check tests (2 tests)
│   ├── test_tenancy_rbac.py      # Phase 2 tenancy, RBAC, invitations, audit tests (16 tests)
│   └── test_datasets.py          # Phase 3 datasets, storage, lakehouse, quotas, isolation (17 tests)
├── .env.example                  # Environment template
├── .env                          # Local development environment
├── Dockerfile                    # Container definition
├── docker-compose.yml            # Docker Compose service definition
└── requirements.txt              # Production & test dependencies
```

---

## Role-Based Access Control (RBAC) Matrix

| Capability | OWNER | ADMIN | MEMBER | VIEWER |
|---|---|---|---|---|
| View workspace resources (`workspace:view`) | Yes | Yes | Yes | Yes |
| Manage workspace parameters (`workspace:update`) | Yes | Yes | No | No |
| Delete workspace (`workspace:delete`) | Yes | No | No | No |
| Archive workspace (`workspace:archive`) | Yes | No | No | No |
| List members (`member:list`) | Yes | Yes | Yes | Yes |
| Update member roles (`member:update_role`) | Yes | Yes (with safeguards) | No | No |
| Remove members (`member:remove`) | Yes | Yes (cannot remove Owner/Admins) | No (can leave) | No (can leave) |
| Transfer ownership (`ownership:transfer`) | Yes | No | No | No |
| Create invitations (`invitation:create`) | Yes | Yes (cannot invite as OWNER) | No | No |
| List invitations (`invitation:list`) | Yes | Yes | No | No |
| Revoke invitations (`invitation:revoke`) | Yes | Yes | No | No |
| Run analytics operations (`analytics:run`) | Yes | Yes | Yes | No |
| View analytics results (`analytics:view`) | Yes | Yes | Yes | Yes |
| Query audit logs (`audit:view`) | Yes | Yes | No | No |
| **Upload datasets** (`dataset:create`) | **Yes** | **Yes** | **Yes** | **No** |
| **View dataset metadata & preview** (`dataset:view`) | **Yes** | **Yes** | **Yes** | **Yes** |
| **Update / Rename datasets** (`dataset:update`) | **Yes** | **Yes** | **Yes** | **No** |
| **Delete datasets** (`dataset:delete`) | **Yes** | **Yes** | **No** | **No** |
| **Download original source file** (`dataset:download`) | **Yes** | **Yes** | **Yes** | **Yes** |
| **Trigger Lakehouse processing** (`dataset:process`) | **Yes** | **Yes** | **Yes** | **No** |

---

## API Endpoints (`/api/v1`)

### Dataset & Medallion Lakehouse Endpoints (`/api/v1/datasets`)

- `POST /api/v1/datasets`: Multipart streaming dataset upload with format inspection, quota check, and Bronze + Silver Parquet ingestion (`OWNER`, `ADMIN`, `MEMBER`).
- `GET /api/v1/datasets?workspace_id={id}`: List datasets in workspace with pagination, display name search, format filter, and status filter (`OWNER`, `ADMIN`, `MEMBER`, `VIEWER`).
- `GET /api/v1/datasets/{dataset_id}`: Retrieve detailed dataset metadata, column schema, Data Quality summary, and lakehouse artifacts.
- `PATCH /api/v1/datasets/{dataset_id}`: Update dataset display name (`OWNER`, `ADMIN`, `MEMBER`).
- `DELETE /api/v1/datasets/{dataset_id}`: Soft-delete dataset and purge physical storage artifacts (`OWNER`, `ADMIN`).
- `GET /api/v1/datasets/{dataset_id}/preview`: Return safe bounded preview rows (custom serializer for NaNs, dates, infinities; supports `offset` and `limit` up to 100).
- `GET /api/v1/datasets/{dataset_id}/schema`: Retrieve normalized column names, inferred standard types, nullability, and counts.
- `GET /api/v1/datasets/{dataset_id}/status`: Inspect ingestion and processing status.
- `GET /api/v1/datasets/{dataset_id}/lineage`: Return Bronze, Silver, and Gold lakehouse artifacts with parent-child lineage connections.
- `GET /api/v1/datasets/{dataset_id}/download`: Securely download original raw Bronze file as attachment with Content-Disposition headers.
- `GET /api/v1/workspaces/{workspace_id}/storage-quota`: Inspect workspace storage consumption, remaining quota, and usage percentage.

### Phase 5: ETL & Data Transformation Engine Endpoints
- `POST /api/v1/etl/pipelines`: Create a structured transformation pipeline definition (`OWNER`, `ADMIN`, `MEMBER`).
- `GET /api/v1/etl/pipelines`: List pipelines belonging to an authorized workspace with pagination (`OWNER`, `ADMIN`, `MEMBER`, `VIEWER`).
- `GET /api/v1/etl/pipelines/{pipeline_id}`: Retrieve pipeline details and step definitions (`OWNER`, `ADMIN`, `MEMBER`, `VIEWER`).
- `PATCH /api/v1/etl/pipelines/{pipeline_id}`: Update pipeline metadata or step configuration; automatically bumps pipeline version (`OWNER`, `ADMIN`, `MEMBER`).
- `DELETE /api/v1/etl/pipelines/{pipeline_id}`: Soft-delete or archive an ETL pipeline (`OWNER`, `ADMIN`).
- `POST /api/v1/etl/pipelines/{pipeline_id}/validate`: Dry-run validation of ordered transformation steps and schema simulation (`OWNER`, `ADMIN`, `MEMBER`).
- `POST /api/v1/etl/pipelines/{pipeline_id}/preview`: Execute transformations against a bounded in-memory sample (`OWNER`, `ADMIN`, `MEMBER`).
- `POST /api/v1/etl/pipelines/{pipeline_id}/runs`: Trigger an asynchronous pipeline execution run (`OWNER`, `ADMIN`, `MEMBER`).
- `GET /api/v1/etl/pipelines/{pipeline_id}/runs`: List execution history and status telemetry for a pipeline (`OWNER`, `ADMIN`, `MEMBER`, `VIEWER`).
- `GET /api/v1/etl/runs/{run_id}`: Inspect execution run status, step timings, and output artifact metadata (`OWNER`, `ADMIN`, `MEMBER`, `VIEWER`).
- `POST /api/v1/etl/runs/{run_id}/cancel`: Cancel a queued or running execution (`OWNER`, `ADMIN`, `MEMBER`).
- `POST /api/v1/etl/runs/{run_id}/retry`: Re-dispatch a failed or cancelled execution run (`OWNER`, `ADMIN`, `MEMBER`).

### Phase 6: Statistical Analysis and Advanced Analytics Engine Endpoints
- `POST /api/v1/datasets/{dataset_id}/statistics`: Request general statistical summaries (univariate descriptive statistics, empirical probability distributions, and theoretical distribution fitting via MLE) (`OWNER`, `ADMIN`, `MEMBER`).
- `GET /api/v1/datasets/{dataset_id}/statistics`: Retrieve all saved statistical analysis records for a dataset with pagination and status filters (`OWNER`, `ADMIN`, `MEMBER`, `VIEWER`).
- `GET /api/v1/statistics/{analysis_id}`: Retrieve a specific statistical analysis result by UUID, enforcing workspace isolation (`OWNER`, `ADMIN`, `MEMBER`, `VIEWER`).
- `POST /api/v1/datasets/{dataset_id}/statistics/confidence-intervals`: Compute parametric (Student's t, Normal z, Wilson score, Clopper-Pearson, Welch's two-sample, Newcombe proportion difference) and non-parametric percentile bootstrap confidence intervals (`OWNER`, `ADMIN`, `MEMBER`).
- `POST /api/v1/datasets/{dataset_id}/statistics/hypothesis-tests`: Execute hypothesis tests with null/alternative hypothesis formulations, effect sizes, test statistics, and epistemic interpretations (One-sample t-test, Binomial exact proportion test, Two-sample independent Student's / Welch's t-test, Paired t-test, Chi-square independence & goodness-of-fit, Fisher's exact 2x2, Mann-Whitney U, Wilcoxon signed-rank, Kruskal-Wallis H, and One-way ANOVA) (`OWNER`, `ADMIN`, `MEMBER`).
- `POST /api/v1/datasets/{dataset_id}/statistics/correlation`: Multi-column pairwise correlation analysis (Pearson with Fisher z-transform CIs and p-values, Spearman rank, and Kendall Tau-b) with pairwise/listwise missing value policies and zero-variance guards (`OWNER`, `ADMIN`, `MEMBER`).
- `POST /api/v1/datasets/{dataset_id}/statistics/regression`: Ordinary Least Squares (OLS) simple and multiple linear regression with R^2, Adjusted R^2, F-test, coefficient standard errors and t-tests, VIF and condition number collinearity diagnostics, and residual analysis (normality, Durbin-Watson autocorrelation, homoscedasticity) (`OWNER`, `ADMIN`, `MEMBER`).
- `POST /api/v1/datasets/{dataset_id}/statistics/group-comparisons`: Numerical measurement comparison across categorical groups with automatic assumption testing (normality per group, Levene's variance homogeneity), omnibus test selection (ANOVA vs Kruskal-Wallis), effect sizes (eta^2, epsilon^2), and controlled post-hoc pairwise testing with Bonferroni, Holm, or Benjamini-Hochberg error rate adjustments (`OWNER`, `ADMIN`, `MEMBER`).

---

## Statistical Assumptions and Scientific Epistemology

The Phase 6 Statistical Engine adheres to rigorous computational statistics principles:
1. **P-Value Meaning**: A p-value is the probability of observing test statistics at least as extreme as the sample data under the assumption that the null hypothesis is true. It does **NOT** represent the probability that the null hypothesis is true.
2. **Statistical vs Practical Significance**: A statistically significant finding (e.g. p < 0.05 in a large sample) does not establish that the observed effect is practically, clinically, or commercially meaningful. Standardized effect sizes (Cohen's d, Hedges' g, Cramér's V, Eta-squared) are reported to quantify real-world magnitude.
3. **Correlation is Not Causation**: Observed statistical correlations (Pearson, Spearman, Kendall) measure mathematical association and directional co-movement; they do not establish causal relationships or unobserved confounders.
4. **Multiple Testing Error Control**: In multi-comparison settings, false discovery rates and family-wise error rates inflate exponentially. The engine provides Bonferroni, Holm-Bonferroni, and Benjamini-Hochberg adjustments for rigorous post-hoc testing.
5. **Defensive Verification**: Assumptions (normality via Shapiro-Wilk/D'Agostino-Pearson, variance homogeneity via Levene, sample size adequacy, Cochran's contingency cell frequency rule, matrix rank and condition numbers) are evaluated transparently with structured statuses (`valid`, `valid_with_warnings`, `insufficient_data`, `invalid_configuration`).

---

## Phase 7: Automated Machine Learning (AutoML) & Model Evaluation

Lumina Analytics provides a zero-leakage, multi-candidate AutoML training and evaluation engine built on Scikit-Learn.

### Core Capabilities
1. **Automated Task Inference**: Automatically distinguishes binary classification, multiclass classification, and continuous regression based on target column characteristics and cardinality heuristics, while supporting user overrides.
2. **Pre-Training Dataset Validation**: Validates target column existence, missing values, constant features, high-cardinality text identifiers, and potential target leakage ($r > 0.999$).
3. **Zero-Leakage Preprocessing**: Constructing `ColumnTransformer` pipelines fitted strictly on training data:
   - Numerical: Median imputation + `StandardScaler`.
   - Categorical: Most frequent imputation + `OneHotEncoder(handle_unknown='ignore')`.
4. **Candidate Model Training & Ranking**: Evaluates multiple algorithms per task type with stratified/k-fold cross-validation and optional hyperparameter grid tuning:
   - **Classification**: Logistic Regression, Decision Tree Classifier, Random Forest Classifier, Gradient Boosting Classifier.
   - **Regression**: Linear Regression (OLS), Decision Tree Regressor, Random Forest Regressor, Gradient Boosting Regressor.
5. **Multi-Metric Evaluation**:
   - Classification: Accuracy, Precision (macro, weighted, per-class), Recall, F1-Score, Confusion Matrix, ROC-AUC (OvR for multiclass), PR-AUC, and sampled ROC/PR curves.
   - Regression: MAE, MSE, RMSE, R-squared ($R^2$), MAPE (with zero/near-zero safeguards), actual-vs-predicted scatter, and residual distributions.
6. **Feature Importance & Interpretability**: Extracting tree Gini gain, linear coefficient magnitudes, and permutation importances with explicit epistemic guardrails ("Feature importance measures predictive association; it does NOT demonstrate or imply causation").
7. **Model Artifact Versioning & Serving**: Persists fitted pipelines as serialized `.joblib` artifacts outside PostgreSQL using the storage service, providing sub-20ms batch inference via `POST /api/v1/models/{model_id}/predict`.
8. **Multi-Tenant Security**: Tenant-isolated model storage (`workspaces/{workspace_id}/models/...`), cross-workspace 404 guards, and capability checks (`MODEL_TRAIN`, `MODEL_VIEW`, `MODEL_PREDICT`).

### Phase 7 API Endpoints

| Method | Endpoint | Required Capability | Description |
|---|---|---|---|
| `GET` | `/api/v1/datasets/{dataset_id}/ml/schema` | `MODEL_VIEW` | Inspect dataset columns, types, missing values, and eligible ML targets |
| `POST` | `/api/v1/datasets/{dataset_id}/ml/validate` | `MODEL_VIEW` | Validate proposed task, target, features, and split configuration |
| `POST` | `/api/v1/datasets/{dataset_id}/ml/train` | `MODEL_TRAIN` | Start synchronous or background AutoML training run |
| `GET` | `/api/v1/datasets/{dataset_id}/ml/runs` | `MODEL_VIEW` | List training runs for dataset |
| `GET` | `/api/v1/ml/runs/{run_id}` | `MODEL_VIEW` | Get training run status and progress |
| `GET` | `/api/v1/ml/runs/{run_id}/results` | `MODEL_VIEW` | Retrieve candidate model comparisons, leaderboards, and test metrics |
| `POST` | `/api/v1/ml/runs/{run_id}/cancel` | `MODEL_TRAIN` | Cancel an active or queued training run |
| `GET` | `/api/v1/models` | `MODEL_VIEW` | List trained models visible to current workspace |
| `GET` | `/api/v1/models/{model_id}` | `MODEL_VIEW` | Get full model metadata, parameters, and metrics |
| `GET` | `/api/v1/models/{model_id}/evaluations` | `MODEL_VIEW` | Retrieve evaluation history and diagnostic chart data |
| `POST` | `/api/v1/models/{model_id}/predict` | `MODEL_PREDICT` | Make batch predictions with pre-trained model |
| `GET` | `/api/v1/models/{model_id}/feature-importance` | `MODEL_VIEW` | Retrieve ranked feature importance and causal warnings |

---

## Phase 8: Anomaly Detection and Time-Series Forecasting

Phase 8 equips Lumina Analytics with enterprise capabilities to detect anomalous observations and forecast future trends using real lakehouse datasets.

### Anomaly Detection Subsystem
- **Algorithms**:
  - **Statistical**: Z-Score (with $\sigma = 0$ protection), Modified Z-Score using Median Absolute Deviation (MAD), Interquartile Range (IQR), and Rolling Statistical Thresholds (preceding window shifted by 1 to prevent self-masking).
  - **Machine Learning**: Isolation Forest, Local Outlier Factor (LOF with `novelty=False`), One-Class SVM (RBF kernel).
  - **Advanced**: DBSCAN clustering (noise point identification), Ensemble Detector (combines Isolation Forest, LOF, and Robust Z-score via average or maximum score voting).
- **Score Normalization**: Anomaly scores standardized to the range $[0.0, 1.0]$ where 1.0 indicates maximum anomaly probability across all algorithms.
- **Explainability**: Quantifies individual feature contribution ratios based on standard deviation distance from feature means.
- **Severity Stratification**: Documented deterministic thresholds: High ($\ge 0.8$), Medium ($\ge 0.5$), Low ($< 0.5$).
- **Storage**: Full scored dataset persisted to Silver/Gold Parquet Lakehouse artifact (`workspaces/{ws}/anomalies/{run_id}/results.parquet`); top 500 flagged records persisted relationally to PostgreSQL `anomaly_result_records`.

### Time-Series Forecasting Subsystem
- **Algorithms**:
  - **Baseline**: Naive Forecaster, Seasonal Naive Forecaster, Moving Average Forecaster.
  - **Statistical**: Exponential Smoothing, Holt-Winters (additive/multiplicative trends and seasonality), ARIMA, SARIMA (via `statsmodels`).
  - **Machine Learning**: Random Forest Regressor and Gradient Boosting Regressor featuring leak-free lag generation ($t-1, t-2, t-7, t-30$), shifted rolling statistics (mean, std, min, max), calendar features, and iterative recursive multi-step forecasting.
- **Temporal Integrity**:
  - Timestamp parsing and chronological sorting.
  - Automatic frequency inference (`H`, `D`, `W`, `M`, `Q`) with user override.
  - Missing timestamp regularization and aggregation of duplicates.
  - Zero-leakage chronological split (Train 70% $\to$ Val 15% $\to$ Test 15%) without dataset shuffling.
- **Evaluation & Intervals**:
  - Comprehensive metrics: MAE, MSE, RMSE, R², sMAPE, and zero-safe MAPE.
  - Relative improvement vs. baseline model benchmark.
  - 95% Prediction Intervals (empirical expanding residual variance envelope or model-native standard errors).
- **Storage**: Full time-series predictions (historical + forecast + bounds) saved to Parquet Lakehouse artifact (`workspaces/{ws}/forecasting/{run_id}/results.parquet`) and relational `forecast_result_records`.

### Phase 8 API Endpoints

#### Anomaly Detection Endpoints
| Method | Endpoint | Required Capability | Description |
|---|---|---|---|
| `GET` | `/api/v1/datasets/{dataset_id}/anomaly-detection/schema` | `ANOMALY_VIEW` | Inspect numerical columns, timestamps, and detection eligibility |
| `POST` | `/api/v1/datasets/{dataset_id}/anomaly-detection/validate` | `ANOMALY_VIEW` | Validate algorithm, features, and parameter configuration |
| `POST` | `/api/v1/datasets/{dataset_id}/anomaly-detection/run` | `ANOMALY_RUN` | Execute synchronous or launch background anomaly detection run |
| `GET` | `/api/v1/anomaly-detection/runs` | `ANOMALY_VIEW` | List anomaly detection runs filtered by dataset or workspace |
| `GET` | `/api/v1/anomaly-detection/runs/{run_id}` | `ANOMALY_VIEW` | Retrieve run status, progress, and configuration summary |
| `GET` | `/api/v1/anomaly-detection/runs/{run_id}/results` | `ANOMALY_VIEW` | Paginated flagged anomaly records with severity and feature contributions |
| `GET` | `/api/v1/anomaly-detection/runs/{run_id}/visualization-data` | `ANOMALY_VIEW` | Complete dashboard payload (score histogram, severity counts, time-series) |

#### Time-Series Forecasting Endpoints
| Method | Endpoint | Required Capability | Description |
|---|---|---|---|
| `GET` | `/api/v1/datasets/{dataset_id}/forecasting/schema` | `FORECAST_VIEW` | Inspect timestamp/target candidates, inferred frequency, and algorithms |
| `POST` | `/api/v1/datasets/{dataset_id}/forecasting/validate` | `FORECAST_VIEW` | Validate timestamp, target, frequency, and forecast horizon |
| `POST` | `/api/v1/datasets/{dataset_id}/forecasting/run` | `FORECAST_RUN` | Execute synchronous or launch background forecasting run |
| `GET` | `/api/v1/forecasting/runs` | `FORECAST_VIEW` | List forecasting runs filtered by dataset or workspace |
| `GET` | `/api/v1/forecasting/runs/{run_id}` | `FORECAST_VIEW` | Retrieve run status, model metadata, and holdout evaluation metrics |
| `GET` | `/api/v1/forecasting/runs/{run_id}/results` | `FORECAST_VIEW` | Paginated forecast points (historical, validation, forecast with 95% bounds) |
| `GET` | `/api/v1/forecasting/runs/{run_id}/visualization-data` | `FORECAST_VIEW` | Complete dashboard payload (historical series, forecast series, metrics) |

---

## Phase 9: AI Insights, Ask Data, and Evidence-Grounded AI Intelligence

Phase 9 integrates natural language intelligence and automated executive summaries while strictly maintaining data privacy, tenant isolation, and mathematical grounding.

### Core Architecture & Operating Principles
- **Separation of Concerns**:
  - **Layer 1: Programmatic Analytics Engine**: Python/Pandas/SciPy/scikit-learn services produce the mathematical facts (aggregations, correlations, distributions, ML metrics, anomaly scores, forecast intervals).
  - **Layer 2: AI Interpretation Engine**: Google Gemini and Groq Cloud explain, contextualize, and summarize these facts without ever inventing or fabricating numbers.
  - **Rule**: *"Programmatic analytics produces the facts. AI explains the facts."*
- **Controlled Analytical Operation Registry**:
  - Natural-language queries parse into strictly allowlisted operations (`describe_dataset`, `column_summary`, `aggregate`, `filter`, `correlation`, `ranking`, `get_ml_summary`, `get_anomaly_summary`, `get_forecast_summary`).
  - Zero arbitrary code execution: no dynamic `eval`, `exec`, or unvetted SQL queries.
- **Provider Fallback & Air-Gapped Resiliency**:
  - Transparently manages Google Gemini (`gemini-1.5-flash`) and Groq Cloud (`llama-3.3-70b-versatile`).
  - If external AI APIs are offline or unconfigured, the engine automatically falls back to deterministic mathematical templates, ensuring 100% platform availability.
- **Data Minimization & Multi-Tenant Privacy**:
  - Full raw datasets are never transmitted to external LLM providers. Prompts strictly receive aggregated summaries, schemas, and bounded preview samples ($\le 100$ rows).
  - Conversations, insights, and executive summaries are strictly partitioned by `workspace_id`. Cross-workspace attempts return HTTP 404.

### Phase 9 API Endpoints

#### AI Provider & Configuration Endpoints
| Method | Endpoint | Required Capability | Description |
|---|---|---|---|
| `GET` | `/api/v1/ai/providers/status` | Authenticated | Inspect active AI provider connectivity and readiness |
| `GET` | `/api/v1/ai/configuration` | Authenticated | Inspect safe operational settings (models, timeouts, limits) |

#### Ask Data & Natural Language Analytics Endpoints
| Method | Endpoint | Required Capability | Description |
|---|---|---|---|
| `POST` | `/api/v1/datasets/{dataset_id}/ask` | `AI_CHAT` | Ask natural language questions with verified evidence references |
| `POST` | `/api/v1/ai/conversations` | `AI_CHAT` | Create new conversational Ask Data thread |
| `GET` | `/api/v1/ai/conversations` | `AI_CHAT` | List conversational threads for current workspace |
| `GET` | `/api/v1/ai/conversations/{conversation_id}` | `AI_CHAT` | Retrieve full message turn history and structured tables |
| `POST` | `/api/v1/ai/conversations/{conversation_id}/messages` | `AI_CHAT` | Append message turn to an existing thread |
| `DELETE` | `/api/v1/ai/conversations/{conversation_id}` | `AI_CHAT` | Delete a conversational thread and its messages |

#### Automated Dataset Insights Endpoints
| Method | Endpoint | Required Capability | Description |
|---|---|---|---|
| `POST` | `/api/v1/datasets/{dataset_id}/ai-insights/generate` | `AI_INSIGHT_GENERATE` | Generate categorized, evidence-grounded insights across all modules |
| `GET` | `/api/v1/datasets/{dataset_id}/ai-insights` | `AI_INSIGHT_VIEW` | Retrieve persisted insights filtered by category |
| `GET` | `/api/v1/ai-insights/{insight_id}` | `AI_INSIGHT_VIEW` | Retrieve details for a specific insight |
| `DELETE` | `/api/v1/ai-insights/{insight_id}` | `AI_INSIGHT_GENERATE` | Delete an insight record |

#### Executive Summaries Endpoints
| Method | Endpoint | Required Capability | Description |
|---|---|---|---|
| `POST` | `/api/v1/datasets/{dataset_id}/executive-summary/generate` | `AI_SUMMARY_GENERATE` | Compile evidence-grounded executive summary report |
| `GET` | `/api/v1/datasets/{dataset_id}/executive-summary` | `AI_SUMMARY_VIEW` | Retrieve latest executive summary report for dataset |
| `GET` | `/api/v1/executive-summaries/{summary_id}` | `AI_SUMMARY_VIEW` | Retrieve specific executive summary by ID |

#### Reports, Exports & Scheduled Intelligence Endpoints (Phase 10)
| Method | Endpoint | Required Capability | Description |
|---|---|---|---|
| `POST` | `/api/v1/workspaces/{workspace_id}/reports` | `REPORT_CREATE` | Define new report configuration with customizable modules |
| `GET` | `/api/v1/workspaces/{workspace_id}/reports` | `REPORT_VIEW` | List reports filtered by type and generation status |
| `GET` | `/api/v1/workspaces/{workspace_id}/reports/{report_id}` | `REPORT_VIEW` | Retrieve report metadata, current version, and file details |
| `PUT` | `/api/v1/workspaces/{workspace_id}/reports/{report_id}` | `REPORT_CREATE` | Update report title, description, sections, and style |
| `DELETE` | `/api/v1/workspaces/{workspace_id}/reports/{report_id}` | `REPORT_DELETE` | Delete report and its associated versions and schedules |
| `POST` | `/api/v1/workspaces/{workspace_id}/reports/{report_id}/generate` | `REPORT_GENERATE` | Enqueue asynchronous report compilation background task |
| `GET` | `/api/v1/workspaces/{workspace_id}/reports/{report_id}/status` | `REPORT_VIEW` | Poll compilation progress percentage, stage, and error details |
| `GET` | `/api/v1/workspaces/{workspace_id}/reports/{report_id}/preview` | `REPORT_VIEW` | Retrieve structured report preview JSON payload |
| `GET` | `/api/v1/workspaces/{workspace_id}/reports/{report_id}/download` | `REPORT_VIEW` | Stream latest compiled report file (PDF, XLSX, CSV) |
| `GET` | `/api/v1/workspaces/{workspace_id}/reports/{report_id}/versions` | `REPORT_VIEW` | List immutable historical versions with data lineage hashes |
| `GET` | `/api/v1/workspaces/{workspace_id}/reports/{report_id}/versions/{version}/download` | `REPORT_VIEW` | Download a specific historical report version artifact |
| `POST` | `/api/v1/workspaces/{workspace_id}/reports/{report_id}/schedules` | `REPORT_SCHEDULE` | Create automated recurring generation schedule |
| `GET` | `/api/v1/workspaces/{workspace_id}/reports/{report_id}/schedules` | `REPORT_VIEW` | List recurring schedules for a report |
| `PUT` | `/api/v1/workspaces/{workspace_id}/reports/{report_id}/schedules/{schedule_id}` | `REPORT_SCHEDULE` | Update schedule frequency, execution time, and status |
| `DELETE` | `/api/v1/workspaces/{workspace_id}/reports/{report_id}/schedules/{schedule_id}` | `REPORT_SCHEDULE` | Remove an automated schedule |
| `POST` | `/api/v1/workspaces/{workspace_id}/reports/{report_id}/schedules/{schedule_id}/trigger` | `REPORT_GENERATE` | Manually trigger scheduled report compilation run |
| `POST` | `/api/v1/workspaces/{workspace_id}/export/dataset/{dataset_id}` | `DATASET_EXPORT` | Stream active Lakehouse dataset as RFC 4180 CSV |

---

## Windows PowerShell Commands

### 1. Apply Database Migrations
```powershell
cd "d:\Projects\V 2 Lumina\backend"

# Upgrade to latest revision (0011_billing_subscriptions)
& ".venv\Scripts\python.exe" -m alembic upgrade head

# Verify current revision
& ".venv\Scripts\python.exe" -m alembic current
```

### 2. Run Automated PyTest Security & Regression Suite
```powershell
cd "d:\Projects\V 2 Lumina\backend"

# Execute all 237 tests across Phases 1–11 against isolated lumina_test PostgreSQL database
& ".venv\Scripts\python.exe" -m pytest tests -v
```

### 3. Start FastAPI Development Server
```powershell
cd "d:\Projects\V 2 Lumina\backend"
& ".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
Interactive OpenAPI documentation will be accessible at: `http://127.0.0.1:8000/api/docs`.

---

## Supported File Formats & Validation Rules

| Format | Content Signature / Inspection | Standardized Lakehouse Stage | Security Defenses |
|---|---|---|---|
| **CSV** | Text structure, newline delimiters, separator sniffing | Converted to Apache Parquet in Silver layer | Path traversal sanitization, formula injection checks |
| **JSON** | JSON Array or JSON Lines parse validation | Converted to Apache Parquet in Silver layer | Resource-bounded streaming, syntax error trapping |
| **Apache Parquet** | Magic bytes `b"PAR1"` at header and footer | Directly validated and registered in Silver layer | Signature verification, schema extraction |
| **Excel (.xlsx)** | ZIP archive header `b"PK\x03\x04"` with spreadsheet XML | Converted to Apache Parquet in Silver layer | Zip-bomb ratio check, uncompressed size threshold |
| **Legacy Excel (.xls)**| OLE2 archive header `b"\xd0\xcf\x11\xe0"` | Converted to Apache Parquet in Silver layer | Header signature verification |


---

## Phase 12 Operational Endpoints & Hardening Highlights

- **Health Probes**:
  - `GET /health/live` & `GET /api/v1/health/live` — Lightweight process liveness check.
  - `GET /health/ready` & `GET /api/v1/health/ready` — Verifies PostgreSQL connectivity and local storage writability (`200` when ready, `503` on dependency failure).
  - `GET /api/v1/metrics` — Non-PII operational counters (`?format=json` or `?format=prometheus`).
- **Notifications API**:
  - Workspace-scoped: `GET /api/v1/workspaces/{workspace_id}/notifications`, `unread-count`, `PATCH .../read`, `POST .../read-all`.
  - User-scoped & Preferences: `GET /api/v1/notifications`, `PATCH /api/v1/notifications/{id}/read`, `POST /api/v1/notifications/read-all`, `GET/PATCH /api/v1/notifications/preferences`.
- **Production Config Validation**: Enforced at startup in `Settings.validate_production_config()` when `ENVIRONMENT=production` (requires `DEBUG=false`, `SESSION_COOKIE_SECURE=true`, strong non-placeholder `SESSION_SECRET_KEY`/`CSRF_SECRET_KEY`, non-default DB credentials, explicit `CORS_ORIGINS`).
- See [DEPLOYMENT.md](../DEPLOYMENT.md) for container setup, CI pipeline, backup/restore procedures, and security runbooks.
