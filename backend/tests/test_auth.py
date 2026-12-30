from datetime import datetime, timedelta, timezone
import pytest
from app.core.config import settings
from app.core.security import hash_session_token
from app.db.models.session import UserSession
from app.db.models.user import User


def test_user_registration_success(client):
    payload = {
        "full_name": "Dr. Sarah Connor",
        "email": "sarah.connor@example.com",
        "password": "StrongPassword123!",
        "workspace_name": "Cyberdyne Research",
    }
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201

    data = response.json()
    assert data["user"]["email"] == "sarah.connor@example.com"
    assert data["user"]["full_name"] == "Dr. Sarah Connor"
    assert data["user"]["account_status"] == "active"
    assert len(data["workspaces"]) == 1
    assert data["workspaces"][0]["name"] == "Cyberdyne Research"
    assert data["workspaces"][0]["role"] == "OWNER"

    # Verify cookies
    cookies = response.cookies
    assert settings.SESSION_COOKIE_NAME in cookies
    assert settings.CSRF_COOKIE_NAME in cookies


def test_user_registration_duplicate_email(client):
    payload = {
        "full_name": "First User",
        "email": "duplicate@example.com",
        "password": "StrongPassword123!",
    }
    r1 = client.post("/api/v1/auth/register", json=payload)
    assert r1.status_code == 201

    r2 = client.post("/api/v1/auth/register", json=payload)
    assert r2.status_code == 409
    assert "already exists" in r2.json()["detail"].lower()


def test_user_registration_validation(client):
    # Short password
    r1 = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Test", "email": "valid@test.com", "password": "short"},
    )
    assert r1.status_code == 422

    # Invalid email
    r2 = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Test", "email": "not-an-email", "password": "StrongPassword123!"},
    )
    assert r2.status_code == 422


def test_user_login_success_and_rotation(client):
    # 1. Register
    reg_payload = {
        "full_name": "John Doe",
        "email": "john.doe@example.com",
        "password": "SecretPassword123!",
    }
    reg_resp = client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_resp.status_code == 201
    initial_session_cookie = reg_resp.cookies.get(settings.SESSION_COOKIE_NAME)

    # 2. Login
    login_payload = {
        "email": "john.doe@example.com",
        "password": "SecretPassword123!",
    }
    login_resp = client.post("/api/v1/auth/login", json=login_payload)
    assert login_resp.status_code == 200
    rotated_session_cookie = login_resp.cookies.get(settings.SESSION_COOKIE_NAME)

    # Session cookie must be rotated
    assert rotated_session_cookie is not None
    assert rotated_session_cookie != initial_session_cookie


def test_user_login_invalid_credentials(client):
    # Non-existent user
    r1 = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "wrongpassword"},
    )
    assert r1.status_code == 401

    # Register user
    client.post(
        "/api/v1/auth/register",
        json={"full_name": "Alice", "email": "alice@example.com", "password": "CorrectPassword123!"},
    )
    # Wrong password
    r2 = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword999!"},
    )
    assert r2.status_code == 401


def test_get_me_authenticated(client):
    # Register to set session cookie
    client.post(
        "/api/v1/auth/register",
        json={"full_name": "Me User", "email": "me@example.com", "password": "Lakehouse-River-42"},
    )

    me_resp = client.get("/api/v1/auth/me")
    assert me_resp.status_code == 200
    data = me_resp.json()
    assert data["user"]["email"] == "me@example.com"
    assert len(data["workspaces"]) == 1


def test_get_me_unauthenticated(client):
    # Clear client cookies
    client.cookies.clear()
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401


def test_logout_with_csrf_protection(client):
    # 1. Register to obtain cookies
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Logout Tester", "email": "logout@example.com", "password": "Lakehouse-River-42"},
    )
    csrf_token = reg_resp.cookies.get(settings.CSRF_COOKIE_NAME)
    assert csrf_token is not None

    # 2. Attempt logout WITHOUT CSRF header -> must fail with 403
    fail_resp = client.post("/api/v1/auth/logout")
    assert fail_resp.status_code == 403

    # 3. Attempt logout WITH correct CSRF header -> must succeed with 200
    success_resp = client.post(
        "/api/v1/auth/logout",
        headers={settings.CSRF_HEADER_NAME: csrf_token},
    )
    assert success_resp.status_code == 200

    # 4. Subsequent request with old session should now be rejected (session revoked)
    me_resp = client.get("/api/v1/auth/me")
    assert me_resp.status_code == 401


def test_expired_session(client, db_session):
    # Register
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Expire User", "email": "expire@example.com", "password": "Lakehouse-River-42"},
    )
    session_cookie = reg_resp.cookies.get(settings.SESSION_COOKIE_NAME)
    token_hash = hash_session_token(session_cookie)

    # Manually expire the session in DB
    db_session.query(UserSession).filter(UserSession.token_hash == token_hash).update(
        {"expires_at": datetime.now(timezone.utc) - timedelta(days=1)}
    )
    db_session.commit()

    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401


def test_cors_preflight(client):
    response = client.options(
        "/api/v1/auth/me",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert response.headers.get("access-control-allow-credentials") == "true"
