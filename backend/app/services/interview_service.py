from datetime import datetime, timezone
from decimal import Decimal
import re
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session, selectinload

from app.models.ai_interview import AIInterview
from app.models.ai_interview_question import AIInterviewQuestion
from app.models.candidate import Candidate
from app.models.candidate_match_assessment import CandidateMatchAssessment
from app.models.candidate_resume import CandidateResume
from app.models.job import Job
from app.models.job_application import JobApplication
from app.models.organization import Organization
from app.models.resume_parsed_data import ResumeParsedData
from app.schemas.ai_interview import (
    AnswerItem,
    CandidateInterviewQuestionView,
    CandidateInterviewView,
    InterviewMode,
)
from app.services.ai_client import generate_json_completion
from app.services.interview_storage_service import (
    delete_interview_recording,
    save_interview_recording,
)


VALID_CATEGORIES = {
    "TECHNICAL",
    "SYSTEM_DESIGN",
    "EXPERIENCE",
    "BEHAVIORAL",
    "SKILL_GAP",
}
VALID_RECOMMENDATIONS = {
    "STRONG_ADVANCE",
    "ADVANCE",
    "HOLD",
    "DO_NOT_ADVANCE",
}
DISCLAIMER = (
    "AI interview evaluation is decision-support only. Human recruiters "
    "retain final hiring authority."
)


def _recommendation_from_score(score: Decimal) -> str:
    if score >= Decimal("82"):
        return "STRONG_ADVANCE"
    if score >= Decimal("65"):
        return "ADVANCE"
    if score >= Decimal("45"):
        return "HOLD"
    return "DO_NOT_ADVANCE"


def _clamp_score(value: Any, fallback: float = 50.0) -> Decimal:
    try:
        num = float(value)
    except (TypeError, ValueError):
        num = fallback
    num = max(0.0, min(100.0, num))
    return Decimal(f"{num:.2f}")


def _generate_offline_questions(
    job: Job,
    missing_mandatory: list[str],
    parsed_skills: list[str],
    question_count: int,
) -> list[dict[str, Any]]:
    questions: list[dict[str, Any]] = []

    if missing_mandatory:
        gap = missing_mandatory[0]
        questions.append(
            {
                "category": "SKILL_GAP",
                "question_text": (
                    f"Your resume does not highlight hands-on experience with {gap}. "
                    f"How would you approach ramping up on {gap} for this {job.title} role, "
                    "and what comparable tools have you used?"
                ),
                "rationale": f"Probes missing mandatory requirement: {gap}.",
                "expected_signals": [
                    f"Honesty about current {gap} familiarity",
                    "Transferable concepts from related tools",
                    "Concrete ramp-up or learning plan",
                ],
            }
        )

    skill_label = ", ".join(parsed_skills[:3]) if parsed_skills else job.title
    templates = [
        (
            "TECHNICAL",
            f"Walk us through the most complex project where you applied {skill_label}. What technical trade-offs did you make?",
            "Evaluates real depth behind listed resume skills.",
            ["Clear problem context", "Specific technical decisions", "Measured outcome"],
        ),
        (
            "SYSTEM_DESIGN",
            f"For a {job.title} building production systems, how would you design for reliability, security, and maintainability?",
            "Assesses architecture and production-readiness thinking.",
            ["Error handling & observability", "Security/data isolation", "Scaling considerations"],
        ),
        (
            "EXPERIENCE",
            "Describe a bug or production incident you helped diagnose. What steps did you take to isolate the root cause and prevent recurrence?",
            "Checks debugging discipline and ownership.",
            ["Structured root-cause analysis", "Clear fix", "Preventive follow-up"],
        ),
        (
            "BEHAVIORAL",
            "Tell us about a time you disagreed with a teammate or stakeholder on a technical priority. How did you reach a decision?",
            "Evaluates collaboration and communication.",
            ["Active listening", "Data/evidence-based reasoning", "Constructive outcome"],
        ),
    ]

    for category, text, rationale, signals in templates:
        if len(questions) >= question_count:
            break
        questions.append(
            {
                "category": category,
                "question_text": text,
                "rationale": rationale,
                "expected_signals": signals,
            }
        )

    return questions[:question_count]


