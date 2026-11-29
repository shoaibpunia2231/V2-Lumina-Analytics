import contextvars
import json
import logging
import re
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from app.core.config import settings

# Context variables propagated across async/sync calls & background tasks
request_id_ctx: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "lumina_request_id", default=None
)
workspace_id_ctx: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "lumina_workspace_id", default=None
)

# Regex patterns to prevent accidental secret leakage in logs
_SECRET_PATTERNS = [
    (re.compile(r"(postgresql(?:\+\w+)?://[^:\s]+:)([^@\s]+)(@)"), r"\1***REDACTED***\3"),
    (re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), r"\1***REDACTED***"),
    (re.compile(r"\b(sk_live_|sk_test_|rk_live_|rk_test_|whsec_|re_|gsk_|AIza)[A-Za-z0-9_\-]{10,}"), r"\1***REDACTED***"),
    (re.compile(r"(password|secret|api_key|token|csrf|session_token)([\"']?\s*[:=]\s*[\"']?)([^\s,\"'}]+)", re.IGNORECASE), r"\1\2***REDACTED***"),
]


def redact_sensitive_text(text: str) -> str:
    """Scrubs known secret/credential patterns from log strings."""
    if not text:
        return text
    cleaned = text
    for pattern, replacement in _SECRET_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


class SecretRedactionFilter(logging.Filter):
    """Logging filter that guarantees secrets/credentials never appear in log output."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_sensitive_text(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_sensitive_text(a) if isinstance(a, str) else a
                    for a in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: redact_sensitive_text(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        return True


class StructuredJsonFormatter(logging.Formatter):
    """Machine-readable structured JSON log formatter."""

    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "service": "lumina-api",
            "logger": record.name,
            "request_id": getattr(record, "request_id", None) or request_id_ctx.get(),
            "workspace_id": getattr(record, "workspace_id", None) or workspace_id_ctx.get(),
            "message": redact_sensitive_text(record.getMessage()),
        }

        for optional_field in ("route", "method", "status_code", "duration_ms", "error_code", "user_id"):
            val = getattr(record, optional_field, None)
            if val is not None:
                payload[optional_field] = val

        if record.exc_info and settings.DEBUG:
            payload["exception"] = redact_sensitive_text(self.formatException(record.exc_info))
        elif record.exc_info:
            exc_type = record.exc_info[0].__name__ if record.exc_info[0] else "Exception"
            payload["exception_type"] = exc_type

        return json.dumps({k: v for k, v in payload.items() if v is not None}, default=str)


def setup_logging() -> logging.Logger:
    level_name = (settings.LOG_LEVEL or ("DEBUG" if settings.DEBUG else "INFO")).upper()
    log_level = getattr(logging, level_name, logging.INFO)

    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(SecretRedactionFilter())

    if (settings.LOG_FORMAT or "json").lower() == "json":
        handler.setFormatter(StructuredJsonFormatter())
    else:
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d - %(message)s"
            )
        )

    logging.basicConfig(
        level=log_level,
        handlers=[handler],
        force=True,
    )

    logging.getLogger("uvicorn.access").setLevel(logging.INFO)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

    app_logger = logging.getLogger("lumina")
    app_logger.setLevel(log_level)
    return app_logger


logger = setup_logging()
