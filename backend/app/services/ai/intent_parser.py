"""
Phase 9: Intent Parser and Query Plan Synthesizer for Ask Data

Converts natural-language questions into validated, allowlisted analytical query plans.
Uses a hybrid approach:
1. Fast, deterministic regex/keyword extraction for common analytical questions.
2. AI-assisted query planning for complex phrasing when a provider is configured.
3. Strict plan validation against actual dataset column names and types.
"""
import json
import re
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from app.core.logging import logger
from app.services.ai.providers import ai_provider_manager


class AnalyticalQueryPlan:
    def __init__(
        self,
        operation: str,
        parameters: Optional[Dict[str, Any]] = None,
        confidence: float = 1.0,
        explanation: str = "",
    ):
        self.operation = operation
        self.parameters = parameters or {}
        self.confidence = confidence
        self.explanation = explanation

    def to_dict(self) -> Dict[str, Any]:
        return {
            "operation": self.operation,
            "parameters": self.parameters,
            "confidence": self.confidence,
            "explanation": self.explanation,
        }


def _match_column(term: str, columns: List[str]) -> Optional[str]:
    """Finds the best matching column name for a query term."""
    term_clean = term.lower().replace(" ", "_").replace("-", "_")
    for col in columns:
        if col.lower() == term_clean:
            return col
    for col in columns:
        if term_clean in col.lower() or col.lower() in term_clean:
            return col
    return None


def _match_column_in_query(col: str, query_lower: str) -> bool:
    """Matches a column name against query text on token boundaries to avoid substring false positives."""
    candidates = {col.lower(), col.lower().replace("_", " ")}
    for cand in candidates:
        if not cand:
            continue
        pattern = rf"(?<![a-z0-9_]){re.escape(cand)}(?![a-z0-9_])"
        if re.search(pattern, query_lower):
            return True
    return False