def _generate_questions_with_ai(
    job: Job,
    candidate_text: str,
    missing_mandatory: list[str],
    parsed_skills: list[str],
    question_count: int,
    focus_notes: str | None,
) -> tuple[list[dict[str, Any]], str, str]:
    reqs_summary = "\n".join(
        f"- [{r.requirement_type}] {r.name} ({'mandatory' if r.is_mandatory else 'optional'})"
        for r in job.requirements
    ) or "No structured requirements provided."

    system_prompt = (
        "You are an expert technical recruiter designing structured, fair, "
        "bias-aware interview questions. Return ONLY a JSON object with a "
        "'questions' array. Each item must have: "
        "category (one of TECHNICAL, SYSTEM_DESIGN, EXPERIENCE, BEHAVIORAL, SKILL_GAP), "
        "question_text (string), rationale (string), expected_signals (array of 3 short strings)."
    )
    user_prompt = (
        f"Job Title: {job.title}\n"
        f"Description: {job.description[:1500]}\n"
        f"Requirements:\n{reqs_summary}\n"
        f"Missing Mandatory Skills: {', '.join(missing_mandatory) or 'None detected'}\n"
        f"Detected Candidate Skills: {', '.join(parsed_skills[:15]) or 'Unknown'}\n"
        f"Recruiter Focus Notes: {focus_notes or 'None'}\n"
        f"Resume Excerpt:\n{candidate_text[:2500]}\n\n"
        f"Generate exactly {question_count} role-specific interview questions. "
        "Never ask about protected personal attributes."
    )

    ai_result = generate_json_completion(system_prompt, user_prompt, temperature=0.4)
    if ai_result is not None:
        payload, cfg = ai_result
        raw_questions = payload.get("questions")
        if isinstance(raw_questions, list) and raw_questions:
            cleaned: list[dict[str, Any]] = []
            for item in raw_questions[:question_count]:
                if not isinstance(item, dict) or not item.get("question_text"):
                    continue
                cat = str(item.get("category") or "TECHNICAL").upper()
                if cat not in VALID_CATEGORIES:
                    cat = "TECHNICAL"
                signals = item.get("expected_signals")
                cleaned.append(
                    {
                        "category": cat,
                        "question_text": str(item["question_text"]).strip(),
                        "rationale": str(item.get("rationale") or "").strip() or None,
                        "expected_signals": [
                            str(s).strip() for s in (signals if isinstance(signals, list) else [])
                            if str(s).strip()
                        ][:5],
                    }
                )
            if cleaned:
                return cleaned, cfg.provider, cfg.model

    return (
        _generate_offline_questions(job, missing_mandatory, parsed_skills, question_count),
        "offline_template",
        "1.0.0",
    )


