from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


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