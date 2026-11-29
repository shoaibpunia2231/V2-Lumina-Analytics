"""
Phase 4 Tests: Data Quality Assessment Service and Endpoints
"""
import uuid
import pandas as pd
import pytest

from app.core.config import settings
from app.db.models.membership import Membership, MembershipRole
from app.services.quality_service import (
    _check_completeness,
    _check_consistency,
    _check_outliers_and_distribution,
    _check_uniqueness,
    _check_validity,
    assess_data_quality,
)
from tests.test_datasets import register_user
from tests.test_profiling import _upload_test_dataset


# ==========================================
# 1. Unit Tests for Quality Check Functions
# ==========================================

def test_check_completeness():
    df = pd.DataFrame({
        "col_a": [1, 2, None, 4],
        "col_b": ["x", "", "   ", "z"],
        "col_c": [None, None, None, None],
    })
    checks = _check_completeness(df)
    assert len(checks) > 0

    check_ids = [c["check_id"] for c in checks]
    assert "completeness_overall_missing" in check_ids
    assert "completeness_all_null_columns" in check_ids
    assert "completeness_empty_strings_col_b" in check_ids

    all_null_check = next(c for c in checks if c["check_id"] == "completeness_all_null_columns")
    assert all_null_check["status"] == "fail"


def test_check_uniqueness():
    df = pd.DataFrame({
        "id": [1, 2, 2, 3],
        "name": ["Alice", "Bob", "Bob", "Charlie"],
    })
    checks = _check_uniqueness(df)
    check_ids = [c["check_id"] for c in checks]

    assert "uniqueness_duplicate_rows" in check_ids
    dup_check = next(c for c in checks if c["check_id"] == "uniqueness_duplicate_rows")
    assert dup_check["status"] in ("fail", "warning")
    assert dup_check["metric_value"] == 1


def test_check_consistency():
    df = pd.DataFrame({
        "mixed_col": ["Alpha", "alpha", "BETA", "beta "],
    })
    checks = _check_consistency(df)
    assert len(checks) > 0


def test_check_outliers():
    # Constant column
    df = pd.DataFrame({
        "constant_col": [42, 42, 42, 42, 42, 42],
        "outlier_col": [1, 2, 2, 3, 2, 1000],  # 1000 is an outlier
    })
    checks = _check_outliers_and_distribution(df)
    check_ids = [c["check_id"] for c in checks]

    assert "distribution_constant_constant_col" in check_ids
    const_check = next(c for c in checks if c["check_id"] == "distribution_constant_constant_col")
    assert const_check["status"] == "warning"


# ==========================================
# 2. Integration / API Tests
# ==========================================

def test_quality_unauthenticated_rejected(client):
    fake_id = uuid.uuid4()
    resp = client.post(f"/api/v1/datasets/{fake_id}/quality/checks")
    assert resp.status_code == 401

    resp = client.get(f"/api/v1/datasets/{fake_id}/quality")
    assert resp.status_code == 401


def test_quality_cross_tenant_returns_404(client):
    user_a = register_user(client, "User A", "tenant_a_qual@example.com")
    ds_id = _upload_test_dataset(client, user_a)

    user_b = register_user(client, "User B", "tenant_b_qual@example.com")
    headers_b = {"X-CSRF-Token": user_b["csrf_token"]}

    resp = client.post(f"/api/v1/datasets/{ds_id}/quality/checks", headers=headers_b)
    assert resp.status_code == 404

    resp = client.get(f"/api/v1/datasets/{ds_id}/quality", headers=headers_b)
    assert resp.status_code == 404


def test_run_and_get_quality_checks(client):
    user = register_user(client, "QA Engineer", "qa_user@example.com")
    ds_id = _upload_test_dataset(client, user)
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # GET before checks -> 404
    resp = client.get(f"/api/v1/datasets/{ds_id}/quality", headers=headers)
    assert resp.status_code == 404

    # POST run checks
    resp = client.post(
        f"/api/v1/datasets/{ds_id}/quality/checks",
        headers=headers,
        json={"categories": ["completeness", "uniqueness"]},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["total_checks"] > 0
    assert data["passed"] >= 0
    assert "checks" in data
    assert len(data["checks"]) == data["total_checks"]

    # Verify check categories
    categories = {c["category"] for c in data["checks"]}
    assert categories.issubset({"completeness", "uniqueness"})

    # GET latest quality summary
    resp_get = client.get(f"/api/v1/datasets/{ds_id}/quality", headers=headers)
    assert resp_get.status_code == 200
    assert resp_get.json()["total_checks"] == data["total_checks"]

    # GET list individual checks
    resp_list = client.get(f"/api/v1/datasets/{ds_id}/quality/checks", headers=headers)
    assert resp_list.status_code == 200
    checks_list = resp_list.json()
    assert len(checks_list) == data["total_checks"]

    # Filter by category
    resp_filter = client.get(
        f"/api/v1/datasets/{ds_id}/quality/checks?category=completeness",
        headers=headers,
    )
    assert resp_filter.status_code == 200
    for c in resp_filter.json():
        assert c["category"] == "completeness"
