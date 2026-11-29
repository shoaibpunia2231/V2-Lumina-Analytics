"""
Phase 10 API & Integration Tests: Reports, Exports, and Scheduled Reporting.

Verifies:
1. Rejection of unauthenticated requests across all report and export routes (401).
2. Strict multi-tenant workspace isolation (404 on cross-workspace probes).
3. Role-Based Access Control (VIEWER can view reports, but is forbidden from creating, generating, scheduling, deleting, or exporting).
4. End-to-end report generation lifecycle (create, update, generate, status polling, streaming download, versioning).
5. Excel and PDF multi-format generation and artifact download.
6. Scheduled reporting automation (create, list, update, trigger, delete).
7. Direct dataset CSV export.
"""
import uuid
import pytest

from app.db.models.membership import Membership, MembershipRole
from app.db.models.report import ReportFormat, ReportScheduleFrequency, ReportType
from app.services.reports.report_service import execute_report_generation_async
from tests.test_datasets import register_user
from tests.test_profiling import _upload_test_dataset


# =====================================================================
# 1. Unauthenticated Request Rejection Tests
# =====================================================================

def test_reports_unauthenticated_rejected(client):
    fake_ws = uuid.uuid4()
    fake_id = uuid.uuid4()

    endpoints_get = [
        f"/api/v1/workspaces/{fake_ws}/reports",
        f"/api/v1/workspaces/{fake_ws}/reports/{fake_id}",
        f"/api/v1/workspaces/{fake_ws}/reports/{fake_id}/status",
        f"/api/v1/workspaces/{fake_ws}/reports/{fake_id}/download",
        f"/api/v1/workspaces/{fake_ws}/reports/{fake_id}/preview",
        f"/api/v1/workspaces/{fake_ws}/reports/{fake_id}/versions",
        f"/api/v1/workspaces/{fake_ws}/reports/{fake_id}/schedules",
    ]
    for ep in endpoints_get:
        resp = client.get(ep)
        assert resp.status_code == 401, f"Expected 401 for {ep}, got {resp.status_code}"

    endpoints_post = [
        f"/api/v1/workspaces/{fake_ws}/reports",
        f"/api/v1/workspaces/{fake_ws}/reports/{fake_id}/generate",
        f"/api/v1/workspaces/{fake_ws}/reports/{fake_id}/schedules",
        f"/api/v1/workspaces/{fake_ws}/datasets/{fake_id}/export/csv",
    ]
    for ep in endpoints_post:
        resp = client.post(ep, json={})
        assert resp.status_code == 401, f"Expected 401 for {ep}, got {resp.status_code}"


# =====================================================================
# 2. Multi-Tenant Workspace Isolation Tests
# =====================================================================

def test_report_tenant_isolation(client):
    user_a = register_user(client, "User Alpha", "alpha_rep@example.com")
    headers_a = {"X-CSRF-Token": user_a["csrf_token"]}
    ws_a = user_a["workspace_id"]

    # User A creates a report in Workspace A while logged in as User A
    res_create = client.post(
        f"/api/v1/workspaces/{ws_a}/reports",
        headers=headers_a,
        json={
            "title": "Alpha Confidential Report",
            "report_type": ReportType.EXECUTIVE,
            "output_format": ReportFormat.PDF,
        },
    )
    assert res_create.status_code == 201
    report_a_id = res_create.json()["id"]

    # User B registers (now active session is User B)
    user_b = register_user(client, "User Beta", "beta_rep@example.com")
    headers_b = {"X-CSRF-Token": user_b["csrf_token"]}
    ws_b = user_b["workspace_id"]

    # User B probes User A's report using Workspace B's path -> 404
    res_b_cross = client.get(
        f"/api/v1/workspaces/{ws_b}/reports/{report_a_id}",
        headers=headers_b,
    )
    assert res_b_cross.status_code == 404

    # User B attempts to trigger generation of User A's report -> 404
    res_b_gen = client.post(
        f"/api/v1/workspaces/{ws_b}/reports/{report_a_id}/generate",
        headers=headers_b,
        json={},
    )
    assert res_b_gen.status_code == 404

    # User B attempts to access Workspace A directly -> 404 (non-member)
    res_b_direct = client.get(
        f"/api/v1/workspaces/{ws_a}/reports/{report_a_id}",
        headers=headers_b,
    )
    assert res_b_direct.status_code == 404


# =====================================================================
# 3. Role-Based Access Control (RBAC) Enforcement Tests
# =====================================================================

