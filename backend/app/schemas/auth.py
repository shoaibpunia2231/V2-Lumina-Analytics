from datetime import datetime
import uuid
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=255, description="Full name of user")
    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., min_length=8, max_length=128, description="Password (min 8 characters)")
    workspace_name: Optional[str] = Field(None, max_length=255, description="Optional custom workspace name")
    plan: Optional[str] = Field(None, description="Selected subscription plan")
    agreed_to_terms: Optional[bool] = Field(None, description="Terms acceptance")

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Full name cannot be empty")
        return cleaned


class UserLoginRequest(BaseModel):
    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., min_length=1, max_length=128, description="User password")
    remember_me: Optional[bool] = Field(False, description="Remember session preference")

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class WorkspaceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: Optional[str] = None
    status: str = "active"
    owner_id: uuid.UUID
    role: str
    created_at: datetime


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    account_status: str
    is_email_verified: bool
    created_at: datetime


class UserProfileResponse(BaseModel):
    user: UserResponse
    workspaces: List[WorkspaceResponse]
    active_workspace: Optional[WorkspaceResponse] = None
    id: Optional[uuid.UUID] = None
    user_id: Optional[uuid.UUID] = None
    email_verification_required: bool = False

    def model_post_init(self, __context) -> None:
        if self.user and not self.id:
            self.id = self.user.id
            self.user_id = self.user.id
