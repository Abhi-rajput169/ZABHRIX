
import uuid

from sqlalchemy import (
    Column,
    String,
    Text,
    Boolean,
    Integer,
    ForeignKey,
    CheckConstraint,
    DateTime,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.session import Base


class JobRequirement(Base):
    __tablename__ = "job_requirements"

    __table_args__ = (
        CheckConstraint(
            "requirement_type IN "
            "('SKILL', 'EXPERIENCE', 'EDUCATION', "
            "'CERTIFICATION', 'OTHER')",
            name="ck_job_requirements_type",
        ),
        CheckConstraint(
            "min_years IS NULL OR min_years >= 0",
            name="ck_job_requirements_min_years",
        ),
        CheckConstraint(
            "max_years IS NULL OR max_years >= 0",
            name="ck_job_requirements_max_years",
        ),
        CheckConstraint(
            "min_years IS NULL OR max_years IS NULL "
            "OR max_years >= min_years",
            name="ck_job_requirements_years_range",
        ),
    )

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    job_id = Column(
        UUID(as_uuid=True),
        ForeignKey("jobs.id"),
        nullable=False,
        index=True,
    )

    requirement_type = Column(String(30), nullable=False)

    name = Column(String(200), nullable=False)

    description = Column(Text, nullable=True)

    is_mandatory = Column(
        Boolean,
        nullable=False,
        default=True,
    )

    min_years = Column(Integer, nullable=True)
    max_years = Column(Integer, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    job = relationship(
        "Job",
        back_populates="requirements",
    )
