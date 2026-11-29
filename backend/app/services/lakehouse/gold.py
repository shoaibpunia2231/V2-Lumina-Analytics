import uuid
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.db.models.lakehouse import LakehouseArtifact, LakehouseLayer
from app.services.storage.base import BaseStorageService


def register_gold_artifact(
    db: Session,
    workspace_id: uuid.UUID,
    dataset_id: uuid.UUID,
    storage_key: str,
    format: str,
    file_size_bytes: int,
    transformation_summary: Dict[str, Any],
    row_count: Optional[int] = None,
    column_count: Optional[int] = None,
    schema_metadata: Optional[List[Dict[str, Any]]] = None,
    parent_artifact_id: Optional[uuid.UUID] = None,
) -> LakehouseArtifact:
    """
    Registers a validated Gold layer curated analytical artifact with explicit lineage.
    Connects the Gold analytical product back to its parent Silver/Bronze artifact.
    """
    artifact = LakehouseArtifact(
        workspace_id=workspace_id,
        dataset_id=dataset_id,
        layer=LakehouseLayer.GOLD,
        storage_key=storage_key,
        format=format,
        file_size_bytes=file_size_bytes,
        row_count=row_count,
        column_count=column_count,
        schema_metadata=schema_metadata,
        transformation_summary=transformation_summary,
        lineage_parent_artifact_id=parent_artifact_id,
    )
    db.add(artifact)
    return artifact
