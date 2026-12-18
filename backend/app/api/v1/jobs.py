
from uuid import UUID
from app.services.job_service import (
    create_job,
    update_job,
    publish_job,
    pause_job,
    close_job,
)
from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.orm import selectinload
from app.schemas.job import JobCreate, JobResponse, JobUpdate
from app.models.job import Job
from app.db.dependencies import get_db
from app.models.organization_member import OrganizationMember
from app.models.organization import Organization
from app.models.user import User



router = APIRouter()


@router.post(
    "/",
    response_model=JobResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_job_endpoint(
    job_data: JobCreate,
    db: Session = Depends(get_db),
    organization_id: UUID = Header(alias="X-Organization-ID"),
    user_id: UUID = Header(alias="X-User-ID"),
):
    # Verify that the organization exists and is active
    organization = db.query(Organization).filter(
        Organization.id == organization_id,
        Organization.is_active.is_(True),
    ).first()

    if not organization:
        raise HTTPException(
            status_code=404,
            detail="Organization not found or inactive",
        )

    # Verify that the user exists and is active
    user = db.query(User).filter(
        User.id == user_id,
        User.is_active.is_(True),
    ).first()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found or inactive",
        )

    # Verify organization membership
    membership = db.query(OrganizationMember).filter(
        OrganizationMember.organization_id == organization_id,
        OrganizationMember.user_id == user_id,
    ).first()

    if not membership:
        raise HTTPException(
            status_code=403,
            detail="User does not belong to this organization",
        )

    # Create the job
    new_job = create_job(
        db=db,
        job_data=job_data,
        organization_id=organization_id,
        created_by_user_id=user_id,
    )

    return new_job

@router.get(
    "/",
    response_model=list[JobResponse],
)
def get_all_jobs(
    db: Session = Depends(get_db),
    organization_id: UUID = Header(alias="X-Organization-ID"),
    user_id: UUID = Header(alias="X-User-ID"),
):
    # Check whether the organization exists and is active
    organization = db.query(Organization).filter(
        Organization.id == organization_id,
        Organization.is_active.is_(True),
    ).first()

    if not organization:
        raise HTTPException(
            status_code=404,
            detail="Organization not found or inactive",
        )

    # Check whether the user belongs to this organization
    membership = db.query(OrganizationMember).filter(
        OrganizationMember.organization_id == organization_id,
        OrganizationMember.user_id == user_id,
    ).first()

    if not membership:
        raise HTTPException(
            status_code=403,
            detail="User does not belong to this organization",
        )

    # Retrieve jobs belonging only to this organization
    jobs = (
        db.query(Job)
        .options(selectinload(Job.requirements))
        .filter(Job.organization_id == organization_id)
        .order_by(Job.created_at.desc())
        .all()
    )

    return jobs


@router.get(
    "/{job_id}",
    response_model=JobResponse,
)
def get_job_by_id(
    job_id: UUID,
    db: Session = Depends(get_db),
    organization_id: UUID = Header(alias="X-Organization-ID"),
    user_id: UUID = Header(alias="X-User-ID"),
):
    # Verify organization exists and is active
    organization = db.query(Organization).filter(
        Organization.id == organization_id,
        Organization.is_active.is_(True),
    ).first()

    if not organization:
        raise HTTPException(
            status_code=404,
            detail="Organization not found or inactive",
        )

    # Verify user belongs to this organization
    membership = db.query(OrganizationMember).filter(
        OrganizationMember.organization_id == organization_id,
        OrganizationMember.user_id == user_id,
    ).first()

    if not membership:
        raise HTTPException(
            status_code=403,
            detail="User does not belong to this organization",
        )

    # Retrieve job within the organization
    job = (
        db.query(Job)
        .options(selectinload(Job.requirements))
        .filter(
            Job.id == job_id,
            Job.organization_id == organization_id,
        )
        .first()
    )

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    return job


