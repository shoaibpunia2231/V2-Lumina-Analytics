"""
Phase 5 Tests: ETL and Data Transformation Engine Suite.

Verifies:
1. Unit tests for all deterministic transformation operations
2. Safe AST expression evaluator and code injection defense
3. Pipeline validation, schema simulation, and preview
4. Full pipeline execution engine, temporary cleanup, and medallion lineage
5. Cancellation and retry lifecycle
6. Multi-tenant isolation, RBAC capabilities, and cross-workspace defenses
"""
import uuid
import numpy as np
import pandas as pd
import pytest

from app.core.config import settings
from app.db.models.dataset import Dataset, DatasetStatus
from app.db.models.etl import EtlPipeline, EtlPipelineRun, PipelineRunStatus, PipelineStatus
from app.db.models.lakehouse import LakehouseArtifact, LakehouseLayer
from app.db.models.membership import Membership, MembershipRole
from app.services.etl.evaluator import (
    ExpressionSecurityError,
    SafeExpressionEvaluator,
    evaluate_derived_expression,
)
from app.services.etl.operations import (
    apply_select_columns,
    apply_rename_columns,
    apply_drop_columns,
    apply_reorder_columns,
    apply_derived_column,
    apply_handle_missing,
    apply_cast_types,
    apply_deduplicate,
    apply_normalize_strings,
    apply_transform_numeric,
    apply_filter_rows,
    apply_sort_rows,
    apply_aggregate,
    apply_join_datasets,
)
from app.services.etl.engine import execute_etl_run
from tests.test_datasets import register_user
from tests.test_profiling import _upload_test_dataset


# ==========================================
# 1. UNIT TESTS: TRANSFORMATION OPERATIONS
# ==========================================

def test_column_operations():
    df = pd.DataFrame({"a": [1, 2], "b": [3, 4], "c": [5, 6]})

    # Select
    sel = apply_select_columns(df, ["b", "a"])
    assert list(sel.columns) == ["b", "a"]
    with pytest.raises(ValueError, match="not found"):
        apply_select_columns(df, ["non_existent"])

    # Rename
    ren = apply_rename_columns(df, {"a": "alpha", "b": "beta"})
    assert "alpha" in ren.columns and "beta" in ren.columns and "a" not in ren.columns
    with pytest.raises(ValueError, match="duplicate"):
        apply_rename_columns(df, {"a": "b"})

    # Drop
    drp = apply_drop_columns(df, ["c"])
    assert "c" not in drp.columns and list(drp.columns) == ["a", "b"]
    with pytest.raises(ValueError, match="Cannot drop all"):
        apply_drop_columns(df, ["a", "b", "c"])

    # Reorder
    reo = apply_reorder_columns(df, ["c", "b", "a"])
    assert list(reo.columns) == ["c", "b", "a"]


def test_derived_column_and_ast_security():
    df = pd.DataFrame({"salary": [1000, 2000, 3000], "bonus": [100, 200, 300]})

    # Safe arithmetic
    res = apply_derived_column(df, "total", "salary + bonus")
    assert list(res["total"]) == [1100, 2200, 3300]

    # Multiplication and constants
    res2 = apply_derived_column(df, "taxed", "salary * 0.9")
    assert list(res2["taxed"]) == [900.0, 1800.0, 2700.0]

    # Safe division by zero (must return NaN, not crash)
    df_zero = pd.DataFrame({"x": [10, 20], "y": [0, 2]})
    res_div = apply_derived_column(df_zero, "ratio", "x / y")
    assert pd.isna(res_div["ratio"].iloc[0])
    assert res_div["ratio"].iloc[1] == 10.0

    # RCE / Security injection tests (all MUST be rejected)
    with pytest.raises(ExpressionSecurityError):
        apply_derived_column(df, "hack", "__import__('os').system('ls')")

    with pytest.raises(ExpressionSecurityError):
        apply_derived_column(df, "hack", "eval('1+1')")

    with pytest.raises(ExpressionSecurityError):
        apply_derived_column(df, "hack", "open('/etc/passwd')")

    with pytest.raises(ExpressionSecurityError):
        apply_derived_column(df, "hack", "salary.__class__")


def test_handle_missing_values():
    df = pd.DataFrame({
        "num": [10.0, np.nan, 30.0],
        "cat": ["x", None, "x"],
    })

    # Drop rows
    drp = apply_handle_missing(df, strategy="drop_rows", columns=["num"])
    assert len(drp) == 2

    # Fill scalar
    filled = apply_handle_missing(df, strategy="fill_value", fill_value=99)
    assert filled["num"].iloc[1] == 99.0
    assert filled["cat"].iloc[1] == 99

    # Fill mean
    mean_filled = apply_handle_missing(df, strategy="fill_mean", columns=["num"])
    assert mean_filled["num"].iloc[1] == 20.0

    # Fill median
    med_filled = apply_handle_missing(df, strategy="fill_median", columns=["num"])
    assert med_filled["num"].iloc[1] == 20.0

    # Fill mode
    mode_filled = apply_handle_missing(df, strategy="fill_mode", columns=["cat"])
    assert mode_filled["cat"].iloc[1] == "x"


def test_type_casting():
    df = pd.DataFrame({
        "int_str": ["1", "2", "3"],
        "float_str": ["1.5", "2.5", "invalid"],
        "bool_str": ["true", "false", "yes"],
    })

    # Cast int
    res_int = apply_cast_types(df, casts={"int_str": "integer"}, on_error="fail")
    assert res_int["int_str"].dtype == "Int64"
    assert list(res_int["int_str"]) == [1, 2, 3]

    # Cast float with fail vs coerce
    with pytest.raises(ValueError, match="Failed to cast"):
        apply_cast_types(df, casts={"float_str": "float"}, on_error="fail")

    res_coerce = apply_cast_types(df, casts={"float_str": "float"}, on_error="coerce")
    assert res_coerce["float_str"].iloc[0] == 1.5
    assert pd.isna(res_coerce["float_str"].iloc[2])

    # Cast boolean
    res_bool = apply_cast_types(df, casts={"bool_str": "boolean"}, on_error="fail")
    assert list(res_bool["bool_str"]) == [True, False, True]


def test_deduplication():
    df = pd.DataFrame({
        "id": [1, 1, 2, 3],
        "name": ["A", "A", "B", "C"],
    })
    dedup, removed = apply_deduplicate(df)
    assert len(dedup) == 3
    assert removed == 1

    # Subset deduplication
    dedup_sub, rem_sub = apply_deduplicate(df, subset=["id"])
    assert len(dedup_sub) == 3
    assert rem_sub == 1


def test_string_normalization():
    df = pd.DataFrame({
        "text": ["  Alice  ", "BOB", "", "charlie"],
    })
    res = apply_normalize_strings(
        df,
        columns=["text"],
        trim=True,
        case="lower",
        empty_to_null=True,
    )
    assert res["text"].iloc[0] == "alice"
    assert res["text"].iloc[1] == "bob"
    assert pd.isna(res["text"].iloc[2])
    assert res["text"].iloc[3] == "charlie"


def test_numeric_transformations():
    df = pd.DataFrame({"val": [10.1234, -5.0, 100.5678]})

    # Round
    rnd = apply_transform_numeric(df, "val", "round", decimals=2)
    assert rnd["val"].iloc[0] == 10.12
    assert rnd["val"].iloc[2] == 100.57

    # Clip
    clp = apply_transform_numeric(df, "val", "clip", clip_min=0.0, clip_max=50.0)
    assert clp["val"].iloc[0] == 10.1234
    assert clp["val"].iloc[1] == 0.0
    assert clp["val"].iloc[2] == 50.0

    # Abs
    ab = apply_transform_numeric(df, "val", "abs")
    assert ab["val"].iloc[1] == 5.0

    # Min-max scale
    scl = apply_transform_numeric(df, "val", "scale_min_max")
    assert scl["val"].min() == 0.0
    assert scl["val"].max() == 1.0


def test_filtering_and_sorting():
    df = pd.DataFrame({
        "age": [20, 25, 30, 35, 40],
        "dept": ["sales", "engineering", "sales", "hr", "engineering"],
    })

    # Filter with comparison and IN
    f1 = apply_filter_rows(df, [
        {"column": "age", "operator": "gte", "value": 25},
        {"column": "dept", "operator": "in", "value": ["sales", "engineering"]},
    ], logic="and")
    assert len(f1) == 3

    # Sort descending
    srt = apply_sort_rows(df, [{"column": "age", "ascending": False}])
    assert srt["age"].iloc[0] == 40
    assert srt["age"].iloc[-1] == 20


