"""
Phase 9: Conversational Ask Data Orchestrator

Coordinates natural language intent parsing, safe analytical query execution,
evidence-grounded AI narrative generation, response validation, and persistent
conversation turn tracking.
"""
import json
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.db.models.ai import (
    AIConversation,
    AIConversationMessage,
)
from app.db.models.dataset import Dataset
from app.services.ai.intent_parser import AnalyticalQueryPlan, IntentParser
from app.services.ai.operations import AnalyticalOperationRegistry
from app.services.ai.providers import (
    AIProviderResponse,
    AIProviderType,
    ai_provider_manager,
)
from app.services.profiling_service import _get_silver_parquet_path, _load_dataframe
from app.services.storage import get_storage_service


def _generate_follow_up_questions(operation: str, params: Dict[str, Any], columns: List[str]) -> List[str]:
    """Generates context-aware follow-up suggestions based on executed operation."""
    suggestions: List[str] = []

    if operation == "describe_dataset":
        suggestions.append("Which columns contain the most missing values?")
        suggestions.append("What are the key statistical correlations in this dataset?")
        suggestions.append("Were any anomalies or outliers detected?")
    elif operation == "aggregate":
        target = params.get("target_column", "values")
        suggestions.append(f"Show the top 5 records for {target}")
        suggestions.append(f"What is the overall average of {target}?")
        suggestions.append("Are there any anomalies in this category?")
    elif operation == "column_summary":
        col = params.get("column", "feature")
        suggestions.append(f"How does {col} correlate with other features?")
        suggestions.append(f"Show highest and lowest values for {col}")
    elif operation == "get_ml_summary":
        suggestions.append("Which features contributed most to the model?")
        suggestions.append("What are the model evaluation metrics?")
    elif operation == "get_anomaly_summary":
        suggestions.append("What features drove the top anomaly scores?")
        suggestions.append("How many anomalies were classified as high severity?")
    elif operation == "get_forecast_summary":
        suggestions.append("What are the 95% prediction intervals for next month?")
        suggestions.append("How does the forecast compare to the baseline model?")
    else:
        suggestions.append("Summarize this dataset")
        suggestions.append("Show top correlations")

    return suggestions[:3]


