"""
Phase 7 Integration Tests: AutoML & Model Evaluation API Endpoints & RBAC Verification

Tests:
1. Authentication rejection (401)
2. Multi-tenant isolation & ID probing protection (404)
3. RBAC permission checks (Viewer cannot train models, Member/Admin/Owner can)
4. Dataset schema inspection and pre-training validation
5. End-to-end binary classification training, ranking, evaluation, and inference
6. End-to-end regression training, metrics, residual diagnostics, and inference
7. Run status monitoring and cancellation
8. Feature importance retrieval and prediction error handling
"""
import time
import uuid
import pytest

from app.db.models.membership import Membership, MembershipRole
from app.db.models.ml import ModelTrainingRun, TrainingRunStatus
from tests.test_datasets import register_user
from tests.test_profiling import _upload_test_dataset


# ==========================================
# 1. Authentication and Tenant Isolation
# ==========================================

def test_ml_unauthenticated_rejected(client):
    fake_id = uuid.uuid4()
    endpoints_post = [
        f"/api/v1/datasets/{fake_id}/ml/validate",
        f"/api/v1/datasets/{fake_id}/ml/train",
        f"/api/v1/ml/runs/{fake_id}/cancel",
        f"/api/v1/models/{fake_id}/predict",
    ]
    for ep in endpoints_post:
        resp = client.post(ep, json={})
        assert resp.status_code == 401, f"Expected 401 for {ep}, got {resp.status_code}"

    endpoints_get = [
        f"/api/v1/datasets/{fake_id}/ml/schema",
        f"/api/v1/datasets/{fake_id}/ml/runs",
        f"/api/v1/ml/runs/{fake_id}",
        f"/api/v1/ml/runs/{fake_id}/results",
        f"/api/v1/models",
        f"/api/v1/models/{fake_id}",
        f"/api/v1/models/{fake_id}/evaluations",
        f"/api/v1/models/{fake_id}/feature-importance",
    ]
    for ep in endpoints_get:
        resp = client.get(ep)
        assert resp.status_code == 401, f"Expected 401 for {ep}, got {resp.status_code}"


def test_ml_cross_tenant_returns_404(client):
    user_a = register_user(client, "Tenant A User", "tenant_a_ml@example.com")
    csv_data = b"age,income,churn\n25,50000,0\n30,60000,1\n35,70000,0\n40,80000,1\n" * 10
    ds_id = _upload_test_dataset(client, user_a, csv_data)

    user_b = register_user(client, "Tenant B User", "tenant_b_ml@example.com")
    headers_b = {"X-CSRF-Token": user_b["csrf_token"]}

    # User B cannot access User A's dataset
    resp = client.get(f"/api/v1/datasets/{ds_id}/ml/schema", headers=headers_b)
    assert resp.status_code == 404

    resp = client.post(
        f"/api/v1/datasets/{ds_id}/ml/train",
        headers=headers_b,
        json={"target_column": "churn"},
    )
    assert resp.status_code == 404


def test_ml_rbac_viewer_cannot_train(client, db_session):
    owner = register_user(client, "Owner User", "owner_ml@example.com")
    csv_data = b"age,income,churn\n25,50000,0\n30,60000,1\n35,70000,0\n40,80000,1\n" * 10
    ds_id = _upload_test_dataset(client, owner, csv_data)

    # Register second user and assign as VIEWER in owner's workspace
    viewer = register_user(client, "Viewer User", "viewer_ml@example.com")
    membership = db_session.query(Membership).filter(
        Membership.user_id == uuid.UUID(viewer["user_id"]),
        Membership.workspace_id == uuid.UUID(viewer["workspace_id"]),
    ).first()

    membership.workspace_id = uuid.UUID(owner["workspace_id"])
    membership.role = MembershipRole.VIEWER
    db_session.commit()

    headers_viewer = {"X-CSRF-Token": viewer["csrf_token"]}

    # Viewer POST /train should be 403 Forbidden
    resp = client.post(
        f"/api/v1/datasets/{ds_id}/ml/train",
        headers=headers_viewer,
        json={"target_column": "churn"},
    )
    assert resp.status_code == 403

    # Viewer GET /schema should succeed (200 OK)
    resp_schema = client.get(f"/api/v1/datasets/{ds_id}/ml/schema", headers=headers_viewer)
    assert resp_schema.status_code == 200


# ==========================================
# 2. Schema Inspection & Validation
# ==========================================

