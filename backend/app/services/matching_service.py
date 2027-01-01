from decimal import Decimal
import re
from uuid import UUID

from sqlalchemy.orm import Session, selectinload

from app.models.candidate import Candidate
from app.models.candidate_match_assessment import CandidateMatchAssessment
from app.models.candidate_resume import CandidateResume
from app.models.job import Job
from app.models.job_application import JobApplication
from app.models.job_requirement import JobRequirement
from app.models.resume_parsed_data import ResumeParsedData
from app.services.ai_client import generate_json_completion


ENGINE_NAME = "deterministic_matcher"
ENGINE_VERSION = "1.0.0"

# Base category weights — re-normalized across whichever categories exist on a job
BASE_WEIGHTS = {
    "mandatory": Decimal("60"),
    "optional": Decimal("20"),
    "experience": Decimal("10"),
    "education": Decimal("10"),
}

STOP_WORDS = {
    "and", "the", "for", "with", "that", "this", "from", "will", "your",
    "have", "has", "are", "our", "you", "who", "all", "can", "into",
    "role", "team", "work", "job", "build", "using", "strong", "good",
    "experience", "years", "year", "plus", "required", "preferred", "looking",
}

YEARS_EXP_PATTERN = re.compile(
    r"\b(\d{1,2})\s*\+?\s*(?:years?|yrs?)(?:\s+of)?\s+(?:experience|exp)?",
    re.IGNORECASE,
)


def _find_evidence_snippet(text: str, term: str, window: int = 80) -> str | None:
    if not text or not term:
        return None

    pattern = re.compile(
        rf"(?<![A-Za-z0-9]){re.escape(term.strip())}(?![A-Za-z0-9])",
        re.IGNORECASE,
    )
    match = pattern.search(text)
    if match is None:
        return None

    start = max(0, match.start() - window)
    end = min(len(text), match.end() + window)
    snippet = re.sub(r"\s+", " ", text[start:end]).strip()
    if start > 0:
        snippet = f"...{snippet}"
    if end < len(text):
        snippet = f"{snippet}..."
    return snippet


def _match_requirement(
    requirement: JobRequirement,
    resume_text: str,
    parsed_skills_lower: set[str],
    parsed_education_text: str,
) -> tuple[bool, str | None]:
    name = requirement.name.strip()
    if not name:
        return False, None

    if requirement.requirement_type == "SKILL":
        if name.lower() in parsed_skills_lower:
            snippet = _find_evidence_snippet(resume_text, name) or f"Skill listed: {name}"
            return True, snippet

    if requirement.requirement_type == "EDUCATION":
        snippet = _find_evidence_snippet(parsed_education_text, name)
        if snippet:
            return True, snippet

    snippet = _find_evidence_snippet(resume_text, name)
    if snippet:
        return True, snippet

    # Token fallback for multi-word requirements (e.g. "REST API design")
    tokens = [
        tok for tok in re.findall(r"[A-Za-z0-9+#.]{2,}", name)
        if tok.lower() not in STOP_WORDS
    ]
    if len(tokens) >= 2:
        matched_tokens = [
            tok for tok in tokens
            if _find_evidence_snippet(resume_text, tok) is not None
        ]
        if len(matched_tokens) / len(tokens) >= 0.7:
            first_snippet = _find_evidence_snippet(resume_text, matched_tokens[0])
            return True, first_snippet

    return False, None


def _estimate_years_of_experience(resume_text: str) -> int | None:
    years = [int(m.group(1)) for m in YEARS_EXP_PATTERN.finditer(resume_text)]
    reasonable = [y for y in years if 0 < y <= 45]
    return max(reasonable) if reasonable else None


def _pct(matched: int, total: int) -> Decimal | None:
    if total == 0:
        return None
    return (Decimal(matched) * Decimal("100") / Decimal(total)).quantize(
        Decimal("0.01")
    )


def _compute_weighted_score(category_scores: dict[str, Decimal | None]) -> tuple[Decimal, dict[str, float]]:
    active_weights = {
        key: BASE_WEIGHTS[key]
        for key, score in category_scores.items()
        if score is not None
    }
    total_weight = sum(active_weights.values())
    if not active_weights or total_weight == 0:
        return Decimal("0.00"), {}

    weighted_sum = Decimal("0")
    effective_weights: dict[str, float] = {}

    for key, weight in active_weights.items():
        score = category_scores[key]
        assert score is not None
        normalized_weight = weight / total_weight
        weighted_sum += score * normalized_weight
        effective_weights[key] = round(float(normalized_weight * Decimal("100")), 2)

    return weighted_sum.quantize(Decimal("0.01")), effective_weights


