
import uuid

from sqlalchemy import (
    Column,
    String,
    Text,
    DateTime,
    ForeignKey,
    Numeric,
    CheckConstraint,
    UniqueConstraint,
    Index,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.session import Base


class Job(Base):
    __tablename__ = "jobs"

    __table_args__ = (
        CheckConstraint(
            "salary_min IS NULL OR salary_min >= 0",
            name="ck_jobs_salary_min_nonnegative",
        ),
        CheckConstraint(
            "salary_max IS NULL OR salary_max >= 0",
            name="ck_jobs_salary_max_nonnegative",
        ),
        CheckConstraint(
            "salary_min IS NULL OR salary_max IS NULL "
            "OR salary_max >= salary_min",
            name="ck_jobs_salary_range",
        ),
        CheckConstraint(
            "status IN ('DRAFT', 'PUBLISHED', 'PAUSED', 'CLOSED')",
            name="ck_jobs_status",
        ),
        CheckConstraint(
            "source_type IN ('MANUAL', 'CSV', 'EXTERNAL')",
            name="ck_jobs_source_type",
        ),
        CheckConstraint(
            "employment_type IN "
            "('FULL_TIME', 'PART_TIME', 'CONTRACT', 'INTERNSHIP')",
            name="ck_jobs_employment_type",
        ),
        CheckConstraint(
            "workplace_type IN ('ONSITE', 'HYBRID', 'REMOTE')",
            name="ck_jobs_workplace_type",
        ),
        UniqueConstraint(
            "organization_id",
            "external_source",
            "external_job_id",
            name="uq_jobs_org_external_job",
        ),
        Index("ix_jobs_organization_status", "organization_id", "status"),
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

    created_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True,
    )

    title = Column(String(200), nullable=False)
    department = Column(String(150), nullable=True)
    description = Column(Text, nullable=False)

    location = Column(String(200), nullable=True)

    employment_type = Column(
        String(30),
        nullable=False,
        default="FULL_TIME",
    )

    workplace_type = Column(
        String(20),
        nullable=False,
        default="ONSITE",
    )

    salary_min = Column(Numeric(12, 2), nullable=True)
    salary_max = Column(Numeric(12, 2), nullable=True)
    currency = Column(String(3), nullable=False, default="INR")

    status = Column(
        String(20),
        nullable=False,
        default="DRAFT",
    )

    source_type = Column(
        String(20),
        nullable=False,
        default="MANUAL",
    )

    external_job_id = Column(String(255), nullable=True)
    external_source = Column(String(100), nullable=True)

    published_at = Column(DateTime(timezone=True), nullable=True)
    closing_at = Column(DateTime(timezone=True), nullable=True)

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

    requirements = relationship(
        "JobRequirement",
        back_populates="job",
        cascade="all, delete-orphan",
    )
