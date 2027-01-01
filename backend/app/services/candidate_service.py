from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.candidate import Candidate
from app.schemas.candidate import CandidateCreate


def normalize_email(email: str | None) -> str | None:
    if email is None:
        return None

    cleaned = email.strip().lower()
    return cleaned or None


def get_candidate_by_id(
    db: Session,
    organization_id: UUID,
    candidate_id: UUID,
) -> Candidate | None:
    return (
        db.query(Candidate)
        .filter(
            Candidate.id == candidate_id,
            Candidate.organization_id == organization_id,
        )
        .first()
    )


def get_candidate_by_email(
    db: Session,
    organization_id: UUID,
    email: str,
) -> Candidate | None:
    normalized = normalize_email(email)
    if normalized is None:
        return None

    return (
        db.query(Candidate)
        .filter(
            Candidate.organization_id == organization_id,
            Candidate.email == normalized,
        )
        .first()
    )


def list_candidates(
    db: Session,
    organization_id: UUID,
) -> list[Candidate]:
    return (
        db.query(Candidate)
        .filter(Candidate.organization_id == organization_id)
        .order_by(Candidate.created_at.desc())
        .all()
    )


def get_or_create_candidate(
    db: Session,
    organization_id: UUID,
    candidate_data: CandidateCreate,
    *,
    commit: bool = True,
) -> tuple[Candidate, bool]:
    """Return (candidate, created).

    Deduplicates by normalized email within the organization.
    Candidates without an email always create a new record so unrelated
    profiles are never merged together.
    """
    normalized_email = normalize_email(candidate_data.email)

    if normalized_email is not None:
        existing = get_candidate_by_email(
            db=db,
            organization_id=organization_id,
            email=normalized_email,
        )
        if existing is not None:
            return existing, False

    candidate = Candidate(
        organization_id=organization_id,
        full_name=candidate_data.full_name,
        email=normalized_email,
        phone=candidate_data.phone,
        location=candidate_data.location,
        linkedin_url=candidate_data.linkedin_url,
    )

    try:
        with db.begin_nested():
            db.add(candidate)
            db.flush()
    except IntegrityError:
        if normalized_email is None:
            raise

        existing = get_candidate_by_email(
            db=db,
            organization_id=organization_id,
            email=normalized_email,
        )
        if existing is not None:
            return existing, False
        raise

    if commit:
        db.commit()
        db.refresh(candidate)

    return candidate, True