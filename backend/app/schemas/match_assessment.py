from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class RequirementMatchItem(BaseModel):
    requirement_id: UUID | None = None
    requirement_type: str
    name: str
    is_mandatory: bool
    matched: bool
    evidence: str | None = None


class EvidenceSnippet(BaseModel):
    requirement_name: str
    snippet: str


class MatchAssessmentResponse(BaseModel):
    id: UUID
    organization_id: UUID
    job_id: UUID
    candidate_id: UUID
    application_id: UUID | None
    resume_id: UUID
    evaluated_by_user_id: UUID | None

    engine_name: str
    engine_version: str

    overall_score: Decimal
    mandatory_score: Decimal | None
    optional_score: Decimal | None
    experience_score: Decimal | None
    education_score: Decimal | None

    score_breakdown: dict[str, Any]
    matched_requirements: list[dict[str, Any]]
    missing_mandatory_requirements: list[dict[str, Any]]
    missing_optional_requirements: list[dict[str, Any]]
    evidence_snippets: list[dict[str, Any]]

    summary: str
    uncertainty_notes: str | None

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
