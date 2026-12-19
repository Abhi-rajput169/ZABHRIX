import uuid

from sqlalchemy import (
    Column,
    String,
    DateTime,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint,
    Index,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func

from app.db.session import Base


class JobApplication(Base):

    __tablename__ = "job_applications"

    __table_args__ = (
        UniqueConstraint(
            "job_id",
            "candidate_id",
            name="uq_job_application_candidate",
        ),

        CheckConstraint(
            "source_type IN ('DIRECT_APPLICATION', 'BULK_UPLOAD', 'REFERRAL')",
            name="ck_job_application_source",
        ),

        CheckConstraint(
            "status IN ('NEW', 'UNDER_REVIEW', 'SHORTLISTED', "
            "'REJECTED', 'INTERVIEW', 'HIRED', 'WITHDRAWN')",
            name="ck_job_application_status",
        ),

        Index(
            "ix_job_applications_org_status",
            "organization_id",
            "status",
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

    created_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True,
    )

    source_type = Column(
        String(30),
        nullable=False,
    )

    status = Column(
        String(30),
        nullable=False,
        default="NEW",
    )

    applied_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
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