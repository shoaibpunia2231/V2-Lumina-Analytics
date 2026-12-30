import hashlib
import hmac
import secrets

import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# Argon2id at OWASP's 19 MiB profile (one extra pass): keeps concurrent sign-ins memory-safe.
_hasher = PasswordHasher(time_cost=3, memory_cost=19456, parallelism=1)

# Verified against when an account does not exist, so that unknown and known
# emails cost the same time at sign-in.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(32))


def get_password_hash(password: str) -> str:
    """Hash a password with Argon2id (salted, no length truncation)."""
    return _hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against an Argon2id hash or a legacy bcrypt hash."""
    if hashed_password.startswith("$argon2"):
        try:
            return _hasher.verify(hashed_password, plain_password)
        except (VerificationError, InvalidHashError):
            return False
    if hashed_password.startswith(("$2a$", "$2b$", "$2y$")):
        # Accounts created before the Argon2id migration: bcrypt only used 72 bytes.
        try:
            return bcrypt.checkpw(plain_password[:72].encode("utf-8")[:72], hashed_password.encode("ascii"))
        except ValueError:
            return False
    return False


def password_needs_rehash(hashed_password: str) -> bool:
    """True for legacy bcrypt hashes and for Argon2id hashes with outdated parameters."""
    if not hashed_password.startswith("$argon2id$"):
        return True
    return _hasher.check_needs_rehash(hashed_password)


def run_dummy_password_check(plain_password: str) -> None:
    """Spend the same work as a real verification (prevents account enumeration by timing)."""
    verify_password(plain_password, _DUMMY_HASH)


def generate_session_token() -> str:
    """Generate a high-entropy cryptographically random token (32 bytes urlsafe = 43 chars)."""
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    """Hash a random token using SHA-256 for persistent database storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    """Generate a cryptographically secure CSRF token."""
    return secrets.token_urlsafe(32)


def verify_csrf_token(token_from_header: str, token_from_cookie: str) -> bool:
    """Constant-time comparison for CSRF tokens."""
    if not token_from_header or not token_from_cookie:
        return False
    return hmac.compare_digest(
        token_from_header.strip().encode("utf-8"), token_from_cookie.strip().encode("utf-8")
    )
