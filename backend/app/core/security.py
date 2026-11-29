import hashlib
import hmac
import secrets
import bcrypt

# Fix incompatibility between passlib and bcrypt >= 4.0.0:
# 1. bcrypt >= 4.0.0 removed __about__.__version__ which passlib checks
if not hasattr(bcrypt, "__about__"):
    class _About:
        __version__ = getattr(bcrypt, "__version__", "4.0.0")
    bcrypt.__about__ = _About()

# 2. bcrypt >= 4.0.0 raises ValueError on passwords > 72 bytes instead of truncating
_orig_hashpw = bcrypt.hashpw
def _safe_hashpw(password, salt):
    if isinstance(password, str):
        password = password.encode("utf-8")
    if len(password) > 72:
        password = password[:72]
    return _orig_hashpw(password, salt)
bcrypt.hashpw = _safe_hashpw

from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against a bcrypt hash."""
    return pwd_context.verify(plain_password[:72], hashed_password)


def get_password_hash(password: str) -> str:
    """Generate bcrypt hash for a password (safe up to 72 bytes for bcrypt)."""
    return pwd_context.hash(password[:72])


def generate_session_token() -> str:
    """Generate a high-entropy cryptographically random session token (32 bytes urlsafe = 43 chars)."""
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    """Hash the session token using SHA-256 for persistent database storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    """Generate a cryptographically secure CSRF token."""
    return secrets.token_urlsafe(32)


def verify_csrf_token(token_from_header: str, token_from_cookie: str) -> bool:
    """Constant-time comparison for CSRF tokens."""
    if not token_from_header or not token_from_cookie:
        return False
    return hmac.compare_digest(token_from_header.strip(), token_from_cookie.strip())
