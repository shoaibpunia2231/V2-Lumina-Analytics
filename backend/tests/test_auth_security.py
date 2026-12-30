"""Password policy, Argon2id migration, session lifetime, password reset and origin checks."""
import re
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import pytest
from sqlalchemy import select

from app.core.config import Settings, settings
from app.core.passwords import password_policy_error
from app.core.security import get_password_hash, hash_session_token, verify_password
from app.db.models.billing import Plan, WorkspaceSubscription
from app.db.models.notification import Notification
from app.db.models.password_reset import PasswordResetToken
from app.db.models.session import UserSession
from app.db.models.user import User
from app.services.email.providers import MockEmailProvider

GOOD = "Lakehouse-River-42"
NEW = "orbit velvet canyon ninety"


def _register(client, email="owner@example.com", password=GOOD, **extra):
    return client.post(
        "/api/v1/auth/register", json={"full_name": "Test Owner", "email": email, "password": password, **extra}
    )


def _login(client, email="owner@example.com", password=GOOD, **extra):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password, **extra})


def _reset_token() -> str:
    message, _ = MockEmailProvider.sent_messages[-1]
    return re.search(r"/reset-password#token=([\w-]+)", message.text_body).group(1)


@pytest.mark.parametrize(
    "password",
    ["Short1!", "elevenchars", "Password123!", "P@ssw0rd2024", "123456789012", "qwertyuiop123", "aaaaaaaaaaaaa",
     "abcabcabcabc", "iloveyou!!!!2025", "Welcome12345", "x" * 257],
)
def test_weak_passwords_rejected(password):
    assert password_policy_error(password)


@pytest.mark.parametrize(
    "password", ["alllowercaseletters", NEW, "k9Zq#vLw2!pXe7Rt", "x7" + "pq9mz" * 50, "пароль длинный и свой"]
)
def test_long_passwords_accepted_without_composition_rules(password):
    assert password_policy_error(password) is None


def test_password_must_not_be_email_or_name(client):
    assert _register(client, email="margaret.hamilton@example.com", password="margaret.hamilton").status_code == 422
    assert password_policy_error("TestOwner2024!!", full_name="Test Owner")


def test_validation_error_does_not_echo_password(client):
    resp = _register(client, password="hunter2abc")
    assert resp.status_code == 422
    assert "hunter2abc" not in resp.text
    assert "at least 12 characters" in resp.json()["errors"][0]["msg"]


def test_passwords_are_argon2id_without_truncation(client, db_session):
    long_a, long_b = "p7" * 60 + "A", "p7" * 60 + "B"
    assert _register(client, password=long_a).status_code == 201
    stored = db_session.scalar(select(User.hashed_password).where(User.email == "owner@example.com"))
    assert stored.startswith("$argon2id$") and long_a not in stored
    assert _login(client, password=long_b).status_code == 401
    assert _login(client, password=long_a).status_code == 200


def test_legacy_bcrypt_account_signs_in_and_is_upgraded(client, db_session):
    _register(client)
    user = db_session.scalar(select(User).where(User.email == "owner@example.com"))
    user.hashed_password = bcrypt.hashpw(b"legacy-pw", bcrypt.gensalt(4)).decode()
    db_session.commit()
    assert _login(client, password="wrong").status_code == 401
    assert _login(client, password="legacy-pw").status_code == 200
    db_session.refresh(user)
    assert user.hashed_password.startswith("$argon2id$")
    assert _login(client, password="legacy-pw").status_code == 200


def test_malformed_hash_never_verifies():
    assert not verify_password("x", "plaintext")
    assert not verify_password("x", "$argon2id$broken")
    assert verify_password(NEW, get_password_hash(NEW))


def test_login_error_is_identical_for_unknown_email_and_wrong_password(client):
    _register(client)
    wrong, unknown = _login(client, password="not-the-password"), _login(client, email="nobody@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["detail"] == unknown.json()["detail"] == "Invalid email or password."


def test_unknown_email_still_performs_password_hashing(client, monkeypatch):
    calls = []
    monkeypatch.setattr("app.services.auth_service.run_dummy_password_check", calls.append)
    _login(client, email="nobody@example.com")
    assert len(calls) == 1


def test_suspended_account_cannot_sign_in_or_use_session(client, db_session):
    _register(client)
    db_session.query(User).filter(User.email == "owner@example.com").update({"account_status": "suspended"})
    db_session.commit()
    assert client.get("/api/v1/auth/me").status_code == 401
    assert _login(client).status_code == 403


@pytest.mark.parametrize("remember,seconds", [(True, "SESSION_EXPIRE_SECONDS"), (False, "SESSION_EXPIRE_SECONDS_SHORT")])
def test_remember_me_controls_cookie_and_server_expiry(client, db_session, remember, seconds):
    _register(client)
    resp = _login(client, remember_me=remember)
    cookie = next(c for c in resp.headers.get_list("set-cookie") if c.startswith(settings.SESSION_COOKIE_NAME))
    assert "HttpOnly" in cookie and "samesite=lax" in cookie.lower()
    assert ("Max-Age" in cookie) is remember
    session = db_session.scalar(
        select(UserSession).where(UserSession.token_hash == hash_session_token(resp.cookies[settings.SESSION_COOKIE_NAME]))
    )
    remaining = (session.expires_at - datetime.now(timezone.utc)).total_seconds()
    assert abs(remaining - getattr(settings, seconds)) < 60


def test_login_revokes_previous_session(client):
    old = _register(client).cookies[settings.SESSION_COOKIE_NAME]
    _login(client)
    client.cookies.clear()
    client.cookies.set(settings.SESSION_COOKIE_NAME, old)
    assert client.get("/api/v1/auth/me").status_code == 401


def test_profile_and_login_do_not_create_welcome_notifications(client, db_session):
    _register(client)
    before = db_session.query(Notification).count()
    client.get("/api/v1/auth/me")
    _login(client)
    assert db_session.query(Notification).count() == before
    assert len(MockEmailProvider.sent_messages) == 1


def test_forgot_password_response_does_not_reveal_accounts(client):
    _register(client)
    MockEmailProvider.clear_sent()
    known = client.post("/api/v1/auth/forgot-password", json={"email": "Owner@Example.com"})
    assert len(MockEmailProvider.sent_messages) == 1
    unknown = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})
    assert len(MockEmailProvider.sent_messages) == 1
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()
    assert known.json()["email_delivery_enabled"] is False


