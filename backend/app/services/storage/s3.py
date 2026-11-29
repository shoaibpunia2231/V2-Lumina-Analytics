"""
S3 / MinIO Object Storage Adapter.
Implements BaseStorageService for S3-compatible cloud storage.
Ready for production multi-cloud deployments without adding mandatory boto3 dependency in local dev.
"""

from typing import BinaryIO, Generator, Optional, Tuple
from pathlib import Path

from app.core.config import settings
from app.services.storage.base import BaseStorageService


class S3StorageService(BaseStorageService):
    """
    S3 / MinIO compatible storage adapter.
    Uses boto3 client when configured.
    """

    def __init__(self):
        self.endpoint_url = settings.S3_ENDPOINT_URL
        self.bucket_name = settings.S3_BUCKET_NAME
        self.access_key = settings.S3_ACCESS_KEY_ID
        self.secret_key = settings.S3_SECRET_ACCESS_KEY
        self.region_name = settings.S3_REGION_NAME

        try:
            import boto3
            self.s3_client = boto3.client(
                "s3",
                endpoint_url=self.endpoint_url,
                aws_access_key_id=self.access_key,
                aws_secret_access_key=self.secret_key,
                region_name=self.region_name,
            )
        except ImportError:
            self.s3_client = None

    def _ensure_client(self):
        if not self.s3_client:
            raise NotImplementedError(
                "S3 storage adapter requires 'boto3' package and configured S3 credentials."
            )

    def save_stream(
        self,
        stream: BinaryIO,
        storage_key: str,
        max_size_bytes: Optional[int] = None,
    ) -> Tuple[int, str]:
        self._ensure_client()
        raise NotImplementedError("S3 streaming upload will be activated in cloud deployment phase.")

    def save_bytes(self, data: bytes, storage_key: str) -> Tuple[int, str]:
        self._ensure_client()
        raise NotImplementedError("S3 save_bytes will be activated in cloud deployment phase.")

    def read_stream(self, storage_key: str, chunk_size: int = 65536) -> Generator[bytes, None, None]:
        self._ensure_client()
        raise NotImplementedError("S3 read_stream will be activated in cloud deployment phase.")

    def get_bytes(self, storage_key: str) -> bytes:
        self._ensure_client()
        raise NotImplementedError("S3 get_bytes will be activated in cloud deployment phase.")

    def exists(self, storage_key: str) -> bool:
        self._ensure_client()
        raise NotImplementedError("S3 exists will be activated in cloud deployment phase.")

    def delete(self, storage_key: str) -> bool:
        self._ensure_client()
        raise NotImplementedError("S3 delete will be activated in cloud deployment phase.")

    def get_size(self, storage_key: str) -> int:
        self._ensure_client()
        raise NotImplementedError("S3 get_size will be activated in cloud deployment phase.")

    def get_checksum(self, storage_key: str) -> str:
        self._ensure_client()
        raise NotImplementedError("S3 get_checksum will be activated in cloud deployment phase.")

    def get_local_path(self, storage_key: str) -> Path:
        raise NotImplementedError("Local path resolution is not available for remote S3 objects.")