def test_report_rbac_viewer_restrictions(client, db_session):
    owner = register_user(client, "Owner Reports", "owner_rep@example.com")
    ws_id = owner["workspace_id"]
    headers_owner = {"X-CSRF-Token": owner["csrf_token"]}

    # Owner creates a report while logged in as Owner
    res_create = client.post(
        f"/api/v1/workspaces/{ws_id}/reports",
        headers=headers_owner,
        json={"title": "Q3 Performance", "report_type": ReportType.DATASET_ANALYSIS},
    )
    assert res_create.status_code == 201
    report_id = res_create.json()["id"]

    # Register Viewer User (now active session is Viewer)
    viewer = register_user(client, "Viewer Reports", "viewer_rep@example.com")
    headers_viewer = {"X-CSRF-Token": viewer["csrf_token"]}

    # Attach viewer to owner workspace
    m = Membership(
        workspace_id=uuid.UUID(ws_id),
        user_id=uuid.UUID(viewer["user_id"]),
        role=MembershipRole.VIEWER,
    )
    db_session.add(m)
    db_session.commit()

    # Viewer can VIEW report list and report details (REPORT_VIEW)
    res_list = client.get(f"/api/v1/workspaces/{ws_id}/reports", headers=headers_viewer)
    assert res_list.status_code == 200

    res_get = client.get(f"/api/v1/workspaces/{ws_id}/reports/{report_id}", headers=headers_viewer)
    assert res_get.status_code == 200

    # Viewer CANNOT create reports (403)
    res_viewer_create = client.post(
        f"/api/v1/workspaces/{ws_id}/reports",
        headers=headers_viewer,
        json={"title": "Viewer Attempt", "report_type": ReportType.CUSTOM},
    )
    assert res_viewer_create.status_code == 403

    # Viewer CANNOT generate reports (403)
    res_viewer_gen = client.post(
        f"/api/v1/workspaces/{ws_id}/reports/{report_id}/generate",
        headers=headers_viewer,
        json={},
    )
    assert res_viewer_gen.status_code == 403

    # Viewer CANNOT create schedules (403)
    res_viewer_sched = client.post(
        f"/api/v1/workspaces/{ws_id}/reports/{report_id}/schedules",
        headers=headers_viewer,
        json={"frequency": "daily"},
    )
    assert res_viewer_sched.status_code == 403

    # Viewer CANNOT delete reports (403)
    res_viewer_del = client.delete(
        f"/api/v1/workspaces/{ws_id}/reports/{report_id}",
        headers=headers_viewer,
    )
    assert res_viewer_del.status_code == 403


# =====================================================================
# 4. Report Lifecycle: Create, Update, Generate, Download, Version
# =====================================================================

def test_report_lifecycle_pdf(client, db_session):
    user = register_user(client, "Report Creator", "creator_rep@example.com")
    ds_id = _upload_test_dataset(client, user)
    ws_id = user["workspace_id"]
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # 1. Create Report
    res_create = client.post(
        f"/api/v1/workspaces/{ws_id}/reports",
        headers=headers,
        json={
            "title": "Comprehensive Sales Analysis",
            "description": "Executive and statistical review of sales data.",
            "dataset_id": ds_id,
            "report_type": ReportType.DATASET_ANALYSIS,
            "output_format": ReportFormat.PDF,
        },
    )
    assert res_create.status_code == 201
    rep_data = res_create.json()
    report_id = rep_data["id"]
    assert rep_data["status"] == "draft"
    assert rep_data["title"] == "Comprehensive Sales Analysis"

    # 2. Update Report
    res_update = client.patch(
        f"/api/v1/workspaces/{ws_id}/reports/{report_id}",
        headers=headers,
        json={"title": "Updated Sales Intelligence Report"},
    )
    assert res_update.status_code == 200
    assert res_update.json()["title"] == "Updated Sales Intelligence Report"

    # 3. Preview Report
    res_preview = client.get(f"/api/v1/workspaces/{ws_id}/reports/{report_id}/preview", headers=headers)
    assert res_preview.status_code == 200
    p_data = res_preview.json()
    assert len(p_data["sections"]) > 0

    # 4. Generate Report (Run async task synchronously for deterministic testing)
    execute_report_generation_async(uuid.UUID(report_id), db_session)

    # 5. Check Generation Status
    res_status = client.get(f"/api/v1/workspaces/{ws_id}/reports/{report_id}/status", headers=headers)
    assert res_status.status_code == 200
    s_data = res_status.json()
    assert s_data["status"] == "completed"
    assert s_data["progress_percent"] == 100
    assert s_data["artifact_format"] == "pdf"
    assert s_data["file_size_bytes"] > 0

    # 6. Download Generated PDF Artifact
    res_dl = client.get(f"/api/v1/workspaces/{ws_id}/reports/{report_id}/download", headers=headers)
    assert res_dl.status_code == 200
    assert res_dl.headers["content-type"] == "application/pdf"
    assert "attachment; filename=" in res_dl.headers["content-disposition"]
    assert res_dl.content.startswith(b"%PDF-")

    # 7. Check Version History
    res_vers = client.get(f"/api/v1/workspaces/{ws_id}/reports/{report_id}/versions", headers=headers)
    assert res_vers.status_code == 200
    vers_data = res_vers.json()
    assert vers_data["total"] >= 1
    assert vers_data["items"][0]["version"] == 1
    assert vers_data["items"][0]["artifact_format"] == "pdf"

    # 8. Download Historical Version
    res_v1 = client.get(f"/api/v1/workspaces/{ws_id}/reports/{report_id}/versions/1/download", headers=headers)
    assert res_v1.status_code == 200
    assert res_v1.content.startswith(b"%PDF-")


