from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app.api.dependencies import TenantContext, require_roles
from app.db.dependencies import get_db
from app.models.job import Job
from app.schemas.job import JobCreate, JobResponse, JobUpdate
from app.services.job_service import (
    close_job,
    create_job,
    pause_job,
    publish_job,
    update_job,
)


router = APIRouter()

JOB_READ_ROLES = ("ADMIN", "RECRUITER", "HIRING_MANAGER")
JOB_WRITE_ROLES = ("ADMIN", "RECRUITER")


@router.post(
    "/",
    response_model=JobResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_job_endpoint(
    job_data: JobCreate,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*JOB_WRITE_ROLES)),
):
    return create_job(
        db=db,
        job_data=job_data,
        organization_id=tenant.organization_id,
        created_by_user_id=tenant.user_id,
    )


@router.get(
    "/",
    response_model=list[JobResponse],
)
def get_all_jobs(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*JOB_READ_ROLES)),
):
    return (
        db.query(Job)
        .options(selectinload(Job.requirements))
        .filter(Job.organization_id == tenant.organization_id)
        .order_by(Job.created_at.desc())
        .all()
    )


@router.get(
    "/{job_id}",
    response_model=JobResponse,
)
def get_job_by_id(
    job_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*JOB_READ_ROLES)),
):
    job = (
        db.query(Job)
        .options(selectinload(Job.requirements))
        .filter(
            Job.id == job_id,
            Job.organization_id == tenant.organization_id,
        )
        .first()
    )
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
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
    tenant: TenantContext = Depends(require_roles(*JOB_WRITE_ROLES)),
):
    try:
        updated_job = update_job(
            db=db,
            job_id=job_id,
            organization_id=tenant.organization_id,
            job_data=job_data,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    if not updated_job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    return updated_job


@router.patch("/{job_id}/publish", response_model=JobResponse)
def publish_job_endpoint(
    job_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*JOB_WRITE_ROLES)),
):
    try:
        published_job = publish_job(
            db=db,
            job_id=job_id,
            organization_id=tenant.organization_id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    if not published_job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    return published_job


@router.patch("/{job_id}/pause", response_model=JobResponse)
def pause_job_endpoint(
    job_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*JOB_WRITE_ROLES)),
):
    try:
        paused_job = pause_job(
            db=db,
            job_id=job_id,
            organization_id=tenant.organization_id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    if not paused_job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    return paused_job


@router.patch("/{job_id}/close", response_model=JobResponse)
def close_job_endpoint(
    job_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*JOB_WRITE_ROLES)),
):
    try:
        closed_job = close_job(
            db=db,
            job_id=job_id,
            organization_id=tenant.organization_id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    if not closed_job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    return closed_job
