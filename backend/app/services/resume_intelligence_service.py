from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
import re
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.candidate import Candidate
from app.models.candidate_resume import CandidateResume
from app.models.resume_parsed_data import ResumeParsedData
from app.schemas.resume_parsed_data import ResumeParsedDataUpdate
from app.services.ai_client import generate_json_completion
from app.services.candidate_service import normalize_email
from app.services.resume_parser_service import extract_email_from_text


PARSER_NAME = "rule_based"
PARSER_VERSION = "1.0.0"

PHONE_PATTERN = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3,5}\)?[\s.-]?)?\d{3,5}[\s.-]?\d{4,5}(?!\w)"
)
LINKEDIN_PATTERN = re.compile(
    r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+/?",
    re.IGNORECASE,
)
YEAR_PATTERN = re.compile(r"\b(19|20)\d{2}\b")
LOCATION_LABEL_PATTERN = re.compile(
    r"^(?:location|address|city)\s*[:\-]\s*(.+)$",
    re.IGNORECASE,
)

SECTION_HEADERS: dict[str, set[str]] = {
    "summary": {
        "summary",
        "professional summary",
        "profile",
        "objective",
        "about",
        "about me",
    },
    "skills": {
        "skills",
        "technical skills",
        "core skills",
        "key skills",
        "technologies",
        "tech stack",
    },
    "experience": {
        "experience",
        "work experience",
        "professional experience",
        "employment",
        "employment history",
        "internships",
    },
    "education": {
        "education",
        "academic background",
        "academics",
        "qualifications",
    },
    "certifications": {
        "certifications",
        "certificates",
        "licenses & certifications",
        "licenses and certifications",
        "courses & certifications",
    },
}

ALL_SECTION_NAMES = {
    heading for headings in SECTION_HEADERS.values() for heading in headings
}

KNOWN_SKILLS: list[str] = [
    "Python",
    "Java",
    "JavaScript",
    "TypeScript",
    "C++",
    "C#",
    "Go",
    "Rust",
    "SQL",
    "PostgreSQL",
    "MySQL",
    "MongoDB",
    "Redis",
    "FastAPI",
    "Django",
    "Flask",
    "Node.js",
    "React",
    "Next.js",
    "Angular",
    "Vue",
    "Tailwind CSS",
    "HTML",
    "CSS",
    "SQLAlchemy",
    "Alembic",
    "Pydantic",
    "Docker",
    "Kubernetes",
    "AWS",
    "Azure",
    "GCP",
    "Git",
    "GitHub",
    "CI/CD",
    "Linux",
    "REST API",
    "GraphQL",
    "Celery",
    "OpenAI",
    "LangChain",
    "LangGraph",
    "Machine Learning",
    "Deep Learning",
    "NLP",
    "Pandas",
    "NumPy",
    "Scikit-learn",
    "PyTorch",
    "TensorFlow",
    "Data Analysis",
    "Power BI",
    "Tableau",
    "Excel",
]


@dataclass(frozen=True)
class ParsedResumeDraft:
    full_name: str | None
    email: str | None
    phone: str | None
    location: str | None
    linkedin_url: str | None
    summary: str | None
    skills: list[str]
    experience: list[dict[str, str | None]]
    education: list[dict[str, str | None]]
    certifications: list[dict[str, str | None]]
    parser_name: str
    parser_version: str
    confidence_score: Decimal
    extraction_notes: str | None


def _normalize_heading(line: str) -> str:
    return re.sub(r"[:\-–—_]+$", "", line.strip()).strip().lower()


def _split_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {"header": []}
    current_section = "header"

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        heading_key = _normalize_heading(line)
        matched_section: str | None = None
        for section_name, aliases in SECTION_HEADERS.items():
            if heading_key in aliases:
                matched_section = section_name
                break

        if matched_section is not None:
            current_section = matched_section
            sections.setdefault(current_section, [])
            continue

        sections.setdefault(current_section, []).append(line)

    return sections


def _extract_phone(text: str) -> str | None:
    for match in PHONE_PATTERN.finditer(text):
        candidate = match.group(0).strip()
        digits = re.sub(r"\D", "", candidate)
        if 10 <= len(digits) <= 15:
            return candidate[:30]
    return None


def _extract_linkedin(text: str) -> str | None:
    match = LINKEDIN_PATTERN.search(text)
    if not match:
        return None

    url = match.group(0).strip()
    if not url.lower().startswith("http"):
        url = f"https://{url}"
    return url[:500]