def create_ai_interview(
    db: Session,
    organization_id: UUID,
    job_id: UUID,
    candidate_id: UUID,
    created_by_user_id: UUID,
    question_count: int = 5,
    focus_notes: str | None = None,
    mode: InterviewMode = "VIDEO_CALL",
) -> AIInterview:
    job = (
        db.query(Job)
        .options(selectinload(Job.requirements))
        .filter(Job.id == job_id, Job.organization_id == organization_id)
        .first()
    )
    if not job:
        raise ValueError("Job not found")

    candidate = (
        db.query(Candidate)
        .filter(Candidate.id == candidate_id, Candidate.organization_id == organization_id)
        .first()
    )
    if not candidate:
        raise ValueError("Candidate not found")

    application = (
        db.query(JobApplication)
        .filter(
            JobApplication.organization_id == organization_id,
            JobApplication.job_id == job.id,
            JobApplication.candidate_id == candidate.id,
        )
        .first()
    )

    latest_resume = (
        db.query(CandidateResume)
        .filter(CandidateResume.candidate_id == candidate.id)
        .order_by(CandidateResume.uploaded_at.desc())
        .first()
    )
    parsed = (
        db.query(ResumeParsedData)
        .filter(
            ResumeParsedData.organization_id == organization_id,
            ResumeParsedData.resume_id == latest_resume.id,
        )
        .first()
        if latest_resume
        else None
    )
    latest_match = (
        db.query(CandidateMatchAssessment)
        .filter(
            CandidateMatchAssessment.organization_id == organization_id,
            CandidateMatchAssessment.job_id == job.id,
            CandidateMatchAssessment.candidate_id == candidate.id,
        )
        .order_by(CandidateMatchAssessment.created_at.desc())
        .first()
    )

    missing_mandatory = [
        str(item.get("name"))
        for item in (latest_match.missing_mandatory_requirements if latest_match else [])
        if item.get("name")
    ]
    parsed_skills = [str(s) for s in (parsed.skills if parsed else [])]
    resume_text = latest_resume.extracted_text if (latest_resume and latest_resume.extracted_text) else ""

    # VIDEO_CALL generates a personalized opening question first and adapts
    # every follow-up question live based on the candidate's spoken answers.
    initial_count = 1 if mode == "VIDEO_CALL" else question_count

    generated_questions, engine_name, engine_version = _generate_questions_with_ai(
        job=job,
        candidate_text=resume_text,
        missing_mandatory=missing_mandatory,
        parsed_skills=parsed_skills,
        question_count=initial_count,
        focus_notes=focus_notes,
    )

    interview = AIInterview(
        organization_id=organization_id,
        job_id=job.id,
        candidate_id=candidate.id,
        application_id=application.id if application else None,
        created_by_user_id=created_by_user_id,
        mode=mode,
        max_questions=question_count,
        status="INVITED",
        focus_notes=focus_notes,
        engine_name=engine_name,
        engine_version=engine_version,
        assessment_report={
            "human_review_disclaimer": DISCLAIMER,
        },
    )

    try:
        db.add(interview)
        db.flush()

        for idx, q in enumerate(generated_questions, start=1):
            db.add(
                AIInterviewQuestion(
                    organization_id=organization_id,
                    interview_id=interview.id,
                    order_index=idx,
                    category=q["category"],
                    question_text=q["question_text"],
                    rationale=q["rationale"],
                    expected_signals=q["expected_signals"],
                )
            )

        db.commit()
        return (
            db.query(AIInterview)
            .options(selectinload(AIInterview.questions))
            .filter(AIInterview.id == interview.id)
            .first()
        )
    except Exception:
        db.rollback()
        raise


def _offline_evaluate_interview(
    questions: list[AIInterviewQuestion],
) -> tuple[list[dict[str, Any]], dict[str, Any], Decimal, str, str, str]:
    per_question: list[dict[str, Any]] = []
    scores: list[Decimal] = []
    all_strengths: list[str] = []
    all_gaps: list[str] = []

    for q in questions:
        answer = (q.candidate_answer or "").strip()
        words = re.findall(r"\b\w+\b", answer)
        word_count = len(words)
        answer_lower = answer.lower()

        signals = [str(s) for s in (q.expected_signals or [])]
        matched_signals = [
            s for s in signals
            if any(
                tok in answer_lower
                for tok in re.findall(r"[a-z]{4,}", s.lower())
            )
        ]

        length_score = min(55.0, word_count * 1.1)
        signal_score = (
            (len(matched_signals) / len(signals)) * 45.0 if signals else 25.0
        )
        score = _clamp_score(length_score + signal_score)
        scores.append(score)

        strengths = []
        gaps = []
        if word_count >= 35:
            strengths.append("Provided a substantive, detailed response.")
        else:
            gaps.append("Response was brief; follow-up probing recommended.")
        if matched_signals:
            strengths.append(f"Touched on expected signal(s): {', '.join(matched_signals[:2])}.")
        elif signals:
            gaps.append("Did not clearly cover the core expected technical signals.")

        all_strengths.extend(strengths)
        all_gaps.extend(gaps)
        per_question.append(
            {
                "question_id": str(q.id),
                "score": float(score),
                "feedback": (
                    f"Heuristic evaluation ({word_count} words). "
                    f"{'Good detail.' if word_count >= 35 else 'Consider asking for concrete examples in a live interview.'}"
                ),
                "strengths": strengths,
                "gaps": gaps,
            }
        )

    overall = (sum(scores) / Decimal(len(scores))).quantize(Decimal("0.01"))
    recommendation = _recommendation_from_score(overall)
    report = {
        "summary": (
            f"Completed offline heuristic evaluation across {len(questions)} question(s). "
            f"Average score: {overall}/100. {DISCLAIMER}"
        ),
        "strengths": list(dict.fromkeys(all_strengths))[:5],
        "gaps": list(dict.fromkeys(all_gaps))[:5],
        "follow_up_probes": [
            "Ask for concrete metrics, trade-offs, and architecture decisions from a live project."
        ],
        "uncertainty_notes": (
            "Evaluated using offline heuristics because no live AI response was available. "
            "Human interviewer review is strongly recommended."
        ),
        "human_review_disclaimer": DISCLAIMER,
    }
    return per_question, report, overall, recommendation, "offline_evaluator", "1.0.0"


