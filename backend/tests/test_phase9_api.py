"""
Phase 9 Integration & Security Tests: AI Insights, Ask Data, and Executive Summaries

Verifies:
1. Authentication rejection on all AI endpoints (401)
2. Provider connectivity and configuration inspection endpoints
3. End-to-end Ask Data question answering with verified evidence references
4. Ask Data group-by aggregation calculation
5. Full conversation thread persistence and lifecycle (create, list, message, delete)
6. Automated dataset insights generation and category filtering
7. Executive summary generation and retrieval
8. Multi-tenant workspace isolation (404 on cross-tenant probes)
9. Role-Based Access Control (VIEWER can ask questions and view insights, but cannot generate persistent insights)
"""
import uuid
import pytest

from app.db.models.membership import Membership, MembershipRole
from tests.test_datasets import register_user
from tests.test_profiling import _upload_test_dataset


# =====================================================================
# 1. Unauthenticated Request Rejection Tests
# =====================================================================

def test_ai_unauthenticated_rejected(client):
    fake_id = uuid.uuid4()
    endpoints_get = [
        "/api/v1/ai/providers/status",
        "/api/v1/ai/configuration",
        f"/api/v1/ai/conversations?workspace_id={fake_id}",
        f"/api/v1/ai/conversations/{fake_id}",
        f"/api/v1/datasets/{fake_id}/ai-insights",
        f"/api/v1/ai-insights/{fake_id}",
        f"/api/v1/datasets/{fake_id}/executive-summary",
        f"/api/v1/executive-summaries/{fake_id}",
    ]
    for ep in endpoints_get:
        resp = client.get(ep)
        assert resp.status_code == 401, f"Expected 401 for {ep}, got {resp.status_code}"

    endpoints_post = [
        f"/api/v1/datasets/{fake_id}/ask",
        f"/api/v1/ai/conversations?workspace_id={fake_id}",
        f"/api/v1/ai/conversations/{fake_id}/messages",
        f"/api/v1/datasets/{fake_id}/ai-insights/generate",
        f"/api/v1/datasets/{fake_id}/executive-summary/generate",
    ]
    for ep in endpoints_post:
        resp = client.post(ep, json={})
        assert resp.status_code == 401, f"Expected 401 for {ep}, got {resp.status_code}"


# =====================================================================
# 2. AI Provider Status & Configuration
# =====================================================================

