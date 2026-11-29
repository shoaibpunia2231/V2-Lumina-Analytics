"""
Phase 8 Integration Tests: Anomaly Detection & Time-Series Forecasting API Endpoints & RBAC

Verifies:
1. Authentication rejection (401)
2. Tenant isolation & ID probing protection (404)
3. RBAC capability boundaries (VIEWER cannot execute runs, OWNER/ADMIN/MEMBER can)
4. Schema inspection & configuration validation
5. Synchronous anomaly detection execution, pagination, summaries, and visualization
6. Synchronous forecasting execution, metrics, predictions, intervals, and visualization
"""
import uuid
import pytest

from app.db.models.membership import Membership, MembershipRole
from tests.test_datasets import register_user
from tests.test_profiling import _upload_test_dataset


# ==========================================
# 1. Anomaly Detection API Tests
# ==========================================

def test_anomaly_unauthenticated_rejected(client):
    fake_id = uuid.uuid4()
    endpoints_post = [
        f"/api/v1/datasets/{fake_id}/anomaly-detection/validate",
        f"/api/v1/datasets/{fake_id}/anomaly-detection/run",
    ]
    for ep in endpoints_post:
        resp = client.post(ep, json={})
        assert resp.status_code == 401, f"Expected 401 for {ep}, got {resp.status_code}"

    endpoints_get = [
        f"/api/v1/datasets/{fake_id}/anomaly-detection/schema",
        f"/api/v1/anomaly-detection/runs",
        f"/api/v1/anomaly-detection/runs/{fake_id}",
        f"/api/v1/anomaly-detection/runs/{fake_id}/results",
        f"/api/v1/anomaly-detection/runs/{fake_id}/summary",
        f"/api/v1/anomaly-detection/runs/{fake_id}/visualization-data",
    ]
    for ep in endpoints_get:
        resp = client.get(ep)
        assert resp.status_code == 401, f"Expected 401 for {ep}, got {resp.status_code}"


def test_anomaly_cross_tenant_returns_404(client):
    user_a = register_user(client, "Tenant A User", "tenant_a_ano@example.com")
    csv_data = b"val_x,val_y\n10,20\n12,22\n11,21\n10,19\n100,500\n" * 10
    ds_id = _upload_test_dataset(client, user_a, csv_data)

    user_b = register_user(client, "Tenant B User", "tenant_b_ano@example.com")
    headers_b = {"X-CSRF-Token": user_b["csrf_token"]}

    # User B cannot see schema or run anomaly detection on User A's dataset
    resp = client.get(f"/api/v1/datasets/{ds_id}/anomaly-detection/schema", headers=headers_b)
    assert resp.status_code == 404

    resp = client.post(
        f"/api/v1/datasets/{ds_id}/anomaly-detection/run",
        headers=headers_b,
        json={"algorithm": "z_score", "run_async": False},
    )
    assert resp.status_code == 404


def test_anomaly_rbac_viewer_cannot_run(client, db_session):
    owner = register_user(client, "Owner User", "owner_ano@example.com")
    csv_data = b"val_x,val_y\n10,20\n12,22\n11,21\n10,19\n100,500\n" * 10
    ds_id = _upload_test_dataset(client, owner, csv_data)

    # Register second user and assign as VIEWER in owner's workspace
    viewer = register_user(client, "Viewer User", "viewer_ano@example.com")
    membership = db_session.query(Membership).filter(
        Membership.user_id == uuid.UUID(viewer["user_id"]),
        Membership.workspace_id == uuid.UUID(viewer["workspace_id"]),
    ).first()

    membership.workspace_id = uuid.UUID(owner["workspace_id"])
    membership.role = MembershipRole.VIEWER
    db_session.commit()

    headers_v = {"X-CSRF-Token": viewer["csrf_token"]}

    # Viewer CAN view schema
    resp_view = client.get(f"/api/v1/datasets/{ds_id}/anomaly-detection/schema", headers=headers_v)
    assert resp_view.status_code == 200

    # Viewer CANNOT execute detection run (403 Forbidden)
    resp_run = client.post(
        f"/api/v1/datasets/{ds_id}/anomaly-detection/run",
        headers=headers_v,
        json={"algorithm": "z_score", "run_async": False},
    )
    assert resp_run.status_code == 403