def _evaluate_interview_with_ai(
    job: Job,
    questions: list[AIInterviewQuestion],
) -> tuple[list[dict[str, Any]], dict[str, Any], Decimal, str, str, str]:
    qa_block = []
    for q in questions:
        qa_block.append(
            f"Question ID: {q.id}\n"
            f"Category: {q.category}\n"
            f"Question: {q.question_text}\n"
            f"Expected Signals: {', '.join(q.expected_signals or [])}\n"
            f"Candidate Answer: {q.candidate_answer or '(No answer provided)'}\n"
        )

    system_prompt = (
        "You are an objective, fair recruitment assessment assistant. "
        "Evaluate candidate interview answers ONLY on job-relevant evidence. "
        "Do NOT make final hiring decisions — provide decision-support only. "
        "Return ONLY a JSON object with keys: "
        "'question_evaluations' (array of objects with question_id, score (0-100), feedback, strengths (array of strings), gaps (array of strings)), "
        "'overall_score' (0-100 number), "
        "'recommendation' (one of STRONG_ADVANCE, ADVANCE, HOLD, DO_NOT_ADVANCE), "
        "'summary' (string), "
        "'strengths' (array of strings), "
        "'gaps' (array of strings), "
        "'follow_up_probes' (array of strings), "
        "'uncertainty_notes' (string)."
    )
    user_prompt = (
        f"Job Title: {job.title}\n"
        f"Job Description Excerpt: {job.description[:1200]}\n\n"
        f"Interview Q&A:\n" + "\n---\n".join(qa_block)
    )

    ai_result = generate_json_completion(system_prompt, user_prompt, temperature=0.1)
    if ai_result is not None:
        payload, cfg = ai_result
        raw_evals = payload.get("question_evaluations")
        if isinstance(raw_evals, list) and raw_evals:
            evals: list[dict[str, Any]] = []
            for item in raw_evals:
                if not isinstance(item, dict) or not item.get("question_id"):
                    continue
                evals.append(
                    {
                        "question_id": str(item["question_id"]),
                        "score": float(_clamp_score(item.get("score"))),
                        "feedback": str(item.get("feedback") or "").strip(),
                        "strengths": [str(s) for s in (item.get("strengths") or [])][:4],
                        "gaps": [str(g) for g in (item.get("gaps") or [])][:4],
                    }
                )
            overall = _clamp_score(payload.get("overall_score"))
            rec = str(payload.get("recommendation") or "").upper()
            if rec not in VALID_RECOMMENDATIONS:
                rec = _recommendation_from_score(overall)

            summary = str(payload.get("summary") or "").strip()
            if "final hiring authority" not in summary.lower():
                summary = f"{summary} {DISCLAIMER}".strip()

            report = {
                "summary": summary,
                "strengths": [str(s) for s in (payload.get("strengths") or [])][:6],
                "gaps": [str(g) for g in (payload.get("gaps") or [])][:6],
                "follow_up_probes": [
                    str(p) for p in (payload.get("follow_up_probes") or [])
                ][:5],
                "uncertainty_notes": str(payload.get("uncertainty_notes") or "").strip()
                or "AI evaluation is based solely on written answers; verify depth in a human conversation.",
                "human_review_disclaimer": DISCLAIMER,
            }
            return evals, report, overall, rec, cfg.provider, cfg.model

    return _offline_evaluate_interview(questions)