def test_password_reset_is_single_use_and_revokes_sessions(client, db_session):
    session_cookie = _register(client).cookies[settings.SESSION_COOKIE_NAME]
    client.post("/api/v1/auth/forgot-password", json={"email": "owner@example.com"})
    token = _reset_token()
    row = db_session.scalar(select(PasswordResetToken))
    assert row.token_hash == hash_session_token(token)

    weak = client.post("/api/v1/auth/reset-password", json={"token": token, "password": "Password123!"})
    assert weak.status_code == 422
    done = client.post("/api/v1/auth/reset-password", json={"token": token, "password": NEW})
    assert done.status_code == 200

    client.cookies.clear()
    client.cookies.set(settings.SESSION_COOKIE_NAME, session_cookie)
    assert client.get("/api/v1/auth/me").status_code == 401
    client.cookies.clear()
    assert client.post("/api/v1/auth/reset-password", json={"token": token, "password": NEW + "x"}).status_code == 400
    assert _login(client).status_code == 401
    assert _login(client, password=NEW).status_code == 200


def test_reset_invalidates_other_tokens_and_expired_or_forged_ones_fail(client, db_session):
    _register(client)
    tokens = []
    for _ in range(2):
        client.post("/api/v1/auth/forgot-password", json={"email": "owner@example.com"})
        tokens.append(_reset_token())
    db_session.query(PasswordResetToken).filter_by(token_hash=hash_session_token(tokens[0])).update(
        {"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)}
    )
    db_session.commit()

    def reset(token):
        return client.post("/api/v1/auth/reset-password", json={"token": token, "password": NEW}).status_code

    assert reset(tokens[0]) == 400
    assert reset("f" * 43) == 400
    client.post("/api/v1/auth/forgot-password", json={"email": "owner@example.com"})
    third = _reset_token()
    assert reset(tokens[1]) == 200
    assert reset(third) == 400


def test_reset_emails_are_capped_per_account(client):
    _register(client)
    MockEmailProvider.clear_sent()
    for _ in range(6):
        client.post("/api/v1/auth/forgot-password", json={"email": "owner@example.com"})
    assert len(MockEmailProvider.sent_messages) == 3


def test_csrf_not_bypassed_by_local_looking_origin(client):
    _register(client)
    for origin in ("http://localhost:3000", "https://localhost.attacker.example", "https://evil.example/?192.168."):
        assert client.post("/api/v1/auth/logout", headers={"Origin": origin}).status_code == 403
    assert client.post("/api/v1/auth/logout", headers={settings.CSRF_HEADER_NAME: "forged"}).status_code == 403


def test_cors_rejects_unknown_origin(client):
    for origin in ("https://evil.example", "http://localhost.evil.example"):
        resp = client.get("/health", headers={"Origin": origin})
        assert "access-control-allow-origin" not in resp.headers


def test_paid_plan_not_granted_at_registration_with_real_billing(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "BILLING_PROVIDER", "stripe")
    ws_id = _register(client, plan="enterprise").json()["workspaces"][0]["id"]
    slug = db_session.scalar(
        select(Plan.slug).join(WorkspaceSubscription, WorkspaceSubscription.plan_id == Plan.id)
        .where(WorkspaceSubscription.workspace_id == uuid.UUID(ws_id))
    )
    assert slug == "starter"


def _prod(**overrides):
    base = dict(
        ENVIRONMENT="production", DEBUG=False, SESSION_COOKIE_SECURE=True, SESSION_SECRET_KEY="a1" * 32,
        CSRF_SECRET_KEY="b2" * 32, DATABASE_URL="postgresql://app:x9@db/lumina",
        CORS_ORIGINS="https://app.example.com", FRONTEND_BASE_URL="https://app.example.com",
    )
    return Settings(**{**base, **overrides})


def test_production_config_accepts_real_values_and_rejects_template_placeholders():
    _prod().validate_production_config()
    for field, value in {
        "SESSION_SECRET_KEY": "CHANGE_THIS_TO_A_UNIQUE_64_CHARACTER_RANDOM_SECRET_KEY",
        "DATABASE_URL": "postgresql://postgres:CHANGE_ME@localhost/lumina",
        "FRONTEND_BASE_URL": "http://localhost:3000",
    }.items():
        with pytest.raises(ValueError, match=field):
            _prod(**{field: value}).validate_production_config()


def test_runtime_config_reports_missing_required_values():
    with pytest.raises(ValueError, match="DATABASE_URL"):
        Settings(DATABASE_URL="").validate_runtime_config()
    with pytest.raises(ValueError, match="SMTP_HOST"):
        Settings(EMAIL_PROVIDER="smtp", SMTP_HOST=None).validate_runtime_config()
