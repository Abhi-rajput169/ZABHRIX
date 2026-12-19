import uuid

from sqlalchemy import (
    Column,
    String,
    DateTime,
    ForeignKey,
    Integer,
    Text,
    CheckConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func

from app.db.session import Base


class CandidateResume(Base):

    __tablename__ = "candidate_resumes"

    __table_args__ = (
        CheckConstraint(
            "file_type IN ('PDF', 'DOCX')",
            name="ck_candidate_resume_file_type",
        ),
        CheckConstraint(
            "parsing_status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')",
            name="ck_candidate_resume_parsing_status",
        ),
        CheckConstraint(
            "file_size_bytes > 0",
            name="ck_candidate_resume_file_size",
        ),
    )

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    candidate_id = Column(
        UUID(as_uuid=True),
        ForeignKey("candidates.id"),
        nullable=False,
        index=True,
    )

    uploaded_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True,
    )

    original_filename = Column(
        String(255),
        nullable=False,
    )

    stored_filename = Column(
        String(255),
        nullable=False,
        unique=True,
    )

    storage_path = Column(
        String(1000),
        nullable=False,
    )

    file_type = Column(
        String(10),
        nullable=False,
    )

    file_size_bytes = Column(
        Integer,
        nullable=False,
    )

    file_hash = Column(
        String(64),
        nullable=False,
        index=True,
    )

    parsing_status = Column(
        String(20),
        nullable=False,
        default="PENDING",
    )

    extracted_text = Column(
        Text,
        nullable=True,
    )

    uploaded_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )