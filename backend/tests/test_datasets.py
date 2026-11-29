import io
import json
import uuid
from typing import Optional
import openpyxl
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from app.core.config import settings
from app.db.models.dataset import Dataset, DatasetFormat, DatasetStatus
from app.db.models.lakehouse import LakehouseArtifact, LakehouseLayer
from app.db.models.membership import Membership, MembershipRole
from app.services.storage import get_storage_service
from sqlalchemy import select


def register_user(client, name: str, email: str, password: str = "StrongPassword123!", ws_name: str = "Test Org", plan: Optional[str] = "professional"):
    """Helper to register and obtain auth/csrf cookies."""
    body = {
        "full_name": name,
        "email": email,
        "password": password,
        "workspace_name": ws_name,
    }
    if plan:
        body["plan"] = plan
    resp = client.post(
        "/api/v1/auth/register",
        json=body,
    )
    assert resp.status_code == 201
    csrf_token = resp.cookies.get(settings.CSRF_COOKIE_NAME)
    data = resp.json()
    ws_id = data["workspaces"][0]["id"]
    user_id = data["user"]["id"]
    return {
        "user_id": user_id,
        "email": email,
        "workspace_id": ws_id,
        "csrf_token": csrf_token,
    }


def login_user(client, email: str, password: str = "StrongPassword123!"):
    """Helper to log in an existing user and update cookies."""
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200
    return resp.cookies.get(settings.CSRF_COOKIE_NAME)


# ==========================================
# 1. Authentication and Authorization Tests
# ==========================================

def test_unauthenticated_dataset_access_rejected(client):
    """Verifies that unauthenticated requests to dataset endpoints return 401."""
    fake_id = uuid.uuid4()

    # Listing
    resp = client.get(f"/api/v1/datasets?workspace_id={fake_id}")
    assert resp.status_code == 401

    # Upload
    resp = client.post(
        "/api/v1/datasets",
        data={"workspace_id": str(fake_id)},
        files={"file": ("test.csv", b"a,b\n1,2", "text/csv")},
    )
    assert resp.status_code == 401

    # Detail
    resp = client.get(f"/api/v1/datasets/{fake_id}")
    assert resp.status_code == 401

    # Preview
    resp = client.get(f"/api/v1/datasets/{fake_id}/preview")
    assert resp.status_code == 401

    # Download
    resp = client.get(f"/api/v1/datasets/{fake_id}/download")
    assert resp.status_code == 401


# ==========================================
# 2. Ingestion & Medallion Lakehouse Tests
# ==========================================

def test_upload_csv_dataset_success_and_medallion_lakehouse(client, db_session):
    """
    Verifies that uploading a valid CSV creates:
    - Bronze raw file artifact
    - Silver standardized Parquet artifact with normalized columns
    - Schema metadata and Data Quality summary
    - Audit log entry
    """
    user = register_user(client, "Data Scientist", "ds@example.com", ws_name="Analytics Lab")
    csv_content = (
        "Customer ID, First Name ,Revenue (USD),Is_Active,Sign_Up Date\n"
        "101, Alice,150.50,true,2026-01-15\n"
        "102, Bob,299.00,false,2026-02-20\n"
        "103, Charlie,,true,2026-03-01\n"
    ).encode("utf-8")

    resp = client.post(
        "/api/v1/datasets",
        data={"workspace_id": user["workspace_id"]},
        files={"file": ("customer_churn.csv", csv_content, "text/csv")},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert resp.status_code == 201
    data = resp.json()

    assert data["status"] == "ready"
    assert data["file_format"] == "csv"
    assert data["row_count"] == 3
    assert data["column_count"] == 5
    assert data["file_size_bytes"] == len(csv_content)

    # Verify column normalization in schema metadata
    schema = data["schema_metadata"]
    col_names = [col["name"] for col in schema]
    assert "customer_id" in col_names
    assert "first_name" in col_names
    assert "revenue_usd" in col_names
    assert "is_active" in col_names
    assert "sign_up_date" in col_names

    # Verify data quality summary
    quality = data["data_quality_summary"]
    assert quality["total_rows"] == 3
    assert quality["total_columns"] == 5
    assert quality["missing_cells"] == 1  # Charlie has missing revenue

    # Verify Bronze & Silver artifacts
    artifacts = data["artifacts"]
    assert len(artifacts) == 2
    layers = {a["layer"]: a for a in artifacts}
    assert "bronze" in layers
    assert "silver" in layers
    assert layers["silver"]["format"] == "parquet"
    assert layers["silver"]["lineage_parent_artifact_id"] == layers["bronze"]["id"]

    # Verify physical files exist in storage by querying database records
    artifacts_db = db_session.scalars(
        select(LakehouseArtifact).where(LakehouseArtifact.dataset_id == uuid.UUID(data["id"]))
    ).all()
    storage = get_storage_service()
    for art in artifacts_db:
        assert storage.exists(art.storage_key)


def test_upload_json_dataset_success(client):
    """Verifies that uploading a JSON dataset parses and creates Bronze and Silver layers."""
    user = register_user(client, "JSON Dev", "json@example.com", ws_name="JSON Workspace")
    json_data = [
        {"id": 1, "product": "Widget A", "price": 19.99},
        {"id": 2, "product": "Widget B", "price": 29.99},
    ]
    json_bytes = json.dumps(json_data).encode("utf-8")

    resp = client.post(
        "/api/v1/datasets",
        data={"workspace_id": user["workspace_id"]},
        files={"file": ("products.json", json_bytes, "application/json")},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "ready"
    assert data["file_format"] == "json"
    assert data["row_count"] == 2
    assert data["column_count"] == 3


def test_upload_parquet_dataset_success(client):
    """Verifies that uploading an existing Apache Parquet file is processed successfully."""
    user = register_user(client, "Parquet Dev", "parquet@example.com", ws_name="Parquet Workspace")

    # Create in-memory Parquet
    table = pa.Table.from_arrays(
        [pa.array([1, 2, 3]), pa.array(["alpha", "beta", "gamma"])],
        names=["id", "label"],
    )
    buffer = io.BytesIO()
    pq.write_table(table, buffer)
    parquet_bytes = buffer.getvalue()

    resp = client.post(
        "/api/v1/datasets",
        data={"workspace_id": user["workspace_id"]},
        files={"file": ("metrics.parquet", parquet_bytes, "application/octet-stream")},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "ready"
    assert data["file_format"] == "parquet"
    assert data["row_count"] == 3
    assert data["column_count"] == 2


def test_upload_excel_dataset_success(client):
    """Verifies that uploading an Excel (.xlsx) file parses and converts to Parquet."""
    user = register_user(client, "Excel Dev", "excel@example.com", ws_name="Excel Workspace")

    # Create in-memory openpyxl workbook
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Region", "Sales_Q1", "Sales_Q2"])
    ws.append(["North", 12000, 15000])
    ws.append(["South", 8500, 9200])

    buf = io.BytesIO()
    wb.save(buf)
    excel_bytes = buf.getvalue()

    resp = client.post(
        "/api/v1/datasets",
        data={"workspace_id": user["workspace_id"]},
        files={"file": ("quarterly_sales.xlsx", excel_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "ready"
    assert data["file_format"] == "xlsx"
    assert data["row_count"] == 2
    assert data["column_count"] == 3


def test_upload_empty_file_rejected(client):
    """Verifies that empty files (0 bytes) are rejected with HTTP 422."""
    user = register_user(client, "Empty Tester", "empty@example.com", ws_name="Empty WS")

    resp = client.post(
        "/api/v1/datasets",
        data={"workspace_id": user["workspace_id"]},
        files={"file": ("empty.csv", b"", "text/csv")},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert resp.status_code == 422
    assert "empty" in resp.json()["detail"].lower()


def test_upload_spoofed_extension_rejected(client):
    """Verifies that a plain text file named .parquet is rejected because magic bytes fail."""
    user = register_user(client, "Spoof Tester", "spoof@example.com", ws_name="Spoof WS")

    resp = client.post(
        "/api/v1/datasets",
        data={"workspace_id": user["workspace_id"]},
        files={"file": ("fake.parquet", b"This is just random text, not parquet bytes!", "application/octet-stream")},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    # Rejection: either unprocessable or fails parquet parsing
    assert resp.status_code in (400, 422)


def test_upload_path_traversal_filename_sanitized(client):
    """Verifies that directory traversal filenames are strictly sanitized."""
    user = register_user(client, "Traversal Tester", "traversal@example.com", ws_name="Traversal WS")
    traversal_name = "../../../../etc/passwd.csv"

    resp = client.post(
        "/api/v1/datasets",
        data={"workspace_id": user["workspace_id"]},
        files={"file": (traversal_name, b"col1,col2\n1,2", "text/csv")},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert ".." not in data["original_filename"]
    assert "/" not in data["original_filename"]
    assert "\\" not in data["original_filename"]


# ==========================================
# 3. Tenant Isolation & Anti-Probing Tests
# ==========================================

def test_cross_tenant_dataset_isolation(client):
    """
    CRITICAL SECURITY TEST:
    Verifies that a user from Tenant B cannot view, preview, download, rename,
    or delete a dataset belonging to Tenant A (returns 404 to avoid ID-probing).
    """
    user_a = register_user(client, "Tenant A", "tenant_a@example.com", ws_name="Tenant A Corp")
    resp = client.post(
        "/api/v1/datasets",
        data={"workspace_id": user_a["workspace_id"]},
        files={"file": ("secret_data.csv", b"id,val\n1,classified", "text/csv")},
        headers={"X-CSRF-Token": user_a["csrf_token"]},
    )
    assert resp.status_code == 201
    dataset_a_id = resp.json()["id"]

    # Register and log in as Tenant B
    user_b = register_user(client, "Tenant B", "tenant_b@example.com", ws_name="Tenant B Corp")

    # 1. Detail probe
    resp = client.get(f"/api/v1/datasets/{dataset_a_id}")
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()

    # 2. Preview probe
    resp = client.get(f"/api/v1/datasets/{dataset_a_id}/preview")
    assert resp.status_code == 404

    # 3. Download probe
    resp = client.get(f"/api/v1/datasets/{dataset_a_id}/download")
    assert resp.status_code == 404

    # 4. Schema probe
    resp = client.get(f"/api/v1/datasets/{dataset_a_id}/schema")
    assert resp.status_code == 404

    # 5. Rename probe
    resp = client.patch(
        f"/api/v1/datasets/{dataset_a_id}",
        json={"display_name": "Hacked Dataset"},
        headers={"X-CSRF-Token": user_b["csrf_token"]},
    )
    assert resp.status_code == 404

    # 6. Delete probe
    resp = client.delete(
        f"/api/v1/datasets/{dataset_a_id}",
        headers={"X-CSRF-Token": user_b["csrf_token"]},
    )
    assert resp.status_code == 404


# ==========================================
# 4. RBAC Permission Safeguards
# ==========================================

def test_rbac_viewer_cannot_upload_or_delete(client, db_session):
    """
    Verifies that a VIEWER can inspect preview and download,
    but is strictly denied from uploading, renaming, or deleting datasets.
    """
    owner = register_user(client, "Lab Owner", "owner_lab@example.com", ws_name="Lab Work")

    # Upload a dataset as OWNER
    resp = client.post(
        "/api/v1/datasets",
        data={"workspace_id": owner["workspace_id"]},
        files={"file": ("benchmark.csv", b"run,score\n1,98.5\n2,99.1", "text/csv")},
        headers={"X-CSRF-Token": owner["csrf_token"]},
    )
    assert resp.status_code == 201
    dataset_id = resp.json()["id"]

    # Register Viewer and attach to workspace as VIEWER
    viewer = register_user(client, "Viewer User", "viewer@example.com", ws_name="Viewer Personal")

    membership = Membership(
        workspace_id=uuid.UUID(owner["workspace_id"]),
        user_id=uuid.UUID(viewer["user_id"]),
        role=MembershipRole.VIEWER,
    )
    db_session.add(membership)
    db_session.commit()

    # Log in as Viewer
    viewer_csrf = login_user(client, "viewer@example.com")

    # 1. VIEWER can view metadata
    resp = client.get(f"/api/v1/datasets/{dataset_id}")
    assert resp.status_code == 200

    # 2. VIEWER can view preview
    resp = client.get(f"/api/v1/datasets/{dataset_id}/preview")
    assert resp.status_code == 200

    # 3. VIEWER can download original file
    resp = client.get(f"/api/v1/datasets/{dataset_id}/download")
    assert resp.status_code == 200

    # 4. VIEWER CANNOT upload
    resp = client.post(
        "/api/v1/datasets",
        data={"workspace_id": owner["workspace_id"]},
        files={"file": ("unauthorized.csv", b"a,b\n1,2", "text/csv")},
        headers={"X-CSRF-Token": viewer_csrf},
    )
    assert resp.status_code == 403

    # 5. VIEWER CANNOT rename
    resp = client.patch(
        f"/api/v1/datasets/{dataset_id}",
        json={"display_name": "Viewer Renamed"},
        headers={"X-CSRF-Token": viewer_csrf},
    )
    assert resp.status_code == 403

    # 6. VIEWER CANNOT delete
    resp = client.delete(
        f"/api/v1/datasets/{dataset_id}",
        headers={"X-CSRF-Token": viewer_csrf},
    )
    assert resp.status_code == 403


# ==========================================
# 5. Dataset Operations & Lifecycle Tests
# ==========================================

def test_dataset_listing_pagination_and_filters(client):
    """Verifies listing datasets with search, format filters, and pagination."""
    user = register_user(client, "Listing User", "listing@example.com", ws_name="Listing WS")

    # Upload 3 datasets
    for name in ["sales_january.csv", "sales_february.csv", "users_audit.csv"]:
        client.post(
            "/api/v1/datasets",
            data={"workspace_id": user["workspace_id"]},
            files={"file": (name, b"col1,col2\n1,2", "text/csv")},
            headers={"X-CSRF-Token": user["csrf_token"]},
        )

    # 1. Total count
    resp = client.get(f"/api/v1/datasets?workspace_id={user['workspace_id']}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 3

    # 2. Search filter
    resp = client.get(f"/api/v1/datasets?workspace_id={user['workspace_id']}&search=february")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["original_filename"] == "sales_february.csv"

    # 3. Pagination
    resp = client.get(f"/api/v1/datasets?workspace_id={user['workspace_id']}&page=1&size=2")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["items"]) == 2
    assert data["total_pages"] == 2


def test_dataset_preview_bounded_and_types(client):
    """Verifies that preview endpoint enforces bounds and serializes data safely."""
    user = register_user(client, "Preview User", "preview@example.com", ws_name="Preview WS")
    rows = "\n".join([f"{i},Item {i},{i * 10.5}" for i in range(1, 31)])
    csv_bytes = f"id,name,value\n{rows}".encode("utf-8")

    resp = client.post(
        "/api/v1/datasets",
        data={"workspace_id": user["workspace_id"]},
        files={"file": ("large_sample.csv", csv_bytes, "text/csv")},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    dataset_id = resp.json()["id"]

    # Request bounded preview with offset=5, limit=10
    resp = client.get(f"/api/v1/datasets/{dataset_id}/preview?offset=5&limit=10")
    assert resp.status_code == 200
    prev = resp.json()

    assert prev["preview_rows"] == 10
    assert prev["offset"] == 5
    assert prev["limit"] == 10
    assert prev["total_rows"] == 30
    assert prev["is_truncated"] is True
    assert prev["rows"][0]["id"] == 6


def test_dataset_download_original_bronze(client):
    """Verifies downloading the raw Bronze source file with proper headers."""
    user = register_user(client, "Downloader", "download@example.com", ws_name="Download WS")
    original_bytes = b"col_a,col_b\nalpha,beta\ngamma,delta\n"

    resp = client.post(
        "/api/v1/datasets",
        data={"workspace_id": user["workspace_id"]},
        files={"file": ("my_archive.csv", original_bytes, "text/csv")},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    dataset_id = resp.json()["id"]

    resp = client.get(f"/api/v1/datasets/{dataset_id}/download")
    assert resp.status_code == 200
    assert resp.content == original_bytes
    assert 'attachment; filename="my_archive.csv"' in resp.headers["Content-Disposition"]


def test_dataset_update_display_name(client):
    """Verifies renaming a dataset updates display name and retains original filename."""
    user = register_user(client, "Renamer", "renamer@example.com", ws_name="Rename WS")

    resp = client.post(
        "/api/v1/datasets",
        data={"workspace_id": user["workspace_id"]},
        files={"file": ("raw_data_2026.csv", b"a,b\n1,2", "text/csv")},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    dataset_id = resp.json()["id"]

    resp = client.patch(
        f"/api/v1/datasets/{dataset_id}",
        json={"display_name": "Q1 Cleaned Financials"},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["display_name"] == "Q1 Cleaned Financials"
    assert data["original_filename"] == "raw_data_2026.csv"


def test_dataset_deletion_and_cleanup(client, db_session):
    """Verifies that deleting a dataset soft-deletes record and cleans up storage."""
    user = register_user(client, "Deleter", "deleter@example.com", ws_name="Delete WS")

    resp = client.post(
        "/api/v1/datasets",
        data={"workspace_id": user["workspace_id"]},
        files={"file": ("to_delete.csv", b"a,b\n1,2", "text/csv")},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert resp.status_code == 201
    dataset_id = resp.json()["id"]

    # Query storage keys from db
    dataset_obj = db_session.get(Dataset, uuid.UUID(dataset_id))
    bronze_key = dataset_obj.storage_key
    artifacts_db = db_session.scalars(
        select(LakehouseArtifact).where(LakehouseArtifact.dataset_id == uuid.UUID(dataset_id))
    ).all()
    silver_key = next((a.storage_key for a in artifacts_db if a.layer == "silver"), None)

    storage = get_storage_service()
    assert storage.exists(bronze_key)
    if silver_key:
        assert storage.exists(silver_key)

    # Delete dataset
    resp = client.delete(
        f"/api/v1/datasets/{dataset_id}",
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert resp.status_code == 200
    assert "deleted successfully" in resp.json()["message"].lower()

    # Query detail returns 404
    resp = client.get(f"/api/v1/datasets/{dataset_id}")
    assert resp.status_code == 404

    # Underlying files purged
    assert not storage.exists(bronze_key)
    if silver_key:
        assert not storage.exists(silver_key)


def test_storage_quota_calculation(client):
    """Verifies workspace storage quota endpoint returns accurate metrics."""
    user = register_user(client, "Quota User", "quota@example.com", ws_name="Quota WS")

    csv_data = b"col1,col2,col3\n" + b"1,2,3\n" * 100
    client.post(
        "/api/v1/datasets",
        data={"workspace_id": user["workspace_id"]},
        files={"file": ("sample.csv", csv_data, "text/csv")},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )

    resp = client.get(f"/api/v1/workspaces/{user['workspace_id']}/storage-quota")
    assert resp.status_code == 200
    quota_info = resp.json()

    assert quota_info["used_bytes"] > 0
    assert quota_info["quota_bytes"] == settings.DEFAULT_STORAGE_QUOTA_BYTES
    assert quota_info["usage_percentage"] >= 0.0
    assert quota_info["is_exceeded"] is False


def test_medallion_lineage_graph(client):
    """Verifies the lineage endpoint provides traceable Bronze -> Silver provenance."""
    user = register_user(client, "Lineage User", "lineage@example.com", ws_name="Lineage WS")

    resp = client.post(
        "/api/v1/datasets",
        data={"workspace_id": user["workspace_id"]},
        files={"file": ("provenance.csv", b"id,val\n1,100", "text/csv")},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    dataset_id = resp.json()["id"]

    resp = client.get(f"/api/v1/datasets/{dataset_id}/lineage")
    assert resp.status_code == 200
    data = resp.json()

    artifacts = data["artifacts"]
    assert len(artifacts) >= 2
    bronze = next(a for a in artifacts if a["layer"] == "bronze")
    silver = next(a for a in artifacts if a["layer"] == "silver")

    assert silver["lineage_parent_artifact_id"] == bronze["id"]
    assert silver["format"] == "parquet"
    assert bronze["format"] == "raw"
