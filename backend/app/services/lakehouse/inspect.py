import io
import json
import zipfile
from typing import BinaryIO, Optional, Tuple
from pathlib import Path

from app.db.models.dataset import DatasetFormat


class DatasetValidationError(Exception):
    """Raised when uploaded file fails validation or format inspection."""
    pass


# Magic bytes signatures
PARQUET_MAGIC = b"PAR1"
ZIP_MAGIC = b"PK\x03\x04"
OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

# Maximum uncompressed expansion ratio for zip/xlsx archives to prevent zip-bomb attacks
MAX_ZIP_EXPANSION_RATIO = 100
MAX_ZIP_UNCOMPRESSED_BYTES = 500 * 1024 * 1024  # 500 MB max uncompressed


def detect_file_format(
    file_path: Path,
    declared_filename: str,
) -> Tuple[str, Optional[str]]:
    """
    Inspects actual binary content and structure to reliably determine format.
    Does NOT blindly trust the declared filename or client MIME type.
    Returns: (detected_format, reliable_mime_type).
    """
    file_size = file_path.stat().st_size
    if file_size == 0:
        raise DatasetValidationError("Uploaded file is empty (0 bytes).")

    with open(file_path, "rb") as f:
        header = f.read(512)

    # 1. Check for Apache Parquet
    if header.startswith(PARQUET_MAGIC):
        return DatasetFormat.PARQUET, "application/vnd.apache.parquet"

    # Also check end of file for Parquet magic bytes
    if file_size >= 8:
        with open(file_path, "rb") as f:
            f.seek(-4, io.SEEK_END)
            tail = f.read(4)
            if tail == PARQUET_MAGIC:
                return DatasetFormat.PARQUET, "application/vnd.apache.parquet"

    # 2. Check for Office Open XML (XLSX) or ZIP
    if header.startswith(ZIP_MAGIC):
        try:
            with zipfile.ZipFile(file_path, "r") as zf:
                # Zip-bomb defensive check
                total_uncompressed = sum(info.file_size for info in zf.infolist())
                compressed_size = file_size
                if compressed_size > 0 and (total_uncompressed / compressed_size > MAX_ZIP_EXPANSION_RATIO):
                    raise DatasetValidationError("Decompression ratio exceeds security limit (potential zip bomb).")
                if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                    raise DatasetValidationError("Uncompressed archive size exceeds maximum allowed safety threshold.")

                names = zf.namelist()
                # XLSX standard archives contain "[Content_Types].xml" and "xl/"
                if any("xl/" in n or "workbook.xml" in n for n in names) or "[Content_Types].xml" in names:
                    return DatasetFormat.XLSX, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        except zipfile.BadZipFile:
            raise DatasetValidationError("Corrupted or malformed ZIP/Excel archive.")

    # 3. Check for Legacy Excel (XLS)
    if header.startswith(OLE2_MAGIC):
        return DatasetFormat.XLS, "application/vnd.ms-excel"

    # 4. Check for JSON / JSONLines
    try:
        sample_text = header.decode("utf-8", errors="ignore").strip()
        if sample_text.startswith(("{", "[")):
            # Verify if valid JSON or start of JSON
            # Try reading a chunk
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                first_line = f.readline().strip()
                if first_line.startswith(("{", "[")):
                    try:
                        json.loads(first_line)
                        return DatasetFormat.JSON, "application/json"
                    except json.JSONDecodeError:
                        # Could be multi-line JSON
                        try:
                            f.seek(0)
                            json.load(f)
                            return DatasetFormat.JSON, "application/json"
                        except Exception:
                            pass
    except Exception:
        pass

    # 5. Check for CSV / Delimited text
    try:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            first_chunk = f.read(4096)
            # Must contain readable text, newlines, and common delimiters
            if "\n" in first_chunk or "\r" in first_chunk:
                for delim in (",", ";", "\t", "|"):
                    if delim in first_chunk:
                        return DatasetFormat.CSV, "text/csv"
                # Single column CSV is also valid
                return DatasetFormat.CSV, "text/csv"
    except Exception:
        pass

    # Check declared extension compatibility and spoofing defense
    ext = Path(declared_filename).suffix.lower().lstrip(".")
    if ext == DatasetFormat.PARQUET:
        raise DatasetValidationError("File declared as Parquet is missing valid Apache Parquet magic byte signature.")
    if ext in (DatasetFormat.XLSX, DatasetFormat.XLS):
        raise DatasetValidationError("File declared as Excel is missing valid spreadsheet archive signatures.")
    if ext == DatasetFormat.JSON:
        raise DatasetValidationError("File declared as JSON is not valid JSON content.")

    raise DatasetValidationError(
        f"Unsupported or unrecognized file format. Supported formats: {', '.join(sorted(DatasetFormat.ALL_FORMATS))}."
    )


def sanitize_filename(filename: str) -> str:
    """
    Sanitizes user-provided filename:
    - Removes path components (directory traversal)
    - Replaces unsafe characters
    - Truncates to reasonable length
    """
    safe_name = Path(filename).name
    # Strip dangerous characters
    safe_chars = [c for c in safe_name if c.isalnum() or c in ("-", "_", ".", " ")]
    cleaned = "".join(safe_chars).strip()
    return cleaned[:200] if cleaned else "unnamed_dataset"
