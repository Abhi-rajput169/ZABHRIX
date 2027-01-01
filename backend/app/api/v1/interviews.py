from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.dependencies import TenantContext, get_current_user, require_roles
from app.db.dependencies import get_db
from app.models.user import User
from app.schemas.ai_interview import (
    CandidateInterviewQuestionView,
    CandidateInterviewView,
    InterviewCreateRequest,
    InterviewNextTurnRequest,
    InterviewNextTurnResponse,
    InterviewResponse,
    InterviewStartRequest,
    InterviewSubmitAnswersRequest,
)
from app.services.interview_service import (
    create_ai_interview,
    evaluate_interview_session,
    get_candidate_interview_view,
    get_org_interview,
    list_candidate_interviews,
    list_org_interviews,
    process_adaptive_turn,
    start_candidate_interview,
    store_candidate_interview_recording,
    submit_candidate_answers,
)
from app.services.interview_storage_service import (
    MAX_RECORDING_SIZE_BYTES,
    resolve_recording_path,
)


router = APIRouter()

INTERVIEW_READ_ROLES = ("ADMIN", "RECRUITER", "HIRING_MANAGER")
INTERVIEW_WRITE_ROLES = ("ADMIN", "RECRUITER")


@router.get(
    "/my",
    response_model=list[CandidateInterviewView],
)
def get_my_interviews(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_candidate_interviews(db=db, user_id=current_user.id)


@router.get(
    "/my/{interview_id}",
    response_model=CandidateInterviewView,
)
def get_my_interview_detail(
    interview_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    view = get_candidate_interview_view(
        db=db,
        user_id=current_user.id,
        interview_id=interview_id,
    )
    if view is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )
    return view


@router.post(
    "/{interview_id}/start",
    response_model=CandidateInterviewView,
)
def start_my_interview(
    interview_id: UUID,
    body: InterviewStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        interview = start_candidate_interview(
            db=db,
            user_id=current_user.id,
            interview_id=interview_id,
            recording_consent=body.recording_consent,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    return get_candidate_interview_view(db, current_user.id, interview.id)


@router.post(
    "/{interview_id}/next-turn",
    response_model=InterviewNextTurnResponse,
)
def adaptive_next_turn(
    interview_id: UUID,
    body: InterviewNextTurnRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        interview, next_q, done = process_adaptive_turn(
            db=db,
            user_id=current_user.id,
            interview_id=interview_id,
            question_id=body.question_id,
            answer=body.answer,
            end_early=body.end_early,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    view = get_candidate_interview_view(db, current_user.id, interview.id)
    return InterviewNextTurnResponse(
        done=done,
        next_question=(
            CandidateInterviewQuestionView.model_validate(next_q)
            if next_q is not None
            else None
        ),
        interview=view,
    )


@router.post(
    "/{interview_id}/recording",
    response_model=CandidateInterviewView,
)
def upload_interview_recording(
    interview_id: UUID,
    recording: UploadFile = File(...),
    duration_seconds: int | None = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        content = recording.file.read(MAX_RECORDING_SIZE_BYTES + 1)
    finally:
        recording.file.close()

    try:
        interview = store_candidate_interview_recording(
            db=db,
            user_id=current_user.id,
            interview_id=interview_id,
            filename=recording.filename,
            content_type=recording.content_type,
            content=content,
            duration_seconds=duration_seconds,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    return get_candidate_interview_view(db, current_user.id, interview.id)


@router.get("/{interview_id}/recording")
def stream_interview_recording(
    interview_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*INTERVIEW_READ_ROLES)),
):
    interview = get_org_interview(
        db=db,
        organization_id=tenant.organization_id,
        interview_id=interview_id,
    )
    if not interview or not interview.recording_storage_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview recording not found",
        )

    try:
        file_path = resolve_recording_path(interview.recording_storage_path)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview recording unavailable",
        ) from exc

    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview recording file missing on storage",
        )

    return FileResponse(
        path=file_path,
        media_type=interview.recording_content_type or "video/webm",
        filename=f"interview-{interview.id}.webm",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.post(
    "/{interview_id}/submit",
    response_model=CandidateInterviewView,
)
def submit_my_interview_answers(
    interview_id: UUID,
    body: InterviewSubmitAnswersRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        interview = submit_candidate_answers(
            db=db,
            user_id=current_user.id,
            interview_id=interview_id,
            answers=body.answers,
            auto_evaluate=True,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    if not interview:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    return get_candidate_interview_view(db, current_user.id, interview.id)


@router.post(
    "/",
    response_model=InterviewResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_interview_endpoint(
    body: InterviewCreateRequest,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*INTERVIEW_WRITE_ROLES)),
):
    try:
        return create_ai_interview(
            db=db,
            organization_id=tenant.organization_id,
            job_id=body.job_id,
            candidate_id=body.candidate_id,
            created_by_user_id=tenant.user_id,
            question_count=body.question_count,
            focus_notes=body.focus_notes,
            mode=body.mode,
        )
    except ValueError as exc:
        detail = str(exc)
        status_code = (
            status.HTTP_404_NOT_FOUND
            if "not found" in detail.lower()
            else status.HTTP_422_UNPROCESSABLE_CONTENT
        )
        raise HTTPException(status_code=status_code, detail=detail) from exc


@router.get(
    "/",
    response_model=list[InterviewResponse],
)
def list_interviews_endpoint(
    job_id: UUID | None = Query(default=None),
    candidate_id: UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*INTERVIEW_READ_ROLES)),
):
    return list_org_interviews(
        db=db,
        organization_id=tenant.organization_id,
        job_id=job_id,
        candidate_id=candidate_id,
    )


@router.get(
    "/{interview_id}",
    response_model=InterviewResponse,
)
def get_interview_endpoint(
    interview_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*INTERVIEW_READ_ROLES)),
):
    interview = get_org_interview(
        db=db,
        organization_id=tenant.organization_id,
        interview_id=interview_id,
    )
    if not interview:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )
    return interview


@router.post(
    "/{interview_id}/evaluate",
    response_model=InterviewResponse,
)
def evaluate_interview_endpoint(
    interview_id: UUID,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_roles(*INTERVIEW_WRITE_ROLES)),
):
    interview = get_org_interview(
        db=db,
        organization_id=tenant.organization_id,
        interview_id=interview_id,
    )
    if not interview:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    try:
        return evaluate_interview_session(db=db, interview=interview)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