def _extract_full_name(header_lines: list[str]) -> str | None:
    for line in header_lines[:5]:
        cleaned = re.sub(r"\s+", " ", line).strip()
        if not cleaned or len(cleaned) > 60:
            continue
        if _normalize_heading(cleaned) in ALL_SECTION_NAMES:
            continue
        if "@" in cleaned or "http" in cleaned.lower() or "linkedin" in cleaned.lower():
            continue
        if any(char.isdigit() for char in cleaned):
            continue

        words = cleaned.split()
        if 2 <= len(words) <= 4 and all(
            re.fullmatch(r"[A-Za-z.'-]+", word) for word in words
        ):
            return cleaned[:150]

    return None


def _extract_location(header_lines: list[str]) -> str | None:
    for line in header_lines[:8]:
        label_match = LOCATION_LABEL_PATTERN.match(line)
        if label_match:
            return label_match.group(1).strip()[:200]
    return None


def _extract_skills(text: str, skill_lines: list[str]) -> list[str]:
    found: list[str] = []
    seen_lower: set[str] = set()

    def add_skill(skill: str) -> None:
        cleaned = skill.strip(" •·|-;,.")
        if not cleaned or len(cleaned) > 60:
            return
        key = cleaned.lower()
        if key not in seen_lower:
            seen_lower.add(key)
            found.append(cleaned)

    # 1. Match known skills anywhere in resume text
    for skill in KNOWN_SKILLS:
        pattern = re.compile(
            rf"(?<![A-Za-z0-9]){re.escape(skill)}(?![A-Za-z0-9])",
            re.IGNORECASE,
        )
        if pattern.search(text):
            add_skill(skill)

    # 2. Also capture comma/pipe/bullet-separated items from explicit Skills section
    for line in skill_lines:
        content = re.sub(r"^[A-Za-z &/]+:\s*", "", line)
        parts = re.split(r"[,|•·/]+", content)
        for part in parts:
            token = part.strip()
            if token and len(token.split()) <= 4 and not token.endswith("."):
                add_skill(token)

    return found


def _extract_experience(lines: list[str]) -> list[dict[str, str | None]]:
    items: list[dict[str, str | None]] = []
    for line in lines[:25]:
        cleaned = line.lstrip("•·- ").strip()
        if not cleaned:
            continue
        items.append(
            {
                "title": None,
                "company": None,
                "duration": None,
                "description": cleaned,
            }
        )
    return items


def _extract_education(lines: list[str]) -> list[dict[str, str | None]]:
    items: list[dict[str, str | None]] = []
    for line in lines[:15]:
        cleaned = line.lstrip("•·- ").strip()
        if not cleaned:
            continue
        year_match = YEAR_PATTERN.search(cleaned)
        items.append(
            {
                "degree": None,
                "institution": None,
                "year": year_match.group(0) if year_match else None,
                "details": cleaned,
            }
        )
    return items


def _extract_certifications(lines: list[str]) -> list[dict[str, str | None]]:
    items: list[dict[str, str | None]] = []
    for line in lines[:15]:
        cleaned = line.lstrip("•·- ").strip()
        if not cleaned:
            continue
        year_match = YEAR_PATTERN.search(cleaned)
        items.append(
            {
                "name": cleaned,
                "issuer": None,
                "year": year_match.group(0) if year_match else None,
            }
        )
    return items


def _calculate_confidence(
    full_name: str | None,
    email: str | None,
    phone: str | None,
    skills: list[str],
    experience: list[dict[str, str | None]],
    education: list[dict[str, str | None]],
) -> tuple[Decimal, str]:
    weights = [
        ("full_name", full_name is not None, Decimal("0.15")),
        ("email", email is not None, Decimal("0.20")),
        ("phone", phone is not None, Decimal("0.15")),
        ("skills", len(skills) > 0, Decimal("0.20")),
        ("experience", len(experience) > 0, Decimal("0.15")),
        ("education", len(education) > 0, Decimal("0.15")),
    ]

    score = Decimal("0.00")
    missing: list[str] = []

    for field_name, present, weight in weights:
        if present:
            score += weight
        else:
            missing.append(field_name)

    if missing:
        notes = (
            f"Rule-based extraction (v{PARSER_VERSION}). "
            f"Missing or uncertain fields: {', '.join(missing)}. "
            "Human review recommended."
        )
    else:
        notes = (
            f"Rule-based extraction (v{PARSER_VERSION}). "
            "All core sections detected. Human review recommended before decisions."
        )

    return score.quantize(Decimal("0.01")), notes


