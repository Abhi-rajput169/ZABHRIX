from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.dependencies import TenantContext, require_roles
from app.db.dependencies import get_db
from app.models.candidate import Candidate
from app.models.candidate_resume import CandidateResume
from app.models.job import Job
from app.models.job_application import JobApplication
from app.schemas.candidate import CandidateResponse
from app.schemas.candidate_intake import (
    BulkResumeUploadResponse,
    ResumeUploadItemResult,
)
from app.schemas.candidate_resume import (
    CandidateResumeDetailResponse,
    CandidateResumeResponse,
)
from app.schemas.job_application import JobApplicationResponse
from app.schemas.resume_parsed_data import (
    ResumeParsedDataResponse,
    ResumeParsedDataUpdate,
)
from app.services.candidate_intake_service import ingest_resume_for_job
from app.services.candidate_service import get_candidate_by_id, list_candidates
from app.services.resume_intelligence_service import (
    get_parsed_resume_data,
    parse_and_save_resume_data,
    update_and_verify_parsed_resume_data,
)
from app.services.resume_storage_service import (
    MAX_RESUME_SIZE_BYTES,
    resolve_storage_path,
)


router = APIRouter()

MAX_FILES_PER_UPLOAD = 25
CANDIDATE_READ_ROLES = ("ADMIN", "RECRUITER", "HIRING_MANAGER")
CANDIDATE_WRITE_ROLES = ("ADMIN", "RECRUITER")

MEDIA_TYPES = {
    "PDF": "application/pdf",
    "DOCX": (
        "application/vnd.openxmlformats-officedocument"
        ".wordprocessingml.document"
    ),
}


def _get_organization_job(
    db: Session,
    organization_id: UUID,
    job_id: UUID,
) -> Job:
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


def _get_organization_resume(
    db: Session,
    organization_id: UUID,
    resume_id: UUID,
) -> CandidateResume:
    # Join Candidate to enforce organization-level access control
    resume = (
        db.query(CandidateResume)
        .join(Candidate, CandidateResume.candidate_id == Candidate.id)
        .filter(
            CandidateResume.id == resume_id,
            Candidate.organization_id == organization_id,
        )
        .first()
    )
    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )
    return resume


@router.post(
    "/jobs/{job_id}/resumes/bulk-upload",
    response_model=BulkResumeUploadResponse,
    status_code=status.HTTP_200_OK,
)
def bulk_upload_resumes(
    job_id: UUID,
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*CANDIDATE_WRITE_ROLES)),
):
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one resume file is required",
        )

    if len(files) > MAX_FILES_PER_UPLOAD:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot upload more than {MAX_FILES_PER_UPLOAD} files at once",
        )

    _get_organization_job(db, tenant.organization_id, job_id)

    results: list[ResumeUploadItemResult] = []
    processed_count = 0
    duplicate_count = 0
    parsing_failed_count = 0
    rejected_count = 0

    for upload_file in files:
        raw_filename = upload_file.filename or "unnamed"
        try:
            content = upload_file.file.read(MAX_RESUME_SIZE_BYTES + 1)
            ingestion = ingest_resume_for_job(
                db=db,
                organization_id=tenant.organization_id,
                job_id=job_id,
                uploaded_by_user_id=tenant.user_id,
                filename=upload_file.filename,
                content_type=upload_file.content_type,
                content=content,
                source_type="BULK_UPLOAD",
            )
        except ValueError as exc:
            rejected_count += 1
            results.append(
                ResumeUploadItemResult(
                    filename=raw_filename,
                    status="REJECTED",
                    error=str(exc),
                )
            )
            continue
        finally:
            upload_file.file.close()

        if not ingestion.resume_created:
            item_status = "DUPLICATE_RESUME"
            duplicate_count += 1
        elif ingestion.resume.parsing_status == "FAILED":
            item_status = "PARSING_FAILED"
            parsing_failed_count += 1
        else:
            item_status = "PROCESSED"
            processed_count += 1

        results.append(
            ResumeUploadItemResult(
                filename=ingestion.original_filename,
                status=item_status,
                error=ingestion.parsing_error,
                candidate_created=ingestion.candidate_created,
                resume_created=ingestion.resume_created,
                application_created=ingestion.application_created,
                candidate=CandidateResponse.model_validate(ingestion.candidate),
                resume=CandidateResumeResponse.model_validate(ingestion.resume),
                application=JobApplicationResponse.model_validate(
                    ingestion.application
                ),
            )
        )

    return BulkResumeUploadResponse(
        job_id=job_id,
        total_files=len(files),
        processed_count=processed_count,
        duplicate_count=duplicate_count,
        parsing_failed_count=parsing_failed_count,
        rejected_count=rejected_count,
        results=results,
    )


