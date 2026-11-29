from datetime import datetime
import uuid
from typing import List, Optional, Any, Dict
from pydantic import BaseModel, ConfigDict, Field, field_validator


class WorkspaceCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=255, description="Workspace display name")
    description: Optional[str] = Field(None, max_length=500, description="Workspace description")

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Workspace name cannot be empty")
        return cleaned


class WorkspaceUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=255, description="New workspace name")
    description: Optional[str] = Field(None, max_length=500, description="New workspace description")

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            cleaned = v.strip()
            if not cleaned:
                raise ValueError("Workspace name cannot be empty")
            return cleaned
        return v


class WorkspaceTransferOwnershipRequest(BaseModel):
    target_user_id: uuid.UUID = Field(..., description="UUID of the existing member to become the new OWNER")


class MemberRoleUpdateRequest(BaseModel):
    role: str = Field(..., description="New role: ADMIN, MEMBER, or VIEWER")


class WorkspaceMemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    workspace_id: uuid.UUID
    email: str
    full_name: str
    role: str
    status: str
    joined_at: datetime


class WorkspaceDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: Optional[str] = None
    status: str
    owner_id: uuid.UUID
    current_user_role: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    member_count: Optional[int] = None


class WorkspaceSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: Optional[str] = None
    status: str
    owner_id: uuid.UUID
    role: str
    created_at: datetime


class AnalysisResourceCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    resource_type: str = Field("analysis", max_length=50)
    config: Optional[Dict[str, Any]] = None


class AnalysisResourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    name: str
    resource_type: str
    config: Optional[Dict[str, Any]] = None
    created_by_id: Optional[uuid.UUID] = None
    created_at: datetime
