from collections import Counter
from datetime import datetime, timezone
import hashlib
from uuid import UUID

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models.candidate import Candidate
from app.models.candidate_resume import CandidateResume
from app.models.job import Job
from app.models.job_application import JobApplication
from app.models.organization import Organization
from app.models.user import User
from app.schemas.job_application import (
    ApplicationStatus,
    CandidateApplicationView,
    JobApplicationPipelineSummary,
    PublicJobResponse,
)
from app.services.candidate_service import normalize_email
from app.services.resume_intelligence_service import parse_and_save_resume_data
from app.services.resume_parser_service import (
    ResumeParsingError,
    extract_resume_text,
)
from app.services.resume_storage_service import (
    delete_stored_resume,
    resolve_storage_path,
    save_resume_file,
    validate_resume_file,
)


ALLOWED_STATUS_TRANSITIONS: dict[str, set[str]] = {
    "NEW": {"UNDER_REVIEW", "SHORTLISTED", "REJECTED", "WITHDRAWN"},
    "UNDER_REVIEW": {"SHORTLISTED", "INTERVIEW", "REJECTED", "WITHDRAWN"},
    "SHORTLISTED": {"INTERVIEW", "REJECTED", "HIRED", "WITHDRAWN"},
    "INTERVIEW": {"SHORTLISTED", "REJECTED", "HIRED", "WITHDRAWN"},
    "REJECTED": {"UNDER_REVIEW"},
    "HIRED": set(),
    "WITHDRAWN": set(),
}


def update_application_status(
    db: Session,
    organization_id: UUID,
    application_id: UUID,
    new_status: ApplicationStatus,
) -> JobApplication | None:
    application = (
        db.query(JobApplication)
        .filter(
            JobApplication.id == application_id,
            JobApplication.organization_id == organization_id,
        )
        .first()
    )
    if application is None:
        return None

    if application.status == new_status:
        return application

    allowed = ALLOWED_STATUS_TRANSITIONS.get(application.status, set())
    if new_status not in allowed:
        raise ValueError(
            f"Cannot transition application from {application.status} to {new_status}"
        )

    try:
        application.status = new_status
        db.commit()
        db.refresh(application)
    except Exception:
        db.rollback()
        raise

    return application


def get_job_pipeline_summary(
    db: Session,
    organization_id: UUID,
    job_id: UUID,
) -> JobApplicationPipelineSummary:
    applications = (
        db.query(JobApplication.status)
        .filter(
            JobApplication.organization_id == organization_id,
            JobApplication.job_id == job_id,
        )
        .all()
    )
    counts = Counter(row.status for row in applications)
    all_statuses = [
        "NEW",
        "UNDER_REVIEW",
        "SHORTLISTED",
        "INTERVIEW",
        "REJECTED",
        "HIRED",
        "WITHDRAWN",
    ]
    return JobApplicationPipelineSummary(
        job_id=job_id,
        total_applications=len(applications),
        counts_by_status={s: counts.get(s, 0) for s in all_statuses},
    )


def list_public_published_jobs(
    db: Session,
    *,
    search: str | None = None,
    workplace_type: str | None = None,
) -> list[PublicJobResponse]:
    now = datetime.now(timezone.utc)
    query = (
        db.query(Job, Organization)
        .join(Organization, Job.organization_id == Organization.id)
        .options(selectinload(Job.requirements))
        .filter(
            Job.status == "PUBLISHED",
            Organization.is_active.is_(True),
            or_(Job.closing_at.is_(None), Job.closing_at > now),
        )
    )

    if search and search.strip():
        like = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Job.title.ilike(like),
                Job.description.ilike(like),
                Job.location.ilike(like),
            )
        )

    if workplace_type:
        query = query.filter(Job.workplace_type == workplace_type.upper())

    rows = query.order_by(Job.published_at.desc(), Job.created_at.desc()).all()
    return [
        PublicJobResponse(
            id=job.id,
            organization_id=job.organization_id,
            organization_name=org.name,
            title=job.title,
            department=job.department,
            description=job.description,
            location=job.location,
            employment_type=job.employment_type,
            workplace_type=job.workplace_type,
            salary_min=job.salary_min,
            salary_max=job.salary_max,
            currency=job.currency,
            published_at=job.published_at,
            closing_at=job.closing_at,
            requirements=job.requirements,
        )
        for job, org in rows
    ]


