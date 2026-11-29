import uuid
from datetime import datetime, timedelta, timezone
import pytest
from app.core.config import settings
from app.db.models.audit_event import AuditEvent
from app.db.models.invitation import Invitation, InvitationStatus
from app.db.models.membership import Membership, MembershipRole
from app.db.models.resource import AnalysisResource
from app.db.models.workspace import Workspace


def register_user(client, name: str, email: str, password: str = "StrongPassword123!", ws_name: str = "Test Org", plan: str = "professional"):
    """Helper to register and obtain auth/csrf cookies."""
    payload = {
        "full_name": name,
        "email": email,
        "password": password,
        "workspace_name": ws_name,
    }
    if plan:
        payload["plan"] = plan
    resp = client.post(
        "/api/v1/auth/register",
        json=payload,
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
    csrf_token = resp.cookies.get(settings.CSRF_COOKIE_NAME)
    return csrf_token


# ==========================================
# 1. Workspace Access & Tenant Isolation
# ==========================================

def test_user_can_access_own_workspace(client):
    user_a = register_user(client, "Alice Smith", "alice@example.com", ws_name="Alice Corp")
    
    resp = client.get(f"/api/v1/workspaces/{user_a['workspace_id']}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Alice Corp"
    assert data["current_user_role"] == "OWNER"
    assert data["member_count"] == 1


def test_user_cannot_access_other_workspace_without_membership(client):
    user_a = register_user(client, "Alice Smith", "alice@example.com", ws_name="Alice Corp")
    
    # Register User B in new session
    client.cookies.clear()
    user_b = register_user(client, "Bob Jones", "bob@example.com", ws_name="Bob LLC")

    # Bob attempts to access Alice's workspace -> must return 404 (prevent tenant leakage)
    resp = client.get(f"/api/v1/workspaces/{user_a['workspace_id']}")
    assert resp.status_code == 404

    # Bob attempts to list members of Alice's workspace -> 404
    resp_members = client.get(f"/api/v1/workspaces/{user_a['workspace_id']}/members")
    assert resp_members.status_code == 404


def test_workspace_creation_with_owner_atomic(client, db_session):
    user_a = register_user(client, "Alice Smith", "alice@example.com")

    payload = {"name": "Second Workspace", "description": "Secondary analytics project"}
    resp = client.post(
        "/api/v1/workspaces",
        json=payload,
        headers={settings.CSRF_HEADER_NAME: user_a["csrf_token"]},
    )
    assert resp.status_code == 201
    data = resp.json()
    new_ws_id = uuid.UUID(data["id"])

    # Verify DB has 1 OWNER membership and 1 audit event
    membership = db_session.query(Membership).filter(
        Membership.workspace_id == new_ws_id,
        Membership.user_id == uuid.UUID(user_a["user_id"]),
    ).first()
    assert membership is not None
    assert membership.role == MembershipRole.OWNER

    audit = db_session.query(AuditEvent).filter(
        AuditEvent.workspace_id == new_ws_id,
        AuditEvent.action == "WORKSPACE_CREATED",
    ).first()
    assert audit is not None
    assert audit.actor_id == uuid.UUID(user_a["user_id"])


# ==========================================
# 2. RBAC Permissions & Role Boundaries
# ==========================================

def test_viewer_cannot_perform_unauthorized_mutations(client, db_session):
    # 1. Alice creates workspace as OWNER
    alice = register_user(client, "Alice", "alice@example.com", ws_name="Security Org")

    # 2. Create Viewer directly in DB
    client.cookies.clear()
    viewer = register_user(client, "Victor Viewer", "victor@example.com", ws_name="Victor Personal")

    # Add Victor to Alice's workspace as VIEWER
    db_session.add(
        Membership(
            id=uuid.uuid4(),
            user_id=uuid.UUID(viewer["user_id"]),
            workspace_id=uuid.UUID(alice["workspace_id"]),
            role=MembershipRole.VIEWER,
        )
    )
    db_session.commit()

    # Victor signs in
    login_user(client, "victor@example.com")
    csrf = client.cookies.get(settings.CSRF_COOKIE_NAME)

    # VIEWER can read
    read_resp = client.get(f"/api/v1/workspaces/{alice['workspace_id']}")
    assert read_resp.status_code == 200
    assert read_resp.json()["current_user_role"] == "VIEWER"

    members_resp = client.get(f"/api/v1/workspaces/{alice['workspace_id']}/members")
    assert members_resp.status_code == 200

    # VIEWER CANNOT update workspace settings -> 403
    up_resp = client.patch(
        f"/api/v1/workspaces/{alice['workspace_id']}",
        json={"name": "Hacked Workspace"},
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert up_resp.status_code == 403

    # VIEWER CANNOT invite members -> 403
    inv_resp = client.post(
        f"/api/v1/workspaces/{alice['workspace_id']}/invitations",
        json={"email": "newbie@example.com", "role": "MEMBER"},
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert inv_resp.status_code == 403

    # VIEWER CANNOT run state-changing analytics -> 403
    ana_resp = client.post(
        f"/api/v1/workspaces/{alice['workspace_id']}/analytics/run",
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert ana_resp.status_code == 403

    # VIEWER CANNOT view audit logs -> 403
    audit_resp = client.get(f"/api/v1/workspaces/{alice['workspace_id']}/audit-logs")
    assert audit_resp.status_code == 403


def test_member_cannot_grant_admin_or_invite(client, db_session):
    alice = register_user(client, "Alice", "alice@example.com", ws_name="Member Test Org")

    client.cookies.clear()
    member = register_user(client, "Mark Member", "mark@example.com", ws_name="Mark Personal")

    # Add Mark as MEMBER in Alice's workspace
    db_session.add(
        Membership(
            id=uuid.uuid4(),
            user_id=uuid.UUID(member["user_id"]),
            workspace_id=uuid.UUID(alice["workspace_id"]),
            role=MembershipRole.MEMBER,
        )
    )
    db_session.commit()

    login_user(client, "mark@example.com")
    csrf = client.cookies.get(settings.CSRF_COOKIE_NAME)

    # MEMBER CANNOT invite -> 403
    inv_resp = client.post(
        f"/api/v1/workspaces/{alice['workspace_id']}/invitations",
        json={"email": "friend@example.com", "role": "MEMBER"},
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert inv_resp.status_code == 403

    # MEMBER CANNOT update roles -> 403
    role_resp = client.patch(
        f"/api/v1/workspaces/{alice['workspace_id']}/members/{member['user_id']}",
        json={"role": "ADMIN"},
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert role_resp.status_code == 403

    # MEMBER CANNOT delete workspace -> 403
    del_resp = client.delete(
        f"/api/v1/workspaces/{alice['workspace_id']}",
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert del_resp.status_code == 403

    # But MEMBER CAN run analytics -> 200 OK
    run_resp = client.post(
        f"/api/v1/workspaces/{alice['workspace_id']}/analytics/run",
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert run_resp.status_code == 200


def test_admin_cannot_promote_self_to_owner_or_modify_owner(client, db_session):
    alice = register_user(client, "Alice", "alice@example.com", ws_name="Admin Test Org")

    client.cookies.clear()
    admin = register_user(client, "Adam Admin", "adam@example.com", ws_name="Adam Personal")

    # Add Adam as ADMIN in Alice's workspace
    db_session.add(
        Membership(
            id=uuid.uuid4(),
            user_id=uuid.UUID(admin["user_id"]),
            workspace_id=uuid.UUID(alice["workspace_id"]),
            role=MembershipRole.ADMIN,
        )
    )
    db_session.commit()

    login_user(client, "adam@example.com")
    csrf = client.cookies.get(settings.CSRF_COOKIE_NAME)

    # Admin CANNOT promote self to OWNER -> 403
    self_promote = client.patch(
        f"/api/v1/workspaces/{alice['workspace_id']}/members/{admin['user_id']}",
        json={"role": "OWNER"},
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert self_promote.status_code == 403

    # Admin CANNOT demote OWNER -> 403
    demote_owner = client.patch(
        f"/api/v1/workspaces/{alice['workspace_id']}/members/{alice['user_id']}",
        json={"role": "MEMBER"},
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert demote_owner.status_code == 403

    # Admin CANNOT remove OWNER -> 403
    remove_owner = client.delete(
        f"/api/v1/workspaces/{alice['workspace_id']}/members/{alice['user_id']}",
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert remove_owner.status_code == 403

    # Admin CANNOT delete workspace -> 403
    del_ws = client.delete(
        f"/api/v1/workspaces/{alice['workspace_id']}",
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert del_ws.status_code == 403

    # Admin CANNOT initiate ownership transfer -> 403
    transfer_resp = client.post(
        f"/api/v1/workspaces/{alice['workspace_id']}/transfer-ownership",
        json={"target_user_id": admin["user_id"]},
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert transfer_resp.status_code == 403


def test_admin_cannot_modify_or_remove_other_admin(client, db_session):
    alice = register_user(client, "Alice", "alice@example.com", ws_name="Multi-Admin Org")

    client.cookies.clear()
    admin1 = register_user(client, "Admin 1", "admin1@example.com")
    client.cookies.clear()
    admin2 = register_user(client, "Admin 2", "admin2@example.com")

    # Add both as ADMIN in Alice's workspace
    db_session.add(
        Membership(
            id=uuid.uuid4(),
            user_id=uuid.UUID(admin1["user_id"]),
            workspace_id=uuid.UUID(alice["workspace_id"]),
            role=MembershipRole.ADMIN,
        )
    )
    db_session.add(
        Membership(
            id=uuid.uuid4(),
            user_id=uuid.UUID(admin2["user_id"]),
            workspace_id=uuid.UUID(alice["workspace_id"]),
            role=MembershipRole.ADMIN,
        )
    )
    db_session.commit()

    # Log in as Admin 1
    login_user(client, "admin1@example.com")
    csrf = client.cookies.get(settings.CSRF_COOKIE_NAME)

    # Admin 1 cannot demote Admin 2 -> 403
    demote_resp = client.patch(
        f"/api/v1/workspaces/{alice['workspace_id']}/members/{admin2['user_id']}",
        json={"role": "VIEWER"},
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert demote_resp.status_code == 403

    # Admin 1 cannot remove Admin 2 -> 403
    remove_resp = client.delete(
        f"/api/v1/workspaces/{alice['workspace_id']}/members/{admin2['user_id']}",
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert remove_resp.status_code == 403


# ==========================================
# 3. Ownership Transfer Workflow
# ==========================================

def test_ownership_transfer_workflow_and_safeguards(client, db_session):
    alice = register_user(client, "Alice Owner", "alice@example.com", ws_name="Transfer Org")

    client.cookies.clear()
    bob = register_user(client, "Bob Candidate", "bob@example.com")

    # Add Bob as member
    db_session.add(
        Membership(
            id=uuid.uuid4(),
            user_id=uuid.UUID(bob["user_id"]),
            workspace_id=uuid.UUID(alice["workspace_id"]),
            role=MembershipRole.MEMBER,
        )
    )
    db_session.commit()

    # Switch back to Alice
    login_user(client, "alice@example.com")
    csrf = client.cookies.get(settings.CSRF_COOKIE_NAME)

    # 1. Alice transfers ownership to Bob -> 200 OK
    resp = client.post(
        f"/api/v1/workspaces/{alice['workspace_id']}/transfer-ownership",
        json={"target_user_id": bob["user_id"]},
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert resp.status_code == 200

    # Verify DB: Bob is now OWNER, Alice is now ADMIN
    bob_mem = db_session.query(Membership).filter(
        Membership.workspace_id == uuid.UUID(alice["workspace_id"]),
        Membership.user_id == uuid.UUID(bob["user_id"]),
    ).first()
    assert bob_mem.role == MembershipRole.OWNER

    alice_mem = db_session.query(Membership).filter(
        Membership.workspace_id == uuid.UUID(alice["workspace_id"]),
        Membership.user_id == uuid.UUID(alice["user_id"]),
    ).first()
    assert alice_mem.role == MembershipRole.ADMIN

    # Workspace owner_id is updated
    ws = db_session.query(Workspace).filter(Workspace.id == uuid.UUID(alice["workspace_id"])).first()
    assert ws.owner_id == uuid.UUID(bob["user_id"])

    # 2. Alice tries to transfer again -> must fail with 403 (she is now ADMIN)
    retry_resp = client.post(
        f"/api/v1/workspaces/{alice['workspace_id']}/transfer-ownership",
        json={"target_user_id": alice["user_id"]},
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert retry_resp.status_code == 403

    # 3. Log in as Bob and test invalid transfer targets
    client.cookies.clear()
    login_user(client, "bob@example.com")
    bob_csrf = client.cookies.get(settings.CSRF_COOKIE_NAME)

    # Transfer to self -> 400 Bad Request
    self_transfer = client.post(
        f"/api/v1/workspaces/{alice['workspace_id']}/transfer-ownership",
        json={"target_user_id": bob["user_id"]},
        headers={settings.CSRF_HEADER_NAME: bob_csrf},
    )
    assert self_transfer.status_code == 400

    # Transfer to non-member random UUID -> 404
    non_member_transfer = client.post(
        f"/api/v1/workspaces/{alice['workspace_id']}/transfer-ownership",
        json={"target_user_id": str(uuid.uuid4())},
        headers={settings.CSRF_HEADER_NAME: bob_csrf},
    )
    assert non_member_transfer.status_code == 404


# ==========================================
# 4. Invitation Lifecycle & Security
# ==========================================

def test_invitation_lifecycle_success(client, db_session):
    alice = register_user(client, "Alice", "alice@example.com", ws_name="Invite Org")

    # Alice creates invitation for Bob
    inv_resp = client.post(
        f"/api/v1/workspaces/{alice['workspace_id']}/invitations",
        json={"email": "bob@invitee.com", "role": "MEMBER"},
        headers={settings.CSRF_HEADER_NAME: alice["csrf_token"]},
    )
    assert inv_resp.status_code == 201
    data = inv_resp.json()
    token = data["dev_invitation_token"]
    assert token is not None

    # Inspect preview
    preview_resp = client.get(f"/api/v1/invitations/{token}")
    assert preview_resp.status_code == 200
    pdata = preview_resp.json()
    assert pdata["workspace_name"] == "Invite Org"
    assert pdata["invited_email"] == "bob@invitee.com"
    assert pdata["role"] == "MEMBER"
    assert not pdata["is_expired"]

    # Bob registers and signs in
    client.cookies.clear()
    bob = register_user(client, "Bob Invitee", "bob@invitee.com")

    # Bob accepts invitation
    accept_resp = client.post(
        f"/api/v1/invitations/{token}/accept",
        headers={settings.CSRF_HEADER_NAME: bob["csrf_token"]},
    )
    assert accept_resp.status_code == 200
    assert accept_resp.json()["role"] == "MEMBER"

    # Verify Bob has membership
    memberships = db_session.query(Membership).filter(
        Membership.workspace_id == uuid.UUID(alice["workspace_id"]),
        Membership.user_id == uuid.UUID(bob["user_id"]),
    ).all()
    assert len(memberships) == 1
    assert memberships[0].role == MembershipRole.MEMBER


def test_invitation_cannot_be_accepted_by_different_user(client):
    alice = register_user(client, "Alice", "alice@example.com")

    inv_resp = client.post(
        f"/api/v1/workspaces/{alice['workspace_id']}/invitations",
        json={"email": "target@example.com", "role": "MEMBER"},
        headers={settings.CSRF_HEADER_NAME: alice["csrf_token"]},
    )
    token = inv_resp.json()["dev_invitation_token"]

    # Intruder Eve registers
    client.cookies.clear()
    eve = register_user(client, "Eve Attacker", "eve@attacker.com")

    # Eve tries to accept target's invitation -> 403 Forbidden
    accept_resp = client.post(
        f"/api/v1/invitations/{token}/accept",
        headers={settings.CSRF_HEADER_NAME: eve["csrf_token"]},
    )
    assert accept_resp.status_code == 403


def test_invitation_cannot_be_accepted_twice(client):
    alice = register_user(client, "Alice", "alice@example.com")

    inv_resp = client.post(
        f"/api/v1/workspaces/{alice['workspace_id']}/invitations",
        json={"email": "sam@example.com", "role": "VIEWER"},
        headers={settings.CSRF_HEADER_NAME: alice["csrf_token"]},
    )
    token = inv_resp.json()["dev_invitation_token"]

    client.cookies.clear()
    sam = register_user(client, "Sam", "sam@example.com")

    # First accept -> 200
    r1 = client.post(
        f"/api/v1/invitations/{token}/accept",
        headers={settings.CSRF_HEADER_NAME: sam["csrf_token"]},
    )
    assert r1.status_code == 200

    # Second accept -> 400 Bad Request
    r2 = client.post(
        f"/api/v1/invitations/{token}/accept",
        headers={settings.CSRF_HEADER_NAME: sam["csrf_token"]},
    )
    assert r2.status_code == 400
    assert "already been accepted" in r2.json()["detail"].lower()


def test_invitation_cannot_be_accepted_after_revocation(client):
    alice = register_user(client, "Alice", "alice@example.com")

    inv_resp = client.post(
        f"/api/v1/workspaces/{alice['workspace_id']}/invitations",
        json={"email": "dan@example.com", "role": "MEMBER"},
        headers={settings.CSRF_HEADER_NAME: alice["csrf_token"]},
    )
    token = inv_resp.json()["dev_invitation_token"]
    inv_id = inv_resp.json()["invitation"]["id"]

    # Alice revokes invitation
    rev_resp = client.delete(
        f"/api/v1/workspaces/{alice['workspace_id']}/invitations/{inv_id}",
        headers={settings.CSRF_HEADER_NAME: alice["csrf_token"]},
    )
    assert rev_resp.status_code == 200

    # Dan attempts to accept
    client.cookies.clear()
    dan = register_user(client, "Dan", "dan@example.com")

    acc_resp = client.post(
        f"/api/v1/invitations/{token}/accept",
        headers={settings.CSRF_HEADER_NAME: dan["csrf_token"]},
    )
    assert acc_resp.status_code == 400
    assert "revoked" in acc_resp.json()["detail"].lower()


def test_invitation_cannot_be_accepted_after_expiration(client, db_session):
    alice = register_user(client, "Alice", "alice@example.com")

    inv_resp = client.post(
        f"/api/v1/workspaces/{alice['workspace_id']}/invitations",
        json={"email": "fay@example.com", "role": "MEMBER"},
        headers={settings.CSRF_HEADER_NAME: alice["csrf_token"]},
    )
    token = inv_resp.json()["dev_invitation_token"]
    inv_id = uuid.UUID(inv_resp.json()["invitation"]["id"])

    # Manually expire in DB
    db_session.query(Invitation).filter(Invitation.id == inv_id).update(
        {"expires_at": datetime.now(timezone.utc) - timedelta(days=2)}
    )
    db_session.commit()

    client.cookies.clear()
    fay = register_user(client, "Fay", "fay@example.com")

    acc_resp = client.post(
        f"/api/v1/invitations/{token}/accept",
        headers={settings.CSRF_HEADER_NAME: fay["csrf_token"]},
    )
    assert acc_resp.status_code == 400
    assert "expired" in acc_resp.json()["detail"].lower()


def test_cannot_invite_with_owner_role(client):
    alice = register_user(client, "Alice", "alice@example.com")

    inv_resp = client.post(
        f"/api/v1/workspaces/{alice['workspace_id']}/invitations",
        json={"email": "invalid@example.com", "role": "OWNER"},
        headers={settings.CSRF_HEADER_NAME: alice["csrf_token"]},
    )
    # Pydantic validator blocks OWNER role
    assert inv_resp.status_code == 422


# ==========================================
# 5. Cross-Tenant Resource Isolation
# ==========================================

def test_cross_tenant_resource_isolation(client):
    # Org Alpha creates resource
    alpha_owner = register_user(client, "Alpha", "alpha@tenant.com", ws_name="Alpha Tenant")
    res_a = client.post(
        f"/api/v1/workspaces/{alpha_owner['workspace_id']}/resources",
        json={"name": "alpha_customer_churn_lakehouse", "resource_type": "analysis"},
        headers={settings.CSRF_HEADER_NAME: alpha_owner["csrf_token"]},
    )
    assert res_a.status_code == 201
    resource_a_id = res_a.json()["id"]

    # Org Beta
    client.cookies.clear()
    beta_owner = register_user(client, "Beta", "beta@tenant.com", ws_name="Beta Tenant")

    # 1. Beta attempts to access resource A through Alpha's workspace route -> 404 (no access to Alpha)
    r1 = client.get(f"/api/v1/workspaces/{alpha_owner['workspace_id']}/resources/{resource_a_id}")
    assert r1.status_code == 404

    # 2. Beta attempts to access resource A through Beta's workspace route -> 404 (not in Beta's workspace)
    r2 = client.get(f"/api/v1/workspaces/{beta_owner['workspace_id']}/resources/{resource_a_id}")
    assert r2.status_code == 404


# ==========================================
# 6. Workspace Deletion Cascade
# ==========================================

def test_workspace_deletion_cascade_safeguards(client, db_session):
    alice = register_user(client, "Alice", "alice@example.com", ws_name="Doomed Org")

    # Create resource in workspace
    client.post(
        f"/api/v1/workspaces/{alice['workspace_id']}/resources",
        json={"name": "temporary_dataset"},
        headers={settings.CSRF_HEADER_NAME: alice["csrf_token"]},
    )

    # Delete workspace
    del_resp = client.delete(
        f"/api/v1/workspaces/{alice['workspace_id']}",
        headers={settings.CSRF_HEADER_NAME: alice["csrf_token"]},
    )
    assert del_resp.status_code == 200

    ws_uuid = uuid.UUID(alice["workspace_id"])

    # Verify DB records deleted
    assert db_session.query(Workspace).filter(Workspace.id == ws_uuid).first() is None
    assert db_session.query(Membership).filter(Membership.workspace_id == ws_uuid).first() is None
    assert db_session.query(AnalysisResource).filter(AnalysisResource.workspace_id == ws_uuid).first() is None


# ==========================================
# 7. Audit Logging Secrets Sanitization
# ==========================================

def test_audit_logs_do_not_expose_secrets(client, db_session):
    alice = register_user(client, "Alice", "alice@example.com", ws_name="Audit Audit Org")

    logs_resp = client.get(f"/api/v1/workspaces/{alice['workspace_id']}/audit-logs")
    assert logs_resp.status_code == 200
    data = logs_resp.json()
    assert data["total"] >= 1

    # Check database records
    events = db_session.query(AuditEvent).filter(
        AuditEvent.workspace_id == uuid.UUID(alice["workspace_id"])
    ).all()
    for ev in events:
        if ev.event_metadata:
            meta_str = str(ev.event_metadata).lower()
            assert "password" not in meta_str
            assert "secret" not in meta_str
            assert "token_hash" not in meta_str


# ==========================================
# 8. Unauthenticated Access Denial
# ==========================================

def test_unauthenticated_requests_rejected(client):
    client.cookies.clear()

    # Workspaces list -> 401
    r1 = client.get("/api/v1/workspaces")
    assert r1.status_code == 401

    # Workspace creation -> 401
    r2 = client.post("/api/v1/workspaces", json={"name": "Unauthorized"})
    assert r2.status_code == 401

    # Workspace details -> 401
    r3 = client.get(f"/api/v1/workspaces/{uuid.uuid4()}")
    assert r3.status_code == 401
