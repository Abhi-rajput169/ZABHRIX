from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.dependencies import get_db
from app.models.user import User
from app.schemas.job import WorkplaceType
from app.schemas.job_application import (
    CandidateApplicationView,
    JobApplicationResponse,
    PublicJobResponse,
)
from app.services.application_service import (
    apply_to_published_job,
    get_public_published_job,
    list_candidate_own_applications,
    list_public_published_jobs,
    withdraw_candidate_application,
)
from app.services.resume_storage_service import MAX_RESUME_SIZE_BYTES


router = APIRouter()


@router.get(
    "/jobs",
    response_model=list[PublicJobResponse],
)
def discover_jobs(
    search: str | None = Query(default=None),
    workplace_type: WorkplaceType | None = Query(default=None),
    db: Session = Depends(get_db),
):
    return list_public_published_jobs(
        db=db,
        search=search,
        workplace_type=workplace_type,
    )


@router.get(
    "/jobs/{job_id}",
    response_model=PublicJobResponse,
)
def get_public_job_detail(
    job_id: UUID,
    db: Session = Depends(get_db),
):
    job = get_public_published_job(db=db, job_id=job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Published job not found",
        )
    return job


@router.post(
    "/jobs/{job_id}/apply",
    response_model=JobApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def apply_to_job(
    job_id: UUID,
    phone: str | None = Form(default=None, max_length=30),
    location: str | None = Form(default=None, max_length=200),
    linkedin_url: str | None = Form(default=None, max_length=500),
    resume: UploadFile | None = File(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume_content: bytes | None = None
    resume_filename: str | None = None
    resume_content_type: str | None = None

    if resume is not None:
        try:
            resume_content = resume.file.read(MAX_RESUME_SIZE_BYTES + 1)
            resume_filename = resume.filename
            resume_content_type = resume.content_type
        finally:
            resume.file.close()

    try:
        return apply_to_published_job(
            db=db,
            user=current_user,
            job_id=job_id,
            phone=phone,
            location=location,
            linkedin_url=linkedin_url,
            resume_filename=resume_filename,
            resume_content_type=resume_content_type,
            resume_content=resume_content,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except FileExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.get(
    "/applications",
    response_model=list[CandidateApplicationView],
)
def list_my_applications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_candidate_own_applications(db=db, user_id=current_user.id)


@router.patch(
    "/applications/{application_id}/withdraw",
    response_model=JobApplicationResponse,
)
def withdraw_my_application(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        application = withdraw_candidate_application(
            db=db,
            user_id=current_user.id,
            application_id=application_id,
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