def test_grouping_and_aggregation():
    df = pd.DataFrame({
        "dept": ["sales", "sales", "engineering", "engineering"],
        "salary": [1000, 2000, 3000, 4000],
    })

    agg = apply_aggregate(
        df,
        group_by=["dept"],
        aggregations=[
            {"column": "salary", "agg": "sum", "output_name": "total_salary"},
            {"column": "salary", "agg": "mean", "output_name": "avg_salary"},
            {"column": "salary", "agg": "count", "output_name": "headcount"},
        ],
    )
    assert len(agg) == 2
    assert "total_salary" in agg.columns
    assert "avg_salary" in agg.columns
    assert "headcount" in agg.columns

    eng_row = agg[agg["dept"] == "engineering"].iloc[0]
    assert eng_row["total_salary"] == 7000
    assert eng_row["avg_salary"] == 3500.0
    assert eng_row["headcount"] == 2


def test_dataset_joins():
    left = pd.DataFrame({"id": [1, 2, 3], "val_left": ["a", "b", "c"]})
    right = pd.DataFrame({"id": [2, 3, 4], "val_right": [20, 30, 40]})

    # Inner join
    inner = apply_join_datasets(left, right, join_type="inner", left_on=["id"], right_on=["id"])
    assert len(inner) == 2
    assert list(inner["id"]) == [2, 3]
    assert "val_left" in inner.columns and "val_right" in inner.columns

    # Left join
    left_j = apply_join_datasets(left, right, join_type="left", left_on=["id"], right_on=["id"])
    assert len(left_j) == 3

    # Cartesian expansion safeguard
    left_exp = pd.DataFrame({"k": [1] * 10})
    right_exp = pd.DataFrame({"k": [1] * 100})  # 10 * 100 = 1000 rows (expansion > 10x)
    with pytest.raises(ValueError, match="expansion ratio"):
        apply_join_datasets(left_exp, right_exp, join_type="inner", left_on=["k"], right_on=["k"], max_expansion_ratio=5.0)


# ==========================================
# 2. INTEGRATION & API TESTS
# ==========================================

def test_etl_unauthenticated_rejected(client):
    fake_id = uuid.uuid4()
    resp = client.post("/api/v1/etl/pipelines", json={"workspace_id": str(fake_id), "source_dataset_id": str(fake_id), "name": "Test"})
    assert resp.status_code == 401

    resp = client.get(f"/api/v1/etl/pipelines?workspace_id={fake_id}")
    assert resp.status_code == 401

    resp = client.get(f"/api/v1/etl/pipelines/{fake_id}")
    assert resp.status_code == 401


def test_etl_cross_tenant_returns_404(client):
    user_a = register_user(client, "User A", "tenant_a_etl@example.com")
    ds_id = _upload_test_dataset(client, user_a)
    headers_a = {"X-CSRF-Token": user_a["csrf_token"]}

    # Create pipeline in Workspace A
    resp_create = client.post(
        "/api/v1/etl/pipelines",
        headers=headers_a,
        json={
            "workspace_id": user_a["workspace_id"],
            "source_dataset_id": ds_id,
            "name": "Pipeline A",
            "steps": [{"type": "select_columns", "parameters": {"columns": ["age", "income"]}}],
        },
    )
    assert resp_create.status_code == 201
    pipeline_id = resp_create.json()["id"]

    # User B from different workspace probes pipeline
    user_b = register_user(client, "User B", "tenant_b_etl@example.com")
    headers_b = {"X-CSRF-Token": user_b["csrf_token"]}

    resp_get = client.get(f"/api/v1/etl/pipelines/{pipeline_id}", headers=headers_b)
    assert resp_get.status_code == 404

    resp_run = client.post(f"/api/v1/etl/pipelines/{pipeline_id}/runs", headers=headers_b)
    assert resp_run.status_code == 404


