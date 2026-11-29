import csv
import io
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import openpyxl
import pyarrow as pa
import pyarrow.csv as pacsv
import pyarrow.json as pajson
import pyarrow.parquet as pq

from app.db.models.dataset import DatasetFormat
from app.services.lakehouse.inspect import DatasetValidationError
from app.services.lakehouse.preview import sanitize_preview_rows
from app.services.storage.base import BaseStorageService


def normalize_column_name(raw_name: str, index: int) -> str:
    """
    Deterministic column normalization:
    - Strips leading/trailing whitespace
    - Replaces non-alphanumeric characters with underscore
    - Collapses consecutive underscores
    - Converts to lowercase
    - Falls back to col_{index} if empty
    """
    clean = str(raw_name).strip()
    clean = re.sub(r"[^\w\s-]", "_", clean)
    clean = re.sub(r"[\s-]+", "_", clean)
    clean = re.sub(r"_+", "_", clean).strip("_").lower()
    return clean if clean else f"col_{index}"


def deduplicate_column_names(columns: List[str]) -> List[str]:
    """Ensures all column names are strictly unique."""
    seen: Dict[str, int] = {}
    result: List[str] = []
    for col in columns:
        if col not in seen:
            seen[col] = 1
            result.append(col)
        else:
            new_name = f"{col}_{seen[col]}"
            seen[col] += 1
            result.append(new_name)
    return result


def map_arrow_type_to_standard(arrow_type: pa.DataType) -> str:
    """Maps PyArrow types to platform standard types."""
    if pa.types.is_integer(arrow_type):
        return "integer"
    if pa.types.is_floating(arrow_type):
        return "float"
    if pa.types.is_boolean(arrow_type):
        return "boolean"
    if pa.types.is_timestamp(arrow_type) or pa.types.is_date(arrow_type):
        return "datetime"
    return "string"


class SilverProcessingResult:
    def __init__(
        self,
        row_count: int,
        column_count: int,
        schema_metadata: List[Dict[str, Any]],
        preview_data: List[Dict[str, Any]],
        data_quality_summary: Dict[str, Any],
        silver_storage_key: str,
        silver_size_bytes: int,
        silver_checksum: str,
    ):
        self.row_count = row_count
        self.column_count = column_count
        self.schema_metadata = schema_metadata
        self.preview_data = preview_data
        self.data_quality_summary = data_quality_summary
        self.silver_storage_key = silver_storage_key
        self.silver_size_bytes = silver_size_bytes
        self.silver_checksum = silver_checksum


def _read_excel_to_table(file_path: Path) -> pa.Table:
    """Reads Excel (.xlsx) file into PyArrow Table using openpyxl."""
    wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
    sheet = wb.active
    rows_iter = sheet.iter_rows(values_only=True)

    header_row = next(rows_iter, None)
    if not header_row:
        wb.close()
        raise DatasetValidationError("Excel spreadsheet is empty.")

    headers = [str(h) if h is not None else f"col_{i}" for i, h in enumerate(header_row)]
    pylist: List[Dict[str, Any]] = []

    for row in rows_iter:
        if not any(v is not None for v in row):
            continue
        row_dict = {
            headers[i]: (str(val) if isinstance(val, (dict, list)) else val)
            for i, val in enumerate(row)
            if i < len(headers)
        }
        pylist.append(row_dict)

    wb.close()
    if not pylist:
        # Table with only headers
        return pa.Table.from_arrays([pa.array([]) for _ in headers], names=headers)

    return pa.Table.from_pylist(pylist)


def _read_json_to_table(file_path: Path) -> pa.Table:
    """Reads JSON or JSON Lines file into PyArrow Table."""
    try:
        return pajson.read_json(str(file_path))
    except Exception:
        # Fallback to standard library json parsing
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read().strip()

        if content.startswith("["):
            data = json.loads(content)
            if not isinstance(data, list):
                raise DatasetValidationError("Expected a JSON array of objects.")
            return pa.Table.from_pylist(data)

        # Try line-delimited JSON
        lines = [line.strip() for line in content.splitlines() if line.strip()]
        data = [json.loads(line) for line in lines]
        return pa.Table.from_pylist(data)