def get_public_published_job(
    db: Session,
    job_id: UUID,
) -> PublicJobResponse | None:
    now = datetime.now(timezone.utc)
    row = (
        db.query(Job, Organization)
        .join(Organization, Job.organization_id == Organization.id)
        .options(selectinload(Job.requirements))
        .filter(
            Job.id == job_id,
            Job.status == "PUBLISHED",
            Organization.is_active.is_(True),
            or_(Job.closing_at.is_(None), Job.closing_at > now),
        )
        .first()
    )
    if row is None:
        return None

    job, org = row
    return PublicJobResponse(
        id=job.id,
        organization_id=job.organization_id,
        organization_name=org.name,
        title=job.title,
        department=job.department,
        description=job.description,
        location=job.location,
        employment_type=job.employment_type,
        workplace_type=job.workplace_type,
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        currency=job.currency,
        published_at=job.published_at,
        closing_at=job.closing_at,
        requirements=job.requirements,
    )


def apply_to_published_job(
    db: Session,
    user: User,
    job_id: UUID,
    *,
    phone: str | None = None,
    location: str | None = None,
    linkedin_url: str | None = None,
    resume_filename: str | None = None,
    resume_content_type: str | None = None,
    resume_content: bytes | None = None,
) -> JobApplication:
    now = datetime.now(timezone.utc)
    job = (
        db.query(Job)
        .join(Organization, Job.organization_id == Organization.id)
        .filter(
            Job.id == job_id,
            Job.status == "PUBLISHED",
            Organization.is_active.is_(True),
            or_(Job.closing_at.is_(None), Job.closing_at > now),
        )
        .first()
    )
    if job is None:
        raise LookupError("Published job not found or no longer accepting applications")

    # Validate optional uploaded resume BEFORE writing anything
    if resume_content is not None:
        validate_resume_file(resume_filename, resume_content_type, resume_content)

    stored_path_to_cleanup: str | None = None
    try:
        normalized_email = normalize_email(user.email)

        # Resolve candidate within this organization by user_id first, then email
        candidate = (
            db.query(Candidate)
            .filter(
                Candidate.organization_id == job.organization_id,
                Candidate.user_id == user.id,
            )
            .first()
        )
        if candidate is None and normalized_email is not None:
            candidate = (
                db.query(Candidate)
                .filter(
                    Candidate.organization_id == job.organization_id,
                    Candidate.email == normalized_email,
                )
                .first()
            )
            if candidate is not None and candidate.user_id is None:
                candidate.user_id = user.id

        if candidate is None:
            candidate = Candidate(
                organization_id=job.organization_id,
                user_id=user.id,
                full_name=user.full_name,
                email=normalized_email,
                phone=phone,
                location=location,
                linkedin_url=linkedin_url,
            )
            db.add(candidate)
            db.flush()
        else:
            if not candidate.full_name:
                candidate.full_name = user.full_name
            if phone and not candidate.phone:
                candidate.phone = phone
            if location and not candidate.location:
                candidate.location = location
            if linkedin_url and not candidate.linkedin_url:
                candidate.linkedin_url = linkedin_url

        existing_app = (
            db.query(JobApplication)
            .filter(
                JobApplication.job_id == job.id,
                JobApplication.candidate_id == candidate.id,
            )
            .first()
        )
        if existing_app is not None:
            raise FileExistsError("You have already applied to this job")

        # Save optional resume (deduplicating by SHA-256 within this org)
        if resume_content is not None:
            file_hash = hashlib.sha256(resume_content).hexdigest()
            existing_resume = (
                db.query(CandidateResume)
                .join(Candidate, CandidateResume.candidate_id == Candidate.id)
                .filter(
                    Candidate.organization_id == job.organization_id,
                    CandidateResume.file_hash == file_hash,
                )
                .first()
            )
            if existing_resume is None:
                stored_file = save_resume_file(
                    organization_id=job.organization_id,
                    filename=resume_filename,
                    content_type=resume_content_type,
                    content=resume_content,
                )
                stored_path_to_cleanup = stored_file.storage_path

                extracted_text: str | None = None
                parsing_status = "COMPLETED"
                try:
                    extracted_text = extract_resume_text(
                        file_path=resolve_storage_path(stored_file.storage_path),
                        file_type=stored_file.file_type,
                    )
                except ResumeParsingError:
                    parsing_status = "FAILED"

                resume = CandidateResume(
                    candidate_id=candidate.id,
                    uploaded_by_user_id=user.id,
                    original_filename=stored_file.original_filename,
                    stored_filename=stored_file.stored_filename,
                    storage_path=stored_file.storage_path,
                    file_type=stored_file.file_type,
                    file_size_bytes=stored_file.file_size_bytes,
                    file_hash=stored_file.file_hash,
                    parsing_status=parsing_status,
                    extracted_text=extracted_text,
                )
                db.add(resume)
                db.flush()

                if parsing_status == "COMPLETED" and extracted_text:
                    parse_and_save_resume_data(
                        db=db,
                        organization_id=job.organization_id,
                        resume=resume,
                        commit=False,
                    )

        application = JobApplication(
            organization_id=job.organization_id,
            job_id=job.id,
            candidate_id=candidate.id,
            created_by_user_id=user.id,
            source_type="DIRECT_APPLICATION",
            status="NEW",
        )
        db.add(application)
        db.commit()
        db.refresh(application)
        return application
    except (FileExistsError, LookupError, ValueError):
        db.rollback()
        if stored_path_to_cleanup:
            delete_stored_resume(stored_path_to_cleanup)
        raise
    except IntegrityError as exc:
        db.rollback()
        if stored_path_to_cleanup:
            delete_stored_resume(stored_path_to_cleanup)
        raise FileExistsError("You have already applied to this job") from exc
    except Exception:
        db.rollback()
        if stored_path_to_cleanup:
            delete_stored_resume(stored_path_to_cleanup)
        raise