@router.get(
    "/jobs/{job_id}/applications",
    response_model=list[JobApplicationResponse],
)
def list_job_applications(
    job_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*CANDIDATE_READ_ROLES)),
):
    _get_organization_job(db, tenant.organization_id, job_id)

    return (
        db.query(JobApplication)
        .filter(
            JobApplication.organization_id == tenant.organization_id,
            JobApplication.job_id == job_id,
        )
        .order_by(JobApplication.applied_at.desc())
        .all()
    )


@router.get(
    "/resumes/{resume_id}",
    response_model=CandidateResumeDetailResponse,
)
def get_resume_detail(
    resume_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*CANDIDATE_READ_ROLES)),
):
    return _get_organization_resume(db, tenant.organization_id, resume_id)


@router.get("/resumes/{resume_id}/download")
def download_resume_file(
    resume_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*CANDIDATE_READ_ROLES)),
):
    resume = _get_organization_resume(db, tenant.organization_id, resume_id)

    try:
        file_path = resolve_storage_path(resume.storage_path)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume file unavailable",
        ) from exc

    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume file not found on storage",
        )

    return FileResponse(
        path=file_path,
        media_type=MEDIA_TYPES.get(resume.file_type, "application/octet-stream"),
        filename=resume.original_filename,
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.post(
    "/resumes/{resume_id}/parse",
    response_model=ResumeParsedDataResponse,
)
def parse_resume_endpoint(
    resume_id: UUID,
    force: bool = Query(
        default=False,
        description="Set true to overwrite previously human-verified fields",
    ),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*CANDIDATE_WRITE_ROLES)),
):
    resume = _get_organization_resume(db, tenant.organization_id, resume_id)

    try:
        return parse_and_save_resume_data(
            db=db,
            organization_id=tenant.organization_id,
            resume=resume,
            force=force,
            commit=True,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.get(
    "/resumes/{resume_id}/parsed-data",
    response_model=ResumeParsedDataResponse,
)
def get_resume_parsed_data_endpoint(
    resume_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*CANDIDATE_READ_ROLES)),
):
    resume = _get_organization_resume(db, tenant.organization_id, resume_id)
    record = get_parsed_resume_data(db, tenant.organization_id, resume.id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Parsed resume data not found. Run /parse first.",
        )
    return record


@router.patch(
    "/resumes/{resume_id}/parsed-data",
    response_model=ResumeParsedDataResponse,
)
def update_resume_parsed_data_endpoint(
    resume_id: UUID,
    update_data: ResumeParsedDataUpdate,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*CANDIDATE_WRITE_ROLES)),
):
    resume = _get_organization_resume(db, tenant.organization_id, resume_id)

    try:
        return update_and_verify_parsed_resume_data(
            db=db,
            organization_id=tenant.organization_id,
            resume=resume,
            user_id=tenant.user_id,
            update_data=update_data,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get(
    "/",
    response_model=list[CandidateResponse],
)
def get_all_candidates(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*CANDIDATE_READ_ROLES)),
):
    return list_candidates(db=db, organization_id=tenant.organization_id)


@router.get(
    "/{candidate_id}",
    response_model=CandidateResponse,
)
def get_candidate(
    candidate_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*CANDIDATE_READ_ROLES)),
):
    candidate = get_candidate_by_id(
        db=db,
        organization_id=tenant.organization_id,
        candidate_id=candidate_id,
    )
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found",
        )
    return candidate


@router.get(
    "/{candidate_id}/resumes",
    response_model=list[CandidateResumeResponse],
)
def list_candidate_resumes(
    candidate_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*CANDIDATE_READ_ROLES)),
):
    candidate = get_candidate_by_id(
        db=db,
        organization_id=tenant.organization_id,
        candidate_id=candidate_id,
    )
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found",
        )

    return (
        db.query(CandidateResume)
        .filter(CandidateResume.candidate_id == candidate.id)
        .order_by(CandidateResume.uploaded_at.desc())
        .all()
    )
