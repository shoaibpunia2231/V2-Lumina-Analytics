"""
Phase 12: API Rate Limiting & Brute-Force Protection.

Provides sliding-window in-process rate limiting (zero extra cache dependencies)
and temporary account/IP login lockout safeguards against credential stuffing.
"""
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional, Tuple

from fastapi import status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import settings
from app.core.metrics import metrics_registry


class SlidingWindowLimiter:
    """Thread-safe bounded sliding-window rate limiter."""

    def __init__(self, window_seconds: int = 60, max_buckets: int = 10_000) -> None:
        self.window_seconds = window_seconds
        self.max_buckets = max_buckets
        self._lock = threading.Lock()
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int) -> Tuple[bool, int, int]:
        """
        Returns (allowed, remaining, retry_after_seconds).
        """
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            if len(self._hits) > self.max_buckets:
                # Evict stale buckets to keep memory strictly bounded
                stale_keys = [
                    k for k, dq in self._hits.items() if not dq or dq[-1] <= cutoff
                ]
                for k in stale_keys[: len(stale_keys)]:
                    del self._hits[k]
                if len(self._hits) > self.max_buckets:
                    self._hits.clear()

            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                oldest = bucket[0]
                retry_after = max(1, int(self.window_seconds - (now - oldest)) + 1)
                return False, 0, retry_after

            bucket.append(now)
            remaining = max(0, limit - len(bucket))
            return True, remaining, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


class BruteForceGuard:
    """
    Protects authentication endpoints from brute-force password guessing using
    temporary exponential/fixed lockouts rather than permanent account lockouts.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        # key -> (failure_timestamps deque, locked_until monotonic timestamp)
        self._attempts: Dict[str, Tuple[Deque[float], float]] = {}

    def _make_key(self, email: str, ip: Optional[str]) -> str:
        return f"{(email or '').strip().lower()}|{(ip or 'unknown')}"

    def is_locked(self, email: str, ip: Optional[str]) -> Tuple[bool, int]:
        now = time.monotonic()
        key = self._make_key(email, ip)
        with self._lock:
            entry = self._attempts.get(key)
            if not entry:
                return False, 0
            dq, locked_until = entry
            if locked_until > now:
                return True, max(1, int(locked_until - now) + 1)
            return False, 0

    def record_failure(self, email: str, ip: Optional[str]) -> Tuple[bool, int]:
        """
        Records a failed authentication attempt.
        Returns (newly_locked, lockout_seconds_remaining).
        """
        now = time.monotonic()
        window = settings.BRUTE_FORCE_LOCKOUT_SECONDS
        max_attempts = max(1, settings.BRUTE_FORCE_MAX_ATTEMPTS)
        key = self._make_key(email, ip)

        with self._lock:
            if len(self._attempts) > 10_000:
                self._attempts.clear()

            dq, locked_until = self._attempts.get(key, (deque(), 0.0))
            while dq and dq[0] <= now - window:
                dq.popleft()
            dq.append(now)

            if len(dq) >= max_attempts:
                new_locked_until = now + window
                self._attempts[key] = (dq, new_locked_until)
                return True, window

            self._attempts[key] = (dq, locked_until)
            return False, 0

    def record_success(self, email: str, ip: Optional[str]) -> None:
        key = self._make_key(email, ip)
        with self._lock:
            self._attempts.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._attempts.clear()


rate_limiter = SlidingWindowLimiter(window_seconds=60)
brute_force_guard = BruteForceGuard()


def _classify_limit(path: str, method: str) -> Tuple[str, int]:
    if path.startswith(
        (
            "/api/v1/auth/login",
            "/api/v1/auth/register",
            "/api/v1/auth/forgot-password",
            "/api/v1/auth/reset-password",
        )
    ):
        return "auth", settings.AUTH_RATE_LIMIT_PER_MINUTE
    if path.endswith(("/ask", "/insights", "/executive-summary", "/ai-insights/generate", "/executive-summary/generate")) or "/conversations" in path:
        return "ai", settings.AI_RATE_LIMIT_PER_MINUTE
    if path in ("/api/v1/datasets", "/api/v1/datasets/upload") and method == "POST":
        return "upload", settings.UPLOAD_RATE_LIMIT_PER_MINUTE
    return "api", settings.API_RATE_LIMIT_PER_MINUTE


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        if not settings.RATE_LIMIT_ENABLED:
            return await call_next(request)

        path = request.url.path
        if path.startswith(("/health", "/api/v1/health", "/api/v1/metrics")):
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        bucket_group, limit = _classify_limit(path, request.method.upper())
        key = f"{bucket_group}:{client_ip}"

        allowed, remaining, retry_after = rate_limiter.check(key, limit)
        if not allowed:
            metrics_registry.inc("rate_limit_exceeded_total")
            req_id = getattr(request.state, "request_id", None)
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "code": "RATE_LIMIT_EXCEEDED",
                    "message": "Too many requests. Please slow down and try again shortly.",
                    "detail": "Too many requests. Please slow down and try again shortly.",
                    "request_id": req_id,
                },
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                },
            )

        response = await call_next(request)
        response.headers.setdefault("X-RateLimit-Limit", str(limit))
        response.headers.setdefault("X-RateLimit-Remaining", str(remaining))
        return response