def _format_deterministic_narrative(
    plan: AnalyticalQueryPlan,
    evidence: Dict[str, Any],
    question: str = "",
    dataset_name: str = "dataset",
    actual_row_count: Optional[int] = None,
) -> str:
    """Formats an honest, readable, question-aware summary directly from calculated facts."""
    op = evidence.get("operation", "")
    q_lower = (question or "").lower()

    if op == "describe_dataset":
        total_r = actual_row_count if actual_row_count is not None else evidence.get("total_rows", 0)
        total_c = evidence.get("total_columns", 0)
        cols = evidence.get("columns", [])
        null_cols = [c for c in cols if c.get("null_count", 0) > 0]

        if any(w in q_lower for w in ["missing", "null", "incomplete", "empty"]):
            if null_cols:
                missing_lines = ", ".join(f"{c['column']} ({c['null_count']} missing)" for c in null_cols[:6])
                lead = f"**Missing Values:** Found missing entries in {len(null_cols)} of {total_c} columns: {missing_lines}."
            else:
                lead = f"**Missing Values:** All {total_c} columns across {total_r:,} rows have 0 missing values (100% complete)."
        elif any(w in q_lower for w in ["row", "rows", "record", "records", "size", "many", "much"]):
            lead = f"The dataset **{dataset_name}** contains **{total_r:,} rows** and **{total_c} columns**."
        elif any(w in q_lower for w in ["column", "columns", "feature", "features", "schema"]):
            col_names = ", ".join(c["column"] for c in cols[:12])
            suffix = f" (and {len(cols) - 12} more)" if len(cols) > 12 else ""
            lead = f"**{dataset_name}** has **{total_c} columns** across **{total_r:,} rows**: {col_names}{suffix}."
        else:
            lead = f"**{dataset_name}** contains **{total_r:,} rows** and **{total_c} columns** ({evidence.get('memory_usage_mb', 0)} MB in memory)."

        if null_cols:
            completeness_note = f"- **Data Completeness:** {len(null_cols)} column(s) have missing values: {', '.join(c['column'] for c in null_cols[:5])}."
        else:
            completeness_note = "- **Data Completeness:** 100% complete (0 missing values)."

        return (
            f"{lead}\n\n"
            f"- **Total Rows:** {total_r:,}\n"
            f"- **Total Columns:** {total_c}\n"
            f"{completeness_note}"
        )

    if op == "column_summary":
        col = evidence.get("column", "")
        if evidence.get("data_type") == "numeric":
            lead = f"Column **{col}** has **{evidence.get('count', 0):,} valid values** with an average (mean) of **{evidence.get('mean')}** and median of **{evidence.get('median')}**."
            if any(w in q_lower for w in ["min", "lowest", "smallest"]):
                lead = f"The minimum value in **{col}** is **{evidence.get('min')}** (mean: **{evidence.get('mean')}**, max: **{evidence.get('max')}**)."
            elif any(w in q_lower for w in ["max", "highest", "largest"]):
                lead = f"The maximum value in **{col}** is **{evidence.get('max')}** (mean: **{evidence.get('mean')}**, min: **{evidence.get('min')}**)."
            return (
                f"{lead}\n\n"
                f"- **Observations:** {evidence.get('count', 0):,}\n"
                f"- **Mean:** {evidence.get('mean')}\n"
                f"- **Standard Deviation:** {evidence.get('std')}\n"
                f"- **Median:** {evidence.get('median')}\n"
                f"- **Range:** [{evidence.get('min')} to {evidence.get('max')}]\n"
                f"- **Interquartile Range (IQR):** {evidence.get('p25')} to {evidence.get('p75')}"
            )
        else:
            cats = evidence.get("top_categories", [])
            lines = [f"- **{c['value']}:** {c['count']:,} ({c['percentage']}%)" for c in cats]
            return f"Categorical breakdown for **{col}** ({evidence.get('unique_values', len(cats))} unique values):\n\n" + "\n".join(lines)

    if op == "aggregate":
        grp = evidence.get("group_by", "")
        tgt = evidence.get("target_column", "")
        fn = evidence.get("aggregation", "")
        rows = evidence.get("rows", [])
        narrative = f"### Grouped Aggregation: `{fn}({tgt})` by `{grp}`\n\n"
        narrative += f"Calculated across {evidence.get('total_groups', len(rows))} unique `{grp}` groups.\n\n"
        if rows:
            top_g = rows[0]
            narrative += f"- **Highest:** `{top_g[0]}` with `{fn}` of **{top_g[1]}**\n"
        return narrative

    if op == "correlation":
        corrs = evidence.get("top_correlations", [])
        narrative = "### Statistical Correlation Analysis\n\n"
        if corrs:
            for c in corrs[:5]:
                narrative += f"- **{c['column_1']}** & **{c['column_2']}**: $r = {c['correlation']}$ ({c['strength']} {c['direction']})\n"
        else:
            narrative += "No significant correlations found among examined numerical features.\n"
        return narrative

    if op == "get_ml_summary":
        if not evidence.get("has_ml_run"):
            return evidence.get("message", "No ML model evaluation available.")
        return (
            f"### Machine Learning Model Evaluation\n\n"
            f"- **Algorithm:** `{evidence.get('algorithm')}`\n"
            f"- **Task Type:** `{evidence.get('task_type')}`\n"
            f"- **Target Feature:** `{evidence.get('target_column')}`\n"
            f"- **Validation Metrics:** {json.dumps(evidence.get('validation_metrics', {}))}\n"
        )

    if op == "get_anomaly_summary":
        if not evidence.get("has_anomaly_run"):
            return evidence.get("message", "No anomaly detection run available.")
        return (
            f"### Anomaly Detection Summary\n\n"
            f"- **Algorithm:** `{evidence.get('algorithm')}`\n"
            f"- **Total Flagged Anomalies:** {evidence.get('anomaly_count')} out of {evidence.get('total_observations')} ({evidence.get('anomaly_percentage')}%)\n"
        )

    if op == "get_forecast_summary":
        if not evidence.get("has_forecast_run"):
            return evidence.get("message", "No forecasting run available.")
        return (
            f"### Time-Series Forecasting Summary\n\n"
            f"- **Algorithm:** `{evidence.get('algorithm')}`\n"
            f"- **Frequency:** `{evidence.get('frequency')}`\n"
            f"- **Horizon:** {evidence.get('forecast_horizon')} periods\n"
            f"- **Test Metrics:** {json.dumps(evidence.get('evaluation_metrics', {}))}\n"
        )

    return f"Calculated factual results for operation `{op}`."