def evaluate_interview_session(
    db: Session,
    interview: AIInterview,
) -> AIInterview:
    job = db.query(Job).filter(Job.id == interview.job_id).first()
    if job is None:
        raise ValueError("Associated job not found")

    questions = list(interview.questions)
    if not questions or not any((q.candidate_answer or "").strip() for q in questions):
        raise ValueError("At least one candidate answer is required before evaluation")

    evals, report, overall, rec, engine_name, engine_version = (
        _evaluate_interview_with_ai(job=job, questions=questions)
    )
    eval_map = {item["question_id"]: item for item in evals}

    for q in questions:
        ev = eval_map.get(str(q.id))
        if ev:
            q.score = _clamp_score(ev.get("score"))
            q.ai_feedback = ev.get("feedback")
            q.strengths = ev.get("strengths") or []
            q.gaps = ev.get("gaps") or []

    interview.overall_score = overall
    interview.recommendation = rec
    interview.assessment_report = report
    interview.engine_name = engine_name
    interview.engine_version = engine_version
    interview.status = "COMPLETED"
    interview.completed_at = datetime.now(timezone.utc)

    db.commit()
    return (
        db.query(AIInterview)
        .options(selectinload(AIInterview.questions))
        .filter(AIInterview.id == interview.id)
        .first()
    )


def submit_candidate_answers(
    db: Session,
    user_id: UUID,
    interview_id: UUID,
    answers: list[AnswerItem],
    *,
    auto_evaluate: bool = True,
) -> AIInterview | None:
    interview = (
        db.query(AIInterview)
        .join(Candidate, AIInterview.candidate_id == Candidate.id)
        .options(selectinload(AIInterview.questions))
        .filter(
            AIInterview.id == interview_id,
            Candidate.user_id == user_id,
        )
        .first()
    )
    if interview is None:
        return None

    if interview.status in {"COMPLETED", "CANCELLED"}:
        raise ValueError(f"Interview is already {interview.status.lower()}")

    now = datetime.now(timezone.utc)
    question_map = {q.id: q for q in interview.questions}
    updated_any = False

    for item in answers:
        question = question_map.get(item.question_id)
        if question is None:
            continue
        question.candidate_answer = item.answer.strip()
        question.answered_at = now
        updated_any = True

    if not updated_any:
        raise ValueError("No matching interview questions found for submitted answers")

    if interview.started_at is None:
        interview.started_at = now
    interview.status = "IN_PROGRESS"
    db.commit()

    if auto_evaluate:
        return evaluate_interview_session(db=db, interview=interview)

    return (
        db.query(AIInterview)
        .options(selectinload(AIInterview.questions))
        .filter(AIInterview.id == interview.id)
        .first()
    )


def list_candidate_interviews(
    db: Session,
    user_id: UUID,
) -> list[CandidateInterviewView]:
    rows = (
        db.query(AIInterview, Job, Organization)
        .join(Candidate, AIInterview.candidate_id == Candidate.id)
        .join(Job, AIInterview.job_id == Job.id)
        .join(Organization, AIInterview.organization_id == Organization.id)
        .options(selectinload(AIInterview.questions))
        .filter(
            Candidate.user_id == user_id,
            AIInterview.status != "CANCELLED",
        )
        .order_by(AIInterview.created_at.desc())
        .all()
    )

    return [
        CandidateInterviewView(
            id=interview.id,
            job_id=job.id,
            job_title=job.title,
            organization_name=org.name,
            mode=interview.mode,
            max_questions=interview.max_questions,
            status=interview.status,
            has_recording=bool(interview.recording_size_bytes),
            candidate_consent_given_at=interview.candidate_consent_given_at,
            overall_score=interview.overall_score,
            completed_at=interview.completed_at,
            created_at=interview.created_at,
            questions=[
                CandidateInterviewQuestionView.model_validate(q)
                for q in interview.questions
            ],
        )
        for interview, job, org in rows
    ]