def _clean_item_list(raw: object, allowed_keys: tuple[str, ...], limit: int = 20) -> list[dict[str, str | None]]:
    if not isinstance(raw, list):
        return []
    result: list[dict[str, str | None]] = []
    for item in raw[:limit]:
        if isinstance(item, dict):
            cleaned = {
                key: (str(item[key]).strip()[:500] if item.get(key) not in (None, "") else None)
                for key in allowed_keys
            }
            if any(cleaned.values()):
                result.append(cleaned)
    return result


def _try_llm_extract_resume(extracted_text: str) -> ParsedResumeDraft | None:
    system_prompt = (
        "You are a precise resume parser. Extract structured information strictly "
        "from the provided resume text (including any URLs in the LINKS section). "
        "Never fabricate missing details — use null when not present. "
        "Return ONLY a JSON object with keys: "
        "full_name (string|null), email (string|null), phone (string|null), "
        "location (string|null), linkedin_url (string|null), summary (string|null), "
        "skills (array of strings), "
        "experience (array of {title, company, duration, description}), "
        "education (array of {degree, institution, year, details}), "
        "certifications (array of {name, issuer, year}), "
        "confidence_score (number 0 to 1), "
        "extraction_notes (string)."
    )
    user_prompt = f"Resume Text:\n{extracted_text[:12000]}"

    result = generate_json_completion(system_prompt, user_prompt, temperature=0.0)
    if result is None:
        return None

    payload, cfg = result
    try:
        raw_conf = float(payload.get("confidence_score", 0.75))
    except (TypeError, ValueError):
        raw_conf = 0.75
    confidence = Decimal(f"{max(0.0, min(1.0, raw_conf)):.2f}")

    def _opt_str(key: str, max_len: int) -> str | None:
        val = payload.get(key)
        if val in (None, ""):
            return None
        return str(val).strip()[:max_len] or None

    raw_skills = payload.get("skills")
    skills = [
        str(s).strip()[:60]
        for s in (raw_skills if isinstance(raw_skills, list) else [])
        if str(s).strip()
    ][:60]

    email_val = normalize_email(_opt_str("email", 255))
    linkedin_val = _opt_str("linkedin_url", 500)
    if linkedin_val and not linkedin_val.lower().startswith("http"):
        linkedin_val = f"https://{linkedin_val}"[:500]

    notes = _opt_str("extraction_notes", 1000) or (
        f"Extracted via {cfg.provider} ({cfg.model}). Human review recommended."
    )

    return ParsedResumeDraft(
        full_name=_opt_str("full_name", 150),
        email=email_val,
        phone=_opt_str("phone", 30),
        location=_opt_str("location", 200),
        linkedin_url=linkedin_val,
        summary=_opt_str("summary", 2000),
        skills=skills,
        experience=_clean_item_list(
            payload.get("experience"),
            ("title", "company", "duration", "description"),
        ),
        education=_clean_item_list(
            payload.get("education"),
            ("degree", "institution", "year", "details"),
        ),
        certifications=_clean_item_list(
            payload.get("certifications"),
            ("name", "issuer", "year"),
        ),
        parser_name=cfg.provider,
        parser_version=cfg.model[:30],
        confidence_score=confidence,
        extraction_notes=notes,
    )


def extract_structured_resume_data(
    extracted_text: str,
    *,
    use_ai: bool = True,
) -> ParsedResumeDraft:
    if use_ai:
        llm_draft = _try_llm_extract_resume(extracted_text)
        if llm_draft is not None:
            return llm_draft

    sections = _split_sections(extracted_text)
    header_lines = sections.get("header", [])

    full_name = _extract_full_name(header_lines)
    email = extract_email_from_text(extracted_text)
    phone = _extract_phone(extracted_text)
    location = _extract_location(header_lines)
    linkedin_url = _extract_linkedin(extracted_text)

    summary_lines = sections.get("summary", [])
    summary = " ".join(summary_lines).strip() or None

    skills = _extract_skills(extracted_text, sections.get("skills", []))
    experience = _extract_experience(sections.get("experience", []))
    education = _extract_education(sections.get("education", []))
    certifications = _extract_certifications(sections.get("certifications", []))

    confidence_score, extraction_notes = _calculate_confidence(
        full_name=full_name,
        email=email,
        phone=phone,
        skills=skills,
        experience=experience,
        education=education,
    )

    return ParsedResumeDraft(
        full_name=full_name,
        email=email,
        phone=phone,
        location=location,
        linkedin_url=linkedin_url,
        summary=summary,
        skills=skills,
        experience=experience,
        education=education,
        certifications=certifications,
        parser_name=PARSER_NAME,
        parser_version=PARSER_VERSION,
        confidence_score=confidence_score,
        extraction_notes=extraction_notes,
    )


