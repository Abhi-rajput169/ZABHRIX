from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class ExperienceItem(BaseModel):
    title: str | None = None
    company: str | None = None
    duration: str | None = None
    description: str | None = None


class EducationItem(BaseModel):
    degree: str | None = None
    institution: str | None = None
    year: str | None = None
    details: str | None = None


class CertificationItem(BaseModel):
    name: str | None = None
    issuer: str | None = None
    year: str | None = None


class ResumeParsedDataUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    email: EmailStr | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, min_length=1, max_length=30)
    location: str | None = Field(default=None, min_length=1, max_length=200)
    linkedin_url: str | None = Field(default=None, min_length=1, max_length=500)
    summary: str | None = None

    skills: list[str] | None = None
    experience: list[ExperienceItem] | None = None
    education: list[EducationItem] | None = None
    certifications: list[CertificationItem] | None = None
    extraction_notes: str | None = None

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip().lower()
            return cleaned or None
        return value


class ResumeParsedDataResponse(BaseModel):
    id: UUID
    organization_id: UUID
    resume_id: UUID

    full_name: str | None
    email: str | None
    phone: str | None
    location: str | None
    linkedin_url: str | None
    summary: str | None

    skills: list[str]
    experience: list[ExperienceItem]
    education: list[EducationItem]
    certifications: list[CertificationItem]

    parser_name: str
    parser_version: str
    confidence_score: Decimal | None
    extraction_notes: str | None

    is_human_verified: bool
    verified_by_user_id: UUID | None
    verified_at: datetime | None

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