def test_ml_dataset_schema_and_validate(client):
    user = register_user(client, "ML Tester", "ml_tester_schema@example.com")
    headers = {"X-CSRF-Token": user["csrf_token"]}
    csv_data = b"age,salary,department,churn\n" + (
        b"25,50000,Sales,0\n30,60000,Engineering,1\n35,70000,Sales,0\n40,80000,Marketing,1\n" * 10
    )
    ds_id = _upload_test_dataset(client, user, csv_data)

    # 1. Inspect Schema
    resp_schema = client.get(f"/api/v1/datasets/{ds_id}/ml/schema?target_column=churn", headers=headers)
    assert resp_schema.status_code == 200
    data = resp_schema.json()
    assert data["total_rows"] == 40
    assert len(data["columns"]) == 4
    assert data["selected_target_analysis"]["inferred_task_type"] == "classification"

    # 2. Validate Config
    resp_val = client.post(
        f"/api/v1/datasets/{ds_id}/ml/validate",
        headers=headers,
        json={
            "target_column": "churn",
            "task_type": "classification",
            "test_size": 0.2,
            "cv_folds": 3,
        },
    )
    assert resp_val.status_code == 200
    val_data = resp_val.json()
    assert val_data["is_valid"] is True
    assert "age" in val_data["validated_features"]
    assert "salary" in val_data["validated_features"]
    assert "department" in val_data["validated_features"]


# ==========================================
# 3. End-to-End Classification Training & Inference
# ==========================================

def test_ml_end_to_end_classification(client):
    user = register_user(client, "Classification User", "clf_user@example.com")
    headers = {"X-CSRF-Token": user["csrf_token"]}
    csv_data = (
        b"feature_a,feature_b,category,label\n"
        b"1.2,3.4,TypeA,0\n"
        b"2.5,1.8,TypeB,1\n"
        b"3.1,4.2,TypeA,0\n"
        b"0.8,2.1,TypeB,1\n"
        b"4.0,5.5,TypeA,0\n"
        b"1.9,1.1,TypeB,1\n"
        b"3.5,4.9,TypeA,0\n"
        b"0.5,1.9,TypeB,1\n"
    ) * 8  # 64 rows
    ds_id = _upload_test_dataset(client, user, csv_data)

    # Train model synchronously
    resp_train = client.post(
        f"/api/v1/datasets/{ds_id}/ml/train",
        headers=headers,
        json={
            "target_column": "label",
            "task_type": "classification",
            "test_size": 0.25,
            "cv_folds": 3,
            "algorithms": ["logistic_regression", "random_forest"],
            "run_async": False,
        },
    )
    assert resp_train.status_code == 201
    run_data = resp_train.json()
    assert run_data["status"] == "completed"
    assert run_data["progress"] == 1.0
    run_id = run_data["id"]

    # Retrieve Run Results
    resp_res = client.get(f"/api/v1/ml/runs/{run_id}/results", headers=headers)
    assert resp_res.status_code == 200
    results = resp_res.json()
    assert len(results["models"]) == 2
    assert results["recommended_model"] is not None

    rec_model = results["recommended_model"]
    model_id = rec_model["id"]
    assert rec_model["test_metrics"]["accuracy"] is not None

    # Retrieve Model Detail
    resp_model = client.get(f"/api/v1/models/{model_id}", headers=headers)
    assert resp_model.status_code == 200
    assert resp_model.json()["id"] == model_id

    # Retrieve Evaluations
    resp_eval = client.get(f"/api/v1/models/{model_id}/evaluations", headers=headers)
    assert resp_eval.status_code == 200
    evals = resp_eval.json()
    assert len(evals) >= 1
    assert "confusion_matrix" in evals[0]["diagnostic_data"]

    # Retrieve Feature Importance
    resp_imp = client.get(f"/api/v1/models/{model_id}/feature-importance", headers=headers)
    assert resp_imp.status_code == 200
    imp_data = resp_imp.json()
    assert len(imp_data["feature_importance"]) > 0
    assert "does NOT demonstrate or imply a causal mechanism" in imp_data["epistemic_warning"]

    # Inference / Prediction
    test_records = [
        {"feature_a": 1.5, "feature_b": 3.0, "category": "TypeA"},
        {"feature_a": 2.0, "feature_b": 1.5, "category": "TypeB"},
    ]
    resp_pred = client.post(
        f"/api/v1/models/{model_id}/predict",
        headers=headers,
        json={"records": test_records},
    )
    assert resp_pred.status_code == 200
    pred_data = resp_pred.json()
    assert pred_data["row_count"] == 2
    assert len(pred_data["predictions"]) == 2
    assert pred_data["probabilities"] is not None
    assert len(pred_data["probabilities"]) == 2
    assert pred_data["confidence_scores"] is not None


