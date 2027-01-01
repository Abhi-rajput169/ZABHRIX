from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, computed_field


InterviewStatus = Literal[
    "INVITED",
    "IN_PROGRESS",
    "COMPLETED",
    "CANCELLED",
]

InterviewMode = Literal[
    "TEXT",
    "VIDEO_CALL",
]

InterviewCategory = Literal[
    "TECHNICAL",
    "SYSTEM_DESIGN",
    "EXPERIENCE",
    "BEHAVIORAL",
    "SKILL_GAP",
]

InterviewRecommendation = Literal[
    "STRONG_ADVANCE",
    "ADVANCE",
    "HOLD",
    "DO_NOT_ADVANCE",
]


class InterviewCreateRequest(BaseModel):
    job_id: UUID
    candidate_id: UUID
    mode: InterviewMode = "VIDEO_CALL"
    question_count: int = Field(default=5, ge=3, le=10)
    focus_notes: str | None = Field(default=None, max_length=1000)


class AnswerItem(BaseModel):
    question_id: UUID
    answer: str = Field(min_length=5, max_length=6000)


class InterviewSubmitAnswersRequest(BaseModel):
    answers: list[AnswerItem] = Field(min_length=1)


class InterviewStartRequest(BaseModel):
    recording_consent: bool = True


class InterviewNextTurnRequest(BaseModel):
    question_id: UUID
    answer: str = Field(min_length=2, max_length=6000)
    end_early: bool = False


class InterviewQuestionResponse(BaseModel):
    id: UUID
    interview_id: UUID
    order_index: int
    category: InterviewCategory
    question_text: str
    rationale: str | None
    expected_signals: list[str]
    candidate_answer: str | None
    answered_at: datetime | None
    score: Decimal | None
    ai_feedback: str | None
    strengths: list[str]
    gaps: list[str]

    model_config = ConfigDict(from_attributes=True)


class CandidateInterviewQuestionView(BaseModel):
    """Candidate-safe view: hides internal recruiter rationale & grading rubric."""

    id: UUID
    order_index: int
    category: InterviewCategory
    question_text: str
    candidate_answer: str | None
    answered_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class InterviewResponse(BaseModel):
    id: UUID
    organization_id: UUID
    job_id: UUID
    candidate_id: UUID
    application_id: UUID | None
    created_by_user_id: UUID | None
    mode: InterviewMode
    max_questions: int
    status: InterviewStatus
    focus_notes: str | None
    engine_name: str
    engine_version: str
    overall_score: Decimal | None
    recommendation: InterviewRecommendation | None
    assessment_report: dict[str, Any]
    recording_content_type: str | None = None
    recording_size_bytes: int | None = None
    recording_duration_seconds: int | None = None
    recording_uploaded_at: datetime | None = None
    candidate_consent_given_at: datetime | None = None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    questions: list[InterviewQuestionResponse]

    @computed_field
    @property
    def has_recording(self) -> bool:
        return bool(self.recording_size_bytes and self.recording_size_bytes > 0)

    model_config = ConfigDict(from_attributes=True)


class CandidateInterviewView(BaseModel):
    id: UUID
    job_id: UUID
    job_title: str
    organization_name: str
    mode: InterviewMode
    max_questions: int
    status: InterviewStatus
    has_recording: bool = False
    candidate_consent_given_at: datetime | None = None
    overall_score: Decimal | None = None
    completed_at: datetime | None = None
    created_at: datetime
    questions: list[CandidateInterviewQuestionView]


class InterviewNextTurnResponse(BaseModel):
    done: bool
    next_question: CandidateInterviewQuestionView | None = None
    interview: CandidateInterviewView
