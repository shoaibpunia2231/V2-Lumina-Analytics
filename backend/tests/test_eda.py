"""
Phase 4 Tests: Exploratory Data Analysis (EDA) Service and Endpoints
"""
import uuid
import pandas as pd
import pytest

from app.core.config import settings
from app.services.eda_service import (
    _compute_boxplot_stats,
    _compute_histogram,
)
from tests.test_datasets import register_user
from tests.test_profiling import _upload_test_dataset


# ==========================================
# 1. Unit Tests for EDA Calculations
# ==========================================

def test_compute_histogram():
    series = pd.Series([1, 2, 2, 3, 4, 5, 6, 7, 8, 9, 10], dtype=float)
    hist = _compute_histogram(series, bins=5)

    assert len(hist["bins"]) == 5
    assert hist["summary"]["min"] == 1.0
    assert hist["summary"]["max"] == 10.0
    assert hist["summary"]["mean"] is not None


def test_compute_histogram_constant_column():
    series = pd.Series([5.0, 5.0, 5.0, 5.0])
    hist = _compute_histogram(series)
    assert len(hist["bins"]) == 1
    assert hist["bins"][0]["count"] == 4
    assert hist["summary"]["std"] == 0.0


def test_compute_boxplot_stats():
    series = pd.Series([10, 12, 14, 15, 16, 18, 20, 100], dtype=float)
    box = _compute_boxplot_stats(series)

    assert box["median"] is not None
    assert box["q1"] is not None
    assert box["q3"] is not None
    assert box["outlier_count"] >= 1
    assert 100.0 in box["outliers"]


# ==========================================
# 2. Integration / API Tests
# ==========================================

def test_eda_unauthenticated_rejected(client):
    fake_id = uuid.uuid4()
    resp = client.post(f"/api/v1/datasets/{fake_id}/eda", json={"analysis_type": "summary"})
    assert resp.status_code == 401

    resp = client.get(f"/api/v1/datasets/{fake_id}/eda")
    assert resp.status_code == 401

    resp = client.post(f"/api/v1/datasets/{fake_id}/eda/correlation")
    assert resp.status_code == 401


def test_eda_cross_tenant_returns_404(client):
    user_a = register_user(client, "User A", "tenant_a_eda@example.com")
    ds_id = _upload_test_dataset(client, user_a)

    user_b = register_user(client, "User B", "tenant_b_eda@example.com")
    headers_b = {"X-CSRF-Token": user_b["csrf_token"]}

    resp = client.post(
        f"/api/v1/datasets/{ds_id}/eda",
        headers=headers_b,
        json={"analysis_type": "summary"},
    )
    assert resp.status_code == 404

    resp = client.get(f"/api/v1/datasets/{ds_id}/eda", headers=headers_b)
    assert resp.status_code == 404


def test_eda_correlation_endpoint(client):
    user = register_user(client, "Data Scientist", "ds_user@example.com")
    # Dataset with 2 numeric columns: age and income
    csv_data = b"age,income,score\n20,30000,50\n25,40000,60\n30,50000,70\n35,60000,80\n40,70000,90\n"
    ds_id = _upload_test_dataset(client, user, csv_data)
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # Pearson correlation
    resp = client.post(
        f"/api/v1/datasets/{ds_id}/eda/correlation",
        headers=headers,
        json={"method": "pearson"},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["analysis_type"] == "correlation"
    assert len(data["charts"]) == 1
    chart = data["charts"][0]
    assert chart["chart_type"] == "heatmap"
    assert "age" in chart["columns"]
    assert "income" in chart["columns"]
    assert "score" in chart["columns"]
    # Perfect linear correlation between age and income in this sample data
    matrix = chart["data"]["matrix"]
    assert len(matrix) == 3


def test_eda_distribution_endpoint(client):
    user = register_user(client, "Analyst EDA", "analyst_eda@example.com")
    ds_id = _upload_test_dataset(client, user)
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # Numeric distribution (histogram + boxplot)
    resp = client.post(
        f"/api/v1/datasets/{ds_id}/eda/distribution",
        headers=headers,
        json={"column": "age", "bins": 5},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["analysis_type"] == "distribution"
    assert len(data["charts"]) == 2
    types = [c["chart_type"] for c in data["charts"]]
    assert "histogram" in types
    assert "boxplot" in types

    # Categorical distribution (bar)
    resp_cat = client.post(
        f"/api/v1/datasets/{ds_id}/eda/distribution",
        headers=headers,
        json={"column": "category"},
    )
    assert resp_cat.status_code == 200
    data_cat = resp_cat.json()
    assert len(data_cat["charts"]) == 1
    assert data_cat["charts"][0]["chart_type"] == "bar"


def test_eda_relationship_endpoint(client):
    user = register_user(client, "Researcher", "researcher@example.com")
    ds_id = _upload_test_dataset(client, user)
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # Numeric vs Numeric (scatter)
    resp = client.post(
        f"/api/v1/datasets/{ds_id}/eda/relationship",
        headers=headers,
        json={"column_x": "age", "column_y": "income"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["charts"]) == 1
    assert data["charts"][0]["chart_type"] == "scatter"
    assert "points" in data["charts"][0]["data"]

    # Categorical vs Numeric (grouped boxplot)
    resp_cat_num = client.post(
        f"/api/v1/datasets/{ds_id}/eda/relationship",
        headers=headers,
        json={"column_x": "category", "column_y": "income"},
    )
    assert resp_cat_num.status_code == 200
    assert resp_cat_num.json()["charts"][0]["chart_type"] == "boxplot"


def test_eda_summary_and_get(client):
    user = register_user(client, "Lead Analyst", "lead_analyst@example.com")
    ds_id = _upload_test_dataset(client, user)
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # Run summary EDA
    resp = client.post(
        f"/api/v1/datasets/{ds_id}/eda",
        headers=headers,
        json={"analysis_type": "summary"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["analysis_type"] == "summary"
    assert len(data["charts"]) > 0

    # GET latest EDA
    resp_get = client.get(f"/api/v1/datasets/{ds_id}/eda", headers=headers)
    assert resp_get.status_code == 200
    assert resp_get.json()["analysis_type"] == "summary"
