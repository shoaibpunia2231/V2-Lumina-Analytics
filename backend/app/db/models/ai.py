"""
Phase 9: AI Insights, Ask Data, and Executive Summaries Data Models

Provides persistent multi-tenant storage for AI conversations, messages with structured
evidence, automated dataset insights, and executive summaries.
"""
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, TYPE_CHECKING
from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.user import User
    from app.db.models.workspace import Workspace
    from app.db.models.dataset import Dataset


class AIInsightCategory:
    DATA_QUALITY = "data_quality"
    STATISTICAL = "statistical"
    BUSINESS = "business"
    MACHINE_LEARNING = "machine_learning"
    ANOMALY = "anomaly"
    FORECASTING = "forecasting"

    ALL_CATEGORIES = {
        DATA_QUALITY,
        STATISTICAL,
        BUSINESS,
        MACHINE_LEARNING,
        ANOMALY,
        FORECASTING,
    }


class AISummaryType:
    EXECUTIVE = "executive"
    TECHNICAL = "technical"
    BUSINESS = "business"
    BEGINNER = "beginner"

    ALL_TYPES = {EXECUTIVE, TECHNICAL, BUSINESS, BEGINNER}


class AIEvidenceStrength:
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class AIConversation(Base, TimestampMixin):
    """
    Multi-tenant conversational Ask Data thread.
    Scoped strictly to workspace and user, optionally linked to an active dataset.
    """
    __tablename__ = "ai_conversations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dataset_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        default="New Analysis Conversation",
    )
    context_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
        default=dict,
    )

    # Relationships
    workspace: Mapped["Workspace"] = relationship("Workspace")
    user: Mapped["User"] = relationship("User")
    dataset: Mapped[Optional["Dataset"]] = relationship("Dataset")
    messages: Mapped[List["AIConversationMessage"]] = relationship(
        "AIConversationMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="AIConversationMessage.created_at",
    )

    __table_args__ = (
        Index("ix_ai_conversations_workspace_user", "workspace_id", "user_id"),
        Index("ix_ai_conversations_dataset", "workspace_id", "dataset_id"),
    )


class AIConversationMessage(Base, TimestampMixin):
    """
    Individual message turn within an AI conversation.
    Carries role, markdown content, structured analytical query response, and cited facts.
    """
    __tablename__ = "ai_conversation_messages"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ai_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(
        String(50),
        nullable=False,  # "user", "assistant", "system"
    )
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    structured_response: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,  # {"operation": "...", "columns": [...], "rows": [...], "chart_type": "..."}
    )
    evidence_references: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSONB,
        nullable=True,  # [{"claim": "...", "fact": "...", "source": "..."}]
    )
    provider: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,  # "gemini", "groq", "programmatic"
    )
    model: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )
    prompt_tokens: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    completion_tokens: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    # Relationship
    conversation: Mapped["AIConversation"] = relationship(
        "AIConversation",
        back_populates="messages",
    )

    __table_args__ = (
        Index("ix_ai_messages_conv_created", "conversation_id", "created_at"),
    )


class AIInsight(Base, TimestampMixin):
    """
    Evidence-grounded dataset insight generated from real analytics results.
    """
    __tablename__ = "ai_insights"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dataset_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )
    category: Mapped[str] = mapped_column(
        String(50),
        nullable=False,  # AIInsightCategory
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    summary: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    details: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    grounded_facts: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,  # [{"fact": "...", "metric": "...", "value": 12.3}]
    )
    business_implications: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    recommended_action: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    evidence_strength: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=AIEvidenceStrength.MEDIUM,  # "high", "medium", "low"
    )
    provider: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    model: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )

    # Relationships
    workspace: Mapped["Workspace"] = relationship("Workspace")
    dataset: Mapped["Dataset"] = relationship("Dataset")

    __table_args__ = (
        Index("ix_ai_insights_dataset_cat", "dataset_id", "category"),
        Index("ix_ai_insights_workspace", "workspace_id", "created_at"),
    )


class AIExecutiveSummary(Base, TimestampMixin):
    """
    Comprehensive executive summary generated for a dataset and its analytical artifacts.
    """
    __tablename__ = "ai_executive_summaries"

    # Set only on summaries built by a completed analytics workflow.
    execution_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workflow_executions.id", ondelete="CASCADE"),
        nullable=True,
        unique=True,
    )
    # Complete validated summary (all sections and chart data); the page and exports read only this.
    payload: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dataset_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )
    summary_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default=AISummaryType.EXECUTIVE,
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,  # Markdown structured report
    )
    key_findings: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )
    evidence_references: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )
    limitations: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    provider: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    model: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )

    # Relationships
    workspace: Mapped["Workspace"] = relationship("Workspace")
    dataset: Mapped["Dataset"] = relationship("Dataset")

    __table_args__ = (
        Index("ix_ai_summaries_dataset", "dataset_id", "summary_type"),
        Index("ix_ai_summaries_workspace", "workspace_id", "created_at"),
    )

