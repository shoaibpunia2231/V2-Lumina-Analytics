import uuid
from typing import Any, Dict, List, Optional, TYPE_CHECKING
from sqlalchemy import (
    BigInteger,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.workspace import Workspace
    from app.db.models.dataset import Dataset


class LakehouseLayer:
    BRONZE = "bronze"
    SILVER = "silver"
    GOLD = "gold"

    ALL_LAYERS = {BRONZE, SILVER, GOLD}


class LakehouseArtifact(Base, TimestampMixin):
    __tablename__ = "lakehouse_artifacts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    layer: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
    )  # "bronze", "silver", "gold"
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    format: Mapped[str] = mapped_column(String(32), nullable=False)  # "raw", "parquet", "json"
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    row_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    column_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    schema_metadata: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    transformation_summary: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    lineage_parent_artifact_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lakehouse_artifacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Relationships
    dataset: Mapped["Dataset"] = relationship("Dataset", back_populates="artifacts")
    workspace: Mapped["Workspace"] = relationship("Workspace", back_populates="lakehouse_artifacts")
    parent_artifact: Mapped[Optional["LakehouseArtifact"]] = relationship(
        "LakehouseArtifact",
        remote_side=[id],
        back_populates="child_artifacts",
    )
    child_artifacts: Mapped[List["LakehouseArtifact"]] = relationship(
        "LakehouseArtifact",
        back_populates="parent_artifact",
    )

    __table_args__ = (
        Index("ix_lakehouse_artifacts_workspace_layer", "workspace_id", "layer"),
        Index("ix_lakehouse_artifacts_dataset_layer", "dataset_id", "layer"),
    )

    def __repr__(self) -> str:
        return f"<LakehouseArtifact id={self.id} dataset_id={self.dataset_id} layer={self.layer} format={self.format}>"
