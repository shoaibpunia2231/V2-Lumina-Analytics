"""
Phase 4 Tests: Data Profiling Service and Endpoints
"""
import io
import uuid
import pandas as pd
import pytest

from app.core.config import settings
from app.db.models.dataset import Dataset, DatasetStatus
from app.db.models.membership import Membership, MembershipRole
from app.services.profiling_service import (
    _classify_column_type,
    _profile_boolean_column,
    _profile_categorical_column,
    _profile_datetime_column,
    _profile_numeric_column,
    _safe_float,
    _safe_int,
    profile_dataset,
)
from tests.test_datasets import register_user


# ==========================================
# 1. Unit Tests for Column Profilers
# ==========================================

def test_safe_float_and_int_helpers():
    assert _safe_float(None) is None
    assert _safe_float(float("nan")) is None
    assert _safe_float(float("inf")) is None
    assert _safe_float(float("-inf")) is None
    assert _safe_float("invalid") is None
    assert _safe_float(3.14159265) == 3.141593
    assert _safe_float(10) == 10.0

    assert _safe_int(None) is None
    assert _safe_int(float("nan")) is None
    assert _safe_int("invalid") is None
    assert _safe_int(42) == 42
    assert _safe_int(42.9) == 42


def test_classify_column_type():
    num_s = pd.Series([1, 2, 3, 4, 5])
    assert _classify_column_type(num_s) == "numeric"

    float_s = pd.Series([1.5, 2.5, None, 4.0])
    assert _classify_column_type(float_s) == "numeric"

    cat_s = pd.Series(["apple", "banana", "cherry"])
    assert _classify_column_type(cat_s) == "categorical"

    bool_s = pd.Series([True, False, True, False])
    assert _classify_column_type(bool_s) == "boolean"

    dt_s = pd.Series(pd.to_datetime(["2025-01-01", "2025-01-02"]))
    assert _classify_column_type(dt_s) == "datetime"

    null_s = pd.Series([None, None, None])
    assert _classify_column_type(null_s) == "unknown"


def test_profile_numeric_column_statistics():
    series = pd.Series([10.0, 20.0, 30.0, 40.0, 50.0, 0.0, 1000.0])
    stats = _profile_numeric_column(series)

    assert stats["min_value"] == 0.0
    assert stats["max_value"] == 1000.0
    assert stats["zero_count"] == 1
    assert stats["zero_percentage"] == _safe_float(1 / 7 * 100)
    assert stats["mean"] is not None
    assert stats["median"] == 30.0
    assert stats["iqr"] is not None
    assert stats["percentiles"]["p50"] == 30.0
    # 1000.0 is an outlier
    assert stats["outlier_count"] >= 1


def test_profile_numeric_all_null():
    series = pd.Series([None, None, None], dtype=float)
    stats = _profile_numeric_column(series)
    assert stats.get("mean") is None
    assert stats.get("median") is None
    assert stats.get("outlier_count") is None or stats.get("outlier_count") == 0


def test_profile_categorical_column():
    series = pd.Series(["alpha", "beta", "alpha", "", "   ", None, "gamma"])
    stats = _profile_categorical_column(series)

    assert stats["empty_string_count"] == 1
    assert stats["whitespace_only_count"] == 2
    assert stats["min_length"] == 0
    assert stats["max_length"] == 5
    assert len(stats["top_values"]) > 0
    assert stats["top_values"][0]["value"] == "alpha"
    assert stats["top_values"][0]["count"] == 2


def test_profile_datetime_column():
    series = pd.Series(pd.to_datetime(["2025-01-01", "2025-06-01", "2025-12-31"]))
    stats = _profile_datetime_column(series)

    assert "2025-01-01" in stats["min_datetime"]
    assert "2025-12-31" in stats["max_datetime"]
    assert stats["datetime_range"] is not None


def test_profile_boolean_column():
    series = pd.Series([True, True, False, None])
    stats = _profile_boolean_column(series)

    assert stats["true_count"] == 2
    assert stats["false_count"] == 1


# ==========================================
# 2. Integration / API Tests
# ==========================================

def _upload_test_dataset(client, user_info, csv_content=b"age,income,category\n25,50000,A\n30,60000,B\n35,75000,A\n40,80000,C\n45,95000,B\n"):
    headers = {"X-CSRF-Token": user_info["csrf_token"]}
    resp = client.post(
        "/api/v1/datasets",
        headers=headers,
        data={"workspace_id": user_info["workspace_id"]},
        files={"file": ("profile_test.csv", csv_content, "text/csv")},
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def test_profiling_unauthenticated_rejected(client):
    fake_id = uuid.uuid4()
    resp = client.post(f"/api/v1/datasets/{fake_id}/profile")
    assert resp.status_code == 401

    resp = client.get(f"/api/v1/datasets/{fake_id}/profile")
    assert resp.status_code == 401


def test_profiling_cross_tenant_returns_404(client):
    user_a = register_user(client, "User A", "tenant_a_prof@example.com")
    ds_id = _upload_test_dataset(client, user_a)

    user_b = register_user(client, "User B", "tenant_b_prof@example.com")
    headers_b = {"X-CSRF-Token": user_b["csrf_token"]}

    resp = client.post(f"/api/v1/datasets/{ds_id}/profile", headers=headers_b)
    assert resp.status_code == 404

    resp = client.get(f"/api/v1/datasets/{ds_id}/profile", headers=headers_b)
    assert resp.status_code == 404


def test_profiling_viewer_role_cannot_run(client, db_session):
    owner = register_user(client, "Owner User", "owner_prof@example.com")
    ds_id = _upload_test_dataset(client, owner)

    viewer = register_user(client, "Viewer User", "viewer_prof@example.com")
    # Add viewer to owner workspace
    m = Membership(
        workspace_id=uuid.UUID(owner["workspace_id"]),
        user_id=uuid.UUID(viewer["user_id"]),
        role=MembershipRole.VIEWER,
    )
    db_session.add(m)
    db_session.commit()

    headers_v = {"X-CSRF-Token": viewer["csrf_token"]}
    # Viewer has ANALYTICS_VIEW, not ANALYTICS_RUN
    resp = client.post(f"/api/v1/datasets/{ds_id}/profile", headers=headers_v)
    assert resp.status_code == 403


def test_run_and_get_dataset_profiling(client):
    user = register_user(client, "Analyst User", "analyst_prof@example.com")
    ds_id = _upload_test_dataset(client, user)
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # GET before profiling -> 404
    resp = client.get(f"/api/v1/datasets/{ds_id}/profile", headers=headers)
    assert resp.status_code == 404

    # POST run profiling
    resp = client.post(
        f"/api/v1/datasets/{ds_id}/profile",
        headers=headers,
        json={"force_refresh": False},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["row_count"] == 5
    assert data["column_count"] == 3
    assert data["total_missing_cells"] == 0
    assert len(data["columns"]) == 3

    col_names = [c["name"] for c in data["columns"]]
    assert "age" in col_names
    assert "income" in col_names
    assert "category" in col_names

    # Check numeric stats on age
    age_col = next(c for c in data["columns"] if c["name"] == "age")
    assert age_col["inferred_type"] == "numeric"
    assert age_col["min_value"] == 25.0
    assert age_col["max_value"] == 45.0
    assert age_col["mean"] == 35.0

    # GET profile now succeeds
    resp_get = client.get(f"/api/v1/datasets/{ds_id}/profile", headers=headers)
    assert resp_get.status_code == 200
    data_get = resp_get.json()
    assert data_get["row_count"] == 5
    assert len(data_get["columns"]) == 3
