from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


OrganizationRole = Literal["ADMIN", "RECRUITER", "HIRING_MANAGER"]


class _EmailNormalizedMixin(BaseModel):
    @field_validator("email", mode="before", check_fields=False)
    @classmethod
    def normalize_email(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value


class OrganizationRegisterRequest(_EmailNormalizedMixin):
    organization_name: str = Field(min_length=2, max_length=150)
    organization_slug: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    )
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)


class CandidateRegisterRequest(_EmailNormalizedMixin):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(_EmailNormalizedMixin):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=1, max_length=128)
    organization_id: UUID | None = None


class SwitchOrganizationRequest(BaseModel):
    organization_id: UUID


class MemberCreateRequest(_EmailNormalizedMixin):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: OrganizationRole = "RECRUITER"


class OrganizationResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    is_active: bool
    created_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class UserResponse(BaseModel):
    id: UUID
    full_name: str
    email: str
    is_active: bool
    created_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class MembershipResponse(BaseModel):
    id: UUID
    organization_id: UUID
    user_id: UUID
    role: str
    organization_name: str | None = None
    organization_slug: str | None = None
    user_full_name: str | None = None
    user_email: str | None = None
    created_at: datetime | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
    organization: OrganizationResponse | None = None
    role: str


class MeResponse(BaseModel):
    user: UserResponse
    active_organization_id: UUID | None = None
    active_role: str
    memberships: list[MembershipResponse]