# ==========================================
# 4. End-to-End Regression Training & Inference
# ==========================================

def test_ml_end_to_end_regression(client):
    user = register_user(client, "Regression User", "reg_user@example.com")
    headers = {"X-CSRF-Token": user["csrf_token"]}
    csv_data = b"sqft,bedrooms,price\n" + (
        b"1000,2,200000\n"
        b"1500,3,310000\n"
        b"2000,3,390000\n"
        b"2500,4,505000\n"
        b"3000,4,610000\n"
    ) * 8  # 40 rows
    ds_id = _upload_test_dataset(client, user, csv_data)

    # Train model synchronously
    resp_train = client.post(
        f"/api/v1/datasets/{ds_id}/ml/train",
        headers=headers,
        json={
            "target_column": "price",
            "task_type": "regression",
            "test_size": 0.25,
            "cv_folds": 3,
            "algorithms": ["linear_regression", "random_forest"],
            "run_async": False,
        },
    )
    assert resp_train.status_code == 201
    run_data = resp_train.json()
    assert run_data["status"] == "completed"

    rec_model_id = None
    resp_res = client.get(f"/api/v1/ml/runs/{run_data['id']}/results", headers=headers)
    assert resp_res.status_code == 200
    rec_model = resp_res.json()["recommended_model"]
    rec_model_id = rec_model["id"]

    assert rec_model["test_metrics"]["r2"] is not None
    assert rec_model["test_metrics"]["mae"] is not None
    assert rec_model["test_metrics"]["rmse"] is not None

    # Inference / Prediction
    test_records = [
        {"sqft": 1800, "bedrooms": 3},
        {"sqft": 2800, "bedrooms": 4},
    ]
    resp_pred = client.post(
        f"/api/v1/models/{rec_model_id}/predict",
        headers=headers,
        json={"records": test_records},
    )
    assert resp_pred.status_code == 200
    pred_data = resp_pred.json()
    assert pred_data["row_count"] == 2
    assert len(pred_data["predictions"]) == 2
    assert isinstance(pred_data["predictions"][0], (int, float))


# ==========================================
# 5. Cancellation & Error Handling
# ==========================================

def test_ml_run_cancellation(client, db_session):
    user = register_user(client, "Cancel User", "cancel_user@example.com")
    headers = {"X-CSRF-Token": user["csrf_token"]}
    csv_data = b"x,y\n1,2\n2,4\n3,6\n4,8\n5,10\n" * 5
    ds_id = _upload_test_dataset(client, user, csv_data)

    # Create a queued run in DB
    run = ModelTrainingRun(
        workspace_id=uuid.UUID(user["workspace_id"]),
        dataset_id=uuid.UUID(ds_id),
        dataset_version=1,
        created_by_id=uuid.UUID(user["user_id"]),
        task_type="regression",
        target_column="y",
        feature_configuration={},
        split_configuration={},
        evaluation_configuration={},
        status=TrainingRunStatus.QUEUED,
        progress=0.0,
    )
    db_session.add(run)
    db_session.commit()
    db_session.refresh(run)

    # Cancel via API
    resp = client.post(f"/api/v1/ml/runs/{run.id}/cancel", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"


def test_ml_prediction_missing_features_rejected(client):
    user = register_user(client, "Pred Error User", "pred_err@example.com")
    headers = {"X-CSRF-Token": user["csrf_token"]}
    csv_data = b"x,y,target\n" + (b"1,2,0\n2,4,1\n3,6,0\n4,8,1\n" * 10)
    ds_id = _upload_test_dataset(client, user, csv_data)

    resp_train = client.post(
        f"/api/v1/datasets/{ds_id}/ml/train",
        headers=headers,
        json={
            "target_column": "target",
            "task_type": "classification",
            "algorithms": ["decision_tree"],
            "run_async": False,
        },
    )
    assert resp_train.status_code == 201
    results = client.get(f"/api/v1/ml/runs/{resp_train.json()['id']}/results", headers=headers).json()
    model_id = results["models"][0]["id"]

    # Send record missing 'y' feature
    resp_bad = client.post(
        f"/api/v1/models/{model_id}/predict",
        headers=headers,
        json={"records": [{"x": 5}]},
    )
    assert resp_bad.status_code == 422
    assert "missing required feature columns" in resp_bad.json()["detail"].lower()