@router.patch(
    "/{job_id}",
    response_model=JobResponse,
)
def update_job_endpoint(
    job_id: UUID,
    job_data: JobUpdate,
    db: Session = Depends(get_db),
    organization_id: UUID = Header(alias="X-Organization-ID"),
    user_id: UUID = Header(alias="X-User-ID"),
):
    # Verify organization exists and is active
    organization = db.query(Organization).filter(
        Organization.id == organization_id,
        Organization.is_active.is_(True),
    ).first()

    if not organization:
        raise HTTPException(
            status_code=404,
            detail="Organization not found or inactive",
        )

    # Verify user belongs to this organization
    membership = db.query(OrganizationMember).filter(
        OrganizationMember.organization_id == organization_id,
        OrganizationMember.user_id == user_id,
    ).first()

    if not membership:
        raise HTTPException(
            status_code=403,
            detail="User does not belong to this organization",
        )

        # Update the job
    try:
        updated_job = update_job(
            db=db,
            job_id=job_id,
            organization_id=organization_id,
            job_data=job_data,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    if not updated_job:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    return updated_job


@router.patch("/{job_id}/publish", response_model=JobResponse)
def publish_job_endpoint(
    job_id: UUID,
    db: Session = Depends(get_db),
    organization_id: UUID = Header(alias="X-Organization-ID"),
    user_id: UUID = Header(alias="X-User-ID"),
):
    # Verify organization exists and is active
    organization = db.query(Organization).filter(
        Organization.id == organization_id,
        Organization.is_active.is_(True),
    ).first()

    if not organization:
        raise HTTPException(
            status_code=404,
            detail="Organization not found or inactive",
        )

    # Verify user belongs to this organization
    membership = db.query(OrganizationMember).filter(
        OrganizationMember.organization_id == organization_id,
        OrganizationMember.user_id == user_id,
    ).first()

    if not membership:
        raise HTTPException(
            status_code=403,
            detail="User does not belong to this organization",
        )

    # Publish the job
    try:
        published_job = publish_job(
            db=db,
            job_id=job_id,
            organization_id=organization_id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    if not published_job:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    return published_job


@router.patch("/{job_id}/pause", response_model=JobResponse)
def pause_job_endpoint(
    job_id: UUID,
    db: Session = Depends(get_db),
    organization_id: UUID = Header(alias="X-Organization-ID"),
    user_id: UUID = Header(alias="X-User-ID"),
):
    # Verify organization exists and is active
    organization = db.query(Organization).filter(
        Organization.id == organization_id,
        Organization.is_active.is_(True),
    ).first()

    if not organization:
        raise HTTPException(
            status_code=404,
            detail="Organization not found or inactive",
        )

    # Verify user belongs to this organization
    membership = db.query(OrganizationMember).filter(
        OrganizationMember.organization_id == organization_id,
        OrganizationMember.user_id == user_id,
    ).first()

    if not membership:
        raise HTTPException(
            status_code=403,
            detail="User does not belong to this organization",
        )

    # Pause the job
    try:
        paused_job = pause_job(
            db=db,
            job_id=job_id,
            organization_id=organization_id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    if not paused_job:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    return paused_job


@router.patch("/{job_id}/close", response_model=JobResponse)
def close_job_endpoint(
    job_id: UUID,
    db: Session = Depends(get_db),
    organization_id: UUID = Header(alias="X-Organization-ID"),
    user_id: UUID = Header(alias="X-User-ID"),
):
    # Verify organization exists and is active
    organization = db.query(Organization).filter(
        Organization.id == organization_id,
        Organization.is_active.is_(True),
    ).first()

    if not organization:
        raise HTTPException(
            status_code=404,
            detail="Organization not found or inactive",
        )

    # Verify user belongs to this organization
    membership = db.query(OrganizationMember).filter(
        OrganizationMember.organization_id == organization_id,
        OrganizationMember.user_id == user_id,
    ).first()

    if not membership:
        raise HTTPException(
            status_code=403,
            detail="User does not belong to this organization",
        )

    # Close the job
    try:
        closed_job = close_job(
            db=db,
            job_id=job_id,
            organization_id=organization_id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    if not closed_job:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    return closed_job   