def test_pipeline_crud_and_versioning(client):
    user = register_user(client, "ETL Admin", "etl_admin@example.com")
    ds_id = _upload_test_dataset(client, user)
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # 1. Create pipeline
    create_payload = {
        "workspace_id": user["workspace_id"],
        "source_dataset_id": ds_id,
        "name": "Customer Data Prep",
        "description": "Prepares and cleans customer dataset",
        "destination_layer": "silver",
        "output_dataset_name": "Clean Customers",
        "steps": [
            {"type": "select_columns", "parameters": {"columns": ["age", "income", "category"]}},
            {"type": "handle_missing", "parameters": {"strategy": "fill_median", "columns": ["age"]}},
        ],
    }
    resp = client.post("/api/v1/etl/pipelines", headers=headers, json=create_payload)
    assert resp.status_code == 201
    p_data = resp.json()
    p_id = p_data["id"]
    assert p_data["name"] == "Customer Data Prep"
    assert p_data["version"] == 1
    assert len(p_data["steps"]) == 2

    # 2. List pipelines
    resp_list = client.get(f"/api/v1/etl/pipelines?workspace_id={user['workspace_id']}", headers=headers)
    assert resp_list.status_code == 200
    assert resp_list.json()["total"] >= 1

    # 3. Get pipeline details
    resp_get = client.get(f"/api/v1/etl/pipelines/{p_id}", headers=headers)
    assert resp_get.status_code == 200
    assert resp_get.json()["id"] == p_id

    # 4. Update pipeline steps -> increments version
    patch_payload = {
        "steps": [
            {"type": "select_columns", "parameters": {"columns": ["age", "income"]}},
            {"type": "derived_column", "parameters": {"new_column": "tax", "expression": "income * 0.2"}},
        ]
    }
    resp_patch = client.patch(f"/api/v1/etl/pipelines/{p_id}", headers=headers, json=patch_payload)
    assert resp_patch.status_code == 200
    assert resp_patch.json()["version"] == 2
    assert len(resp_patch.json()["steps"]) == 2

    # 5. Delete pipeline
    resp_del = client.delete(f"/api/v1/etl/pipelines/{p_id}", headers=headers)
    assert resp_del.status_code == 200

    # Verify soft-deletion
    resp_recheck = client.get(f"/api/v1/etl/pipelines/{p_id}", headers=headers)
    assert resp_recheck.status_code == 404


def test_pipeline_validation_and_preview(client):
    user = register_user(client, "Validator User", "validator_user@example.com")
    ds_id = _upload_test_dataset(client, user)
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # Create pipeline with valid steps
    p_resp = client.post(
        "/api/v1/etl/pipelines",
        headers=headers,
        json={
            "workspace_id": user["workspace_id"],
            "source_dataset_id": ds_id,
            "name": "Validation Pipeline",
            "steps": [
                {"type": "select_columns", "parameters": {"columns": ["age", "income"]}},
                {"type": "derived_column", "parameters": {"new_column": "bonus", "expression": "income * 0.1"}},
            ],
        },
    )
    p_id = p_resp.json()["id"]

    # Validate valid pipeline
    resp_val = client.post(f"/api/v1/etl/pipelines/{p_id}/validate", headers=headers)
    assert resp_val.status_code == 200
    val_data = resp_val.json()
    assert val_data["is_valid"] is True
    assert val_data["inferred_schema"] is not None
    inferred_cols = [c["name"] for c in val_data["inferred_schema"]]
    assert "age" in inferred_cols and "income" in inferred_cols and "bonus" in inferred_cols

    # Preview pipeline
    resp_prev = client.post(
        f"/api/v1/etl/pipelines/{p_id}/preview",
        headers=headers,
        json={"sample_size": 50},
    )
    assert resp_prev.status_code == 200
    prev_data = resp_prev.json()
    assert prev_data["row_count"] > 0
    assert prev_data["is_sampled"] is True
    assert "bonus" in prev_data["column_names"]
    assert prev_data["steps_applied_count"] == 2


