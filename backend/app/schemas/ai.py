"""
Phase 9: Pydantic Schemas for AI Insights, Ask Data, and Executive Summaries
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class AskDataRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000, description="Natural language question about the dataset")
    conversation_id: Optional[str] = Field(None, description="Optional conversation UUID to continue a thread")
    preferred_provider: Optional[str] = Field(None, description="'gemini' or 'groq' (defaults to system default)")


class AskDataResponse(BaseModel):
    conversation_id: str
    message_id: str
    question: str
    answer: str
    operation: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    structured_result: Optional[Dict[str, Any]] = None
    evidence_references: List[Dict[str, Any]] = Field(default_factory=list)
    suggested_follow_ups: List[str] = Field(default_factory=list)
    provider: str
    model: str
    is_fallback: bool
    latency_ms: float


class CreateConversationRequest(BaseModel):
    dataset_id: Optional[str] = Field(None, description="Optional dataset UUID to associate with this conversation")
    title: Optional[str] = Field("New Analysis Conversation", max_length=255)


class AIConversationMessageResponse(BaseModel):
    id: str
    role: str
    content: str
    structured_response: Optional[Dict[str, Any]] = None
    evidence_references: Optional[List[Dict[str, Any]]] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    created_at: datetime


class AIConversationResponse(BaseModel):
    id: str
    workspace_id: str
    user_id: str
    dataset_id: Optional[str] = None
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class AIConversationDetailResponse(BaseModel):
    id: str
    workspace_id: str
    user_id: str
    dataset_id: Optional[str] = None
    title: str
    created_at: datetime
    updated_at: datetime
    messages: List[AIConversationMessageResponse] = Field(default_factory=list)


class GenerateInsightsRequest(BaseModel):
    preferred_provider: Optional[str] = Field(None, description="Optional AI provider preference ('gemini' or 'groq')")


class AIInsightResponse(BaseModel):
    id: str
    dataset_id: str
    dataset_version: int
    category: str
    title: str
    summary: str
    details: str
    grounded_facts: List[Dict[str, Any]]
    business_implications: Optional[str] = None
    recommended_action: Optional[str] = None
    evidence_strength: str
    provider: Optional[str] = None
    model: Optional[str] = None
    created_at: datetime


class ExecutiveSummaryRequest(BaseModel):
    summary_type: str = Field("executive", description="'executive', 'technical', 'business', or 'beginner'")
    preferred_provider: Optional[str] = Field(None, description="Optional provider preference")


class ExecutiveSummaryResponse(BaseModel):
    id: str
    dataset_id: str
    dataset_version: int
    summary_type: str
    title: str
    content: str
    key_findings: List[Dict[str, Any]]
    evidence_references: List[Dict[str, Any]]
    limitations: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    created_at: datetime


class AIProviderStatusResponse(BaseModel):
    default_provider: str
    fallback_enabled: bool
    providers: Dict[str, Any]
    offline_mode_ready: bool

