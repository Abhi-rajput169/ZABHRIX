import uuid

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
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


class AIInterviewQuestion(Base):
    __tablename__ = "ai_interview_questions"

    __table_args__ = (
        CheckConstraint(
            "category IN "
            "('TECHNICAL', 'SYSTEM_DESIGN', 'EXPERIENCE', 'BEHAVIORAL', 'SKILL_GAP')",
            name="ck_ai_interview_questions_category",
        ),
        CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= 100)",
            name="ck_ai_interview_questions_score",
        ),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    organization_id = Column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id"),
        nullable=False,
        index=True,
    )
    interview_id = Column(
        UUID(as_uuid=True),
        ForeignKey("ai_interviews.id"),
        nullable=False,
        index=True,
    )

    order_index = Column(Integer, nullable=False)
    category = Column(String(30), nullable=False)
    question_text = Column(Text, nullable=False)
    rationale = Column(Text, nullable=True)

    expected_signals = Column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )

    candidate_answer = Column(Text, nullable=True)
    answered_at = Column(DateTime(timezone=True), nullable=True)

    score = Column(Numeric(5, 2), nullable=True)
    ai_feedback = Column(Text, nullable=True)
    strengths = Column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    gaps = Column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )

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

    interview = relationship(
        "AIInterview",
        back_populates="questions",
    )