def test_anomaly_end_to_end_flow(client):
    user = register_user(client, "Anomaly Pro", "ano_pro@example.com")
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # 50 normal rows and 2 extreme outliers
    rows = ["val_a,val_b"]
    for i in range(50):
        rows.append(f"{50 + (i % 5)},{100 + (i % 7)}")
    rows.append("500,100")   # Extreme outlier in val_a
    rows.append("50,2000")  # Extreme outlier in val_b
    csv_data = "\n".join(rows).encode("utf-8")

    ds_id = _upload_test_dataset(client, user, csv_data)

    # 1. Inspect Schema
    schema_resp = client.get(f"/api/v1/datasets/{ds_id}/anomaly-detection/schema", headers=headers)
    assert schema_resp.status_code == 200
    schema = schema_resp.json()
    assert "val_a" in schema["recommended_features"]
    assert "val_b" in schema["recommended_features"]

    # 2. Validate Request
    val_resp = client.post(
        f"/api/v1/datasets/{ds_id}/anomaly-detection/validate",
        headers=headers,
        json={
            "algorithm": "z_score",
            "selected_features": ["val_a", "val_b"],
            "configuration": {"threshold": 3.0},
        },
    )
    assert val_resp.status_code == 200
    assert val_resp.json()["is_valid"] is True

    # 3. Execute Run (Synchronous)
    run_resp = client.post(
        f"/api/v1/datasets/{ds_id}/anomaly-detection/run",
        headers=headers,
        json={
            "algorithm": "z_score",
            "selected_features": ["val_a", "val_b"],
            "configuration": {"threshold": 3.0},
            "run_async": False,
        },
    )
    assert run_resp.status_code == 201
    run_data = run_resp.json()
    run_id = run_data["id"]
    assert run_data["status"] == "completed"
    assert run_data["progress"] == 1.0
    assert run_data["anomaly_count"] >= 2

    # 4. Get Run by ID
    get_run = client.get(f"/api/v1/anomaly-detection/runs/{run_id}", headers=headers)
    assert get_run.status_code == 200

    # 5. Get Results (Paginated)
    results_resp = client.get(f"/api/v1/anomaly-detection/runs/{run_id}/results?page=1&page_size=10", headers=headers)
    assert results_resp.status_code == 200
    res_page = results_resp.json()
    assert res_page["total_records"] >= 2
    assert len(res_page["results"]) > 0

    # 6. Get Visualization Data
    vis_resp = client.get(f"/api/v1/anomaly-detection/runs/{run_id}/visualization-data", headers=headers)
    assert vis_resp.status_code == 200
    vis_data = vis_resp.json()
    assert vis_data["anomaly_count"] >= 2
    assert len(vis_data["score_histogram"]) == 10
    assert len(vis_data["feature_summaries"]) == 2


# ==========================================
# 2. Time-Series Forecasting API Tests
# ==========================================

def test_forecasting_unauthenticated_rejected(client):
    fake_id = uuid.uuid4()
    endpoints_post = [
        f"/api/v1/datasets/{fake_id}/forecasting/validate",
        f"/api/v1/datasets/{fake_id}/forecasting/run",
    ]
    for ep in endpoints_post:
        resp = client.post(ep, json={})
        assert resp.status_code == 401

    endpoints_get = [
        f"/api/v1/datasets/{fake_id}/forecasting/schema",
        f"/api/v1/forecasting/runs",
        f"/api/v1/forecasting/runs/{fake_id}",
        f"/api/v1/forecasting/runs/{fake_id}/results",
        f"/api/v1/forecasting/runs/{fake_id}/metrics",
        f"/api/v1/forecasting/runs/{fake_id}/visualization-data",
    ]
    for ep in endpoints_get:
        resp = client.get(ep)
        assert resp.status_code == 401


def test_forecasting_cross_tenant_returns_404(client):
    user_a = register_user(client, "User A Forecast", "user_a_fc@example.com")
    csv_data = b"date,sales\n2026-01-01,100\n2026-01-02,120\n2026-01-03,110\n" * 15
    ds_id = _upload_test_dataset(client, user_a, csv_data)

    user_b = register_user(client, "User B Forecast", "user_b_fc@example.com")
    headers_b = {"X-CSRF-Token": user_b["csrf_token"]}

    resp = client.get(f"/api/v1/datasets/{ds_id}/forecasting/schema", headers=headers_b)
    assert resp.status_code == 404

    resp = client.post(
        f"/api/v1/datasets/{ds_id}/forecasting/run",
        headers=headers_b,
        json={
            "timestamp_column": "date",
            "target_column": "sales",
            "algorithm": "naive",
        },
    )
    assert resp.status_code == 404


