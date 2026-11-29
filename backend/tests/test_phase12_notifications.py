"""Phase 12 Tests: Centralized Notifications, Preferences & Escaped Email Templates."""

import uuid

from app.core.config import settings
from app.db.models.notification import NotificationSeverity, NotificationType
from app.services.email.providers import MockEmailProvider
from app.services.email.templates import render_email_template
from app.services.notification_service import NotificationService
from tests.test_datasets import register_user


def test_notification_endpoints_reject_unauthenticated(client):
    fake_ws = uuid.uuid4()
    fake_id = uuid.uuid4()

    assert client.get("/api/v1/notifications").status_code == 401
    assert client.get("/api/v1/notifications/unread-count").status_code == 401
    assert client.get("/api/v1/notifications/preferences").status_code == 401
    assert client.get(f"/api/v1/workspaces/{fake_ws}/notifications").status_code == 401
    assert client.patch(f"/api/v1/notifications/{fake_id}/read").status_code == 401


def test_notification_lifecycle_and_workspace_isolation(client, db_session):
    # User A (Workspace A)
    user_a = register_user(client, "Alice Owner", "alice-notif@example.com", ws_name="Workspace A")
    ws_a = uuid.UUID(user_a["workspace_id"])
    uid_a = uuid.UUID(user_a["user_id"])
    headers_a = {settings.CSRF_HEADER_NAME: user_a["csrf_token"]}

    # Registration triggers welcome notification + mock email
    assert len(MockEmailProvider.sent_messages) >= 1

    # Add targeted + workspace-wide notifications for Workspace A
    n1 = NotificationService.notify_user(
        db=db_session,
        workspace_id=ws_a,
        user_id=uid_a,
        notification_type=NotificationType.ETL_COMPLETED,
        title="ETL Pipeline Succeeded",
        message="Processed 500 rows cleanly.",
        severity=NotificationSeverity.SUCCESS,
        link_url="/dashboard/etl",
    )
    n2 = NotificationService.notify_workspace(
        db=db_session,
        workspace_id=ws_a,
        notification_type=NotificationType.REPORT_GENERATED,
        title="Weekly Report Ready",
        message="PDF export completed.",
        severity=NotificationSeverity.INFO,
        link_url="/dashboard/reports",
    )
    assert n1 is not None and n2 is not None

    # List workspace notifications (welcome + n1 + n2 = 3)
    resp = client.get(f"/api/v1/workspaces/{ws_a}/notifications?page=1&page_size=10")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["total"] >= 3
    assert payload["unread_count"] >= 3

    # Filter by unread_only and severity
    sev_resp = client.get(f"/api/v1/workspaces/{ws_a}/notifications?severity=success")
    assert sev_resp.status_code == 200
    assert all(item["severity"] == "success" for item in sev_resp.json()["items"])

    # Mark single notification read
    mark_resp = client.patch(
        f"/api/v1/workspaces/{ws_a}/notifications/{n1.id}/read",
        headers=headers_a,
    )
    assert mark_resp.status_code == 200
    assert mark_resp.json()["notification"]["is_read"] is True

    # Unread count decreased
    count_resp = client.get(f"/api/v1/workspaces/{ws_a}/notifications/unread-count")
    assert count_resp.status_code == 200
    assert count_resp.json()["unread_count"] == payload["unread_count"] - 1

    # User B (Workspace B) must NEVER access or mutate Workspace A notifications
    user_b = register_user(client, "Bob Intruder", "bob-notif@example.com", ws_name="Workspace B")
    headers_b = {settings.CSRF_HEADER_NAME: user_b["csrf_token"]}

    assert client.get(f"/api/v1/workspaces/{ws_a}/notifications").status_code == 404
    assert client.get(f"/api/v1/notifications?workspace_id={ws_a}").status_code == 403
    assert (
        client.patch(f"/api/v1/notifications/{n2.id}/read", headers=headers_b).status_code
        == 404
    )
    assert (
        client.post(f"/api/v1/notifications/read-all?workspace_id={ws_a}", headers=headers_b).status_code
        == 403
    )


def test_notification_preferences_and_mandatory_security_alerts(client, db_session):
    user = register_user(client, "Pref Tester", "prefs@example.com", ws_name="Pref Org")
    ws_id = uuid.UUID(user["workspace_id"])
    uid = uuid.UUID(user["user_id"])
    headers = {settings.CSRF_HEADER_NAME: user["csrf_token"]}

    # 1. Default preferences are all enabled
    get_res = client.get("/api/v1/notifications/preferences")
    assert get_res.status_code == 200
    prefs = get_res.json()
    assert prefs["email_notifications"] is True
    assert prefs["in_app_notifications"] is True
    assert prefs["security_notifications"] is True

    # 2. Disable job alerts and attempt to disable security_notifications
    patch_res = client.patch(
        "/api/v1/notifications/preferences",
        json={
            "job_notifications": False,
            "email_notifications": False,
            "security_notifications": False,
        },
        headers=headers,
    )
    assert patch_res.status_code == 200
    updated = patch_res.json()
    assert updated["job_notifications"] is False
    assert updated["email_notifications"] is False
    # Mandatory security alerts cannot be silenced
    assert updated["security_notifications"] is True

    # 3. Job notification is suppressed when job_notifications=False
    suppressed = NotificationService.notify_user(
        db=db_session,
        workspace_id=ws_id,
        user_id=uid,
        notification_type=NotificationType.ETL_COMPLETED,
        title="Muted ETL",
        message="Should be suppressed",
    )
    assert suppressed is None

    # 4. Security notification STILL delivers despite preferences
    MockEmailProvider.clear_sent()
    sec_notif = NotificationService.notify_user(
        db=db_session,
        workspace_id=ws_id,
        user_id=uid,
        notification_type=NotificationType.SECURITY_EVENT,
        title="Security Warning",
        message="Brute force attempt blocked",
        severity=NotificationSeverity.WARNING,
        send_email=True,
    )
    assert sec_notif is not None
    assert len(MockEmailProvider.sent_messages) == 1

    # 5. Re-enable & mark all as read
    mark_all = client.post("/api/v1/notifications/read-all", headers=headers)
    assert mark_all.status_code == 200
    unread_after = client.get("/api/v1/notifications/unread-count")
    assert unread_after.status_code == 200
    assert unread_after.json()["unread_count"] == 0


def test_email_templates_escape_untrusted_html():
    xss_payload = '<script>alert("xss")</script>'
    subject, html_body, _ = render_email_template(
        "report_ready",
        {
            "title": xss_payload,
            "action_url": "javascript:alert(1)",
        },
    )
    assert "Report Ready:" in subject
    assert "<script>" not in html_body
    assert "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;" in html_body
    # Unsafe javascript: scheme stripped to '#'
    assert "javascript:alert(1)" not in html_body

