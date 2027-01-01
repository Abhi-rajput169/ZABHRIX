from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from app.schemas.candidate import CandidateResponse
from app.schemas.candidate_resume import CandidateResumeResponse
from app.schemas.job_application import JobApplicationResponse


UploadItemStatus = Literal[
    "PROCESSED",
    "DUPLICATE_RESUME",
    "PARSING_FAILED",
    "REJECTED",
]


class ResumeUploadItemResult(BaseModel):
    filename: str
    status: UploadItemStatus
    error: str | None = None
    candidate_created: bool = False
    resume_created: bool = False
    application_created: bool = False
    candidate: CandidateResponse | None = None
    resume: CandidateResumeResponse | None = None
    application: JobApplicationResponse | None = None


class BulkResumeUploadResponse(BaseModel):
    job_id: UUID
    total_files: int
    processed_count: int
    duplicate_count: int
    parsing_failed_count: int
    rejected_count: int
    results: list[ResumeUploadItemResult]