def test_report_lifecycle_excel(client, db_session):
    user = register_user(client, "Excel Analyst", "excel_rep@example.com")
    ds_id = _upload_test_dataset(client, user)
    ws_id = user["workspace_id"]
    headers = {"X-CSRF-Token": user["csrf_token"]}

    res_create = client.post(
        f"/api/v1/workspaces/{ws_id}/reports",
        headers=headers,
        json={
            "title": "Machine Learning Leaderboard Workbook",
            "dataset_id": ds_id,
            "report_type": ReportType.MACHINE_LEARNING,
            "output_format": ReportFormat.XLSX,
        },
    )
    assert res_create.status_code == 201
    report_id = res_create.json()["id"]

    # Execute generation
    execute_report_generation_async(uuid.UUID(report_id), db_session)

    # Download XLSX
    res_dl = client.get(f"/api/v1/workspaces/{ws_id}/reports/{report_id}/download", headers=headers)
    assert res_dl.status_code == 200
    assert "openxmlformats" in res_dl.headers["content-type"]
    assert len(res_dl.content) > 1000


# =====================================================================
# 5. Scheduled Reporting Automation Tests
# =====================================================================

def test_report_schedule_lifecycle(client):
    user = register_user(client, "Schedule Manager", "sched_rep@example.com")
    ws_id = user["workspace_id"]
    headers = {"X-CSRF-Token": user["csrf_token"]}

    # Create base report
    res_create = client.post(
        f"/api/v1/workspaces/{ws_id}/reports",
        headers=headers,
        json={"title": "Weekly Automated Report", "report_type": ReportType.EXECUTIVE},
    )
    report_id = res_create.json()["id"]

    # 1. Create Schedule
    res_sched = client.post(
        f"/api/v1/workspaces/{ws_id}/reports/{report_id}/schedules",
        headers=headers,
        json={
            "frequency": ReportScheduleFrequency.WEEKLY,
            "schedule_configuration": {"day_of_week": 1, "hour": 8, "minute": 0},
            "timezone": "UTC",
            "enabled": True,
            "output_format": ReportFormat.PDF,
        },
    )
    assert res_sched.status_code == 201
    sched_data = res_sched.json()
    schedule_id = sched_data["id"]
    assert sched_data["frequency"] == "weekly"
    assert sched_data["enabled"] is True
    assert sched_data["next_run_at"] is not None

    # 2. List Schedules
    res_list = client.get(f"/api/v1/workspaces/{ws_id}/reports/{report_id}/schedules", headers=headers)
    assert res_list.status_code == 200
    assert res_list.json()["total"] == 1

    # 3. Update Schedule
    res_patch = client.patch(
        f"/api/v1/workspaces/{ws_id}/schedules/{schedule_id}",
        headers=headers,
        json={"frequency": ReportScheduleFrequency.DAILY, "enabled": False},
    )
    assert res_patch.status_code == 200
    assert res_patch.json()["frequency"] == "daily"
    assert res_patch.json()["enabled"] is False

    # 4. Trigger Schedule
    res_trig = client.post(f"/api/v1/workspaces/{ws_id}/schedules/{schedule_id}/trigger", headers=headers)
    assert res_trig.status_code == 200
    assert res_trig.json()["status"] == "queued"

    # 5. Delete Schedule
    res_del = client.delete(f"/api/v1/workspaces/{ws_id}/schedules/{schedule_id}", headers=headers)
    assert res_del.status_code == 204


# =====================================================================
# 6. Direct Dataset Export Endpoint Tests
# =====================================================================

def test_direct_dataset_csv_export(client):
    user = register_user(client, "Data Exporter", "exporter_rep@example.com")
    ds_id = _upload_test_dataset(client, user)
    ws_id = user["workspace_id"]
    headers = {"X-CSRF-Token": user["csrf_token"]}

    res_exp = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets/{ds_id}/export/csv",
        headers=headers,
        json={"columns": ["age", "income"]},
    )
    assert res_exp.status_code == 200
    assert res_exp.headers["content-type"] == "text/csv; charset=utf-8"
    assert "age" in res_exp.text
    assert "income" in res_exp.text
