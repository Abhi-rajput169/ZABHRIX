from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import TenantContext, require_roles
from app.db.dependencies import get_db
from app.models.job import Job
from app.models.job_application import JobApplication
from app.schemas.match_assessment import MatchAssessmentResponse
from app.services.matching_service import (
    evaluate_candidate_for_job,
    get_assessment_by_id,
    list_job_assessments,
)


router = APIRouter()

ASSESSMENT_READ_ROLES = ("ADMIN", "RECRUITER", "HIRING_MANAGER")
ASSESSMENT_WRITE_ROLES = ("ADMIN", "RECRUITER")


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


@router.post(
    "/jobs/{job_id}/candidates/{candidate_id}/evaluate",
    response_model=MatchAssessmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def evaluate_candidate_endpoint(
    job_id: UUID,
    candidate_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*ASSESSMENT_WRITE_ROLES)),
):
    try:
        return evaluate_candidate_for_job(
            db=db,
            organization_id=tenant.organization_id,
            job_id=job_id,
            candidate_id=candidate_id,
            evaluated_by_user_id=tenant.user_id,
        )
    except ValueError as exc:
        detail = str(exc)
        status_code = (
            status.HTTP_404_NOT_FOUND
            if "not found" in detail.lower()
            else status.HTTP_422_UNPROCESSABLE_ENTITY
        )
        raise HTTPException(status_code=status_code, detail=detail) from exc


@router.post(
    "/jobs/{job_id}/evaluate-all",
    response_model=list[MatchAssessmentResponse],
)
def evaluate_all_applicants_endpoint(
    job_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*ASSESSMENT_WRITE_ROLES)),
):
    _ensure_org_job(db, tenant.organization_id, job_id)

    candidate_ids = [
        row.candidate_id
        for row in (
            db.query(JobApplication.candidate_id)
            .filter(
                JobApplication.organization_id == tenant.organization_id,
                JobApplication.job_id == job_id,
            )
            .all()
        )
    ]

    assessments = []
    for candidate_id in candidate_ids:
        try:
            assessment = evaluate_candidate_for_job(
                db=db,
                organization_id=tenant.organization_id,
                job_id=job_id,
                candidate_id=candidate_id,
                evaluated_by_user_id=tenant.user_id,
            )
            assessments.append(assessment)
        except ValueError:
            # Skip candidates who don't yet have parsed resume text
            continue

    assessments.sort(key=lambda item: item.overall_score, reverse=True)
    return assessments


@router.get(
    "/jobs/{job_id}",
    response_model=list[MatchAssessmentResponse],
)
def list_job_assessments_endpoint(
    job_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*ASSESSMENT_READ_ROLES)),
):
    _ensure_org_job(db, tenant.organization_id, job_id)
    return list_job_assessments(
        db=db,
        organization_id=tenant.organization_id,
        job_id=job_id,
    )


@router.get(
    "/{assessment_id}",
    response_model=MatchAssessmentResponse,
)
def get_assessment_endpoint(
    assessment_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*ASSESSMENT_READ_ROLES)),
):
    assessment = get_assessment_by_id(
        db=db,
        organization_id=tenant.organization_id,
        assessment_id=assessment_id,
    )
    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )
    return assessment