def _compute_fallback_description_score(
    job: Job,
    resume_text: str,
) -> tuple[Decimal, list[dict], list[dict], list[dict]]:
    corpus = f"{job.title} {job.description}"
    raw_tokens = re.findall(r"\b[A-Za-z][A-Za-z0-9+#.-]{2,}\b", corpus)

    keywords: list[str] = []
    seen: set[str] = set()
    for token in raw_tokens:
        low = token.lower()
        if low in STOP_WORDS or low in seen:
            continue
        seen.add(low)
        keywords.append(token)
        if len(keywords) >= 20:
            break

    matched_reqs: list[dict] = []
    missing_opt: list[dict] = []
    evidence: list[dict] = []

    for kw in keywords:
        snippet = _find_evidence_snippet(resume_text, kw)
        if snippet:
            matched_reqs.append(
                {
                    "requirement_id": None,
                    "requirement_type": "KEYWORD",
                    "name": kw,
                    "is_mandatory": False,
                    "matched": True,
                }
            )
            evidence.append({"requirement_name": kw, "snippet": snippet})
        else:
            missing_opt.append(
                {
                    "requirement_id": None,
                    "requirement_type": "KEYWORD",
                    "name": kw,
                    "is_mandatory": False,
                    "matched": False,
                }
            )

    score = _pct(len(matched_reqs), len(keywords)) or Decimal("0.00")
    return score, matched_reqs, missing_opt, evidence


