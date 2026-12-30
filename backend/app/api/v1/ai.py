"""
Phase 9: AI Insights, Ask Data, and Executive Summaries REST Endpoints

Provides REST endpoints for natural language question answering, conversation thread
persistence, automated evidence-grounded dataset insights, executive summary generation,
and AI provider management. Strictly enforces multi-tenant isolation and RBAC.
"""
import uuid
from typing import Any, Dict, List, Optional, Tuple
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.errors import public_error
from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.core.logging import logger
from app.core.permissions import WorkspaceCapability, check_workspace_permission
from app.db.models.ai import (
    AIConversation,
    AIConversationMessage,
    AIExecutiveSummary,
    AIInsight,
)
from app.db.models.dataset import Dataset
from app.db.models.membership import Membership
from app.db.models.user import User
from app.schemas.ai import (
    AIConversationDetailResponse,
    AIConversationMessageResponse,
    AIConversationResponse,
    AIInsightResponse,
    AIProviderStatusResponse,
    AskDataRequest,
    AskDataResponse,
    CreateConversationRequest,
    ExecutiveSummaryRequest,
    ExecutiveSummaryResponse,
    GenerateInsightsRequest,
)
from app.services.ai.ask_data_service import AskDataService
from app.services.ai.executive_summary_service import ExecutiveSummaryService
from app.services.ai.insights_service import DatasetInsightsService
from app.services.ai.providers import ai_provider_manager
from app.services.workspace_service import get_workspace_and_membership_for_user
from app.services.billing.usage_service import UsageMeteringService

router = APIRouter(tags=["ai"])


def _verify_dataset_access(
    dataset_id: uuid.UUID,
    user: User,
    db: Session,
    capability: WorkspaceCapability,
) -> Tuple[Dataset, Membership]:
    """Retrieves dataset and checks workspace isolation and capability."""
    dataset = db.query(Dataset).filter(
        Dataset.id == dataset_id,
        Dataset.is_deleted.is_(False),
    ).first()

    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found or access denied.",
        )

    res = get_workspace_and_membership_for_user(
        workspace_id=dataset.workspace_id,
        user_id=user.id,
        db=db,
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found or access denied.",
        )

    _, membership = res
    check_workspace_permission(membership.role, capability)
    return dataset, membership


def _verify_workspace_access(
    workspace_id: uuid.UUID,
    user: User,
    db: Session,
    capability: WorkspaceCapability,
) -> Membership:
    """Verifies workspace membership and permission."""
    res = get_workspace_and_membership_for_user(
        workspace_id=workspace_id,
        user_id=user.id,
        db=db,
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workspace '{workspace_id}' not found or access denied.",
        )

    _, membership = res
    check_workspace_permission(membership.role, capability)
    return membership


# ─── AI Provider Management ─────────────────────────────────────

@router.get("/ai/providers/status", response_model=AIProviderStatusResponse)
def get_provider_status(
    current_user: User = Depends(get_current_user),
):
    """Returns safe provider connectivity status without revealing secret keys."""
    return ai_provider_manager.get_provider_status()


@router.get("/ai/configuration")
def get_ai_configuration(
    current_user: User = Depends(get_current_user),
):
    """Returns safe operational settings for AI subsystems."""
    return {
        "default_provider": settings.AI_DEFAULT_PROVIDER,
        "gemini_model": settings.GEMINI_MODEL,
        "groq_model": settings.GROQ_MODEL,
        "request_timeout_seconds": settings.AI_REQUEST_TIMEOUT,
        "fallback_enabled": settings.AI_ENABLE_FALLBACK,
        "max_context_turns": settings.AI_MAX_CONTEXT_MESSAGES,
        "max_data_sample_rows": settings.AI_MAX_DATA_SAMPLE_ROWS,
    }


# ─── Ask Data & Natural Language Analytics ──────────────────────

