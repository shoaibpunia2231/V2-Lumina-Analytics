from app.core.config import settings
from app.services.storage.base import BaseStorageService
from app.services.storage.local import (
    LocalStorageService,
    StorageQuotaExceededError,
    StorageSecurityError,
    StorageFileNotFoundError,
)
from app.services.storage.s3 import S3StorageService

_storage_instance: BaseStorageService | None = None


def get_storage_service() -> BaseStorageService:
    """
    Factory function returning the configured storage backend (local filesystem by default).
    """
    global _storage_instance
    if _storage_instance is None:
        if settings.STORAGE_BACKEND.lower() == "s3":
            _storage_instance = S3StorageService()
        else:
            _storage_instance = LocalStorageService()
    return _storage_instance


__all__ = [
    "BaseStorageService",
    "LocalStorageService",
    "S3StorageService",
    "StorageQuotaExceededError",
    "StorageSecurityError",
    "StorageFileNotFoundError",
    "get_storage_service",
]