def list_candidate_own_applications(
    db: Session,
    user_id: UUID,
) -> list[CandidateApplicationView]:
    rows = (
        db.query(JobApplication, Job, Organization)
        .join(Candidate, JobApplication.candidate_id == Candidate.id)
        .join(Job, JobApplication.job_id == Job.id)
        .join(Organization, JobApplication.organization_id == Organization.id)
        .filter(Candidate.user_id == user_id)
        .order_by(JobApplication.applied_at.desc())
        .all()
    )
    return [
        CandidateApplicationView(
            id=app.id,
            job_id=job.id,
            job_title=job.title,
            organization_id=org.id,
            organization_name=org.name,
            location=job.location,
            workplace_type=job.workplace_type,
            source_type=app.source_type,
            status=app.status,
            applied_at=app.applied_at,
            updated_at=app.updated_at,
        )
        for app, job, org in rows
    ]


def withdraw_candidate_application(
    db: Session,
    user_id: UUID,
    application_id: UUID,
) -> JobApplication | None:
    application = (
        db.query(JobApplication)
        .join(Candidate, JobApplication.candidate_id == Candidate.id)
        .filter(
            JobApplication.id == application_id,
            Candidate.user_id == user_id,
        )
        .first()
    )
    if application is None:
        return None

    if application.status == "WITHDRAWN":
        return application

    if "WITHDRAWN" not in ALLOWED_STATUS_TRANSITIONS.get(application.status, set()):
        raise ValueError(
            f"Application in status {application.status} cannot be withdrawn"
        )

    try:
        application.status = "WITHDRAWN"
        db.commit()
        db.refresh(application)
    except Exception:
        db.rollback()
        raise

    return application
