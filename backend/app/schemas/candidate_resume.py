from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


ResumeFileType = Literal["PDF", "DOCX"]

ResumeParsingStatus = Literal[
    "PENDING",
    "PROCESSING",
    "COMPLETED",
    "FAILED",
]


class CandidateResumeResponse(BaseModel):
    id: UUID
    candidate_id: UUID
    uploaded_by_user_id: UUID | None
    original_filename: str
    file_type: ResumeFileType
    file_size_bytes: int
    parsing_status: ResumeParsingStatus
    uploaded_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CandidateResumeDetailResponse(CandidateResumeResponse):
    extracted_text: str | None