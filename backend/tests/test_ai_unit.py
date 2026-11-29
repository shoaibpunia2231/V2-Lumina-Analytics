"""
Phase 9 Unit Tests: AI Provider Layer, Safe Analytical Operations, and Intent Parsing
"""
import pytest
import pandas as pd
import numpy as np

from app.services.ai.providers import (
    AIProviderManager,
    AIProviderType,
    GeminiClient,
    GroqClient,
)
from app.services.ai.operations import AnalyticalOperationRegistry
from app.services.ai.intent_parser import IntentParser


# =====================================================================
# 1. AI Provider Layer Unit Tests
# =====================================================================

def test_ai_provider_status():
    manager = AIProviderManager()
    status = manager.get_provider_status()

    assert "default_provider" in status
    assert "fallback_enabled" in status
    assert "providers" in status
    assert AIProviderType.GEMINI in status["providers"]
    assert AIProviderType.GROQ in status["providers"]
    assert status["offline_mode_ready"] is True


@pytest.mark.asyncio
async def test_ai_provider_programmatic_fallback():
    # Test that when no external keys are present, manager gracefully falls back to deterministic math engine
    manager = AIProviderManager()
    manager.gemini_client.api_key = None
    manager.groq_client.api_key = None

    resp = await manager.generate(prompt="What is the average of 10 and 20?")
    assert resp.provider == AIProviderType.PROGRAMMATIC
    assert resp.is_fallback is True
    assert "Analytical Interpretation" in resp.content


def test_gemini_client_unconfigured():
    client = GeminiClient(api_key=None)
    assert client.is_configured() is False


def test_groq_client_unconfigured():
    client = GroqClient(api_key=None)
    assert client.is_configured() is False


# =====================================================================
# 2. Safe Analytical Operations Registry Unit Tests
# =====================================================================

@pytest.fixture
def sample_df():
    return pd.DataFrame({
        "region": ["North", "North", "South", "South", "East", "West"],
        "sales": [100.0, 150.0, 200.0, 250.0, 300.0, 50.0],
        "quantity": [10, 15, 20, 25, 30, 5],
        "category": ["A", "B", "A", "B", "A", "C"],
    })


def test_operation_describe_dataset(sample_df):
    res = AnalyticalOperationRegistry.describe_dataset(sample_df)
    assert res["operation"] == "describe_dataset"
    assert res["total_rows"] == 6
    assert res["total_columns"] == 4
    assert len(res["columns"]) == 4


def test_operation_column_summary_numeric(sample_df):
    res = AnalyticalOperationRegistry.column_summary(sample_df, "sales")
    assert res["operation"] == "column_summary"
    assert res["data_type"] == "numeric"
    assert res["count"] == 6
    assert np.isclose(res["mean"], 175.0)
    assert res["min"] == 50.0
    assert res["max"] == 300.0


def test_operation_column_summary_categorical(sample_df):
    res = AnalyticalOperationRegistry.column_summary(sample_df, "region")
    assert res["operation"] == "column_summary"
    assert res["data_type"] == "categorical"
    assert res["count"] == 6
    assert res["unique_values"] == 4
    assert len(res["top_categories"]) > 0


def test_operation_aggregate(sample_df):
    res = AnalyticalOperationRegistry.aggregate(
        sample_df,
        group_by="region",
        target_column="sales",
        aggregation="sum",
        sort_desc=True,
    )
    assert res["operation"] == "aggregate"
    assert res["group_by"] == "region"
    assert res["target_column"] == "sales"
    assert len(res["rows"]) == 4
    # South sum = 450, North sum = 250, East sum = 300, West sum = 50
    # Top sorted row should be South with 450.0
    assert res["rows"][0][0] == "South"
    assert np.isclose(res["rows"][0][1], 450.0)


def test_operation_aggregate_invalid_column(sample_df):
    with pytest.raises(ValueError, match="does not exist"):
        AnalyticalOperationRegistry.aggregate(sample_df, "nonexistent", "sales")


def test_operation_filter_and_preview(sample_df):
    filters = [{"column": "sales", "operator": "gte", "value": 200.0}]
    res = AnalyticalOperationRegistry.filter_and_preview(sample_df, filters)
    assert res["operation"] == "filter"
    assert res["matching_rows"] == 3
    assert res["total_rows"] == 6


def test_operation_correlation(sample_df):
    res = AnalyticalOperationRegistry.correlation(sample_df)
    assert res["operation"] == "correlation"
    assert len(res["top_correlations"]) >= 1
    # sales and quantity have exact correlation 1.0
    top = res["top_correlations"][0]
    assert np.isclose(top["correlation"], 1.0)
    assert top["strength"] == "strong"


def test_operation_ranking(sample_df):
    res = AnalyticalOperationRegistry.ranking(sample_df, sort_by="sales", ascending=False, limit=2)
    assert res["operation"] == "ranking"
    assert len(res["rows"]) == 2
    # Highest sales is East (300.0)
    assert res["rows"][0][0] == 300.0


# =====================================================================
# 3. Intent Parser Unit Tests
# =====================================================================

def test_intent_parser_ml_question():
    cols = ["age", "income", "churn"]
    plan = IntentParser.parse_rule_based("Which machine learning model performed best?", cols)
    assert plan.operation == "get_ml_summary"


def test_intent_parser_anomaly_question():
    cols = ["age", "income", "churn"]
    plan = IntentParser.parse_rule_based("Were any anomalies or outliers detected?", cols)
    assert plan.operation == "get_anomaly_summary"


def test_intent_parser_forecast_question():
    cols = ["date", "sales"]
    plan = IntentParser.parse_rule_based("What does the forecast indicate for next month?", cols)
    assert plan.operation == "get_forecast_summary"


def test_intent_parser_correlation_question():
    cols = ["age", "income", "churn"]
    plan = IntentParser.parse_rule_based("Show correlation between age and income", cols)
    assert plan.operation == "correlation"


def test_intent_parser_group_aggregation():
    cols = ["region", "sales", "customer_id"]
    plan = IntentParser.parse_rule_based("Show average sales by region", cols)
    assert plan.operation == "aggregate"
    assert plan.parameters["group_by"] == "region"
    assert plan.parameters["target_column"] == "sales"
    assert plan.parameters["aggregation"] == "mean"


def test_intent_parser_column_summary():
    cols = ["monthly_spend", "tenure"]
    plan = IntentParser.parse_rule_based("What is the average monthly_spend?", cols)
    assert plan.operation == "column_summary"
    assert plan.parameters["column"] == "monthly_spend"

