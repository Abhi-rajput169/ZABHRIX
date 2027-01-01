from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.schemas.job import EmploymentType, WorkplaceType
from app.schemas.job_requirement import JobRequirementResponse


ApplicationSourceType = Literal[
    "DIRECT_APPLICATION",
    "BULK_UPLOAD",
    "REFERRAL",
]

ApplicationStatus = Literal[
    "NEW",
    "UNDER_REVIEW",
    "SHORTLISTED",
    "REJECTED",
    "INTERVIEW",
    "HIRED",
    "WITHDRAWN",
]


class JobApplicationResponse(BaseModel):
    id: UUID
    organization_id: UUID
    job_id: UUID
    candidate_id: UUID
    created_by_user_id: UUID | None
    source_type: ApplicationSourceType
    status: ApplicationStatus
    applied_at: datetime
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class JobApplicationStatusUpdate(BaseModel):
    status: ApplicationStatus


class JobApplicationPipelineSummary(BaseModel):
    job_id: UUID
    total_applications: int
    counts_by_status: dict[str, int]


class PublicJobResponse(BaseModel):
    id: UUID
    organization_id: UUID
    organization_name: str
    title: str
    department: str | None
    description: str
    location: str | None
    employment_type: EmploymentType
    workplace_type: WorkplaceType
    salary_min: Decimal | None
    salary_max: Decimal | None
    currency: str
    published_at: datetime | None
    closing_at: datetime | None
    requirements: list[JobRequirementResponse]


class CandidateApplicationView(BaseModel):
    id: UUID
    job_id: UUID
    job_title: str
    organization_id: UUID
    organization_name: str
    location: str | None
    workplace_type: WorkplaceType
    source_type: ApplicationSourceType
    status: ApplicationStatus
    applied_at: datetime
    updated_at: datetime