def test_ai_provider_status_and_config(client):
    user = register_user(client, "AI Admin", "ai_admin@example.com")

    # Status check
    res_status = client.get(
        "/api/v1/ai/providers/status",
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert res_status.status_code == 200
    data = res_status.json()
    assert "default_provider" in data
    assert "providers" in data
    assert data["offline_mode_ready"] is True

    # Configuration check
    res_config = client.get(
        "/api/v1/ai/configuration",
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert res_config.status_code == 200
    c_data = res_config.json()
    assert "default_provider" in c_data
    assert "request_timeout_seconds" in c_data
    assert "max_data_sample_rows" in c_data


# =====================================================================
# 3. Ask Data End-to-End Workflow
# =====================================================================

def test_ask_data_overview_question(client):
    user = register_user(client, "Ask User", "ask_user@example.com")
    csv_data = b"region,sales,category\nNorth,100,A\nNorth,150,B\nSouth,200,A\nSouth,250,B\nEast,300,A\nWest,50,C\n"
    ds_id = _upload_test_dataset(client, user, csv_data)

    resp = client.post(
        f"/api/v1/datasets/{ds_id}/ask",
        json={"question": "What does this dataset contain?"},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["operation"] == "describe_dataset"
    assert "answer" in data
    assert len(data["answer"]) > 0
    assert data["structured_result"] is not None
    assert len(data["evidence_references"]) > 0
    assert len(data["suggested_follow_ups"]) > 0
    assert "conversation_id" in data


def test_ask_data_aggregate_question(client):
    user = register_user(client, "Agg User", "agg_user@example.com")
    csv_data = b"region,sales,category\nNorth,100,A\nNorth,150,B\nSouth,200,A\nSouth,250,B\nEast,300,A\nWest,50,C\n"
    ds_id = _upload_test_dataset(client, user, csv_data)

    resp = client.post(
        f"/api/v1/datasets/{ds_id}/ask",
        json={"question": "Show total sales by region"},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["operation"] == "aggregate"
    assert data["parameters"]["group_by"] == "region"
    assert data["parameters"]["target_column"] == "sales"
    assert data["structured_result"] is not None
    rows = data["structured_result"]["rows"]
    assert len(rows) == 4


# =====================================================================
# 4. Conversational Thread Lifecycle
# =====================================================================

def test_conversation_thread_lifecycle(client):
    user = register_user(client, "Conv User", "conv_user@example.com")
    ws_id = user["workspace_id"]
    csv_data = b"monthly_spend,tenure\n50.0,12\n80.0,24\n120.0,36\n"
    ds_id = _upload_test_dataset(client, user, csv_data)

    # 1. Create conversation
    create_res = client.post(
        f"/api/v1/ai/conversations?workspace_id={ws_id}",
        json={"dataset_id": ds_id, "title": "Customer Spend Discussion"},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert create_res.status_code == 200
    conv = create_res.json()
    conv_id = conv["id"]
    assert conv["title"] == "Customer Spend Discussion"

    # 2. List conversations
    list_res = client.get(
        f"/api/v1/ai/conversations?workspace_id={ws_id}",
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert list_res.status_code == 200
    convs = list_res.json()
    assert any(c["id"] == conv_id for c in convs)

    # 3. Post message to conversation
    msg_res = client.post(
        f"/api/v1/ai/conversations/{conv_id}/messages",
        json={"question": "What is the average monthly_spend?"},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert msg_res.status_code == 200
    msg_data = msg_res.json()
    assert msg_data["conversation_id"] == conv_id

    # 4. Get conversation details
    detail_res = client.get(
        f"/api/v1/ai/conversations/{conv_id}",
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert len(detail["messages"]) >= 2  # user + assistant

    # 5. Delete conversation
    del_res = client.delete(
        f"/api/v1/ai/conversations/{conv_id}",
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert del_res.status_code == 204


# =====================================================================
# 5. Automated Dataset Insights
# =====================================================================

def test_dataset_insights_generate_and_list(client):
    user = register_user(client, "Insight User", "insight_user@example.com")
    csv_data = b"col_a,col_b,col_c\n1,10,X\n2,20,Y\n3,30,Z\n"
    ds_id = _upload_test_dataset(client, user, csv_data)

    # Generate insights
    gen_res = client.post(
        f"/api/v1/datasets/{ds_id}/ai-insights/generate",
        json={},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert gen_res.status_code == 200
    insights = gen_res.json()
    assert len(insights) >= 1

    first = insights[0]
    assert "category" in first
    assert "title" in first
    assert "summary" in first
    assert "grounded_facts" in first
    assert "evidence_strength" in first

    # List insights
    list_res = client.get(
        f"/api/v1/datasets/{ds_id}/ai-insights",
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 1


# =====================================================================
# 6. Executive Summary Generation & Retrieval
# =====================================================================

def test_executive_summary_lifecycle(client):
    user = register_user(client, "Exec User", "exec_user@example.com")
    csv_data = b"feature_1,feature_2\n100,200\n150,250\n180,290\n"
    ds_id = _upload_test_dataset(client, user, csv_data)

    # Generate summary
    gen_res = client.post(
        f"/api/v1/datasets/{ds_id}/executive-summary/generate",
        json={"summary_type": "executive"},
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert gen_res.status_code == 200
    summary = gen_res.json()

    assert summary["summary_type"] == "executive"
    assert "Executive Intelligence Report" in summary["title"]
    assert "content" in summary
    assert len(summary["key_findings"]) >= 1
    assert "limitations" in summary

    # Retrieve latest summary
    get_res = client.get(
        f"/api/v1/datasets/{ds_id}/executive-summary",
        headers={"X-CSRF-Token": user["csrf_token"]},
    )
    assert get_res.status_code == 200
    assert get_res.json() is not None
    assert get_res.json()["id"] == summary["id"]


# =====================================================================
# 7. Multi-Tenant Cross-Workspace Isolation Tests
# =====================================================================

def test_ai_cross_tenant_isolation_returns_404(client):
    user_a = register_user(client, "Tenant A User", "user_a_iso@example.com")
    csv_data = b"x,y\n1,2\n3,4\n"
    ds_id_a = _upload_test_dataset(client, user_a, csv_data)

    user_b = register_user(client, "Tenant B User", "user_b_iso@example.com")

    # User B attempts to ask question on User A's dataset
    ask_res = client.post(
        f"/api/v1/datasets/{ds_id_a}/ask",
        json={"question": "What is x?"},
        headers={"X-CSRF-Token": user_b["csrf_token"]},
    )
    assert ask_res.status_code == 404

    # User B attempts to generate insights on User A's dataset
    gen_res = client.post(
        f"/api/v1/datasets/{ds_id_a}/ai-insights/generate",
        json={},
        headers={"X-CSRF-Token": user_b["csrf_token"]},
    )
    assert gen_res.status_code == 404

    # User B attempts to get executive summary on User A's dataset
    sum_res = client.get(
        f"/api/v1/datasets/{ds_id_a}/executive-summary",
        headers={"X-CSRF-Token": user_b["csrf_token"]},
    )
    assert sum_res.status_code == 404


# =====================================================================
# 8. RBAC Capability Boundaries
# =====================================================================

def test_ai_rbac_viewer_capabilities(client, db_session):
    owner = register_user(client, "Owner User", "ai_owner@example.com")
    ws_id = owner["workspace_id"]
    csv_data = b"metric_a,metric_b\n10,20\n30,40\n"
    ds_id = _upload_test_dataset(client, owner, csv_data)

    # Pre-generate insights and summary as OWNER
    client.post(
        f"/api/v1/datasets/{ds_id}/ai-insights/generate",
        json={},
        headers={"X-CSRF-Token": owner["csrf_token"]},
    )
    client.post(
        f"/api/v1/datasets/{ds_id}/executive-summary/generate",
        json={},
        headers={"X-CSRF-Token": owner["csrf_token"]},
    )

    # Register Viewer User and add to Owner's workspace as VIEWER
    viewer = register_user(client, "Viewer User", "ai_viewer@example.com")
    viewer_membership = Membership(
        user_id=uuid.UUID(viewer["user_id"]),
        workspace_id=uuid.UUID(ws_id),
        role=MembershipRole.VIEWER,
    )
    db_session.add(viewer_membership)
    db_session.commit()

    # 1. Viewer CAN ask questions (AI_CHAT capability)
    ask_res = client.post(
        f"/api/v1/datasets/{ds_id}/ask",
        json={"question": "What does this dataset contain?"},
        headers={"X-CSRF-Token": viewer["csrf_token"]},
    )
    assert ask_res.status_code == 200

    # 2. Viewer CAN view insights (AI_INSIGHT_VIEW capability)
    view_ins_res = client.get(
        f"/api/v1/datasets/{ds_id}/ai-insights",
        headers={"X-CSRF-Token": viewer["csrf_token"]},
    )
    assert view_ins_res.status_code == 200

    # 3. Viewer CAN view executive summary (AI_SUMMARY_VIEW capability)
    view_sum_res = client.get(
        f"/api/v1/datasets/{ds_id}/executive-summary",
        headers={"X-CSRF-Token": viewer["csrf_token"]},
    )
    assert view_sum_res.status_code == 200

    # 4. Viewer CANNOT generate persistent insights (AI_INSIGHT_GENERATE forbidden)
    gen_ins_res = client.post(
        f"/api/v1/datasets/{ds_id}/ai-insights/generate",
        json={},
        headers={"X-CSRF-Token": viewer["csrf_token"]},
    )
    assert gen_ins_res.status_code == 403

    # 5. Viewer CANNOT generate executive summary (AI_SUMMARY_GENERATE forbidden)
    gen_sum_res = client.post(
        f"/api/v1/datasets/{ds_id}/executive-summary/generate",
        json={},
        headers={"X-CSRF-Token": viewer["csrf_token"]},
    )
    assert gen_sum_res.status_code == 403