def process_to_silver(
    bronze_path: Path,
    file_format: str,
    storage: BaseStorageService,
    workspace_id: str,
    dataset_id: str,
    preview_limit: int = 50,
) -> SilverProcessingResult:
    """
    Silver Lakehouse Layer Ingestion (Powered by PyArrow):
    1. Parses raw Bronze source file into columnar Apache Arrow table.
    2. Normalizes column names deterministically.
    3. Infers types and calculates missingness / quality metrics.
    4. Serializes standardized table to Apache Parquet in the Silver layer.
    5. Produces sanitized preview sample.
    """
    try:
        if file_format == DatasetFormat.CSV:
            try:
                table = pacsv.read_csv(str(bronze_path))
            except Exception:
                # Fallback to python csv reader if auto-detect delimiters had edge cases
                with open(bronze_path, "r", encoding="utf-8", errors="replace") as f:
                    sample = f.read(4096)
                    f.seek(0)
                    try:
                        dialect = csv.Sniffer().sniff(sample)
                        reader = csv.DictReader(f, dialect=dialect)
                    except Exception:
                        reader = csv.DictReader(f)
                    records = list(reader)
                    if not records and reader.fieldnames:
                        table = pa.Table.from_arrays(
                            [pa.array([]) for _ in reader.fieldnames],
                            names=reader.fieldnames,
                        )
                    else:
                        table = pa.Table.from_pylist(records)

        elif file_format == DatasetFormat.JSON:
            table = _read_json_to_table(bronze_path)

        elif file_format in (DatasetFormat.XLSX, DatasetFormat.XLS):
            table = _read_excel_to_table(bronze_path)

        elif file_format == DatasetFormat.PARQUET:
            table = pq.read_table(str(bronze_path))

        else:
            raise DatasetValidationError(f"Unsupported format for tabular processing: {file_format}")

    except DatasetValidationError:
        raise
    except Exception as e:
        raise DatasetValidationError(f"Failed to parse {file_format.upper()} data: {str(e)}")

    if table.num_columns == 0:
        raise DatasetValidationError("Dataset has no readable columns.")

    original_cols = list(table.column_names)
    normalized_cols = [normalize_column_name(c, i) for i, c in enumerate(original_cols)]
    final_cols = deduplicate_column_names(normalized_cols)

    table = table.rename_columns(final_cols)
    row_count = table.num_rows
    column_count = table.num_columns

    # Extract schema metadata & types
    schema_metadata: List[Dict[str, Any]] = []
    missing_cells = 0
    for orig_name, col_name in zip(original_cols, final_cols):
        col_chunk = table.column(col_name)
        null_count = col_chunk.null_count
        missing_cells += null_count
        std_type = map_arrow_type_to_standard(col_chunk.type)

        schema_metadata.append({
            "name": col_name,
            "original_name": orig_name,
            "type": std_type,
            "nullable": null_count > 0,
            "null_count": null_count,
            "non_null_count": row_count - null_count,
        })

    # Data Quality summary
    total_cells = row_count * column_count
    completeness_pct = round(((total_cells - missing_cells) / total_cells * 100), 2) if total_cells > 0 else 0.0

    # Estimate memory bytes
    memory_bytes = table.nbytes

    data_quality_summary = {
        "total_rows": row_count,
        "total_columns": column_count,
        "total_cells": total_cells,
        "missing_cells": missing_cells,
        "completeness_pct": completeness_pct,
        "memory_bytes": memory_bytes,
    }

    # Bounded preview data
    slice_len = min(row_count, preview_limit)
    preview_rows = table.slice(0, slice_len).to_pylist() if row_count > 0 else []
    sanitized_preview = sanitize_preview_rows(preview_rows)

    # Save standardized Silver Parquet artifact
    silver_storage_key = f"workspaces/{workspace_id}/silver/{dataset_id}/data.parquet"
    buffer = io.BytesIO()
    pq.write_table(table, buffer, compression="snappy")
    parquet_bytes = buffer.getvalue()

    silver_size_bytes, silver_checksum = storage.save_bytes(
        data=parquet_bytes,
        storage_key=silver_storage_key,
    )

    return SilverProcessingResult(
        row_count=row_count,
        column_count=column_count,
        schema_metadata=schema_metadata,
        preview_data=sanitized_preview,
        data_quality_summary=data_quality_summary,
        silver_storage_key=silver_storage_key,
        silver_size_bytes=silver_size_bytes,
        silver_checksum=silver_checksum,
    )
