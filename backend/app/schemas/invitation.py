from datetime import datetime
import uuid
from typing import Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class InvitationCreateRequest(BaseModel):
    email: EmailStr = Field(..., description="Email address of the invitee")
    role: str = Field(..., description="Assigned role: ADMIN, MEMBER, or VIEWER")

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        role = v.strip().upper()
        if role == "OWNER":
            raise ValueError("Direct invitations with OWNER role are forbidden. Use ownership transfer workflow.")
        if role not in ["ADMIN", "MEMBER", "VIEWER"]:
            raise ValueError("Role must be ADMIN, MEMBER, or VIEWER.")
        return role


class InvitationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    inviter_id: uuid.UUID
    email: str
    role: str
    status: str
    expires_at: datetime
    created_at: datetime


class InvitationCreateResponse(BaseModel):
    invitation: InvitationResponse
    # Security requirement: In production, tokens are delivered via email; only in development are tokens exposed with explicit warning.
    dev_invitation_token: Optional[str] = None
    dev_invitation_link: Optional[str] = None
    dev_notice: Optional[str] = None


class InvitationAcceptPreviewResponse(BaseModel):
    workspace_id: uuid.UUID
    workspace_name: str
    workspace_slug: str
    inviter_name: str
    invited_email: str
    role: str
    status: str
    expires_at: datetime
    is_expired: bool


class InvitationAcceptResponse(BaseModel):
    message: str
    workspace_id: uuid.UUID
    workspace_name: str
    role: str
