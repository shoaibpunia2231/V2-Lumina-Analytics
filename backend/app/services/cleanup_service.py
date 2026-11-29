"""Operational maintenance & storage/session cleanup utilities."""

import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models.session import UserSession

logger = logging.getLogger("app.services.cleanup")


class CleanupService:
    """Safe, bounded retention maintenance for sessions and temporary storage files."""

    @staticmethod
    def cleanup_expired_sessions(
        db: Session,
        older_than_days: int = 7,
    ) -> int:
        """Delete expired or revoked sessions older than the retention window."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=max(1, older_than_days))
        stmt = delete(UserSession).where(UserSession.expires_at < cutoff)
        res = db.execute(stmt)
        db.commit()
        removed = int(res.rowcount or 0)
        logger.info("Cleaned up %s expired sessions older than %s days", removed, older_than_days)
        return removed

    @staticmethod
    def cleanup_temp_storage_files(
        storage_root: str | None = None,
        max_age_hours: int | None = None,
    ) -> int:
        """Remove orphaned `.tmp_*` staging files older than `max_age_hours` without touching user data."""
        root = Path(storage_root or settings.STORAGE_LOCAL_ROOT).resolve()
        if not root.exists():
            return 0

        age_hours = max_age_hours if max_age_hours is not None else settings.CLEANUP_TEMP_MAX_AGE_HOURS
        cutoff_ts = datetime.now(timezone.utc).timestamp() - max(0.0, age_hours * 3600.0)
        removed = 0

        for path in root.rglob(".tmp_*"):
            try:
                resolved = path.resolve()
                # Defense-in-depth boundary check
                resolved.relative_to(root)
                if resolved.is_file() and resolved.stat().st_mtime <= cutoff_ts:
                    resolved.unlink(missing_ok=True)
                    removed += 1
            except Exception as exc:
                logger.warning("Skipping temp cleanup for %s: %s", path.name, type(exc).__name__)

        logger.info("Removed %s orphaned temporary storage files", removed)
        return removed

    @staticmethod
    def get_storage_health_summary(storage_root: str | None = None) -> Dict[str, Any]:
        """Compute local storage usage, file count, and temp-file count safely."""
        root = Path(storage_root or settings.STORAGE_LOCAL_ROOT).resolve()
        if not root.exists():
            return {
                "exists": False,
                "writable": False,
                "total_files": 0,
                "temp_files": 0,
                "total_bytes": 0,
            }

        total_files = 0
        temp_files = 0
        total_bytes = 0
        for item in root.rglob("*"):
            if item.is_file():
                total_files += 1
                if item.name.startswith(".tmp_"):
                    temp_files += 1
                try:
                    total_bytes += item.stat().st_size
                except OSError:
                    pass

        writable = os.access(root, os.W_OK)
        return {
            "exists": True,
            "writable": writable,
            "total_files": total_files,
            "temp_files": temp_files,
            "total_bytes": total_bytes,
        }

