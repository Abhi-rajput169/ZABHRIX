
from uuid import UUID
from app.schemas.job import JobCreate, JobUpdate
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from app.models.job import Job
from app.models.job_requirement import JobRequirement
from app.schemas.job import JobCreate


def create_job(
    db: Session,
    job_data: JobCreate,
    organization_id: UUID,
    created_by_user_id: UUID,
) -> Job:

    try:
        # Convert validated Pydantic data into a dictionary
        job_fields = job_data.model_dump(
            exclude={"requirements"}
        )

        # Create the main job record
        new_job = Job(
            **job_fields,
            organization_id=organization_id,
            created_by_user_id=created_by_user_id,
            status="DRAFT",
            source_type="MANUAL",
        )

        # Add the job to the current database session
        db.add(new_job)

        # Create associated job requirements
        for requirement_data in job_data.requirements:
            requirement = JobRequirement(
                **requirement_data.model_dump()
            )

            new_job.requirements.append(requirement)

        # Save job and requirements together
        db.commit()

        # Refresh the object with database-generated values
        db.refresh(new_job)

        return new_job

    except Exception:
        db.rollback()
        raise


def update_job(
    db: Session,
    job_id: UUID,
    organization_id: UUID,
    job_data: JobUpdate,
) -> Job | None:

    try:
        # Find job belonging to this organization
        job = (
            db.query(Job)
            .filter(
                Job.id == job_id,
                Job.organization_id == organization_id,
            )
            .first()
        )

        if not job:
            return None

        # Get only fields explicitly provided by the recruiter
        update_data = job_data.model_dump(
            exclude_unset=True,
            exclude={"requirements"},
        )

        # Validate the effective salary range
        new_min = update_data.get("salary_min", job.salary_min)
        new_max = update_data.get("salary_max", job.salary_max)

        if (
            new_min is not None
            and new_max is not None
            and new_max < new_min
        ):
            raise ValueError(
                "salary_max cannot be less than salary_min"
            )

        # Update job fields
        for field, value in update_data.items():
            setattr(job, field, value)

        # Replace requirements only if a non-null list was provided
        if (
            "requirements" in job_data.model_fields_set
            and job_data.requirements is not None
        ):
            job.requirements.clear()

            for requirement_data in job_data.requirements:
                requirement = JobRequirement(
                    **requirement_data.model_dump()
                )
                job.requirements.append(requirement)

        db.commit()
        db.refresh(job)

        return job

    except Exception:
        db.rollback()
        raise

def publish_job(
    db: Session,
    job_id: UUID,
    organization_id: UUID,
) -> Job | None:

    job = (
        db.query(Job)
        .filter(
            Job.id == job_id,
            Job.organization_id == organization_id,
        )
        .first()
    )

    if not job:
        return None

    if job.status != "DRAFT":
        raise ValueError("Only draft jobs can be published")

    if not job.title or not job.description:
        raise ValueError("Job title and description are required")

    if job.closing_at is not None:
        if job.closing_at <= datetime.now(timezone.utc):
            raise ValueError("Cannot publish a job with an expired closing date")

    try:
        job.status = "PUBLISHED"
        job.published_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(job)

        return job

    except Exception:
        db.rollback()
        raise

def pause_job(
    db: Session,
    job_id: UUID,
    organization_id: UUID,
) -> Job | None:

    job = (
        db.query(Job)
        .filter(
            Job.id == job_id,
            Job.organization_id == organization_id,
        )
        .first()
    )

    if not job:
        return None

    if job.status != "PUBLISHED":
        raise ValueError("Only published jobs can be paused")

    try:
        job.status = "PAUSED"

        db.commit()
        db.refresh(job)

        return job

    except Exception:
        db.rollback()
        raise


def close_job(
    db: Session,
    job_id: UUID,
    organization_id: UUID,
) -> Job | None:

    job = (
        db.query(Job)
        .filter(
            Job.id == job_id,
            Job.organization_id == organization_id,
        )
        .first()
    )

    if not job:
        return None

    if job.status == "CLOSED":
        raise ValueError("Job is already closed")

    try:
        job.status = "CLOSED"

        db.commit()
        db.refresh(job)

        return job

    except Exception:
        db.rollback()
        raise