def test_pipeline_execution_and_lakehouse_lineage(client, db_session):
    user = register_user(client, "Pipeline Runner", "pipeline_runner@example.com")
    ds_id = _upload_test_dataset(client, user)
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # Get original Bronze file checksum to prove immutability
    original_dataset = db_session.get(Dataset, uuid.UUID(ds_id))
    original_checksum = original_dataset.checksum_sha256
    original_size = original_dataset.file_size_bytes

    # Create pipeline targeting Gold layer
    p_resp = client.post(
        "/api/v1/etl/pipelines",
        headers=headers,
        json={
            "workspace_id": user["workspace_id"],
            "source_dataset_id": ds_id,
            "name": "Curated Income Gold",
            "destination_layer": "gold",
            "output_dataset_name": "Curated Gold Income Table",
            "steps": [
                {"type": "select_columns", "parameters": {"columns": ["age", "income"]}},
                {"type": "derived_column", "parameters": {"new_column": "net_income", "expression": "income * 0.8"}},
                {"type": "filter_rows", "parameters": {"conditions": [{"column": "age", "operator": "gte", "value": 30}], "logic": "and"}},
            ],
        },
    )
    assert p_resp.status_code == 201
    p_id = p_resp.json()["id"]

    # Start execution run
    resp_run = client.post(f"/api/v1/etl/pipelines/{p_id}/runs", headers=headers)
    assert resp_run.status_code == 201
    run_data = resp_run.json()
    run_id = uuid.UUID(run_data["id"])

    # Run was dispatched via background_tasks in client.post
    run_record = db_session.get(EtlPipelineRun, run_id)
    if run_record.status != PipelineRunStatus.COMPLETED:
        print("RUN ERROR MSG:", run_record.error_message)
    assert run_record.status == PipelineRunStatus.COMPLETED
    assert run_record.total_rows_out is not None
    assert run_record.total_rows_out > 0
    assert run_record.output_dataset_id is not None
    assert run_record.output_artifact_id is not None
    assert run_record.output_layer == "gold"

    # Verify Bronze Source Immutability
    db_session.refresh(original_dataset)
    assert original_dataset.checksum_sha256 == original_checksum
    assert original_dataset.file_size_bytes == original_size

    # Verify Gold Artifact in Lakehouse with Parent Lineage
    gold_artifact = db_session.get(LakehouseArtifact, run_record.output_artifact_id)
    assert gold_artifact is not None
    assert gold_artifact.layer == LakehouseLayer.GOLD
    assert gold_artifact.format == "parquet"
    assert gold_artifact.lineage_parent_artifact_id is not None

    # Verify Output Dataset
    output_ds = db_session.get(Dataset, run_record.output_dataset_id)
    assert output_ds is not None
    assert output_ds.display_name == "Curated Gold Income Table"
    assert output_ds.status == DatasetStatus.READY
    output_cols = [c["name"] for c in output_ds.schema_metadata]
    assert "net_income" in output_cols


def test_pipeline_run_cancellation_and_retry(client, db_session):
    user = register_user(client, "Lifecycle User", "lifecycle_user@example.com")
    ds_id = _upload_test_dataset(client, user)
    headers = {"X-CSRF-Token": user["csrf_token"]}

    p_resp = client.post(
        "/api/v1/etl/pipelines",
        headers=headers,
        json={
            "workspace_id": user["workspace_id"],
            "source_dataset_id": ds_id,
            "name": "Cancel and Retry Test",
            "steps": [{"type": "select_columns", "parameters": {"columns": ["age"]}}],
        },
    )
    p_id = p_resp.json()["id"]

    # Create a run in QUEUED status
    queued_run = EtlPipelineRun(
        pipeline_id=uuid.UUID(p_id),
        workspace_id=uuid.UUID(user["workspace_id"]),
        created_by_id=uuid.UUID(user["user_id"]),
        status=PipelineRunStatus.QUEUED,
        steps_snapshot=[{"type": "select_columns", "parameters": {"columns": ["age"]}}],
    )
    db_session.add(queued_run)
    db_session.commit()
    db_session.refresh(queued_run)
    run_id = str(queued_run.id)

    # Cancel run
    cancel_resp = client.post(f"/api/v1/etl/runs/{run_id}/cancel", headers=headers)
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"

    # Retry run
    retry_resp = client.post(f"/api/v1/etl/runs/{run_id}/retry", headers=headers)
    assert retry_resp.status_code == 201
    new_run_id = retry_resp.json()["id"]
    assert new_run_id != run_id
    assert retry_resp.json()["status"] in ("queued", "running", "completed")


def test_viewer_role_cannot_mutate_or_execute(client, db_session):
    owner = register_user(client, "Workspace Owner", "owner_etl@example.com")
    ds_id = _upload_test_dataset(client, owner)
    viewer = register_user(client, "Workspace Viewer", "viewer_etl@example.com")

    # Add viewer to owner's workspace with VIEWER role
    membership = Membership(
        workspace_id=uuid.UUID(owner["workspace_id"]),
        user_id=uuid.UUID(viewer["user_id"]),
        role=MembershipRole.VIEWER,
    )
    db_session.add(membership)
    db_session.commit()

    headers_viewer = {"X-CSRF-Token": viewer["csrf_token"]}

    # Viewer attempts to create pipeline -> Forbidden 403
    resp_create = client.post(
        "/api/v1/etl/pipelines",
        headers=headers_viewer,
        json={
            "workspace_id": owner["workspace_id"],
            "source_dataset_id": ds_id,
            "name": "Unauthorized Pipeline",
            "steps": [{"type": "select_columns", "parameters": {"columns": ["age"]}}],
        },
    )
    assert resp_create.status_code == 403
