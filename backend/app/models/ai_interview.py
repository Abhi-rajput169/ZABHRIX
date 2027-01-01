import uuid

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.session import Base


class AIInterview(Base):
    __tablename__ = "ai_interviews"

    __table_args__ = (
        CheckConstraint(
            "status IN ('INVITED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')",
            name="ck_ai_interviews_status",
        ),
        CheckConstraint(
            "mode IN ('TEXT', 'VIDEO_CALL')",
            name="ck_ai_interviews_mode",
        ),
        CheckConstraint(
            "overall_score IS NULL OR (overall_score >= 0 AND overall_score <= 100)",
            name="ck_ai_interviews_overall_score",
        ),
        CheckConstraint(
            "recommendation IS NULL OR recommendation IN "
            "('STRONG_ADVANCE', 'ADVANCE', 'HOLD', 'DO_NOT_ADVANCE')",
            name="ck_ai_interviews_recommendation",
        ),
        Index(
            "ix_ai_interviews_org_job_status",
            "organization_id",
            "job_id",
            "status",
        ),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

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
    created_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True,
    )

    mode = Column(
        String(20),
        nullable=False,
        default="VIDEO_CALL",
        server_default=text("'VIDEO_CALL'"),
    )
    max_questions = Column(
        Integer,
        nullable=False,
        default=5,
        server_default=text("5"),
    )

    status = Column(String(20), nullable=False, default="INVITED")
    focus_notes = Column(Text, nullable=True)

    engine_name = Column(String(50), nullable=False)
    engine_version = Column(String(50), nullable=False)

    overall_score = Column(Numeric(5, 2), nullable=True)
    recommendation = Column(String(30), nullable=True)
    assessment_report = Column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    # Video recording metadata (raw media stored securely on disk / future S3)
    recording_storage_path = Column(String(1000), nullable=True)
    recording_content_type = Column(String(100), nullable=True)
    recording_size_bytes = Column(Integer, nullable=True)
    recording_duration_seconds = Column(Integer, nullable=True)
    recording_uploaded_at = Column(DateTime(timezone=True), nullable=True)
    candidate_consent_given_at = Column(DateTime(timezone=True), nullable=True)

    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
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

    questions = relationship(
        "AIInterviewQuestion",
        back_populates="interview",
        cascade="all, delete-orphan",
        order_by="AIInterviewQuestion.order_index",
    )
