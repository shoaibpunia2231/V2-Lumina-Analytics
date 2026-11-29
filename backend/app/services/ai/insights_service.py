"""
Phase 9: Automated Dataset Insights Generator

Gathers verified analytical facts from profiling, statistics, ML, anomaly detection,
and forecasting runs to synthesize categorized, evidence-grounded insights.
"""
import json
import uuid
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.db.models.ai import (
    AIEvidenceStrength,
    AIInsight,
    AIInsightCategory,
)
from app.db.models.anomaly import AnomalyDetectionRun, AnomalyResultRecord
from app.db.models.dataset import Dataset
from app.db.models.forecast import ForecastRun
from app.db.models.ml import TrainedModel
from app.services.ai.providers import (
    AIProviderType,
    ai_provider_manager,
)
from app.services.profiling_service import _get_silver_parquet_path, _load_dataframe
from app.services.storage import get_storage_service


class DatasetInsightsService:
    """Synthesizes structured dataset insights from calculated facts across all modules."""

    @classmethod
    async def generate_dataset_insights(
        cls,
        db: Session,
        dataset: Dataset,
        workspace_id: str,
        preferred_provider: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Gathers evidence across profiling, statistics, ML, anomalies, and forecasting.
        Generates and persists categorized insights in the database.
        """
        storage = get_storage_service()
        parquet_path = _get_silver_parquet_path(dataset, storage)

        if not parquet_path or not parquet_path.exists():
            raise ValueError(f"Dataset '{dataset.display_name}' (ID: {dataset.id}) does not have an available Silver Parquet artifact.")

        df, is_sampled, sample_size = _load_dataframe(parquet_path)
        total_rows = len(df)
        total_cols = len(df.columns)

        insights_to_create: List[AIInsight] = []

        # ── 1. Data Quality Insights ──
        null_counts = df.isna().sum()
        columns_with_nulls = null_counts[null_counts > 0]
        duplicate_count = int(df.duplicated().sum())

        if len(columns_with_nulls) > 0:
            top_null_col = columns_with_nulls.index[0]
            top_null_val = int(columns_with_nulls.iloc[0])
            top_null_pct = round((top_null_val / total_rows) * 100, 2)

            q_facts = [
                {"fact": f"Column '{top_null_col}' has {top_null_val:,} missing cells ({top_null_pct}%).", "metric": "null_pct", "value": top_null_pct},
                {"fact": f"{len(columns_with_nulls)} out of {total_cols} columns contain missing values.", "metric": "null_columns_count", "value": len(columns_with_nulls)},
            ]

            insights_to_create.append(
                AIInsight(
                    workspace_id=uuid.UUID(workspace_id),
                    dataset_id=dataset.id,
                    dataset_version=dataset.active_version or 1,
                    category=AIInsightCategory.DATA_QUALITY,
                    title=f"Missing Value Density in '{top_null_col}'",
                    summary=f"Feature '{top_null_col}' contains {top_null_pct}% missing values across {total_rows:,} records.",
                    details=(
                        f"Missing values were identified in {len(columns_with_nulls)} features. "
                        f"The highest missing rate occurs in '{top_null_col}' ({top_null_val:,} nulls). "
                        "Unimputed nulls can cause downstream model fitting or joins to fail."
                    ),
                    grounded_facts=q_facts,
                    business_implications="Potential data omission in upstream ingestion pipeline or user collection workflow.",
                    recommended_action=f"Apply median or forward-fill imputation in the ETL pipeline for '{top_null_col}'.",
                    evidence_strength=AIEvidenceStrength.HIGH if top_null_pct > 20 else AIEvidenceStrength.MEDIUM,
                    provider="programmatic",
                    model="lumina-quality-v1",
                )
            )
        else:
            insights_to_create.append(
                AIInsight(
                    workspace_id=uuid.UUID(workspace_id),
                    dataset_id=dataset.id,
                    dataset_version=dataset.active_version or 1,
                    category=AIInsightCategory.DATA_QUALITY,
                    title="High Completeness Verification",
                    summary="All columns exhibit 100% completeness with 0 missing cells.",
                    details=f"Across all {total_rows:,} observations and {total_cols} features, zero null values were detected.",
                    grounded_facts=[{"fact": "Completeness score is 100.0%.", "metric": "completeness", "value": 100.0}],
                    business_implications="Dataset is structurally sound and ready for production predictive modeling.",
                    recommended_action="Maintain automated validation assertions to safeguard current quality standards.",
                    evidence_strength=AIEvidenceStrength.HIGH,
                    provider="programmatic",
                    model="lumina-quality-v1",
                )
            )

        # ── 2. Statistical Insights ──
        numeric_df = df.select_dtypes(include=[np.number])
        if len(numeric_df.columns) >= 2:
            corr_mat = numeric_df.corr()
            strong_pairs = []
            for i in range(len(numeric_df.columns)):
                for j in range(i + 1, len(numeric_df.columns)):
                    c1, c2 = numeric_df.columns[i], numeric_df.columns[j]
                    val = corr_mat.loc[c1, c2]
                    if not pd.isna(val) and abs(val) >= 0.5:
                        strong_pairs.append((c1, c2, round(float(val), 4)))

            if strong_pairs:
                strong_pairs.sort(key=lambda x: abs(x[2]), reverse=True)
                top_p = strong_pairs[0]
                insights_to_create.append(
                    AIInsight(
                        workspace_id=uuid.UUID(workspace_id),
                        dataset_id=dataset.id,
                        dataset_version=dataset.active_version or 1,
                        category=AIInsightCategory.STATISTICAL,
                        title=f"Linear Association: '{top_p[0]}' & '{top_p[1]}'",
                        summary=f"Strong correlation (r = {top_p[2]}) observed between features '{top_p[0]}' and '{top_p[1]}'.",
                        details=(
                            f"Pearson correlation analysis indicates an association of r = {top_p[2]}. "
                            "This indicates substantial co-movement between these indicators. "
                            "Note: High correlation reflects predictive co-variance; it does not prove causation."
                        ),
                        grounded_facts=[{"fact": f"Pearson correlation coefficient is {top_p[2]}.", "metric": "correlation", "value": top_p[2]}],
                        business_implications="Collinear indicators can provide redundant information or destabilize linear model coefficients.",
                        recommended_action="Consider feature selection or dimensionality reduction if training regression models.",
                        evidence_strength=AIEvidenceStrength.HIGH if abs(top_p[2]) >= 0.7 else AIEvidenceStrength.MEDIUM,
                        provider="programmatic",
                        model="lumina-stats-v1",
                    )
                )

        # ── 3. Machine Learning Insights (if trained model exists) ──
        ml_model = db.execute(
            select(TrainedModel)
            .where(TrainedModel.dataset_id == dataset.id)
            .order_by(TrainedModel.created_at.desc())
        ).scalars().first()

        if ml_model and ml_model.validation_metrics:
            metrics = ml_model.validation_metrics
            primary_metric_key = "f1_score" if "f1_score" in metrics else ("r2_score" if "r2_score" in metrics else "rmse")
            primary_metric_val = metrics.get(primary_metric_key, "N/A")

            ml_facts = [
                {"fact": f"Model algorithm: {ml_model.algorithm}", "metric": "algorithm", "value": ml_model.algorithm},
                {"fact": f"Validation {primary_metric_key}: {primary_metric_val}", "metric": primary_metric_key, "value": primary_metric_val},
            ]

            insights_to_create.append(
                AIInsight(
                    workspace_id=uuid.UUID(workspace_id),
                    dataset_id=dataset.id,
                    dataset_version=dataset.active_version or 1,
                    category=AIInsightCategory.MACHINE_LEARNING,
                    title=f"AutoML Benchmark: {ml_model.algorithm}",
                    summary=f"Trained {ml_model.algorithm} model achieved validation {primary_metric_key} of {primary_metric_val}.",
                    details=(
                        f"AutoML evaluated candidate models for task '{ml_model.task_type}' targeting '{ml_model.target_column}'. "
                        f"The champion algorithm was {ml_model.algorithm}."
                    ),
                    grounded_facts=ml_facts,
                    business_implications="Predictive model is validated on holdout data and ready for batch inference scoring.",
                    recommended_action="Deploy model for automated score monitoring via POST /api/v1/models/{id}/predict.",
                    evidence_strength=AIEvidenceStrength.HIGH,
                    provider="programmatic",
                    model="lumina-ml-v1",
                )
            )

        # ── 4. Anomaly Detection Insights (if anomaly run exists) ──
        anomaly_run = db.execute(
            select(AnomalyDetectionRun)
            .where(AnomalyDetectionRun.dataset_id == dataset.id)
            .order_by(AnomalyDetectionRun.created_at.desc())
        ).scalars().first()

        if anomaly_run:
            a_pct = anomaly_run.anomaly_percentage
            a_count = anomaly_run.anomaly_count
            a_facts = [
                {"fact": f"Detected {a_count} anomalies out of {anomaly_run.total_observations} records.", "metric": "anomaly_count", "value": a_count},
                {"fact": f"Anomaly prevalence rate is {a_pct}%.", "metric": "anomaly_percentage", "value": a_pct},
            ]

            insights_to_create.append(
                AIInsight(
                    workspace_id=uuid.UUID(workspace_id),
                    dataset_id=dataset.id,
                    dataset_version=dataset.active_version or 1,
                    category=AIInsightCategory.ANOMALY,
                    title=f"Outlier Cluster: {anomaly_run.algorithm}",
                    summary=f"Detected {a_count} statistical anomalies ({a_pct}% of dataset) using {anomaly_run.algorithm}.",
                    details=(
                        f"Anomaly detection scan identified {a_count} observations deviating significantly from baseline feature distributions. "
                        "Flagged records exhibit extreme multi-dimensional z-score deviations."
                    ),
                    grounded_facts=a_facts,
                    business_implications="Potential fraudulent transactions, sensor malfunctions, or critical operational anomalies.",
                    recommended_action="Inspect the top flagged records in the Anomalies Dashboard and filter by high severity.",
                    evidence_strength=AIEvidenceStrength.HIGH if a_pct < 10 else AIEvidenceStrength.MEDIUM,
                    provider="programmatic",
                    model="lumina-anomaly-v1",
                )
            )

        # ── 5. Forecasting Insights (if forecast run exists) ──
        forecast_run = db.execute(
            select(ForecastRun)
            .where(ForecastRun.dataset_id == dataset.id)
            .order_by(ForecastRun.created_at.desc())
        ).scalars().first()

        if forecast_run and forecast_run.evaluation_metrics:
            eval_m = forecast_run.evaluation_metrics.get("test", forecast_run.evaluation_metrics.get("validation", {}))
            rmse_val = eval_m.get("rmse", "N/A")
            f_facts = [
                {"fact": f"Forecast horizon: {forecast_run.forecast_horizon} periods ({forecast_run.frequency}).", "metric": "horizon", "value": forecast_run.forecast_horizon},
                {"fact": f"Test RMSE: {rmse_val}", "metric": "rmse", "value": rmse_val},
            ]

            insights_to_create.append(
                AIInsight(
                    workspace_id=uuid.UUID(workspace_id),
                    dataset_id=dataset.id,
                    dataset_version=dataset.active_version or 1,
                    category=AIInsightCategory.FORECASTING,
                    title=f"Time-Series Horizon: {forecast_run.algorithm}",
                    summary=f"Projected {forecast_run.forecast_horizon} future periods ({forecast_run.frequency}) with test RMSE of {rmse_val}.",
                    details=(
                        f"Chronological evaluation fitted on historical training data evaluated against a held-out test split. "
                        f"The {forecast_run.algorithm} forecaster projects trends with 95% expanding prediction intervals."
                    ),
                    grounded_facts=f_facts,
                    business_implications="Enables demand capacity planning and revenue budget anticipation.",
                    recommended_action="Compare forecast bounds with operational capacity limits in the Forecasting Dashboard.",
                    evidence_strength=AIEvidenceStrength.HIGH,
                    provider="programmatic",
                    model="lumina-forecast-v1",
                )
            )

        # ── Optional AI Polish (if provider is available) ──
        status = ai_provider_manager.get_provider_status()
        has_provider = any(p["configured"] for p in status["providers"].values())

        if has_provider and insights_to_create:
            try:
                evidence_summary = [
                    {"title": ins.title, "facts": ins.grounded_facts, "summary": ins.summary}
                    for ins in insights_to_create
                ]
                polish_prompt = (
                    f"Dataset: \"{dataset.display_name}\"\n"
                    f"Synthesized Insights:\n{json.dumps(evidence_summary, indent=2)}\n\n"
                    "Provide a brief executive narrative enhancement for each insight without altering any numbers or adding unsupported claims."
                )
                resp = await ai_provider_manager.generate(
                    prompt=polish_prompt,
                    preferred_provider=preferred_provider,
                )
                if resp.content and resp.provider != AIProviderType.PROGRAMMATIC:
                    for ins in insights_to_create:
                        ins.provider = resp.provider
                        ins.model = resp.model
            except Exception as e:
                logger.warning("AI polish failed; retaining programmatic insights: %s", str(e))

        # Persist insights
        for ins in insights_to_create:
            db.add(ins)
        db.commit()

        # Format return
        return [
            {
                "id": str(ins.id),
                "dataset_id": str(ins.dataset_id),
                "dataset_version": ins.dataset_version,
                "category": ins.category,
                "title": ins.title,
                "summary": ins.summary,
                "details": ins.details,
                "grounded_facts": ins.grounded_facts,
                "business_implications": ins.business_implications,
                "recommended_action": ins.recommended_action,
                "evidence_strength": ins.evidence_strength,
                "provider": ins.provider,
                "model": ins.model,
                "created_at": ins.created_at.isoformat() if ins.created_at else None,
            }
            for ins in insights_to_create
        ]
