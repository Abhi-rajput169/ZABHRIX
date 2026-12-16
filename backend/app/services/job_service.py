
from uuid import UUID

from sqlalchemy.orm import Session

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