@router.post("/datasets/{dataset_id}/ask", response_model=AskDataResponse)
async def ask_dataset_question(
    dataset_id: uuid.UUID,
    request: AskDataRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Executes a natural language analytical question against the specified dataset.
    Converts question to a validated plan, calculates results via safe operations,
    and returns an evidence-grounded answer.
    """
    dataset, membership = _verify_dataset_access(
        dataset_id=dataset_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.AI_CHAT,
    )

    allowed, current_usage, limit = UsageMeteringService.check_quota(db, dataset.workspace_id, "ai_requests", 1)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Monthly AI request quota exceeded ({current_usage}/{limit}). Please upgrade your subscription plan.",
        )

    try:
        result = await AskDataService.process_question(
            db=db,
            dataset=dataset,
            question=request.question,
            user_id=str(current_user.id),
            workspace_id=str(dataset.workspace_id),
            conversation_id=request.conversation_id,
            preferred_provider=request.preferred_provider,
        )
        try:
            UsageMeteringService.record_usage(db, dataset.workspace_id, "ai_requests", 1)
            from app.services.billing.entitlement_service import EntitlementService

            limit = (
                EntitlementService.get_entitlement_limit(db, dataset.workspace_id, "ai_requests")
                or EntitlementService.get_entitlement_limit(db, dataset.workspace_id, "ai_requests_per_month")
            )
            used = UsageMeteringService.get_usage(db, dataset.workspace_id, "ai_requests")
            if limit > 0 and (used / limit) >= 0.80:
                from app.db.models.notification import NotificationSeverity, NotificationType
                from app.services.notification_service import NotificationService

                pct = min(100, int(round((used / limit) * 100)))
                NotificationService.notify_workspace(
                    db=db,
                    workspace_id=dataset.workspace_id,
                    notification_type=NotificationType.AI_QUOTA_WARNING,
                    title=f"AI Request Quota at {pct}%",
                    message=f"Your workspace has used {used} of {limit} monthly AI requests.",
                    severity=NotificationSeverity.WARNING,
                    link_url="/dashboard/billing",
                    send_email=True,
                    email_template="quota_warning",
                    email_context={"metric": "AI requests", "percent": pct},
                )
        except Exception:
            pass
        return result
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err),
        )
    except Exception as exc:
        logger.error("Ask Data execution failed: %s", str(exc), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process natural language query: {public_error(exc)}",
        )


# ─── Conversational Thread Management ───────────────────────────

@router.post("/ai/conversations", response_model=AIConversationResponse)
def create_conversation(
    request: CreateConversationRequest,
    workspace_id: uuid.UUID = Query(..., description="Active workspace UUID"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Creates a new conversational Ask Data thread."""
    _verify_workspace_access(
        workspace_id=workspace_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.AI_CHAT,
    )

    ds_id = None
    if request.dataset_id:
        ds = db.query(Dataset).filter(
            Dataset.id == uuid.UUID(request.dataset_id),
            Dataset.workspace_id == workspace_id,
            Dataset.is_deleted.is_(False),
        ).first()
        if not ds:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset '{request.dataset_id}' not found in workspace.",
            )
        ds_id = ds.id

    conv = AIConversation(
        workspace_id=workspace_id,
        user_id=current_user.id,
        dataset_id=ds_id,
        title=request.title or "New Analysis Conversation",
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)

    return AIConversationResponse(
        id=str(conv.id),
        workspace_id=str(conv.workspace_id),
        user_id=str(conv.user_id),
        dataset_id=str(conv.dataset_id) if conv.dataset_id else None,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=0,
    )