def evaluate_candidate_for_job(
    db: Session,
    organization_id: UUID,
    job_id: UUID,
    candidate_id: UUID,
    evaluated_by_user_id: UUID | None,
) -> CandidateMatchAssessment:
    job = (
        db.query(Job)
        .options(selectinload(Job.requirements))
        .filter(
            Job.id == job_id,
            Job.organization_id == organization_id,
        )
        .first()
    )
    if not job:
        raise ValueError("Job not found")

    candidate = (
        db.query(Candidate)
        .filter(
            Candidate.id == candidate_id,
            Candidate.organization_id == organization_id,
        )
        .first()
    )
    if not candidate:
        raise ValueError("Candidate not found")

    # Use the candidate's most recent resume that has extracted text
    resume = (
        db.query(CandidateResume)
        .filter(
            CandidateResume.candidate_id == candidate.id,
            CandidateResume.extracted_text.is_not(None),
        )
        .order_by(CandidateResume.uploaded_at.desc())
        .first()
    )
    if not resume or not resume.extracted_text:
        raise ValueError("Candidate has no parsed resume text available for matching")

    parsed = (
        db.query(ResumeParsedData)
        .filter(
            ResumeParsedData.organization_id == organization_id,
            ResumeParsedData.resume_id == resume.id,
        )
        .first()
    )

    application = (
        db.query(JobApplication)
        .filter(
            JobApplication.organization_id == organization_id,
            JobApplication.job_id == job.id,
            JobApplication.candidate_id == candidate.id,
        )
        .first()
    )

    resume_text = resume.extracted_text
    parsed_skills_lower = {
        str(s).strip().lower() for s in (parsed.skills if parsed else [])
    }
    parsed_education_text = " ".join(
        str(item.get("details") or item.get("degree") or "")
        for item in (parsed.education if parsed else [])
    )

    matched_reqs: list[dict] = []
    missing_mandatory: list[dict] = []
    missing_optional: list[dict] = []
    evidence: list[dict] = []
    uncertainty_items: list[str] = []

    mandatory_score: Decimal | None = None
    optional_score: Decimal | None = None
    experience_score: Decimal | None = None
    education_score: Decimal | None = None
    effective_weights: dict[str, float] = {}

    if not job.requirements:
        overall_score, matched_reqs, missing_optional, evidence = (
            _compute_fallback_description_score(job, resume_text)
        )
        effective_weights = {"description_keyword_fallback": 100.0}
        uncertainty_items.append(
            "Job has no structured job_requirements defined; used keyword overlap "
            "against job title and description. Add structured requirements for "
            "more reliable scoring."
        )
    else:
        mand_matched = mand_total = 0
        opt_matched = opt_total = 0
        exp_matched = exp_total = 0
        edu_matched = edu_total = 0

        candidate_years = _estimate_years_of_experience(resume_text)

        for req in job.requirements:
            if req.requirement_type == "EXPERIENCE" and req.min_years is not None:
                exp_total += 1
                if candidate_years is not None and candidate_years >= req.min_years:
                    matched = True
                    snippet = (
                        f"Detected ~{candidate_years} year(s) of experience "
                        f"(requirement: >= {req.min_years})"
                    )
                    exp_matched += 1
                else:
                    matched = False
                    snippet = None
                    if candidate_years is None:
                        uncertainty_items.append(
                            f"Could not reliably detect years of experience for "
                            f"requirement '{req.name}'."
                        )
            else:
                matched, snippet = _match_requirement(
                    requirement=req,
                    resume_text=resume_text,
                    parsed_skills_lower=parsed_skills_lower,
                    parsed_education_text=parsed_education_text,
                )
                if req.requirement_type in {"EDUCATION", "CERTIFICATION"}:
                    edu_total += 1
                    if matched:
                        edu_matched += 1

            entry = {
                "requirement_id": str(req.id),
                "requirement_type": req.requirement_type,
                "name": req.name,
                "is_mandatory": req.is_mandatory,
                "matched": matched,
            }

            if req.is_mandatory:
                mand_total += 1
                if matched:
                    mand_matched += 1
                    matched_reqs.append(entry)
                    if snippet:
                        evidence.append(
                            {"requirement_name": req.name, "snippet": snippet}
                        )
                else:
                    missing_mandatory.append(entry)
            else:
                opt_total += 1
                if matched:
                    opt_matched += 1
                    matched_reqs.append(entry)
                    if snippet:
                        evidence.append(
                            {"requirement_name": req.name, "snippet": snippet}
                        )
                else:
                    missing_optional.append(entry)

        mandatory_score = _pct(mand_matched, mand_total)
        optional_score = _pct(opt_matched, opt_total)
        experience_score = _pct(exp_matched, exp_total)
        education_score = _pct(edu_matched, edu_total)

        overall_score, effective_weights = _compute_weighted_score(
            {
                "mandatory": mandatory_score,
                "optional": optional_score,
                "experience": experience_score,
                "education": education_score,
            }
        )

    if parsed is None:
        uncertainty_items.append(
            "Structured parsed resume data was unavailable; matched directly "
            "against raw extracted resume text."
        )
    elif not parsed.is_human_verified:
        uncertainty_items.append(
            "Parsed resume fields have not yet been verified by a human recruiter."
        )

    summary = (
        f"Score {overall_score}/100 ({ENGINE_NAME} v{ENGINE_VERSION}): "
        f"{len(matched_reqs)} requirement(s) matched, "
        f"{len(missing_mandatory)} mandatory requirement(s) missing, "
        f"{len(missing_optional)} optional requirement(s) missing. "
        "Decision-support only — human recruiters retain final hiring authority."
    )

    engine_name = ENGINE_NAME
    engine_version = ENGINE_VERSION

    # Optionally enrich narrative reasoning with Gemini/OpenAI while keeping
    # scores and quoted evidence strictly grounded in deterministic checks.
    ai_narrative = generate_json_completion(
        system_prompt=(
            "You are a fair recruitment analyst. Write a concise, objective "
            "2-3 sentence recruiter assessment summary based ONLY on the facts "
            "given. Never invent skills or make a final hiring decision. "
            "Return JSON with keys: 'summary' (string) and 'uncertainty_notes' (string)."
        ),
        user_prompt=(
            f"Job: {job.title}\n"
            f"Score: {overall_score}/100\n"
            f"Matched: {', '.join(r['name'] for r in matched_reqs) or 'None'}\n"
            f"Missing Mandatory: {', '.join(r['name'] for r in missing_mandatory) or 'None'}\n"
            f"Missing Optional: {', '.join(r['name'] for r in missing_optional) or 'None'}\n"
            f"Existing uncertainty: {' '.join(uncertainty_items) or 'None'}"
        ),
        temperature=0.2,
    )
    if ai_narrative is not None:
        ai_payload, ai_cfg = ai_narrative
        ai_summary = str(ai_payload.get("summary") or "").strip()
        if ai_summary:
            summary = (
                f"{ai_summary} "
                "Decision-support only — human recruiters retain final hiring authority."
            )
            ai_unc = str(ai_payload.get("uncertainty_notes") or "").strip()
            if ai_unc:
                uncertainty_items.append(ai_unc)
            engine_name = f"hybrid_{ai_cfg.provider}"
            engine_version = ai_cfg.model[:30]

    assessment = CandidateMatchAssessment(
        organization_id=organization_id,
        job_id=job.id,
        candidate_id=candidate.id,
        application_id=application.id if application else None,
        resume_id=resume.id,
        evaluated_by_user_id=evaluated_by_user_id,
        engine_name=engine_name,
        engine_version=engine_version,
        overall_score=overall_score,
        mandatory_score=mandatory_score,
        optional_score=optional_score,
        experience_score=experience_score,
        education_score=education_score,
        score_breakdown={
            "effective_weights_pct": effective_weights,
            "matched_count": len(matched_reqs),
            "missing_mandatory_count": len(missing_mandatory),
            "missing_optional_count": len(missing_optional),
        },
        matched_requirements=matched_reqs,
        missing_mandatory_requirements=missing_mandatory,
        missing_optional_requirements=missing_optional,
        evidence_snippets=evidence,
        summary=summary,
        uncertainty_notes=" ".join(uncertainty_items) if uncertainty_items else None,
    )

    try:
        db.add(assessment)
        db.commit()
        db.refresh(assessment)
    except Exception:
        db.rollback()
        raise

    return assessment


def list_job_assessments(
    db: Session,
    organization_id: UUID,
    job_id: UUID,
) -> list[CandidateMatchAssessment]:
    return (
        db.query(CandidateMatchAssessment)
        .filter(
            CandidateMatchAssessment.organization_id == organization_id,
            CandidateMatchAssessment.job_id == job_id,
        )
        .order_by(
            CandidateMatchAssessment.overall_score.desc(),
            CandidateMatchAssessment.created_at.desc(),
        )
        .all()
    )


def get_assessment_by_id(
    db: Session,
    organization_id: UUID,
    assessment_id: UUID,
) -> CandidateMatchAssessment | None:
    return (
        db.query(CandidateMatchAssessment)
        .filter(
            CandidateMatchAssessment.id == assessment_id,
            CandidateMatchAssessment.organization_id == organization_id,
        )
        .first()
    )