def test_forecasting_rbac_viewer_cannot_run(client, db_session):
    owner = register_user(client, "Owner Forecast", "owner_fc@example.com")
    csv_data = b"date,sales\n2026-01-01,100\n2026-01-02,120\n2026-01-03,110\n" * 15
    ds_id = _upload_test_dataset(client, owner, csv_data)

    viewer = register_user(client, "Viewer Forecast", "viewer_fc@example.com")
    membership = db_session.query(Membership).filter(
        Membership.user_id == uuid.UUID(viewer["user_id"]),
        Membership.workspace_id == uuid.UUID(viewer["workspace_id"]),
    ).first()

    membership.workspace_id = uuid.UUID(owner["workspace_id"])
    membership.role = MembershipRole.VIEWER
    db_session.commit()

    headers_v = {"X-CSRF-Token": viewer["csrf_token"]}

    # Viewer CAN view schema
    resp_view = client.get(f"/api/v1/datasets/{ds_id}/forecasting/schema", headers=headers_v)
    assert resp_view.status_code == 200

    # Viewer CANNOT execute forecast run (403 Forbidden)
    resp_run = client.post(
        f"/api/v1/datasets/{ds_id}/forecasting/run",
        headers=headers_v,
        json={
            "timestamp_column": "date",
            "target_column": "sales",
            "algorithm": "naive",
            "run_async": False,
        },
    )
    assert resp_run.status_code == 403


def test_forecasting_end_to_end_flow(client):
    user = register_user(client, "Forecaster Lead", "fc_lead@example.com")
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # 45 daily records
    import pandas as pd
    dates = pd.date_range("2026-01-01", periods=45, freq="D")
    rows = ["timestamp,revenue"]
    for i, d in enumerate(dates):
        rev = 1000 + i * 15 + (i % 7) * 20
        rows.append(f"{d.strftime('%Y-%m-%d')},{rev}")
    csv_data = "\n".join(rows).encode("utf-8")

    ds_id = _upload_test_dataset(client, user, csv_data)

    # 1. Inspect Schema
    schema_resp = client.get(f"/api/v1/datasets/{ds_id}/forecasting/schema", headers=headers)
    assert schema_resp.status_code == 200
    schema = schema_resp.json()
    assert "timestamp" in schema["recommended_timestamps"]
    assert "revenue" in schema["recommended_targets"]
    assert schema["inferred_frequency"] == "D"

    # 2. Validate Request
    val_resp = client.post(
        f"/api/v1/datasets/{ds_id}/forecasting/validate",
        headers=headers,
        json={
            "timestamp_column": "timestamp",
            "target_column": "revenue",
            "algorithm": "naive",
            "frequency": "D",
            "forecast_horizon": 7,
        },
    )
    assert val_resp.status_code == 200
    assert val_resp.json()["is_valid"] is True

    # 3. Execute Run (Synchronous)
    run_resp = client.post(
        f"/api/v1/datasets/{ds_id}/forecasting/run",
        headers=headers,
        json={
            "timestamp_column": "timestamp",
            "target_column": "revenue",
            "algorithm": "naive",
            "frequency": "D",
            "forecast_horizon": 7,
            "run_async": False,
        },
    )
    assert run_resp.status_code == 201
    run_data = run_resp.json()
    run_id = run_data["id"]
    assert run_data["status"] == "completed"
    assert run_data["progress"] == 1.0

    # 4. Get Metrics
    metrics_resp = client.get(f"/api/v1/forecasting/runs/{run_id}/metrics", headers=headers)
    assert metrics_resp.status_code == 200
    metrics_data = metrics_resp.json()
    assert "validation" in metrics_data["evaluation_metrics"]
    assert "test" in metrics_data["evaluation_metrics"]

    # 5. Get Results (Paginated)
    results_resp = client.get(f"/api/v1/forecasting/runs/{run_id}/results?point_type=forecast&page=1&page_size=20", headers=headers)
    assert results_resp.status_code == 200
    res_page = results_resp.json()
    assert res_page["total_points"] >= 7
    # Check that forecast points contain prediction intervals
    forecast_points = [p for p in res_page["results"] if p["point_type"] == "forecast"]
    assert len(forecast_points) > 0
    assert forecast_points[0]["lower_bound"] is not None
    assert forecast_points[0]["upper_bound"] is not None

    # 6. Get Visualization Data
    vis_resp = client.get(f"/api/v1/forecasting/runs/{run_id}/visualization-data", headers=headers)
    assert vis_resp.status_code == 200
    vis_data = vis_resp.json()
    assert len(vis_data["historical_series"]) > 0
    assert len(vis_data["forecast_series"]) == 7