@router.get("/ai/conversations", response_model=List[AIConversationResponse])
def list_conversations(
    workspace_id: uuid.UUID = Query(..., description="Active workspace UUID"),
    dataset_id: Optional[uuid.UUID] = Query(None, description="Optional dataset filter"),
    limit: int = Query(50, ge=1, le=200, description="Max conversations to return"),
    offset: int = Query(0, ge=0, description="Number of records to skip"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lists conversations accessible to the current user in the active workspace."""
    _verify_workspace_access(
        workspace_id=workspace_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.AI_CHAT,
    )

    query = select(AIConversation).where(
        AIConversation.workspace_id == workspace_id,
    )

    if dataset_id:
        query = query.where(AIConversation.dataset_id == dataset_id)

    query = query.order_by(desc(AIConversation.updated_at)).offset(offset).limit(limit)
    conversations = db.execute(query).scalars().all()

    return [
        AIConversationResponse(
            id=str(c.id),
            workspace_id=str(c.workspace_id),
            user_id=str(c.user_id),
            dataset_id=str(c.dataset_id) if c.dataset_id else None,
            title=c.title,
            created_at=c.created_at,
            updated_at=c.updated_at,
            message_count=len(c.messages),
        )
        for c in conversations
    ]


@router.get("/ai/conversations/{conversation_id}", response_model=AIConversationDetailResponse)
def get_conversation_details(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieves full conversation turn history."""
    conv = db.query(AIConversation).filter(AIConversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    _verify_workspace_access(
        workspace_id=conv.workspace_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.AI_CHAT,
    )

    messages = [
        AIConversationMessageResponse(
            id=str(m.id),
            role=m.role,
            content=m.content,
            structured_response=m.structured_response,
            evidence_references=m.evidence_references,
            provider=m.provider,
            model=m.model,
            created_at=m.created_at,
        )
        for m in conv.messages
    ]

    return AIConversationDetailResponse(
        id=str(conv.id),
        workspace_id=str(conv.workspace_id),
        user_id=str(conv.user_id),
        dataset_id=str(conv.dataset_id) if conv.dataset_id else None,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=messages,
    )


@router.post("/ai/conversations/{conversation_id}/messages", response_model=AskDataResponse)
async def post_conversation_message(
    conversation_id: uuid.UUID,
    request: AskDataRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Appends a new user question to an existing conversation thread."""
    conv = db.query(AIConversation).filter(AIConversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    _verify_workspace_access(
        workspace_id=conv.workspace_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.AI_CHAT,
    )

    if not conv.dataset_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conversation is not associated with an active dataset. Specify dataset_id.",
        )

    dataset = db.query(Dataset).filter(Dataset.id == conv.dataset_id).first()
    if not dataset or dataset.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated dataset no longer exists.")

    allowed, current_usage, limit = UsageMeteringService.check_quota(db, conv.workspace_id, "ai_requests", 1)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Monthly AI request quota exceeded ({current_usage}/{limit}). Please upgrade your subscription plan.",
        )

    result = await AskDataService.process_question(
        db=db,
        dataset=dataset,
        question=request.question,
        user_id=str(current_user.id),
        workspace_id=str(conv.workspace_id),
        conversation_id=str(conv.id),
        preferred_provider=request.preferred_provider,
    )
    try:
        UsageMeteringService.record_usage(db, conv.workspace_id, "ai_requests", 1)
    except Exception:
        pass
    return result


@router.delete("/ai/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Deletes a conversation thread and its associated message turns."""
    conv = db.query(AIConversation).filter(AIConversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    _verify_workspace_access(
        workspace_id=conv.workspace_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.AI_CHAT,
    )

    db.delete(conv)
    db.commit()


# ─── Automated Dataset Insights ─────────────────────────────────

@router.post("/datasets/{dataset_id}/ai-insights/generate", response_model=List[AIInsightResponse])
async def generate_dataset_insights(
    dataset_id: uuid.UUID,
    request: GenerateInsightsRequest = GenerateInsightsRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gathers factual evidence across dataset profiling, statistics, ML, anomalies,
    and forecasting to synthesize and persist categorized insights.
    """
    dataset, membership = _verify_dataset_access(
        dataset_id=dataset_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.AI_INSIGHT_GENERATE,
    )

    allowed, current_usage, limit = UsageMeteringService.check_quota(db, dataset.workspace_id, "ai_requests", 1)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Monthly AI request quota exceeded ({current_usage}/{limit}). Please upgrade your subscription plan.",
        )

    insights = await DatasetInsightsService.generate_dataset_insights(
        db=db,
        dataset=dataset,
        workspace_id=str(dataset.workspace_id),
        preferred_provider=request.preferred_provider,
    )
    try:
        UsageMeteringService.record_usage(db, dataset.workspace_id, "ai_requests", 1)
    except Exception:
        pass
    return insights


@router.get("/datasets/{dataset_id}/ai-insights", response_model=List[AIInsightResponse])
def list_dataset_insights(
    dataset_id: uuid.UUID,
    category: Optional[str] = Query(None, description="Optional category filter"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieves persisted insights for a given dataset."""
    dataset, membership = _verify_dataset_access(
        dataset_id=dataset_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.AI_INSIGHT_VIEW,
    )

    query = select(AIInsight).where(AIInsight.dataset_id == dataset.id)
    if category:
        query = query.where(AIInsight.category == category)
    query = query.order_by(desc(AIInsight.created_at))

    insights = db.execute(query).scalars().all()
    return [
        AIInsightResponse(
            id=str(ins.id),
            dataset_id=str(ins.dataset_id),
            dataset_version=ins.dataset_version,
            category=ins.category,
            title=ins.title,
            summary=ins.summary,
            details=ins.details,
            grounded_facts=ins.grounded_facts,
            business_implications=ins.business_implications,
            recommended_action=ins.recommended_action,
            evidence_strength=ins.evidence_strength,
            provider=ins.provider,
            model=ins.model,
            created_at=ins.created_at,
        )
        for ins in insights
    ]


@router.get("/ai-insights/{insight_id}", response_model=AIInsightResponse)
def get_insight_by_id(
    insight_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieves single insight details."""
    insight = db.query(AIInsight).filter(AIInsight.id == insight_id).first()
    if not insight:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Insight not found.")

    _verify_workspace_access(
        workspace_id=insight.workspace_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.AI_INSIGHT_VIEW,
    )

    return AIInsightResponse(
        id=str(insight.id),
        dataset_id=str(insight.dataset_id),
        dataset_version=insight.dataset_version,
        category=insight.category,
        title=insight.title,
        summary=insight.summary,
        details=insight.details,
        grounded_facts=insight.grounded_facts,
        business_implications=insight.business_implications,
        recommended_action=insight.recommended_action,
        evidence_strength=insight.evidence_strength,
        provider=insight.provider,
        model=insight.model,
        created_at=insight.created_at,
    )


@router.delete("/ai-insights/{insight_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_insight_by_id(
    insight_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Deletes an insight."""
    insight = db.query(AIInsight).filter(AIInsight.id == insight_id).first()
    if not insight:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Insight not found.")

    _verify_workspace_access(
        workspace_id=insight.workspace_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.AI_INSIGHT_GENERATE,
    )

    db.delete(insight)
    db.commit()


# ─── Executive Summaries ────────────────────────────────────────

@router.post("/datasets/{dataset_id}/executive-summary/generate", response_model=ExecutiveSummaryResponse)
async def generate_executive_summary(
    dataset_id: uuid.UUID,
    request: ExecutiveSummaryRequest = ExecutiveSummaryRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generates an evidence-grounded executive summary report for the dataset."""
    dataset, membership = _verify_dataset_access(
        dataset_id=dataset_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.AI_SUMMARY_GENERATE,
    )

    allowed, current_usage, limit = UsageMeteringService.check_quota(db, dataset.workspace_id, "ai_requests", 1)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Monthly AI request quota exceeded ({current_usage}/{limit}). Please upgrade your subscription plan.",
        )

    summary = await ExecutiveSummaryService.generate_summary(
        db=db,
        dataset=dataset,
        workspace_id=str(dataset.workspace_id),
        summary_type=request.summary_type,
        preferred_provider=request.preferred_provider,
    )
    try:
        UsageMeteringService.record_usage(db, dataset.workspace_id, "ai_requests", 1)
    except Exception:
        pass
    return summary


@router.get("/datasets/{dataset_id}/executive-summary", response_model=Optional[ExecutiveSummaryResponse])
def get_latest_executive_summary(
    dataset_id: uuid.UUID,
    summary_type: Optional[str] = Query(None, description="Optional summary style"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieves latest generated executive summary for dataset."""
    dataset, membership = _verify_dataset_access(
        dataset_id=dataset_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.AI_SUMMARY_VIEW,
    )

    query = select(AIExecutiveSummary).where(AIExecutiveSummary.dataset_id == dataset.id)
    if summary_type:
        query = query.where(AIExecutiveSummary.summary_type == summary_type)
    query = query.order_by(desc(AIExecutiveSummary.created_at))

    summary = db.execute(query).scalars().first()
    if not summary:
        return None

    return ExecutiveSummaryResponse(
        id=str(summary.id),
        dataset_id=str(summary.dataset_id),
        dataset_version=summary.dataset_version,
        summary_type=summary.summary_type,
        title=summary.title,
        content=summary.content,
        key_findings=summary.key_findings,
        evidence_references=summary.evidence_references,
        limitations=summary.limitations,
        provider=summary.provider,
        model=summary.model,
        created_at=summary.created_at,
    )


@router.get("/executive-summaries/{summary_id}", response_model=ExecutiveSummaryResponse)
def get_executive_summary_by_id(
    summary_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieves executive summary by ID."""
    summary = db.query(AIExecutiveSummary).filter(AIExecutiveSummary.id == summary_id).first()
    if not summary:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Executive summary not found.")

    _verify_workspace_access(
        workspace_id=summary.workspace_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.AI_SUMMARY_VIEW,
    )

    return ExecutiveSummaryResponse(
        id=str(summary.id),
        dataset_id=str(summary.dataset_id),
        dataset_version=summary.dataset_version,
        summary_type=summary.summary_type,
        title=summary.title,
        content=summary.content,
        key_findings=summary.key_findings,
        evidence_references=summary.evidence_references,
        limitations=summary.limitations,
        provider=summary.provider,
        model=summary.model,
        created_at=summary.created_at,
    )

