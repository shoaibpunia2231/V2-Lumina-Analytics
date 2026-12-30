import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class JobResponse(BaseModel):
    """One background run of any module, in a common shape."""
    id: uuid.UUID
    kind: str
    name: str
    status: str
    dataset_id: Optional[uuid.UUID] = None
    dataset_name: Optional[str] = None
    error: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None


class JobListResponse(BaseModel):
    items: List[JobResponse]