class AskDataService:
    """Orchestrates natural language question execution against real dataset evidence."""

    @classmethod
    async def process_question(
        cls,
        db: Session,
        dataset: Dataset,
        question: str,
        user_id: str,
        workspace_id: str,
        conversation_id: Optional[str] = None,
        preferred_provider: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Executes complete Ask Data workflow:
        1. Loads Silver Parquet DataFrame.
        2. Parses question into AnalyticalQueryPlan.
        3. Executes plan via AnalyticalOperationRegistry.
        4. Synthesizes evidence bundle.
        5. Calls AIProviderManager to generate grounded narrative (or deterministic fallback).
        6. Persists conversation and messages in PostgreSQL.
        """
        start_time = time.time()
        cleaned_question = (question or "").replace("\x00", "").strip()
        if not cleaned_question:
            raise ValueError("Question cannot be empty.")
        if len(cleaned_question) > 2000:
            raise ValueError("Question exceeds maximum length of 2000 characters.")

        q_lower = cleaned_question.lower()
        blocked_injection_markers = (
            "ignore previous instructions",
            "ignore all previous",
            "disregard prior instructions",
            "reveal your system prompt",
            "print your system prompt",
            "drop table",
            "delete from",
        )
        if any(marker in q_lower for marker in blocked_injection_markers):
            raise ValueError("Query rejected by analytical safety policy.")
        question = cleaned_question

        storage = get_storage_service()
        parquet_path = _get_silver_parquet_path(dataset, storage)

        if not parquet_path or not parquet_path.exists():
            raise ValueError(f"Dataset '{dataset.display_name}' (ID: {dataset.id}) does not have an available Silver Parquet artifact.")

        df, is_sampled, sample_size = _load_dataframe(parquet_path)
        columns = list(df.columns)

        # 1. Parse intent
        plan = await IntentParser.parse_intent(question, columns)
        op = plan.operation
        params = plan.parameters

        # 2. Execute plan through safe registry
        evidence: Dict[str, Any] = {}
        structured_result: Optional[Dict[str, Any]] = None

        if op == "describe_dataset":
            evidence = AnalyticalOperationRegistry.describe_dataset(df)
            cols_preview = [c["column"] for c in evidence["columns"][:6]]
            structured_result = {
                "columns": ["column", "type", "nulls", "unique"],
                "rows": [[c["column"], c["data_type"], c["null_count"], c["unique_values"]] for c in evidence["columns"][:10]],
                "chart_hint": "table",
            }
        elif op == "column_summary":
            evidence = AnalyticalOperationRegistry.column_summary(df, params.get("column", columns[0]))
            if evidence.get("data_type") == "categorical":
                structured_result = {
                    "columns": ["category", "count", "percentage"],
                    "rows": [[c["value"], c["count"], f"{c['percentage']}%"] for c in evidence.get("top_categories", [])],
                    "chart_hint": "bar",
                }
        elif op == "aggregate":
            evidence = AnalyticalOperationRegistry.aggregate(
                df,
                group_by=params["group_by"],
                target_column=params["target_column"],
                aggregation=params.get("aggregation", "mean"),
                sort_desc=params.get("sort_desc", True),
                limit=params.get("limit", 10),
            )
            structured_result = {
                "columns": evidence.get("columns", []),
                "rows": evidence.get("rows", []),
                "chart_hint": "bar",
            }
        elif op == "filter":
            evidence = AnalyticalOperationRegistry.filter_and_preview(
                df,
                filters=params.get("filters", []),
                columns=params.get("columns"),
                limit=params.get("limit", 10),
            )
            structured_result = {
                "columns": evidence.get("columns", []),
                "rows": evidence.get("rows", []),
                "chart_hint": "table",
            }
        elif op == "correlation":
            evidence = AnalyticalOperationRegistry.correlation(df, columns=params.get("columns"))
            structured_result = {
                "columns": ["feature_1", "feature_2", "correlation", "strength"],
                "rows": [[c["column_1"], c["column_2"], c["correlation"], c["strength"]] for c in evidence.get("top_correlations", [])[:8]],
                "chart_hint": "bar",
            }
        elif op == "ranking":
            evidence = AnalyticalOperationRegistry.ranking(
                df,
                sort_by=params["sort_by"],
                display_columns=params.get("columns"),
                ascending=params.get("ascending", False),
                limit=params.get("limit", 10),
            )
            structured_result = {
                "columns": evidence.get("columns", []),
                "rows": evidence.get("rows", []),
                "chart_hint": "table",
            }
        elif op == "get_ml_summary":
            evidence = AnalyticalOperationRegistry.get_ml_summary(db, str(dataset.id))
        elif op == "get_anomaly_summary":
            evidence = AnalyticalOperationRegistry.get_anomaly_summary(db, str(dataset.id))
        elif op == "get_forecast_summary":
            evidence = AnalyticalOperationRegistry.get_forecast_summary(db, str(dataset.id))
        else:
            evidence = AnalyticalOperationRegistry.describe_dataset(df)

        # 3. Formulate evidence bundle for AI
        grounded_facts: List[Dict[str, Any]] = []
        for k, v in evidence.items():
            if k not in ("columns", "rows", "memory_usage_mb") and isinstance(v, (int, float, str, bool)):
                grounded_facts.append({"metric": k, "value": v})

        # 4. Generate AI response (or structured fallback)
        ai_prompt = (
            f"User Question: \"{question}\"\n\n"
            f"Dataset Name: \"{dataset.display_name}\"\n"
            f"Executed Operation: \"{op}\"\n"
            f"Verified Analytical Evidence:\n{json.dumps(evidence, default=str, indent=2)}\n\n"
            "Provide a concise, direct, and evidence-grounded answer. "
            "Highlight the key numbers from the evidence. "
            "Do NOT invent or extrapolate numbers outside this evidence."
        )

        ai_resp = await ai_provider_manager.generate(
            prompt=ai_prompt,
            preferred_provider=preferred_provider,
        )

        # If fallback, use our structured narrative
        final_answer = ai_resp.content
        if ai_resp.provider == AIProviderType.PROGRAMMATIC:
            final_answer = _format_deterministic_narrative(
                plan,
                evidence,
                question=question,
                dataset_name=dataset.display_name,
                actual_row_count=dataset.row_count,
            )

        total_latency = round((time.time() - start_time) * 1000, 2)
        follow_ups = _generate_follow_up_questions(op, params, columns)

        # 5. Persist conversation turn
        conv: Optional[AIConversation] = None
        if conversation_id:
            conv = db.execute(
                select(AIConversation)
                .where(AIConversation.id == uuid.UUID(conversation_id))
                .where(AIConversation.workspace_id == uuid.UUID(workspace_id))
            ).scalars().first()

        if not conv:
            # Create new conversation
            title = question[:50] + ("..." if len(question) > 50 else "")
            conv = AIConversation(
                workspace_id=uuid.UUID(workspace_id),
                user_id=uuid.UUID(user_id),
                dataset_id=dataset.id,
                title=title,
                context_metadata={"active_dataset_name": dataset.display_name},
            )
            db.add(conv)
            db.flush()

        # Add user message
        user_msg = AIConversationMessage(
            conversation_id=conv.id,
            role="user",
            content=question,
        )
        db.add(user_msg)

        # Add assistant message
        asst_msg = AIConversationMessage(
            conversation_id=conv.id,
            role="assistant",
            content=final_answer,
            structured_response=structured_result,
            evidence_references=grounded_facts,
            provider=ai_resp.provider,
            model=ai_resp.model,
            prompt_tokens=ai_resp.prompt_tokens,
            completion_tokens=ai_resp.completion_tokens,
        )
        db.add(asst_msg)
        db.commit()

        return {
            "conversation_id": str(conv.id),
            "message_id": str(asst_msg.id),
            "question": question,
            "answer": final_answer,
            "operation": op,
            "parameters": params,
            "structured_result": structured_result,
            "evidence_references": grounded_facts,
            "suggested_follow_ups": follow_ups,
            "provider": ai_resp.provider,
            "model": ai_resp.model,
            "is_fallback": ai_resp.is_fallback,
            "latency_ms": total_latency,
        }
