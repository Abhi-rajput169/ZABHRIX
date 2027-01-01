from dataclasses import dataclass
import hashlib
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.candidate import Candidate
from app.models.candidate_resume import CandidateResume
from app.models.job_application import JobApplication
from app.schemas.candidate import CandidateCreate
from app.schemas.job_application import ApplicationSourceType
from app.services.candidate_service import (
    get_candidate_by_id,
    get_or_create_candidate,
)
from app.services.resume_intelligence_service import parse_and_save_resume_data
from app.services.resume_parser_service import (
    ResumeParsingError,
    extract_email_from_text,
    extract_resume_text,
)
from app.services.resume_storage_service import (
    delete_stored_resume,
    resolve_storage_path,
    save_resume_file,
    validate_resume_file,
)


@dataclass(frozen=True)
class ResumeIngestionResult:
    original_filename: str
    candidate: Candidate
    resume: CandidateResume
    application: JobApplication
    candidate_created: bool
    resume_created: bool
    application_created: bool
    parsing_error: str | None = None


def _find_resume_by_hash(
    db: Session,
    organization_id: UUID,
    file_hash: str,
) -> CandidateResume | None:
    # Join Candidate so SHA-256 deduplication never crosses tenant boundaries
    return (
        db.query(CandidateResume)
        .join(Candidate, CandidateResume.candidate_id == Candidate.id)
        .filter(
            Candidate.organization_id == organization_id,
            CandidateResume.file_hash == file_hash,
        )
        .first()
    )


def _get_job_application(
    db: Session,
    organization_id: UUID,
    job_id: UUID,
    candidate_id: UUID,
) -> JobApplication | None:
    return (
        db.query(JobApplication)
        .filter(
            JobApplication.organization_id == organization_id,
            JobApplication.job_id == job_id,
            JobApplication.candidate_id == candidate_id,
        )
        .first()
    )


def get_or_create_job_application(
    db: Session,
    organization_id: UUID,
    job_id: UUID,
    candidate_id: UUID,
    created_by_user_id: UUID | None,
    source_type: ApplicationSourceType,
    *,
    commit: bool = True,
) -> tuple[JobApplication, bool]:
    existing = _get_job_application(
        db=db,
        organization_id=organization_id,
        job_id=job_id,
        candidate_id=candidate_id,
    )
    if existing is not None:
        return existing, False

    application = JobApplication(
        organization_id=organization_id,
        job_id=job_id,
        candidate_id=candidate_id,
        created_by_user_id=created_by_user_id,
        source_type=source_type,
        status="NEW",
    )

    try:
        with db.begin_nested():
            db.add(application)
            db.flush()
    except IntegrityError:
        existing = _get_job_application(
            db=db,
            organization_id=organization_id,
            job_id=job_id,
            candidate_id=candidate_id,
        )
        if existing is not None:
            return existing, False
        raise

    if commit:
        db.commit()
        db.refresh(application)

    return application, True


def _build_candidate_data(raw_email: str | None) -> CandidateCreate:
    if not raw_email:
        return CandidateCreate()

    try:
        return CandidateCreate(email=raw_email)
    except ValidationError:
        # Regex can occasionally match malformed strings; don't fail the upload
        return CandidateCreate()


def ingest_resume_for_job(
    db: Session,
    organization_id: UUID,
    job_id: UUID,
    uploaded_by_user_id: UUID,
    filename: str | None,
    content_type: str | None,
    content: bytes,
    source_type: ApplicationSourceType = "BULK_UPLOAD",
) -> ResumeIngestionResult:
    # 1. Validate before touching disk or database
    safe_name, _ = validate_resume_file(filename, content_type, content)
    file_hash = hashlib.sha256(content).hexdigest()

    # 2. Check SHA-256 duplicate within this organization
    existing_resume = _find_resume_by_hash(
        db=db,
        organization_id=organization_id,
        file_hash=file_hash,
    )
    if existing_resume is not None:
        candidate = get_candidate_by_id(
            db=db,
            organization_id=organization_id,
            candidate_id=existing_resume.candidate_id,
        )
        if candidate is None:
            raise RuntimeError("Candidate record missing for existing resume")

        try:
            application, application_created = get_or_create_job_application(
                db=db,
                organization_id=organization_id,
                job_id=job_id,
                candidate_id=candidate.id,
                created_by_user_id=uploaded_by_user_id,
                source_type=source_type,
                commit=False,
            )
            db.commit()
            db.refresh(candidate)
            db.refresh(existing_resume)
            db.refresh(application)
        except Exception:
            db.rollback()
            raise

        return ResumeIngestionResult(
            original_filename=safe_name,
            candidate=candidate,
            resume=existing_resume,
            application=application,
            candidate_created=False,
            resume_created=False,
            application_created=application_created,
        )

    # 3. Store new file on disk (clean up if DB write fails later)
    stored_file = save_resume_file(
        organization_id=organization_id,
        filename=filename,
        content_type=content_type,
        content=content,
    )

    try:
        # 4. Extract text & email (parsing failure marks FAILED instead of crashing)
        parsing_error: str | None = None
        extracted_text: str | None = None
        extracted_email: str | None = None
        parsing_status = "COMPLETED"

        try:
            extracted_text = extract_resume_text(
                file_path=resolve_storage_path(stored_file.storage_path),
                file_type=stored_file.file_type,
            )
            extracted_email = extract_email_from_text(extracted_text)
        except ResumeParsingError as exc:
            parsing_status = "FAILED"
            parsing_error = str(exc)

        # 5. Create/resolve candidate, save resume metadata, create/resolve application
        candidate, candidate_created = get_or_create_candidate(
            db=db,
            organization_id=organization_id,
            candidate_data=_build_candidate_data(extracted_email),
            commit=False,
        )

        resume = CandidateResume(
            candidate_id=candidate.id,
            uploaded_by_user_id=uploaded_by_user_id,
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

        # Run initial structured extraction when raw text is available
        if parsing_status == "COMPLETED" and extracted_text:
            parse_and_save_resume_data(
                db=db,
                organization_id=organization_id,
                resume=resume,
                commit=False,
            )

        application, application_created = get_or_create_job_application(
            db=db,
            organization_id=organization_id,
            job_id=job_id,
            candidate_id=candidate.id,
            created_by_user_id=uploaded_by_user_id,
            source_type=source_type,
            commit=False,
        )

        db.commit()
        db.refresh(candidate)
        db.refresh(resume)
        db.refresh(application)

        return ResumeIngestionResult(
            original_filename=stored_file.original_filename,
            candidate=candidate,
            resume=resume,
            application=application,
            candidate_created=candidate_created,
            resume_created=True,
            application_created=application_created,
            parsing_error=parsing_error,
        )
    except Exception:
        db.rollback()
        delete_stored_resume(stored_file.storage_path)
        raise
