import hashlib
import os
from pathlib import Path
from typing import BinaryIO, Generator, Optional, Tuple
import uuid

from app.core.config import settings
from app.services.storage.base import BaseStorageService


class StorageQuotaExceededError(Exception):
    """Raised when an upload exceeds the allowed byte size limit."""
    pass


class StorageSecurityError(Exception):
    """Raised when an unsafe path traversal attempt is detected."""
    pass


class StorageFileNotFoundError(Exception):
    """Raised when the requested file does not exist in storage."""
    pass


class LocalStorageService(BaseStorageService):
    """
    Local filesystem implementation of BaseStorageService.
    Hardened for Windows and Linux environments:
    - Guarantees files are confined inside configured storage root
    - Prevents directory traversal attacks
    - Implements streaming chunk writes with on-the-fly SHA-256 calculation
    - Uses atomic replacement to avoid corrupted or partial files on failure
    """

    def __init__(self, root_dir: Optional[Path] = None):
        self.root_dir = (root_dir or settings.storage_root_path).resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, storage_key: str) -> Path:
        """
        Validates and resolves a storage key to an absolute Path inside self.root_dir.
        Rejects directory traversal (e.g. '../', null bytes, root overrides).
        """
        if not storage_key or not storage_key.strip():
            raise StorageSecurityError("Storage key cannot be empty.")

        # Normalize separators
        clean_key = storage_key.replace("\\", "/").strip("/")

        # Check for traversal sequences
        parts = clean_key.split("/")
        if any(p in ("..", ".", "") for p in parts):
            raise StorageSecurityError(f"Invalid path traversal sequence in storage key: {storage_key}")

        target_path = (self.root_dir / clean_key).resolve()

        # Enforce boundary check: target_path must be relative to root_dir
        try:
            target_path.relative_to(self.root_dir)
        except ValueError:
            raise StorageSecurityError(f"Access denied. Path '{storage_key}' escapes the storage root.")

        return target_path

    def save_stream(
        self,
        stream: BinaryIO,
        storage_key: str,
        max_size_bytes: Optional[int] = None,
    ) -> Tuple[int, str]:
        """
        Streams binary data into storage, computing SHA-256 on the fly.
        Writes to a temporary sibling file and atomically renames on completion.
        If max_size_bytes is exceeded or an exception occurs, cleans up partial data.
        """
        target_path = self._resolve_safe_path(storage_key)
        target_path.parent.mkdir(parents=True, exist_ok=True)

        # Temporary file in same directory ensures atomic os.replace across filesystem boundaries
        temp_filename = f".tmp_{uuid.uuid4().hex}_{target_path.name}"
        temp_path = target_path.parent / temp_filename

        sha256 = hashlib.sha256()
        bytes_written = 0
        chunk_size = 64 * 1024  # 64 KB chunks

        try:
            with open(temp_path, "wb") as f_out:
                while True:
                    chunk = stream.read(chunk_size)
                    if not chunk:
                        break

                    bytes_written += len(chunk)
                    if max_size_bytes is not None and bytes_written > max_size_bytes:
                        raise StorageQuotaExceededError(
                            f"File size exceeds maximum allowed upload limit of {max_size_bytes} bytes."
                        )

                    sha256.update(chunk)
                    f_out.write(chunk)

            # Atomic rename
            temp_path.replace(target_path)
            return bytes_written, sha256.hexdigest()

        except Exception:
            # Defensive cleanup of incomplete / corrupted temporary file
            if temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError:
                    pass
            raise

    def save_bytes(
        self,
        data: bytes,
        storage_key: str,
    ) -> Tuple[int, str]:
        """Saves bytes atomically."""
        target_path = self._resolve_safe_path(storage_key)
        target_path.parent.mkdir(parents=True, exist_ok=True)

        temp_filename = f".tmp_{uuid.uuid4().hex}_{target_path.name}"
        temp_path = target_path.parent / temp_filename

        sha256 = hashlib.sha256(data)
        try:
            with open(temp_path, "wb") as f_out:
                f_out.write(data)
            temp_path.replace(target_path)
            return len(data), sha256.hexdigest()
        except Exception:
            if temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError:
                    pass
            raise

    def read_stream(
        self,
        storage_key: str,
        chunk_size: int = 65536,
    ) -> Generator[bytes, None, None]:
        """Yields chunks of the file."""
        target_path = self._resolve_safe_path(storage_key)
        if not target_path.is_file():
            raise StorageFileNotFoundError(f"File not found for key: {storage_key}")

        with open(target_path, "rb") as f:
            while True:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                yield chunk

    def get_bytes(self, storage_key: str) -> bytes:
        """Reads complete binary content."""
        target_path = self._resolve_safe_path(storage_key)
        if not target_path.is_file():
            raise StorageFileNotFoundError(f"File not found for key: {storage_key}")

        with open(target_path, "rb") as f:
            return f.read()

    def exists(self, storage_key: str) -> bool:
        """Checks if file exists."""
        try:
            target_path = self._resolve_safe_path(storage_key)
            return target_path.is_file()
        except StorageSecurityError:
            return False

    def delete(self, storage_key: str) -> bool:
        """Deletes file from storage."""
        try:
            target_path = self._resolve_safe_path(storage_key)
            if target_path.is_file():
                target_path.unlink()
                return True
            return False
        except StorageSecurityError:
            return False

    def get_size(self, storage_key: str) -> int:
        """Returns size in bytes."""
        target_path = self._resolve_safe_path(storage_key)
        if not target_path.is_file():
            raise StorageFileNotFoundError(f"File not found for key: {storage_key}")
        return target_path.stat().st_size

    def get_checksum(self, storage_key: str) -> str:
        """Computes SHA-256."""
        target_path = self._resolve_safe_path(storage_key)
        if not target_path.is_file():
            raise StorageFileNotFoundError(f"File not found for key: {storage_key}")

        sha256 = hashlib.sha256()
        with open(target_path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                sha256.update(chunk)
        return sha256.hexdigest()

    def get_local_path(self, storage_key: str) -> Path:
        """Returns safe resolved Path."""
        return self._resolve_safe_path(storage_key)
