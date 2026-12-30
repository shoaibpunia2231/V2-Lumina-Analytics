"""Safe headers for file downloads."""
import re
from typing import Dict
from urllib.parse import quote


def attachment_headers(filename: str) -> Dict[str, str]:
    """User-chosen names may hold quotes, line breaks or non-Latin letters, so send both forms."""
    name = re.sub(r'[\x00-\x1f\x7f"\\/:*?<>|]+', "_", filename).strip(" ._") or "download"
    ascii_name = name.encode("ascii", "ignore").decode().strip(" ._")
    if not re.search(r"[A-Za-z0-9]", ascii_name.rsplit(".", 1)[0]):
        ascii_name = "download" + (f".{name.rsplit('.', 1)[1]}" if "." in name else "")
    return {"Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}"}
