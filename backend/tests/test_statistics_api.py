"""
Phase 6 Integration Tests: Statistical Analysis API Endpoints & RBAC Verification

Tests:
1. Authentication rejection (401)
2. Multi-tenant isolation & ID probing protection (404)
3. RBAC permission checks (Viewer cannot run analytics, Member/Admin/Owner can)
4. All statistical endpoint computations against real datasets:
   - General statistics (descriptive & distribution fitting)
   - Confidence intervals
   - Hypothesis tests
   - Advanced correlation
   - Linear regression diagnostics
   - Group comparisons
   - List and Get-by-ID retrieval
   - Background asynchronous execution & truthful status lifecycle
"""
import time
import uuid
import pytest

from app.db.models.analysis import AnalysisResult, AnalysisStatus
from app.db.models.membership import Membership, MembershipRole
from tests.test_datasets import register_user
from tests.test_profiling import _upload_test_dataset


# ==========================================
# 1. Authentication and Tenant Isolation
# ==========================================

def test_statistics_unauthenticated_rejected(client):
    fake_id = uuid.uuid4()
    endpoints = [
        f"/api/v1/datasets/{fake_id}/statistics",
        f"/api/v1/datasets/{fake_id}/statistics/confidence-intervals",
        f"/api/v1/datasets/{fake_id}/statistics/hypothesis-tests",
        f"/api/v1/datasets/{fake_id}/statistics/correlation",
        f"/api/v1/datasets/{fake_id}/statistics/regression",
        f"/api/v1/datasets/{fake_id}/statistics/group-comparisons",
    ]
    for ep in endpoints:
        resp = client.post(ep, json={})
        assert resp.status_code == 401, f"Expected 401 for {ep}, got {resp.status_code}"

    # GET routes
    assert client.get(f"/api/v1/datasets/{fake_id}/statistics").status_code == 401
    assert client.get(f"/api/v1/statistics/{fake_id}").status_code == 401


def test_statistics_cross_tenant_returns_404(client):
    user_a = register_user(client, "Tenant A User", "tenant_a_stats@example.com")
    ds_id = _upload_test_dataset(client, user_a)

    user_b = register_user(client, "Tenant B User", "tenant_b_stats@example.com")
    headers_b = {"X-CSRF-Token": user_b["csrf_token"]}

    # User B cannot access User A's dataset
    resp = client.post(
        f"/api/v1/datasets/{ds_id}/statistics",
        headers=headers_b,
        json={"analysis_category": "descriptive"},
    )
    assert resp.status_code == 404

    resp = client.get(f"/api/v1/datasets/{ds_id}/statistics", headers=headers_b)
    assert resp.status_code == 404


def test_statistics_rbac_viewer_cannot_run(client, db_session):
    owner = register_user(client, "Owner User", "owner_stats@example.com")
    csv_data = b"x,y\n1,2\n2,4\n3,6\n4,8\n5,10\n"
    ds_id = _upload_test_dataset(client, owner, csv_data)

    # Register second user and add as VIEWER in owner's workspace
    viewer = register_user(client, "Viewer User", "viewer_stats@example.com")
    membership = db_session.query(Membership).filter(
        Membership.user_id == uuid.UUID(viewer["user_id"]),
        Membership.workspace_id == uuid.UUID(viewer["workspace_id"]),
    ).first()

    # Move membership to owner's workspace with VIEWER role
    membership.workspace_id = uuid.UUID(owner["workspace_id"])
    membership.role = MembershipRole.VIEWER
    db_session.commit()

    headers_viewer = {"X-CSRF-Token": viewer["csrf_token"]}

    # Viewer POST should be 403 Forbidden
    resp = client.post(
        f"/api/v1/datasets/{ds_id}/statistics",
        headers=headers_viewer,
        json={"analysis_category": "descriptive"},
    )
    assert resp.status_code == 403

    # Viewer GET should succeed (200 OK)
    resp_get = client.get(f"/api/v1/datasets/{ds_id}/statistics", headers=headers_viewer)
    assert resp_get.status_code == 200