class IntentParser:
    """Hybrid intent parser with deterministic keyword matching and LLM planning fallback."""

    @classmethod
    def parse_rule_based(cls, question: str, columns: List[str]) -> AnalyticalQueryPlan:
        """Deterministic keyword and pattern matching parser."""
        q = question.lower().strip()

        # 1. Machine Learning questions
        if any(w in q for w in ["machine learning", "ml model", "best model", "f1-score", "feature importance", "accuracy"]):
            return AnalyticalQueryPlan(
                operation="get_ml_summary",
                explanation="Retrieved machine learning model evaluation and feature importance.",
            )

        # 2. Anomaly Detection questions
        if any(w in q for w in ["anomal", "outlier", "unusual record", "flagged record", "spike"]):
            return AnalyticalQueryPlan(
                operation="get_anomaly_summary",
                explanation="Retrieved anomaly detection results and outlier severity breakdown.",
            )

        # 3. Forecasting questions
        if any(w in q for w in ["forecast", "predict", "future trend", "next month", "horizon"]):
            return AnalyticalQueryPlan(
                operation="get_forecast_summary",
                explanation="Retrieved time-series forecast projections and prediction intervals.",
            )

        # 4. Correlation questions
        if any(w in q for w in ["correlat", "relationship between", "associated with", "driver"]):
            matched_cols = [c for c in columns if _match_column_in_query(c, q)]
            return AnalyticalQueryPlan(
                operation="correlation",
                parameters={"columns": matched_cols if len(matched_cols) >= 2 else None},
                explanation="Calculated correlation matrix across numerical features.",
            )

        # 5. Dataset Overview & Data Quality questions (row count, columns, missing values, summary)
        overview_phrases = [
            "overview",
            "contain",
            "how many",
            "how much",
            "row",
            "rows",
            "record",
            "records",
            "column",
            "columns",
            "feature",
            "features",
            "shape",
            "missing",
            "null",
            "summarize",
            "summary",
            "describe dataset",
            "about this dataset",
            "about my dataset",
        ]
        # Only route to overview if no specific column ranking/aggregation is clearly asked
        has_agg_by = bool(
            re.search(r"\b(average|mean|total|sum|count|maximum|max|minimum|min)\b", q)
            and re.search(r"\b(by|for each|per|grouped by)\s+([a-zA-Z0-9_ -]+)", q)
        )
        has_ranking = bool(re.search(r"\b(top|highest|lowest|bottom)\s*(\d+)?\b", q))
        matched_specific_cols = [c for c in sorted(columns, key=len, reverse=True) if _match_column_in_query(c, q)]

        if not has_agg_by and not has_ranking and not matched_specific_cols:
            if any(re.search(rf"(?<![a-z0-9_]){re.escape(p)}(?![a-z0-9_])", q) if " " not in p else p in q for p in overview_phrases):
                return AnalyticalQueryPlan(
                    operation="describe_dataset",
                    explanation="Computed overall dataset structural dimensions and completeness.",
                )

        # 6. Group by / Aggregation questions
        # e.g., "average sales by region", "total revenue for each category"
        agg_match = re.search(r"\b(average|mean|total|sum|count|maximum|max|minimum|min)\b", q)
        by_match = re.search(r"\b(by|for each|per|grouped by)\s+([a-zA-Z0-9_ -]+)", q)

        if agg_match and by_match:
            agg_type = agg_match.group(1)
            if agg_type in ("average", "mean"):
                agg_fn = "mean"
            elif agg_type in ("total", "sum"):
                agg_fn = "sum"
            elif agg_type == "count":
                agg_fn = "count"
            elif agg_type in ("maximum", "max"):
                agg_fn = "max"
            else:
                agg_fn = "min"

            group_term = by_match.group(2).strip().split()[0]
            matched_group_col = _match_column(group_term, columns)

            # Find target column
            target_candidates = [
                c for c in sorted(columns, key=len, reverse=True)
                if c != matched_group_col and (_match_column_in_query(c, q) or any(part in q for part in c.lower().split("_") if len(part) >= 3))
            ]
            target_col = target_candidates[0] if target_candidates else None

            if matched_group_col and target_col:
                return AnalyticalQueryPlan(
                    operation="aggregate",
                    parameters={
                        "group_by": matched_group_col,
                        "target_column": target_col,
                        "aggregation": agg_fn,
                        "sort_desc": True,
                        "limit": 10,
                    },
                    explanation=f"Grouped dataset by '{matched_group_col}' and aggregated {agg_fn}('{target_col}').",
                )

        # 7. Top / Ranking questions (checked before single column summary)
        top_match = re.search(r"\b(top|highest|lowest|bottom)\s*(\d+)?\b", q)
        if top_match and matched_specific_cols:
            is_lowest = top_match.group(1) in ("lowest", "bottom")
            limit = int(top_match.group(2)) if top_match.group(2) else 5
            col = matched_specific_cols[0]
            return AnalyticalQueryPlan(
                operation="ranking",
                parameters={
                    "sort_by": col,
                    "ascending": is_lowest,
                    "limit": limit,
                },
                explanation=f"Ranked {'bottom' if is_lowest else 'top'} {limit} records by '{col}'.",
            )

        # 8. Single column summary / metric questions
        # e.g., "what is the average monthly_spend", "describe churn_label"
        if matched_specific_cols:
            col = matched_specific_cols[0]
            return AnalyticalQueryPlan(
                operation="column_summary",
                parameters={"column": col},
                explanation=f"Computed descriptive statistics for column '{col}'.",
            )

        # Default fallback: full dataset structural overview
        return AnalyticalQueryPlan(
            operation="describe_dataset",
            explanation="Synthesized general dataset structural overview.",
        )

    @classmethod
    async def parse_intent(cls, question: str, columns: List[str]) -> AnalyticalQueryPlan:
        """
        Executes hybrid parsing: deterministic pattern matching first;
        if provider is available, allows LLM query plan formulation.
        """
        rule_plan = cls.parse_rule_based(question, columns)

        # If rule plan matched a specific operation other than generic describe, use it directly
        if rule_plan.operation != "describe_dataset":
            return rule_plan

        # If the question was specifically asking for structural summary/counts/missingness, keep it
        q_lower = question.lower()
        if any(w in q_lower for w in ["summar", "overview", "what does", "describe", "record", "how many", "how much", "row", "column", "missing", "null"]):
            return rule_plan

        # Try LLM planning if a provider is configured
        status = ai_provider_manager.get_provider_status()
        has_provider = any(p["configured"] for p in status["providers"].values())

        if has_provider:
            system_prompt = (
                "You are an analytical query planner. Convert the user's question into a JSON analytical plan.\n"
                f"Valid Columns: {json.dumps(columns)}\n"
                "Allowed Operations: 'describe_dataset', 'column_summary', 'aggregate', 'filter', 'correlation', 'ranking', 'get_ml_summary', 'get_anomaly_summary', 'get_forecast_summary'\n"
                "Return ONLY a JSON object with: {'operation': '...', 'parameters': {...}, 'explanation': '...'}"
            )
            try:
                resp = await ai_provider_manager.generate(
                    prompt=f"Question: {question}",
                    system_instruction=system_prompt,
                    json_mode=True,
                )
                if resp.raw_json and "operation" in resp.raw_json:
                    op = resp.raw_json["operation"]
                    params = resp.raw_json.get("parameters", {})
                    # Validate columns in parameters
                    for k, v in list(params.items()):
                        if isinstance(v, str) and (k.endswith("column") or k in ("group_by", "sort_by")):
                            matched = _match_column(v, columns)
                            if matched:
                                params[k] = matched
                            else:
                                raise ValueError(f"Column '{v}' not found in dataset.")

                    return AnalyticalQueryPlan(
                        operation=op,
                        parameters=params,
                        confidence=0.9,
                        explanation=resp.raw_json.get("explanation", f"Executed {op} operation."),
                    )
            except Exception as e:
                logger.warning("LLM intent parsing failed; using rule-based plan: %s", str(e))

        return rule_plan

