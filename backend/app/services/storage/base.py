from abc import ABC, abstractmethod
from typing import BinaryIO, Generator, Optional, Tuple
from pathlib import Path


class BaseStorageService(ABC):
    """
    Abstract Storage Interface for Lumina Analytics.
    Decouples storage operations from API routes and allows transparent switching
    between local filesystem and S3/MinIO cloud storage.
    """

    @abstractmethod
    def save_stream(
        self,
        stream: BinaryIO,
        storage_key: str,
        max_size_bytes: Optional[int] = None,
    ) -> Tuple[int, str]:
        """
        Streams binary data into storage, computing SHA-256 checksum on the fly.
        Enforces max_size_bytes if specified and cleans up partial writes on error.
        Returns: (size_in_bytes, sha256_checksum_hex).
        """
        pass

    @abstractmethod
    def save_bytes(
        self,
        data: bytes,
        storage_key: str,
    ) -> Tuple[int, str]:
        """
        Saves in-memory bytes into storage.
        Returns: (size_in_bytes, sha256_checksum_hex).
        """
        pass

    @abstractmethod
    def read_stream(
        self,
        storage_key: str,
        chunk_size: int = 65536,
    ) -> Generator[bytes, None, None]:
        """
        Yields chunks of binary data for streaming downloads.
        """
        pass

    @abstractmethod
    def get_bytes(self, storage_key: str) -> bytes:
        """
        Reads and returns the complete binary content of the file.
        """
        pass

    @abstractmethod
    def exists(self, storage_key: str) -> bool:
        """
        Checks whether the storage key exists in storage.
        """
        pass

    @abstractmethod
    def delete(self, storage_key: str) -> bool:
        """
        Deletes the file corresponding to the storage key.
        Returns True if deleted, False if file did not exist.
        """
        pass

    @abstractmethod
    def get_size(self, storage_key: str) -> int:
        """
        Returns the size of the stored file in bytes.
        """
        pass

    @abstractmethod
    def get_checksum(self, storage_key: str) -> str:
        """
        Computes or retrieves the SHA-256 checksum of the stored file.
        """
        pass

    @abstractmethod
    def get_local_path(self, storage_key: str) -> Path:
        """
        Returns a local filesystem Path if supported (with path-traversal safeguards).
        """
        pass
