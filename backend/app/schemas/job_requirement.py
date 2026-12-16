
from datetime import datetime
from uuid import UUID
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


RequirementType = Literal[
    "SKILL",
    "EXPERIENCE",
    "EDUCATION",
    "CERTIFICATION",
    "OTHER",
]


class JobRequirementCreate(BaseModel):
    requirement_type: RequirementType
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    is_mandatory: bool = True
    min_years: int | None = Field(default=None, ge=0)
    max_years: int | None = Field(default=None, ge=0)


class JobRequirementResponse(BaseModel):
    id: UUID
    job_id: UUID
    requirement_type: RequirementType
    name: str
    description: str | None
    is_mandatory: bool
    min_years: int | None
    max_years: int | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