def get_candidate_interview_view(
    db: Session,
    user_id: UUID,
    interview_id: UUID,
) -> CandidateInterviewView | None:
    row = (
        db.query(AIInterview, Job, Organization)
        .join(Candidate, AIInterview.candidate_id == Candidate.id)
        .join(Job, AIInterview.job_id == Job.id)
        .join(Organization, AIInterview.organization_id == Organization.id)
        .options(selectinload(AIInterview.questions))
        .filter(
            AIInterview.id == interview_id,
            Candidate.user_id == user_id,
            AIInterview.status != "CANCELLED",
        )
        .first()
    )
    if row is None:
        return None
    interview, job, org = row
    return CandidateInterviewView(
        id=interview.id,
        job_id=job.id,
        job_title=job.title,
        organization_name=org.name,
        mode=interview.mode,
        max_questions=interview.max_questions,
        status=interview.status,
        has_recording=bool(interview.recording_size_bytes),
        candidate_consent_given_at=interview.candidate_consent_given_at,
        overall_score=interview.overall_score,
        completed_at=interview.completed_at,
        created_at=interview.created_at,
        questions=[
            CandidateInterviewQuestionView.model_validate(q)
            for q in interview.questions
        ],
    )


def start_candidate_interview(
    db: Session,
    user_id: UUID,
    interview_id: UUID,
    recording_consent: bool,
) -> AIInterview | None:
    interview = (
        db.query(AIInterview)
        .join(Candidate, AIInterview.candidate_id == Candidate.id)
        .options(selectinload(AIInterview.questions))
        .filter(
            AIInterview.id == interview_id,
            Candidate.user_id == user_id,
        )
        .first()
    )
    if interview is None:
        return None

    if interview.status in {"COMPLETED", "CANCELLED"}:
        raise ValueError(f"Interview is already {interview.status.lower()}")

    if interview.mode == "VIDEO_CALL" and not recording_consent:
        raise ValueError(
            "Camera, microphone, and recording consent is required to start this video interview"
        )

    now = datetime.now(timezone.utc)
    if interview.candidate_consent_given_at is None and recording_consent:
        interview.candidate_consent_given_at = now
    if interview.started_at is None:
        interview.started_at = now
    interview.status = "IN_PROGRESS"

    db.commit()
    return (
        db.query(AIInterview)
        .options(selectinload(AIInterview.questions))
        .filter(AIInterview.id == interview.id)
        .first()
    )


