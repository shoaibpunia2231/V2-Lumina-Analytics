from typing import List, Optional, Union
from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
import os
import re
from pathlib import Path


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=os.path.join(Path(__file__).resolve().parent.parent.parent, ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Lumina Analytics API"

    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # PostgreSQL Database
    DATABASE_URL: str = "postgresql://postgres@localhost:5432/lumina_dev"
    TEST_DATABASE_URL: str = "postgresql://postgres@localhost:5432/lumina_test"

    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_TIMEOUT: int = 30

    # Session Security
    SESSION_SECRET_KEY: str = "lumina-local-dev-session-secret-key-at-least-32-bytes-long!"
    SESSION_COOKIE_NAME: str = "lumina_session"
    SESSION_EXPIRE_SECONDS: int = 604800  # 7 days, used with "remember me"
    SESSION_EXPIRE_SECONDS_SHORT: int = 43200  # 12 hours, used without "remember me"
    PASSWORD_RESET_EXPIRE_MINUTES: int = 15
    FRONTEND_BASE_URL: str = "http://localhost:3000"  # Base for links in outgoing emails
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "lax"  # 'lax', 'strict', or 'none'
    SESSION_COOKIE_SECURE: bool = False  # False in dev (HTTP), True in prod (HTTPS)

    # CSRF Protection
    CSRF_COOKIE_NAME: str = "lumina_csrf"
    CSRF_HEADER_NAME: str = "X-CSRF-Token"
    CSRF_SECRET_KEY: str = "lumina-local-dev-csrf-secret-key-at-least-32-bytes-long!"

    # CORS
    CORS_ORIGINS: Union[str, List[str]] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
    ]

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug(cls, v: Union[bool, str]) -> bool:
        if isinstance(v, str):
            if v.lower() in ("true", "1", "yes", "t", "dev", "development"):
                return True
            if v.lower() in ("false", "0", "no", "f", "release", "prod", "production"):
                return False
        return bool(v)

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        origins: List[str] = []
        if isinstance(v, str):
            origins = [origin.strip() for origin in v.split(",") if origin.strip()]
        elif isinstance(v, list):
            origins = [str(origin).strip() for origin in v if str(origin).strip()]
        if "*" in origins:
            raise ValueError(
                "Wildcard '*' cannot be used in CORS_ORIGINS when credentialed requests are enabled."
            )
        return origins

    # Phase 12: Observability, Rate Limiting, Brute-Force Protection & Security
    LOG_FORMAT: str = "json"  # "json" or "text"
    LOG_LEVEL: str = "INFO"
    METRICS_ENABLED: bool = True
    SECURITY_HEADERS_ENABLED: bool = True

    RATE_LIMIT_ENABLED: bool = True
    AUTH_RATE_LIMIT_PER_MINUTE: int = 30
    API_RATE_LIMIT_PER_MINUTE: int = 300
    AI_RATE_LIMIT_PER_MINUTE: int = 60
    UPLOAD_RATE_LIMIT_PER_MINUTE: int = 30
    BRUTE_FORCE_MAX_ATTEMPTS: int = 5
    BRUTE_FORCE_LOCKOUT_SECONDS: int = 300

    # Phase 12: Email Provider Configuration
    EMAIL_PROVIDER: str = "mock"  # "mock", "smtp", "resend"
    EMAIL_FROM_ADDRESS: str = "noreply@lumina-analytics.local"
    EMAIL_FROM_NAME: str = "Lumina Analytics"
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_USE_TLS: bool = True
    RESEND_API_KEY: Optional[str] = None

    # Phase 12: Storage Cleanup & Retention
    CLEANUP_TEMP_MAX_AGE_HOURS: int = 24

    # Phase 3: Storage & Dataset Ingestion
    STORAGE_BACKEND: str = "local"  # "local" or "s3"
    STORAGE_LOCAL_ROOT: str = ""    # Empty defaults to backend/storage
    MAX_UPLOAD_SIZE_BYTES: int = 104_857_600  # 100 MB default max file size
    DEFAULT_STORAGE_QUOTA_BYTES: int = 1_073_741_824  # 1 GB default workspace quota

    # Optional S3 / MinIO Settings for future deployment
    S3_ENDPOINT_URL: Optional[str] = None
    S3_BUCKET_NAME: str = "lumina-lakehouse"
    S3_ACCESS_KEY_ID: Optional[str] = None
    S3_SECRET_ACCESS_KEY: Optional[str] = None
    S3_REGION_NAME: str = "us-east-1"

    # Phase 4: Profiling, Quality, and EDA Configuration
    PROFILING_MAX_ROWS: int = 500_000           # Max rows for full profiling (sample above this)
    PROFILING_SAMPLE_SIZE: int = 100_000         # Sample size when dataset exceeds max rows
    PROFILING_MAX_CATEGORIES: int = 100          # Max distinct values to enumerate for categoricals
    PROFILING_TIMEOUT_SECONDS: int = 300         # Max seconds for a single profiling operation
    EDA_MAX_CORRELATION_COLUMNS: int = 50        # Max columns for correlation matrix
    EDA_MAX_CHART_POINTS: int = 10_000           # Max data points returned in chart payloads
    EDA_HISTOGRAM_BINS: int = 30                 # Default histogram bin count

    # Phase 5: ETL and Data Transformation Engine Configuration
    ETL_MAX_STEPS: int = 50                      # Maximum operations in an individual pipeline
    ETL_MAX_PREVIEW_ROWS: int = 100              # Default bounded preview rows
    ETL_MAX_MEMORY_MB: int = 512                 # Memory limit for in-memory transform processing
    ETL_TIMEOUT_SECONDS: int = 300               # Execution run timeout in seconds
    ETL_MAX_JOIN_EXPANSION_RATIO: float = 10.0   # Safeguard against explosive Cartesian products
    ETL_MAX_GROUPING_CARDINALITY: int = 100_000  # Safeguard on distinct groups in aggregation

    # Phase 6: Statistical Analysis and Advanced Analytics Configuration
    STATS_MAX_SAMPLE_SIZE: int = 500_000           # Sample limit for intensive statistical operations
    STATS_MAX_CORRELATION_COLUMNS: int = 50        # Max columns in pairwise correlation matrix
    STATS_MAX_REGRESSION_PREDICTORS: int = 50      # Max independent variables in regression
    STATS_BOOTSTRAP_MAX_ITERATIONS: int = 10_000   # Hard upper limit on bootstrap resamples
    STATS_DEFAULT_CONFIDENCE_LEVEL: float = 0.95   # Standard 95% confidence level
    STATS_DEFAULT_SIGNIFICANCE_LEVEL: float = 0.05 # Standard alpha = 0.05

    # Phase 7: Automated Machine Learning (AutoML) and Model Evaluation
    ML_MAX_SAMPLE_ROWS: int = 100_000              # Max rows for model training (sample if higher)
    ML_MAX_FEATURES: int = 100                     # Max feature columns to accept
    ML_MAX_MODELS_PER_RUN: int = 5                 # Max candidate algorithms per AutoML run
    ML_MAX_CV_FOLDS: int = 10                      # Upper bound on cross-validation folds
    ML_DEFAULT_CV_FOLDS: int = 5                   # Default cross-validation folds
    ML_MAX_TUNING_TRIALS: int = 20                 # Upper bound on hyperparameter tuning trials
    ML_TRAINING_TIMEOUT_SECONDS: int = 300         # Maximum training duration per run
    WORKFLOW_STALE_MINUTES: int = 60               # An active workflow without progress for this long counts as interrupted
    ML_PREDICTION_MAX_BATCH_SIZE: int = 10_000     # Maximum rows in a single batch prediction

    # Phase 9: AI Insights, Ask Data, and Executive Summaries
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-1.5-flash"
    GROQ_API_KEY: Optional[str] = None
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    OPENROUTER_API_KEY: Optional[str] = None
    OPENROUTER_MODEL: str = "nvidia/llama-3.1-nemotron-70b-instruct"
    AI_DEFAULT_PROVIDER: str = "openrouter"        # "openrouter", "gemini", or "groq"
    AI_REQUEST_TIMEOUT: int = 30                  # Request timeout in seconds
    AI_MAX_RETRIES: int = 2                       # Max retries on provider failure
    AI_ENABLE_FALLBACK: bool = True               # Enable fallback from primary to secondary provider
    AI_MAX_INSIGHTS_PER_RUN: int = 15             # Maximum generated insights per dataset analysis
    AI_MAX_CONTEXT_MESSAGES: int = 20             # Maximum conversation history turns retained in context
    AI_MAX_DATA_SAMPLE_ROWS: int = 100            # Data minimization: maximum preview rows sent to AI

    # Phase 10: Reports, Exports, and Scheduled Reporting
    REPORT_MAX_FILE_SIZE_BYTES: int = 52_428_800  # 50 MB max report size
    REPORT_MAX_CHARTS: int = 20                   # Max charts per report
    REPORT_MAX_SECTIONS: int = 30                 # Max sections per report
    REPORT_MAX_EXPORT_ROWS_XLSX: int = 100_000    # Max rows for Excel export
    REPORT_MAX_EXPORT_ROWS_CSV: int = 500_000     # Max rows for CSV export
    REPORT_GENERATION_TIMEOUT_SECONDS: int = 300  # Max report generation duration
    REPORT_MAX_SCHEDULES_PER_WORKSPACE: int = 25  # Max active schedules per workspace

    # Phase 11: SaaS Subscriptions, Usage Metering, and Billing
    BILLING_PROVIDER: str = "mock"                # "mock", "stripe", or "disabled"
    BILLING_SECRET_KEY: Optional[str] = None      # Secret key (e.g. sk_test_... or mock secret)
    BILLING_PUBLISHABLE_KEY: Optional[str] = None  # Publishable key (e.g. pk_test_...)
    BILLING_WEBHOOK_SECRET: Optional[str] = None  # Webhook signing secret (e.g. whsec_...)
    BILLING_SUCCESS_URL: str = "http://localhost:3000/dashboard/billing?status=success"
    BILLING_CANCEL_URL: str = "http://localhost:3000/dashboard/billing?status=cancelled"


    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() in ("production", "prod")

    @property
    def storage_root_path(self) -> Path:
        if self.STORAGE_LOCAL_ROOT and self.STORAGE_LOCAL_ROOT.strip():
            p = Path(self.STORAGE_LOCAL_ROOT).resolve()
        else:
            p = (Path(__file__).resolve().parent.parent.parent / "storage").resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    def validate_runtime_config(self) -> None:
        """Checks required in every environment; fails startup with a clear message."""
        errors: List[str] = []
        if not self.DATABASE_URL.startswith("postgresql"):
            errors.append("DATABASE_URL must be set to a postgresql:// connection string.")
        if self.SESSION_COOKIE_SAMESITE.lower() not in ("lax", "strict", "none"):
            errors.append("SESSION_COOKIE_SAMESITE must be 'lax', 'strict' or 'none'.")
        if self.SESSION_COOKIE_SAMESITE.lower() == "none" and not self.SESSION_COOKIE_SECURE:
            errors.append("SESSION_COOKIE_SAMESITE=none requires SESSION_COOKIE_SECURE=true.")
        if not self.SESSION_COOKIE_HTTPONLY:
            errors.append("SESSION_COOKIE_HTTPONLY must be true.")
        if min(self.SESSION_EXPIRE_SECONDS, self.SESSION_EXPIRE_SECONDS_SHORT, self.PASSWORD_RESET_EXPIRE_MINUTES) <= 0:
            errors.append("Session and password reset lifetimes must be positive.")
        if self.EMAIL_PROVIDER == "smtp" and not self.SMTP_HOST:
            errors.append("SMTP_HOST is required when EMAIL_PROVIDER=smtp.")
        if self.EMAIL_PROVIDER == "resend" and not self.RESEND_API_KEY:
            errors.append("RESEND_API_KEY is required when EMAIL_PROVIDER=resend.")
        if errors:
            raise ValueError("Invalid configuration: " + " | ".join(errors))

    @staticmethod
    def _is_placeholder(value: Optional[str]) -> bool:
        lowered = re.sub(r"[-_ ]", "", (value or "").lower())
        return any(m in lowered for m in ("luminalocaldev", "changethis", "changeme", "replacewith"))

    def validate_production_config(self) -> None:
        """
        Validates critical security configuration at startup in production mode.
        Fails clearly if insecure development defaults or unsafe flags are active.
        """
        if not self.is_production:
            return

        errors: List[str] = []
        if self.DEBUG:
            errors.append("DEBUG must be false in production.")
        if (
            not self.SESSION_SECRET_KEY
            or len(self.SESSION_SECRET_KEY) < 32
            or self._is_placeholder(self.SESSION_SECRET_KEY)
        ):
            errors.append("SESSION_SECRET_KEY must be replaced with a secure >=32-byte production secret.")
        if (
            not self.CSRF_SECRET_KEY
            or len(self.CSRF_SECRET_KEY) < 32
            or self._is_placeholder(self.CSRF_SECRET_KEY)
        ):
            errors.append("CSRF_SECRET_KEY must be replaced with a secure >=32-byte production secret.")
        if not self.SESSION_COOKIE_SECURE:
            errors.append("SESSION_COOKIE_SECURE must be true in production (HTTPS).")
        if not self.CORS_ORIGINS or "*" in self.CORS_ORIGINS:
            errors.append("CORS_ORIGINS must specify explicit allowed HTTPS origins without wildcards in production.")
        if self.FRONTEND_BASE_URL.startswith("http://"):
            errors.append("FRONTEND_BASE_URL must be the public https:// address in production.")
        if (
            ":1234@" in self.DATABASE_URL
            or "postgres:postgres@" in self.DATABASE_URL
            or self._is_placeholder(self.DATABASE_URL)
        ):
            errors.append("DATABASE_URL must not use default local development credentials in production.")
        if self.BILLING_PROVIDER == "stripe" and (not self.BILLING_SECRET_KEY or not self.BILLING_WEBHOOK_SECRET):
            errors.append("BILLING_SECRET_KEY and BILLING_WEBHOOK_SECRET are required when BILLING_PROVIDER=stripe.")

        if errors:
            raise ValueError("Invalid production configuration: " + " | ".join(errors))


settings = Settings()
