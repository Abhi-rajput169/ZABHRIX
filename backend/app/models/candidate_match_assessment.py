import uuid

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.sql import func

from app.db.session import Base


class CandidateMatchAssessment(Base):
    __tablename__ = "candidate_match_assessments"

    __table_args__ = (
        CheckConstraint(
            "overall_score >= 0 AND overall_score <= 100",
            name="ck_match_assessment_overall_score",
        ),
        CheckConstraint(
            "mandatory_score IS NULL OR "
            "(mandatory_score >= 0 AND mandatory_score <= 100)",
            name="ck_match_assessment_mandatory_score",
        ),
        CheckConstraint(
            "optional_score IS NULL OR "
            "(optional_score >= 0 AND optional_score <= 100)",
            name="ck_match_assessment_optional_score",
        ),
        CheckConstraint(
            "experience_score IS NULL OR "
            "(experience_score >= 0 AND experience_score <= 100)",
            name="ck_match_assessment_experience_score",
        ),
        CheckConstraint(
            "education_score IS NULL OR "
            "(education_score >= 0 AND education_score <= 100)",
            name="ck_match_assessment_education_score",
        ),
        Index(
            "ix_match_assessments_org_job_score",
            "organization_id",
            "job_id",
            "overall_score",
        ),
    )

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    organization_id = Column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id"),
        nullable=False,
        index=True,
    )
    job_id = Column(
        UUID(as_uuid=True),
        ForeignKey("jobs.id"),
        nullable=False,
        index=True,
    )
    candidate_id = Column(
        UUID(as_uuid=True),
        ForeignKey("candidates.id"),
        nullable=False,
        index=True,
    )
    application_id = Column(
        UUID(as_uuid=True),
        ForeignKey("job_applications.id"),
        nullable=True,
        index=True,
    )
    resume_id = Column(
        UUID(as_uuid=True),
        ForeignKey("candidate_resumes.id"),
        nullable=False,
        index=True,
    )
    evaluated_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True,
    )

    engine_name = Column(String(50), nullable=False)
    engine_version = Column(String(30), nullable=False)

    overall_score = Column(Numeric(5, 2), nullable=False)
    mandatory_score = Column(Numeric(5, 2), nullable=True)
    optional_score = Column(Numeric(5, 2), nullable=True)
    experience_score = Column(Numeric(5, 2), nullable=True)
    education_score = Column(Numeric(5, 2), nullable=True)

    score_breakdown = Column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    matched_requirements = Column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    missing_mandatory_requirements = Column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    missing_optional_requirements = Column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    evidence_snippets = Column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )

    summary = Column(Text, nullable=False)
    uncertainty_notes = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