def _generate_adaptive_followup(
    db: Session,
    interview: AIInterview,
) -> tuple[dict[str, Any], str, str]:
    job = (
        db.query(Job)
        .options(selectinload(Job.requirements))
        .filter(Job.id == interview.job_id)
        .first()
    )
    latest_resume = (
        db.query(CandidateResume)
        .filter(CandidateResume.candidate_id == interview.candidate_id)
        .order_by(CandidateResume.uploaded_at.desc())
        .first()
    )
    latest_match = (
        db.query(CandidateMatchAssessment)
        .filter(
            CandidateMatchAssessment.organization_id == interview.organization_id,
            CandidateMatchAssessment.job_id == interview.job_id,
            CandidateMatchAssessment.candidate_id == interview.candidate_id,
        )
        .order_by(CandidateMatchAssessment.created_at.desc())
        .first()
    )

    transcript = "\n\n".join(
        f"Q{q.order_index} ({q.category}): {q.question_text}\n"
        f"A{q.order_index}: {q.candidate_answer or '(no answer)'}"
        for q in interview.questions
    )
    missing_mandatory = [
        str(item.get("name"))
        for item in (latest_match.missing_mandatory_requirements if latest_match else [])
        if item.get("name")
    ]
    reqs_summary = "\n".join(
        f"- [{r.requirement_type}] {r.name} ({'mandatory' if r.is_mandatory else 'optional'})"
        for r in (job.requirements if job else [])
    ) or "No structured requirements."

    system_prompt = (
        "You are an experienced, warm, sharp human-like interviewer conducting a live "
        "video interview. Based DIRECTLY on the candidate's latest answer and the "
        "conversation history so far, ask ONE natural conversational follow-up question "
        "(either digging deeper into what they just claimed, clarifying trade-offs, "
        "or smoothly pivoting to an uncovered job requirement/skill gap). "
        "Keep the question concise and easy to speak aloud (1-2 sentences). "
        "Never ask about protected personal attributes. "
        "Return ONLY a JSON object with keys: "
        "category (TECHNICAL | SYSTEM_DESIGN | EXPERIENCE | BEHAVIORAL | SKILL_GAP), "
        "question_text (string), rationale (string), expected_signals (array of 3 short strings)."
    )
    user_prompt = (
        f"Job Title: {job.title if job else 'Role'}\n"
        f"Job Requirements:\n{reqs_summary}\n"
        f"Missing Mandatory Skills: {', '.join(missing_mandatory) or 'None'}\n"
        f"Recruiter Focus Notes: {interview.focus_notes or 'None'}\n"
        f"Resume Excerpt: {(latest_resume.extracted_text or '')[:1500] if latest_resume else 'None'}\n\n"
        f"Conversation So Far:\n{transcript}\n\n"
        f"Turn {len(interview.questions) + 1} of {interview.max_questions}. "
        "Ask the single best next spoken question."
    )

    ai_result = generate_json_completion(system_prompt, user_prompt, temperature=0.45)
    if ai_result is not None:
        payload, cfg = ai_result
        q_text = str(payload.get("question_text") or "").strip()
        if q_text:
            cat = str(payload.get("category") or "TECHNICAL").upper()
            if cat not in VALID_CATEGORIES:
                cat = "TECHNICAL"
            signals = payload.get("expected_signals")
            return (
                {
                    "category": cat,
                    "question_text": q_text,
                    "rationale": str(payload.get("rationale") or "").strip() or None,
                    "expected_signals": [
                        str(s).strip()
                        for s in (signals if isinstance(signals, list) else [])
                        if str(s).strip()
                    ][:5],
                },
                cfg.provider,
                cfg.model,
            )

    # Safe offline fallback referencing the candidate's previous answer
    last_answer = (interview.questions[-1].candidate_answer or "").strip()
    snippet = " ".join(last_answer.split()[:10])
    fallback_bank = _generate_offline_questions(
        job=job,
        missing_mandatory=missing_mandatory,
        parsed_skills=[],
        question_count=interview.max_questions,
    )
    fallback_idx = min(len(interview.questions), len(fallback_bank) - 1)
    chosen = dict(fallback_bank[fallback_idx])
    if snippet and len(interview.questions) == 1:
        chosen["question_text"] = (
            f"You mentioned \"{snippet}...\". Could you walk me through a concrete "
            "example or trade-off from that experience?"
        )
        chosen["rationale"] = "Follow-up probing concrete depth behind previous answer."
    return chosen, "offline_adaptive", "1.0.0"


