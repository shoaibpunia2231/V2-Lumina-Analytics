from datetime import datetime, timedelta, timezone
import uuid
from typing import Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.security import (
    get_password_hash,
    verify_password,
    generate_session_token,
    hash_session_token,
    password_needs_rehash,
    run_dummy_password_check,
)
from app.db.models.user import User
from app.db.models.password_reset import PasswordResetToken
from app.db.models.session import UserSession
from app.db.models.billing import WorkspaceSubscription, SubscriptionStatus
from app.schemas.auth import UserRegisterRequest
from app.services.workspace_service import create_workspace_for_user
from app.services.billing.entitlement_service import EntitlementService


def register_new_user(
    db: Session,
    reg_data: UserRegisterRequest,
) -> User:
    """
    Registers a new user and creates their default workspace and owner membership
    in an atomic transaction.
    """
    # 1. Check existing email
    normalized_email = reg_data.email.strip().lower()
    existing_user = db.execute(
        select(User).where(User.email == normalized_email)
    ).scalar_one_or_none()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email address already exists.",
        )

    # 2. Hash password
    hashed_pwd = get_password_hash(reg_data.password)

    # 3. Create User record
    new_user = User(
        id=uuid.uuid4(),
        full_name=reg_data.full_name.strip(),
        email=normalized_email,
        hashed_password=hashed_pwd,
        account_status="active",
        is_email_verified=False,
    )
    try:
        with db.begin_nested():
            db.add(new_user)
    except IntegrityError:
        # Lost a race against a concurrent registration for the same address.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email address already exists.",
        )

    # 4. Provision initial workspace & membership
    ws = create_workspace_for_user(
        db=db,
        user=new_user,
        name=reg_data.workspace_name,
    )

    # 5. Provision initial plan subscription. Paid plans need a checkout; only the
    #    development/test mock billing provider may grant them at registration.
    plan_slug = (reg_data.plan or "starter").strip().lower()
    if settings.is_production or (settings.BILLING_PROVIDER or "mock").lower() != "mock":
        plan_slug = "starter"
    plan = EntitlementService.get_plan_by_slug(db, plan_slug) or EntitlementService.get_plan_by_slug(db, "starter")
    if plan:
        now = datetime.now(timezone.utc)
        sub = WorkspaceSubscription(
            id=uuid.uuid4(),
            workspace_id=ws.id,
            plan_id=plan.id,
            provider="mock",
            provider_subscription_id=f"sub_reg_{ws.id.hex[:12]}",
            status=SubscriptionStatus.ACTIVE.value,
            current_period_start=now,
            current_period_end=now + timedelta(days=30),
            cancel_at_period_end=False,
        )
        db.add(sub)

    db.commit()
    db.refresh(new_user)
    return new_user


def authenticate_user(
    db: Session,
    email: str,
    password: str,
) -> User:
    """
    Authenticates user credentials against the database.
    Returns User if valid, raises HTTPException(401) on failure.
    """
    normalized_email = email.strip().lower()
    user = db.execute(
        select(User).where(User.email == normalized_email)
    ).scalar_one_or_none()

    if not user:
        run_dummy_password_check(password)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if user.account_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is currently inactive or suspended.",
        )

    # Transparently move legacy bcrypt accounts to Argon2id.
    if password_needs_rehash(user.hashed_password):
        user.hashed_password = get_password_hash(password)
        db.commit()

    return user


def create_user_session(
    db: Session,
    user_id: uuid.UUID,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    remember_me: bool = True,
) -> Tuple[str, UserSession]:
    """
    Creates a new persistent session for a user.
    Returns (raw_session_token, session_model).
    """
    raw_token = generate_session_token()
    token_hash = hash_session_token(raw_token)
    lifetime = settings.SESSION_EXPIRE_SECONDS if remember_me else settings.SESSION_EXPIRE_SECONDS_SHORT
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=lifetime)

    session = UserSession(
        id=uuid.uuid4(),
        user_id=user_id,
        token_hash=token_hash,
        expires_at=expires_at,
        is_revoked=False,
        ip_address=ip_address[:45] if ip_address else None,
        user_agent=user_agent[:512] if user_agent else None,
        last_accessed_at=datetime.now(timezone.utc),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return raw_token, session


def get_user_from_session_token(
    db: Session,
    raw_token: str,
) -> Optional[User]:
    """
    Resolves an active User from a raw session token.
    Validates token hash, expiration, and revocation status.
    Updates last_accessed_at timestamp.
    """
    if not raw_token:
        return None

    token_hash = hash_session_token(raw_token)
    now = datetime.now(timezone.utc)

    session = db.execute(
        select(UserSession).where(
            UserSession.token_hash == token_hash,
            UserSession.is_revoked == False,
            UserSession.expires_at > now,
        )
    ).scalar_one_or_none()

    if not session:
        return None

    # Update touch timestamp
    session.last_accessed_at = now
    db.commit()

    # Load associated user
    user = db.execute(
        select(User).where(User.id == session.user_id)
    ).scalar_one_or_none()

    if not user or user.account_status != "active":
        return None

    return user


def revoke_session_token(
    db: Session,
    raw_token: str,
) -> bool:
    """
    Revokes an active session by token.
    """
    if not raw_token:
        return False

    token_hash = hash_session_token(raw_token)
    session = db.execute(
        select(UserSession).where(
            UserSession.token_hash == token_hash,
            UserSession.is_revoked == False,
        )
    ).scalar_one_or_none()

    if session:
        session.is_revoked = True
        db.commit()
        return True
    return False


def revoke_all_user_sessions(db: Session, user_id: uuid.UUID) -> int:
    """Signs the user out everywhere. The caller commits."""
    result = db.execute(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.is_revoked == False)
        .values(is_revoked=True)
    )
    return int(result.rowcount or 0)


# At most this many reset emails per account within one token lifetime.
_MAX_ACTIVE_RESET_TOKENS = 3


def issue_password_reset(db: Session, email: str, ip_address: Optional[str] = None) -> Optional[Tuple[User, str]]:
    """
    Creates a single-use reset token. Returns (user, raw_token), or None when no email
    should be sent; callers must not expose the difference to the client.
    """
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if not user or user.account_status != "active":
        return None

    now = datetime.now(timezone.utc)
    lifetime = timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES)
    recent = db.scalar(
        select(func.count(PasswordResetToken.id)).where(
            PasswordResetToken.user_id == user.id, PasswordResetToken.created_at > now - lifetime
        )
    )
    if (recent or 0) >= _MAX_ACTIVE_RESET_TOKENS:
        return None

    raw_token = generate_session_token()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_session_token(raw_token),
            expires_at=now + lifetime,
            ip_address=ip_address[:45] if ip_address else None,
        )
    )
    db.commit()
    return user, raw_token


def reset_password_with_token(db: Session, raw_token: str, new_password: str) -> User:
    """
    Consumes a reset token, stores the new password and revokes every session.
    Unknown, expired and already used tokens are indistinguishable to the caller.
    """
    now = datetime.now(timezone.utc)
    # The conditional UPDATE makes consumption atomic: two parallel requests cannot both win.
    user_id = db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.token_hash == hash_session_token(raw_token),
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
        .values(used_at=now)
        .returning(PasswordResetToken.user_id)
    ).scalar_one_or_none()
    user = db.get(User, user_id) if user_id else None
    if not user or user.account_status != "active":
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This password reset link is invalid or has expired. Please request a new one.",
        )

    user.hashed_password = get_password_hash(new_password)
    db.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=now)
    )
    revoke_all_user_sessions(db, user.id)
    db.commit()
    return user