def parse_and_save_resume_data(
    db: Session,
    organization_id: UUID,
    resume: CandidateResume,
    *,
    force: bool = False,
    commit: bool = True,
) -> ResumeParsedData:
    if not resume.extracted_text:
        raise ValueError("Resume has no extracted text to analyze")

    existing = (
        db.query(ResumeParsedData)
        .filter(
            ResumeParsedData.organization_id == organization_id,
            ResumeParsedData.resume_id == resume.id,
        )
        .first()
    )

    # Never silently overwrite human-verified corrections
    if existing is not None and existing.is_human_verified and not force:
        return existing

    draft = extract_structured_resume_data(resume.extracted_text)

    if existing is None:
        record = ResumeParsedData(
            organization_id=organization_id,
            resume_id=resume.id,
            full_name=draft.full_name,
            email=draft.email,
            phone=draft.phone,
            location=draft.location,
            linkedin_url=draft.linkedin_url,
            summary=draft.summary,
            skills=draft.skills,
            experience=draft.experience,
            education=draft.education,
            certifications=draft.certifications,
            parser_name=draft.parser_name,
            parser_version=draft.parser_version,
            confidence_score=draft.confidence_score,
            extraction_notes=draft.extraction_notes,
        )
        db.add(record)
    else:
        record = existing
        record.full_name = draft.full_name
        record.email = draft.email
        record.phone = draft.phone
        record.location = draft.location
        record.linkedin_url = draft.linkedin_url
        record.summary = draft.summary
        record.skills = draft.skills
        record.experience = draft.experience
        record.education = draft.education
        record.certifications = draft.certifications
        record.parser_name = draft.parser_name
        record.parser_version = draft.parser_version
        record.confidence_score = draft.confidence_score
        record.extraction_notes = draft.extraction_notes
        record.is_human_verified = False
        record.verified_by_user_id = None
        record.verified_at = None

    if commit:
        db.commit()
        db.refresh(record)
    else:
        db.flush()

    return record


def get_parsed_resume_data(
    db: Session,
    organization_id: UUID,
    resume_id: UUID,
) -> ResumeParsedData | None:
    return (
        db.query(ResumeParsedData)
        .filter(
            ResumeParsedData.organization_id == organization_id,
            ResumeParsedData.resume_id == resume_id,
        )
        .first()
    )


def update_and_verify_parsed_resume_data(
    db: Session,
    organization_id: UUID,
    resume: CandidateResume,
    user_id: UUID,
    update_data: ResumeParsedDataUpdate,
) -> ResumeParsedData:
    record = get_parsed_resume_data(db, organization_id, resume.id)
    if record is None:
        raise ValueError("Resume has not been parsed yet")

    fields = update_data.model_dump(exclude_unset=True)

    for field, value in fields.items():
        setattr(record, field, value)

    record.is_human_verified = True
    record.verified_by_user_id = user_id
    record.verified_at = datetime.now(timezone.utc)

    # Sync human-verified contact details onto the linked candidate profile
    candidate = (
        db.query(Candidate)
        .filter(
            Candidate.id == resume.candidate_id,
            Candidate.organization_id == organization_id,
        )
        .first()
    )
    if candidate is not None:
        for profile_field in ("full_name", "phone", "location", "linkedin_url"):
            if profile_field in fields and fields[profile_field] is not None:
                setattr(candidate, profile_field, fields[profile_field])

        if "email" in fields and fields["email"] is not None:
            normalized = normalize_email(fields["email"])
            if normalized is not None:
                conflict = (
                    db.query(Candidate)
                    .filter(
                        Candidate.organization_id == organization_id,
                        Candidate.email == normalized,
                        Candidate.id != candidate.id,
                    )
                    .first()
                )
                if conflict is None:
                    candidate.email = normalized

    try:
        db.commit()
        db.refresh(record)
    except Exception:
        db.rollback()
        raise

    return record