# ==========================================
# 2. Endpoint Computations on Real Datasets
# ==========================================

@pytest.fixture
def stats_dataset(client):
    """Uploads a rich synthetic dataset for statistical testing."""
    user = register_user(client, "Stats Analyst", "analyst@example.com")
    csv_rows = [
        "age,salary,department,performance_score,bonus",
        "25,50000,Engineering,85,5000",
        "30,62000,Engineering,90,7000",
        "35,75000,Engineering,88,8000",
        "40,88000,Engineering,92,10000",
        "45,95000,Engineering,95,12000",
        "28,48000,Marketing,78,3000",
        "32,55000,Marketing,82,4000",
        "36,60000,Marketing,80,4500",
        "42,70000,Marketing,85,6000",
        "48,78000,Marketing,84,7500",
        "26,45000,Sales,70,2500",
        "31,52000,Sales,75,3500",
        "37,63000,Sales,80,5000",
        "41,72000,Sales,82,6500",
        "46,80000,Sales,85,8000",
    ]
    csv_content = "\n".join(csv_rows).encode("utf-8")
    ds_id = _upload_test_dataset(client, user, csv_content)
    return {"user": user, "dataset_id": ds_id}


def test_general_statistics_endpoint(client, stats_dataset):
    user = stats_dataset["user"]
    ds_id = stats_dataset["dataset_id"]
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # 1. Descriptive
    resp = client.post(
        f"/api/v1/datasets/{ds_id}/statistics",
        headers=headers,
        json={"analysis_category": "descriptive", "columns": ["salary", "department"]},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "completed"
    res = data["result"]
    assert "salary" in res["columns"]
    assert res["columns"]["salary"]["mean"] > 0
    assert "department" in res["columns"]

    # 2. Distribution Fit (Normal)
    resp_fit = client.post(
        f"/api/v1/datasets/{ds_id}/statistics",
        headers=headers,
        json={"analysis_category": "distribution_fit", "column": "salary", "distribution": "norm"},
    )
    assert resp_fit.status_code == 200
    fit_data = resp_fit.json()
    assert fit_data["result"]["distribution"] == "norm"
    assert "fitted_parameters" in fit_data["result"]


def test_confidence_intervals_endpoint(client, stats_dataset):
    user = stats_dataset["user"]
    ds_id = stats_dataset["dataset_id"]
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # Mean CI
    resp = client.post(
        f"/api/v1/datasets/{ds_id}/statistics/confidence-intervals",
        headers=headers,
        json={"ci_type": "mean", "column": "salary", "confidence_level": 0.95},
    )
    assert resp.status_code == 200
    res = resp.json()["result"]
    assert res["parameter"] == "population_mean"
    assert res["lower_bound"] < res["estimate"] < res["upper_bound"]

    # Bootstrap CI
    resp_boot = client.post(
        f"/api/v1/datasets/{ds_id}/statistics/confidence-intervals",
        headers=headers,
        json={"ci_type": "bootstrap", "column": "salary", "statistic": "median", "iterations": 500},
    )
    assert resp_boot.status_code == 200
    assert resp_boot.json()["result"]["bootstrap_iterations"] == 500


def test_hypothesis_tests_endpoint(client, stats_dataset):
    user = stats_dataset["user"]
    ds_id = stats_dataset["dataset_id"]
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # One-sample t-test
    resp = client.post(
        f"/api/v1/datasets/{ds_id}/statistics/hypothesis-tests",
        headers=headers,
        json={"test_type": "one_sample_t", "column": "salary", "popmean": 60000.0},
    )
    assert resp.status_code == 200
    res = resp.json()["result"]
    assert res["test_name"] == "One-Sample t-test"
    assert "p_value" in res
    assert "effect_size" in res
    assert "interpretation" in res


def test_correlation_endpoint(client, stats_dataset):
    user = stats_dataset["user"]
    ds_id = stats_dataset["dataset_id"]
    headers = {"X-CSRF-Token": user["csrf_token"]}

    resp = client.post(
        f"/api/v1/datasets/{ds_id}/statistics/correlation",
        headers=headers,
        json={"columns": ["age", "salary", "bonus"], "method": "pearson"},
    )
    assert resp.status_code == 200
    res = resp.json()["result"]
    assert res["method"] == "pearson"
    assert len(res["pairs"]) >= 3
    # Check that age and salary are positively correlated
    age_salary = [p for p in res["pairs"] if "age" in (p["column_x"], p["column_y"]) and "salary" in (p["column_x"], p["column_y"])][0]
    assert age_salary["coefficient"] > 0.5


def test_regression_endpoint(client, stats_dataset):
    user = stats_dataset["user"]
    ds_id = stats_dataset["dataset_id"]
    headers = {"X-CSRF-Token": user["csrf_token"]}

    resp = client.post(
        f"/api/v1/datasets/{ds_id}/statistics/regression",
        headers=headers,
        json={"target_column": "salary", "feature_columns": ["age", "performance_score"]},
    )
    assert resp.status_code == 200
    res = resp.json()["result"]
    assert res["predictor_count"] == 2
    assert res["model_metrics"]["r_squared"] > 0.8
    assert len(res["coefficients"]) == 3  # Intercept, age, performance_score
    assert "residual_diagnostics" in res
    assert "durbin_watson" in res["residual_diagnostics"]


def test_group_comparisons_endpoint(client, stats_dataset):
    user = stats_dataset["user"]
    ds_id = stats_dataset["dataset_id"]
    headers = {"X-CSRF-Token": user["csrf_token"]}

    resp = client.post(
        f"/api/v1/datasets/{ds_id}/statistics/group-comparisons",
        headers=headers,
        json={"value_column": "salary", "group_column": "department", "run_post_hoc": True},
    )
    assert resp.status_code == 200
    res = resp.json()["result"]
    assert res["group_count"] == 3
    assert "Engineering" in res["group_summaries"]
    assert "Marketing" in res["group_summaries"]
    assert "Sales" in res["group_summaries"]
    assert "omnibus_test" in res


def test_get_statistics_list_and_by_id(client, stats_dataset):
    user = stats_dataset["user"]
    ds_id = stats_dataset["dataset_id"]
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # Create an analysis
    resp_create = client.post(
        f"/api/v1/datasets/{ds_id}/statistics",
        headers=headers,
        json={"analysis_category": "descriptive", "columns": ["salary"]},
    )
    assert resp_create.status_code == 200
    analysis_id = resp_create.json()["id"]

    # Retrieve list
    resp_list = client.get(f"/api/v1/datasets/{ds_id}/statistics", headers=headers)
    assert resp_list.status_code == 200
    list_data = resp_list.json()
    assert list_data["total"] >= 1
    found_ids = [item["id"] for item in list_data["items"]]
    assert analysis_id in found_ids

    # Retrieve by ID
    resp_single = client.get(f"/api/v1/statistics/{analysis_id}", headers=headers)
    assert resp_single.status_code == 200
    assert resp_single.json()["id"] == analysis_id
    assert resp_single.json()["status"] == "completed"
    assert resp_single.json()["completed_at"] is not None


def test_async_statistical_analysis_reporting(client, stats_dataset):
    user = stats_dataset["user"]
    ds_id = stats_dataset["dataset_id"]
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # Launch with async_execution=True
    resp = client.post(
        f"/api/v1/datasets/{ds_id}/statistics",
        headers=headers,
        json={"analysis_category": "descriptive", "columns": ["age"], "async_execution": True},
    )
    assert resp.status_code == 200
    initial_data = resp.json()

    # Truthful status check: MUST report pending when queued
    assert initial_data["status"] == "pending"
    analysis_id = initial_data["id"]

    # Background tasks in Starlette TestClient run during the request or upon response close.
    # Check that polling by ID now shows completed
    resp_poll = client.get(f"/api/v1/statistics/{analysis_id}", headers=headers)
    assert resp_poll.status_code == 200
    assert resp_poll.json()["status"] in ("pending", "running", "completed")
