import math
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List
import uuid


def sanitize_preview_value(val: Any) -> Any:
    """
    Recursively converts non-serializable, infinite, NaN, or non-primitive values
    into safe JSON-serializable primitives.
    """
    if val is None:
        return None

    # Handle float NaNs and Infinities
    if isinstance(val, float):
        if math.isnan(val) or math.isinf(val):
            return None
        return val

    # Dates and datetimes
    if isinstance(val, (datetime, date)):
        return val.isoformat()

    # Decimals and UUIDs
    if isinstance(val, (Decimal, uuid.UUID)):
        return str(val)

    # Lists / tuples
    if isinstance(val, (list, tuple)):
        return [sanitize_preview_value(item) for item in val]

    # Dicts
    if isinstance(val, dict):
        return {str(k): sanitize_preview_value(v) for k, v in val.items()}

    # Pandas/Numpy types if present
    try:
        import pandas as pd
        if pd.isna(val):
            return None
    except Exception:
        pass

    try:
        import numpy as np
        if isinstance(val, (np.integer, np.int64, np.int32)):
            return int(val)
        if isinstance(val, (np.floating, np.float64, np.float32)):
            if np.isnan(val) or np.isinf(val):
                return None
            return float(val)
        if isinstance(val, np.bool_):
            return bool(val)
    except Exception:
        pass

    return val


def sanitize_preview_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Sanitizes an entire list of row dicts for preview responses."""
    return [
        {str(k): sanitize_preview_value(v) for k, v in row.items()}
        for row in rows
    ]