def process_adaptive_turn(
    db: Session,
    user_id: UUID,
    interview_id: UUID,
    question_id: UUID,
    answer: str,
    *,
    end_early: bool = False,
) -> tuple[AIInterview | None, AIInterviewQuestion | None, bool]:
    """Save spoken answer and either ask an adaptive follow-up or finish & evaluate."""
    interview = (
        db.query(AIInterview)
        .join(Candidate, AIInterview.candidate_id == Candidate.id)
        .options(selectinload(AIInterview.questions))
        .filter(
            AIInterview.id == interview_id,
            Candidate.user_id == user_id,
        )
        .first()
    )
    if interview is None:
        return None, None, False

    if interview.status in {"COMPLETED", "CANCELLED"}:
        raise ValueError(f"Interview is already {interview.status.lower()}")

    target_q = next((q for q in interview.questions if q.id == question_id), None)
    if target_q is None:
        raise ValueError("Question not found in this interview")

    now = datetime.now(timezone.utc)
    target_q.candidate_answer = answer.strip()
    target_q.answered_at = now
    if interview.started_at is None:
        interview.started_at = now
    interview.status = "IN_PROGRESS"
    db.commit()

    # Reload with fresh question ordering
    interview = (
        db.query(AIInterview)
        .options(selectinload(AIInterview.questions))
        .filter(AIInterview.id == interview.id)
        .first()
    )

    answered_count = sum(1 for q in interview.questions if (q.candidate_answer or "").strip())

    # If there is already an unanswered pre-generated question (e.g. TEXT mode), serve it
    next_unanswered = next(
        (q for q in interview.questions if not (q.candidate_answer or "").strip()),
        None,
    )
    if not end_early and next_unanswered is not None:
        return interview, next_unanswered, False

    if end_early or answered_count >= interview.max_questions:
        completed = evaluate_interview_session(db=db, interview=interview)
        return completed, None, True

    q_data, engine_name, engine_version = _generate_adaptive_followup(db, interview)
    new_q = AIInterviewQuestion(
        organization_id=interview.organization_id,
        interview_id=interview.id,
        order_index=len(interview.questions) + 1,
        category=q_data["category"],
        question_text=q_data["question_text"],
        rationale=q_data["rationale"],
        expected_signals=q_data["expected_signals"],
    )
    db.add(new_q)
    interview.engine_name = engine_name
    interview.engine_version = engine_version
    db.commit()
    db.refresh(new_q)

    interview = (
        db.query(AIInterview)
        .options(selectinload(AIInterview.questions))
        .filter(AIInterview.id == interview.id)
        .first()
    )
    return interview, new_q, False


def store_candidate_interview_recording(
    db: Session,
    user_id: UUID,
    interview_id: UUID,
    filename: str | None,
    content_type: str | None,
    content: bytes,
    duration_seconds: int | None = None,
) -> AIInterview | None:
    interview = (
        db.query(AIInterview)
        .join(Candidate, AIInterview.candidate_id == Candidate.id)
        .options(selectinload(AIInterview.questions))
        .filter(
            AIInterview.id == interview_id,
            Candidate.user_id == user_id,
        )
        .first()
    )
    if interview is None:
        return None

    old_path = interview.recording_storage_path
    stored = save_interview_recording(
        organization_id=interview.organization_id,
        interview_id=interview.id,
        filename=filename,
        content_type=content_type,
        content=content,
    )

    try:
        interview.recording_storage_path = stored.storage_path
        interview.recording_content_type = stored.content_type
        interview.recording_size_bytes = stored.size_bytes
        interview.recording_duration_seconds = (
            max(0, int(duration_seconds)) if duration_seconds is not None else None
        )
        interview.recording_uploaded_at = datetime.now(timezone.utc)
        db.commit()
    except Exception:
        db.rollback()
        delete_interview_recording(stored.storage_path)
        raise

    if old_path and old_path != stored.storage_path:
        try:
            delete_interview_recording(old_path)
        except Exception:
            pass

    return (
        db.query(AIInterview)
        .options(selectinload(AIInterview.questions))
        .filter(AIInterview.id == interview.id)
        .first()
    )


def list_org_interviews(
    db: Session,
    organization_id: UUID,
    *,
    job_id: UUID | None = None,
    candidate_id: UUID | None = None,
) -> list[AIInterview]:
    query = (
        db.query(AIInterview)
        .options(selectinload(AIInterview.questions))
        .filter(AIInterview.organization_id == organization_id)
    )
    if job_id is not None:
        query = query.filter(AIInterview.job_id == job_id)
    if candidate_id is not None:
        query = query.filter(AIInterview.candidate_id == candidate_id)
    return query.order_by(AIInterview.created_at.desc()).all()


def get_org_interview(
    db: Session,
    organization_id: UUID,
    interview_id: UUID,
) -> AIInterview | None:
    return (
        db.query(AIInterview)
        .options(selectinload(AIInterview.questions))
        .filter(
            AIInterview.id == interview_id,
            AIInterview.organization_id == organization_id,
        )
        .first()
    )
