from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import TenantContext, require_roles
from app.db.dependencies import get_db
from app.models.job import Job
from app.models.job_application import JobApplication
from app.schemas.job_application import (
    ApplicationStatus,
    JobApplicationPipelineSummary,
    JobApplicationResponse,
    JobApplicationStatusUpdate,
)
from app.services.application_service import (
    get_job_pipeline_summary,
    update_application_status,
)


router = APIRouter()

APP_READ_ROLES = ("ADMIN", "RECRUITER", "HIRING_MANAGER")
APP_STAGE_ROLES = ("ADMIN", "RECRUITER", "HIRING_MANAGER")


def _ensure_org_job(db: Session, organization_id: UUID, job_id: UUID) -> Job:
    job = (
        db.query(Job)
        .filter(
            Job.id == job_id,
            Job.organization_id == organization_id,
        )
        .first()
    )
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    return job


@router.get(
    "/jobs/{job_id}",
    response_model=list[JobApplicationResponse],
)
def list_applications_for_job(
    job_id: UUID,
    status_filter: ApplicationStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*APP_READ_ROLES)),
):
    _ensure_org_job(db, tenant.organization_id, job_id)

    query = db.query(JobApplication).filter(
        JobApplication.organization_id == tenant.organization_id,
        JobApplication.job_id == job_id,
    )
    if status_filter is not None:
        query = query.filter(JobApplication.status == status_filter)

    return query.order_by(JobApplication.applied_at.desc()).all()


@router.get(
    "/jobs/{job_id}/pipeline",
    response_model=JobApplicationPipelineSummary,
)
def get_pipeline_summary_endpoint(
    job_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*APP_READ_ROLES)),
):
    _ensure_org_job(db, tenant.organization_id, job_id)
    return get_job_pipeline_summary(
        db=db,
        organization_id=tenant.organization_id,
        job_id=job_id,
    )


@router.get(
    "/{application_id}",
    response_model=JobApplicationResponse,
)
def get_application_detail(
    application_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*APP_READ_ROLES)),
):
    application = (
        db.query(JobApplication)
        .filter(
            JobApplication.id == application_id,
            JobApplication.organization_id == tenant.organization_id,
        )
        .first()
    )
    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found",
        )
    return application


@router.patch(
    "/{application_id}/status",
    response_model=JobApplicationResponse,
)
def change_application_status(
    application_id: UUID,
    body: JobApplicationStatusUpdate,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*APP_STAGE_ROLES)),
):
    try:
        application = update_application_status(
            db=db,
            organization_id=tenant.organization_id,
            application_id=application_id,
            new_status=body.status,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found",
        )
    return application


@router.post(
    "/{application_id}/shortlist",
    response_model=JobApplicationResponse,
)
def shortlist_application(
    application_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*APP_STAGE_ROLES)),
):
    try:
        application = update_application_status(
            db=db,
            organization_id=tenant.organization_id,
            application_id=application_id,
            new_status="SHORTLISTED",
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found",
        )
    return application


@router.post(
    "/{application_id}/reject",
    response_model=JobApplicationResponse,
)
def reject_application(
    application_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*APP_STAGE_ROLES)),
):
    try:
        application = update_application_status(
            db=db,
            organization_id=tenant.organization_id,
            application_id=application_id,
            new_status="REJECTED",
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found",
        )
    return application
