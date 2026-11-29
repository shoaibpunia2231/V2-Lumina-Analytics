"""
Phase 6: Pydantic Schemas for Statistical Analysis Engine

Defines request and response validation models for all statistical analysis endpoints.
Rejects arbitrary expressions, shell commands, or malicious payloads through strict validation.
"""
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AnalysisCategoryEnum(str, Enum):
    DESCRIPTIVE = "descriptive"
    DISTRIBUTION = "distribution"
    DISTRIBUTION_FIT = "distribution_fit"


class CorrelationMethodEnum(str, Enum):
    PEARSON = "pearson"
    SPEARMAN = "spearman"
    KENDALL = "kendall"


class MissingPolicyEnum(str, Enum):
    PAIRWISE = "pairwise"
    COMPLETE = "complete"


class AlternativeHypothesisEnum(str, Enum):
    TWO_SIDED = "two-sided"
    GREATER = "greater"
    LESS = "less"


class PostHocMethodEnum(str, Enum):
    BONFERRONI = "bonferroni"
    HOLM = "holm"
    BENJAMINI_HOCHBERG = "benjamini_hochberg"


# ──────────────────────────────────────────────
# Requests
# ──────────────────────────────────────────────

class GeneralStatisticsRequest(BaseModel):
    """Request for general statistical analyses (descriptive statistics or distributions)."""
    analysis_category: AnalysisCategoryEnum = Field(
        default=AnalysisCategoryEnum.DESCRIPTIVE,
        description="Category: 'descriptive', 'distribution', or 'distribution_fit'.",
    )
    columns: Optional[List[str]] = Field(
        None, description="List of columns for descriptive summary. If null, summarizes all columns."
    )
    column: Optional[str] = Field(
        None, description="Target column name for distribution or distribution_fit."
    )
    distribution: Optional[str] = Field(
        "norm", description="Distribution to fit ('norm', 'expon', 'uniform', 'lognorm')."
    )
    percentiles: Optional[List[float]] = Field(
        None, description="Custom percentiles to compute (e.g. [5, 10, 25, 50, 75, 90, 95])."
    )
    bins: Optional[int] = Field(
        30, ge=2, le=200, description="Number of histogram bins."
    )
    async_execution: bool = Field(
        False, description="Whether to execute as a background asynchronous job."
    )

    @field_validator("distribution")
    @classmethod
    def validate_distribution_name(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v_clean = v.lower().strip()
            if v_clean not in ("norm", "expon", "uniform", "lognorm"):
                raise ValueError("Supported distributions are: 'norm', 'expon', 'uniform', 'lognorm'.")
            return v_clean
        return v


class ConfidenceIntervalsRequest(BaseModel):
    """Request for parametric, non-parametric, or bootstrap confidence intervals."""
    ci_type: str = Field(
        "mean",
        description="Type of CI: 'mean', 'proportion', 'two_means', 'two_proportions', 'bootstrap'.",
    )
    confidence_level: float = Field(
        0.95, gt=0.0, lt=1.0, description="Confidence level (e.g. 0.90, 0.95, 0.99)."
    )
    column: Optional[str] = Field(None, description="Target column for single mean or bootstrap.")
    method: Optional[str] = Field("t", description="Estimation method (e.g. 't', 'z', 'wilson', 'wald').")
    success_count: Optional[int] = Field(None, ge=0, description="Number of successes for proportion CI.")
    total_count: Optional[int] = Field(None, gt=0, description="Total trials for proportion CI.")
    column_1: Optional[str] = Field(None, description="First numeric column for two-sample difference.")
    column_2: Optional[str] = Field(None, description="Second numeric column for two-sample difference.")
    equal_var: bool = Field(False, description="Whether to assume equal variances for two-mean comparison.")
    paired: bool = Field(False, description="Whether two means are paired samples.")
    successes_1: Optional[int] = Field(None, ge=0)
    total_1: Optional[int] = Field(None, gt=0)
    successes_2: Optional[int] = Field(None, ge=0)
    total_2: Optional[int] = Field(None, gt=0)
    statistic: Optional[str] = Field("mean", description="Bootstrap statistic: 'mean', 'median', 'std'.")
    iterations: Optional[int] = Field(1000, ge=100, le=10000, description="Bootstrap iterations.")
    random_seed: Optional[int] = Field(42, description="Random seed for deterministic bootstrap.")
    async_execution: bool = Field(False, description="Execute asynchronously in background.")


class HypothesisTestRequest(BaseModel):
    """Request to perform a specific hypothesis test."""
    test_type: str = Field(
        ...,
        description=(
            "Supported tests: 'one_sample_t', 'one_sample_proportion', 'two_sample_t', "
            "'paired_t', 'chi_square_independence', 'chi_square_goodness_of_fit', "
            "'fisher_exact', 'mann_whitney', 'wilcoxon', 'kruskal_wallis', 'anova'."
        ),
    )
    alternative: AlternativeHypothesisEnum = Field(
        default=AlternativeHypothesisEnum.TWO_SIDED,
        description="Alternative hypothesis direction: 'two-sided', 'greater', or 'less'.",
    )
    alpha: float = Field(
        0.05, gt=0.0, lt=0.5, description="Significance level alpha (default 0.05)."
    )
    column: Optional[str] = Field(None, description="Column for one-sample test.")
    popmean: Optional[float] = Field(0.0, description="Hypothesized population mean for one-sample t-test.")
    column_1: Optional[str] = Field(None, description="First group column for two-sample test.")
    column_2: Optional[str] = Field(None, description="Second group column for two-sample test.")
    equal_var: bool = Field(False, description="Equal variance assumption (False = Welch's t-test).")
    paired: bool = Field(False, description="Paired observations indicator.")
    contingency_columns: Optional[List[str]] = Field(
        None, description="Two categorical columns to cross-tabulate for Chi-Square independence test."
    )
    success_count: Optional[int] = Field(None, ge=0)
    total_count: Optional[int] = Field(None, gt=0)
    p0: Optional[float] = Field(0.5, gt=0.0, lt=1.0, description="Hypothesized proportion for binomial test.")
    async_execution: bool = Field(False, description="Execute asynchronously in background.")


class CorrelationAnalysisRequest(BaseModel):
    """Request for multi-column pairwise correlation analysis."""
    columns: Optional[List[str]] = Field(
        None, description="Columns to include. If null, includes all non-constant numeric columns."
    )
    method: CorrelationMethodEnum = Field(
        default=CorrelationMethodEnum.PEARSON,
        description="Correlation method: 'pearson', 'spearman', or 'kendall'.",
    )
    missing_policy: MissingPolicyEnum = Field(
        default=MissingPolicyEnum.PAIRWISE,
        description="Missing value policy: 'pairwise' or 'complete' (listwise deletion).",
    )
    confidence_level: float = Field(
        0.95, gt=0.0, lt=1.0, description="Confidence level for Pearson Fisher z-intervals."
    )
    async_execution: bool = Field(False, description="Execute asynchronously in background.")


class RegressionAnalysisRequest(BaseModel):
    """Request for OLS linear regression analysis."""
    target_column: str = Field(..., description="Continuous dependent variable (Y).")
    feature_columns: List[str] = Field(
        ..., min_length=1, description="One or more independent predictor columns (X)."
    )
    confidence_level: float = Field(
        0.95, gt=0.0, lt=1.0, description="Confidence level for coefficient intervals."
    )
    async_execution: bool = Field(False, description="Execute asynchronously in background.")


class GroupComparisonRequest(BaseModel):
    """Request to compare numeric measurements across categorical groups."""
    value_column: str = Field(..., description="Continuous numeric measurement column.")
    group_column: str = Field(..., description="Categorical grouping column.")
    test_type: str = Field(
        "auto",
        description="Test selection: 'auto' (evaluates assumptions), 'anova', or 'kruskal'.",
    )
    run_post_hoc: bool = Field(
        False, description="Explicitly compute pairwise post-hoc tests even if omnibus is not significant."
    )
    post_hoc_method: PostHocMethodEnum = Field(
        default=PostHocMethodEnum.HOLM,
        description="Error rate adjustment: 'bonferroni', 'holm', or 'benjamini_hochberg'.",
    )
    confidence_level: float = Field(
        0.95, gt=0.0, lt=1.0, description="Confidence level for group mean intervals."
    )
    async_execution: bool = Field(False, description="Execute asynchronously in background.")


# ──────────────────────────────────────────────
# Responses
# ──────────────────────────────────────────────

class StatisticalAnalysisResponse(BaseModel):
    """Standardized response schema for statistical analysis records."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dataset_id: uuid.UUID
    workspace_id: uuid.UUID
    analysis_type: str
    status: str
    dataset_version: int
    config: Optional[Dict[str, Any]] = None
    result: Optional[Dict[str, Any]] = None
    warnings: Optional[List[str]] = None
    error_message: Optional[str] = None
    is_sampled: bool = False
    sample_size: Optional[int] = None
    duration_seconds: Optional[float] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


class StatisticalAnalysisListResponse(BaseModel):
    """List response for dataset statistical analysis records."""
    items: List[StatisticalAnalysisResponse]
    total: int
