"""
Phase 9: Automated Executive Summary Service

Synthesizes high-level executive summaries across dataset profiling, data quality,
statistical findings, machine learning evaluations, anomalies, and forecasting.
Supports distinct narrative styles (executive, technical, business, beginner).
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
    AIExecutiveSummary,
    AISummaryType,
)
from app.db.models.anomaly import AnomalyDetectionRun
from app.db.models.dataset import Dataset
from app.db.models.forecast import ForecastRun
from app.db.models.ml import TrainedModel
from app.services.ai.providers import (
    AIProviderType,
    ai_provider_manager,
)
from app.services.profiling_service import _get_silver_parquet_path, _load_dataframe
from app.services.storage import get_storage_service


class ExecutiveSummaryService:
    """Generates structured executive reports grounded in verified lakehouse facts."""

    @classmethod
    async def generate_summary(
        cls,
        db: Session,
        dataset: Dataset,
        workspace_id: str,
        summary_type: str = AISummaryType.EXECUTIVE,
        preferred_provider: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Gathers facts across all Lakehouse analytical artifacts, builds structured markdown report,
        enriches with AI narrator if available, and persists summary in database.
        """
        storage = get_storage_service()
        parquet_path = _get_silver_parquet_path(dataset, storage)

        if not parquet_path or not parquet_path.exists():
            raise ValueError(f"Dataset '{dataset.display_name}' (ID: {dataset.id}) does not have an available Silver Parquet artifact.")

        df, is_sampled, sample_size = _load_dataframe(parquet_path)
        total_rows = len(df)
        total_cols = len(df.columns)
        null_counts = int(df.isna().sum().sum())
        total_cells = total_rows * total_cols
        completeness = round(((total_cells - null_counts) / total_cells) * 100, 2) if total_cells > 0 else 100.0

        key_findings: List[Dict[str, Any]] = [
            {"finding": f"Analyzed {total_rows:,} records across {total_cols} attributes.", "metric": "rows", "value": total_rows},
            {"finding": f"Overall dataset completeness is {completeness}%.", "metric": "completeness", "value": completeness},
        ]
        evidence_refs: List[Dict[str, Any]] = [
            {"module": "lakehouse_metadata", "layer": "Silver", "format": "parquet"},
            {"module": "data_quality", "metric": "completeness_pct", "value": completeness},
        ]

        # ML Run check
        ml_model = db.execute(
            select(TrainedModel)
            .where(TrainedModel.dataset_id == dataset.id)
            .order_by(TrainedModel.created_at.desc())
        ).scalars().first()

        ml_text = "No machine learning runs have been executed for this dataset."
        if ml_model:
            val_m = ml_model.validation_metrics or {}
            key_findings.append({
                "finding": f"Best ML model: {ml_model.algorithm} for task '{ml_model.task_type}' targeting '{ml_model.target_column}'.",
                "metric": "ml_algorithm",
                "value": ml_model.algorithm,
            })
            evidence_refs.append({"module": "automl", "model_id": str(ml_model.id), "metrics": val_m})
            ml_text = (
                f"- **Champion Algorithm:** `{ml_model.algorithm}`\n"
                f"- **Task Type:** `{ml_model.task_type}`\n"
                f"- **Target Feature:** `{ml_model.target_column}`\n"
                f"- **Validation Metrics:** {json.dumps(val_m)}\n"
            )

        # Anomaly Run check
        anomaly_run = db.execute(
            select(AnomalyDetectionRun)
            .where(AnomalyDetectionRun.dataset_id == dataset.id)
            .order_by(AnomalyDetectionRun.created_at.desc())
        ).scalars().first()

        anomaly_text = "No anomaly detection scans have been executed for this dataset."
        if anomaly_run:
            key_findings.append({
                "finding": f"Anomaly scan ({anomaly_run.algorithm}) flagged {anomaly_run.anomaly_count} records ({anomaly_run.anomaly_percentage}%).",
                "metric": "anomaly_count",
                "value": anomaly_run.anomaly_count,
            })
            evidence_refs.append({"module": "anomaly_detection", "run_id": str(anomaly_run.id)})
            anomaly_text = (
                f"- **Algorithm:** `{anomaly_run.algorithm}`\n"
                f"- **Flagged Anomalies:** {anomaly_run.anomaly_count:,} ({anomaly_run.anomaly_percentage}%)\n"
                f"- **Analyzed Population:** {anomaly_run.total_observations:,} observations\n"
            )

        # Forecast Run check
        forecast_run = db.execute(
            select(ForecastRun)
            .where(ForecastRun.dataset_id == dataset.id)
            .order_by(ForecastRun.created_at.desc())
        ).scalars().first()

        forecast_text = "No forecasting models have been executed for this dataset."
        if forecast_run:
            eval_m = forecast_run.evaluation_metrics or {}
            key_findings.append({
                "finding": f"Forecasting model ({forecast_run.algorithm}) projected {forecast_run.forecast_horizon} future periods.",
                "metric": "forecast_horizon",
                "value": forecast_run.forecast_horizon,
            })
            evidence_refs.append({"module": "forecasting", "run_id": str(forecast_run.id)})
            forecast_text = (
                f"- **Algorithm:** `{forecast_run.algorithm}`\n"
                f"- **Cadence / Frequency:** `{forecast_run.frequency}`\n"
                f"- **Forecast Horizon:** {forecast_run.forecast_horizon} periods\n"
                f"- **Test Metrics:** {json.dumps(eval_m.get('test', eval_m.get('validation', {})))}\n"
            )

        # Build baseline structured markdown content
        title = f"Executive Intelligence Report: {dataset.display_name}"
        limitations = (
            "This report is generated strictly from available dataset records and executed analytical modules. "
            "Statistical associations describe co-variance and do NOT imply causal relationships. "
            "Unexecuted modules (e.g. ML or Forecasting) reflect absence of scheduled pipeline runs rather than data deficiency."
        )

        content = (
            f"# {title}\n\n"
            f"**Report Style:** {summary_type.capitalize()}  \n"
            f"**Target Dataset:** `{dataset.display_name}` (Layer: Silver Parquet)  \n"
            f"**Record Count:** {total_rows:,} | **Feature Count:** {total_cols}\n\n"
            f"---\n\n"
            f"## 1. Executive Overview\n"
            f"Lumina Analytics analyzed `{dataset.display_name}`, comprising {total_rows:,} observations across {total_cols} attributes. "
            f"Overall dataset quality and completeness is rated at **{completeness}%** with {null_counts:,} total missing values.\n\n"
            f"## 2. Key Analytical Highlights\n"
        )
        for kf in key_findings:
            content += f"- {kf['finding']}\n"

        content += (
            f"\n## 3. Machine Learning Evaluation\n{ml_text}\n"
            f"## 4. Anomaly & Outlier Assessment\n{anomaly_text}\n"
            f"## 5. Predictive Forecasting Outlook\n{forecast_text}\n"
            f"## 6. Strategic Business Recommendations\n"
            f"- **Data Hygiene:** Prioritize automated imputation for columns exhibiting missing values prior to production joins.\n"
            f"- **Outlier Investigation:** Audit high-severity anomalies flagged by the detection engine to minimize operational risk.\n"
            f"- **Predictive Deployment:** Validate candidate models against holdout sets before serving live batch scoring.\n\n"
            f"## 7. Analytical Limitations\n{limitations}\n"
        )

        provider_name = "programmatic"
        model_name = "lumina-report-v1"

        # AI Enrichment if provider available
        status = ai_provider_manager.get_provider_status()
        has_provider = any(p["configured"] for p in status["providers"].values())

        if has_provider:
            prompt = (
                f"Dataset: \"{dataset.display_name}\"\n"
                f"Summary Type: \"{summary_type}\"\n"
                f"Verified Findings:\n{json.dumps(key_findings, indent=2)}\n\n"
                f"Draft Report:\n{content}\n\n"
                f"Please refine and polish this {summary_type} report into clear, professional markdown. "
                "Retain all specific numbers and findings. Do NOT invent new facts or numbers."
            )
            try:
                resp = await ai_provider_manager.generate(
                    prompt=prompt,
                    preferred_provider=preferred_provider,
                )
                if resp.content and resp.provider != AIProviderType.PROGRAMMATIC:
                    content = resp.content
                    provider_name = resp.provider
                    model_name = resp.model
            except Exception as e:
                logger.warning("AI executive summary generation failed; using deterministic report: %s", str(e))

        summary = AIExecutiveSummary(
            workspace_id=uuid.UUID(workspace_id),
            dataset_id=dataset.id,
            dataset_version=dataset.active_version or 1,
            summary_type=summary_type,
            title=title,
            content=content,
            key_findings=key_findings,
            evidence_references=evidence_refs,
            limitations=limitations,
            provider=provider_name,
            model=model_name,
        )
        db.add(summary)
        db.commit()

        return {
            "id": str(summary.id),
            "dataset_id": str(summary.dataset_id),
            "dataset_version": summary.dataset_version,
            "summary_type": summary.summary_type,
            "title": summary.title,
            "content": summary.content,
            "key_findings": summary.key_findings,
            "evidence_references": summary.evidence_references,
            "limitations": summary.limitations,
            "provider": summary.provider,
            "model": summary.model,
            "created_at": summary.created_at.isoformat() if summary.created_at else None,
        }
