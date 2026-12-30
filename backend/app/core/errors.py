"""Turning exceptions into messages that are safe to store and show to users."""
import re

from sqlalchemy.exc import SQLAlchemyError

GENERIC_ERROR = "The operation could not be completed because of an internal error."

_PATH = re.compile(r"(?:[A-Za-z]:[\\/]|/)[^\s'\"]*[\\/][^\s'\"]+")
_URL = re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s'\"]+", re.IGNORECASE)


def public_error(exc: BaseException, limit: int = 300) -> str:
    """
    Data and configuration errors keep their explanation. Database, file system and
    programming errors only ever produce a generic message.
    """
    if isinstance(
        exc, (SQLAlchemyError, OSError, AttributeError, NameError, ImportError, AssertionError, MemoryError)
    ):
        return GENERIC_ERROR
    text = _PATH.sub("[path]", _URL.sub("[address]", str(exc))).strip()
    return text[:limit] or GENERIC_ERROR
