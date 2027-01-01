from pathlib import Path
import re

from docx import Document
import pymupdf

from app.services.candidate_service import normalize_email
from app.services.resume_storage_service import ResumeFileType


EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)


class ResumeParsingError(Exception):
    """Raised when text cannot be extracted from a resume file."""


def _clean_text(raw_text: str) -> str:
    normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.strip() for line in normalized.split("\n")]

    cleaned_lines: list[str] = []
    previous_blank = False
    for line in lines:
        if not line:
            if not previous_blank and cleaned_lines:
                cleaned_lines.append("")
            previous_blank = True
        else:
            cleaned_lines.append(line)
            previous_blank = False

    return "\n".join(cleaned_lines).strip()


def _append_unique_links(parts: list[str], raw_links: list[str]) -> list[str]:
    """Append hidden hyperlinks (e.g. LinkedIn / mailto) not visible in page text."""
    existing_lower = "\n".join(parts).lower()
    seen: set[str] = set()
    extras: list[str] = []

    for raw in raw_links:
        cleaned = (raw or "").strip()
        if not cleaned:
            continue
        if cleaned.lower().startswith("mailto:"):
            cleaned = cleaned[7:].split("?", 1)[0].strip()
        key = cleaned.lower()
        if key in seen or key in existing_lower:
            continue
        seen.add(key)
        extras.append(cleaned)

    if extras:
        parts.append("")
        parts.append("LINKS")
        parts.extend(extras)

    return parts


def extract_text_from_pdf(file_path: Path) -> str:
    links: list[str] = []
    try:
        with pymupdf.open(file_path) as document:
            pages: list[str] = []
            for page in document:
                pages.append(page.get_text("text"))
                for link in page.get_links():
                    uri = link.get("uri")
                    if isinstance(uri, str) and uri.strip():
                        links.append(uri.strip())
    except Exception as exc:
        raise ResumeParsingError(f"Failed to read PDF: {exc}") from exc

    parts = [page for page in pages if page.strip()]
    parts = _append_unique_links(parts, links)
    return _clean_text("\n\n".join(parts))


def extract_text_from_docx(file_path: Path) -> str:
    try:
        document = Document(str(file_path))
    except Exception as exc:
        raise ResumeParsingError(f"Failed to read DOCX: {exc}") from exc

    parts: list[str] = []

    # Contact info (like email/phone) is often placed in headers/footers
    for section in document.sections:
        for paragraph in section.header.paragraphs:
            if paragraph.text.strip():
                parts.append(paragraph.text)

    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            parts.append(paragraph.text)

    # Many resumes use tables for two-column layouts or skill grids
    seen_cells: set[int] = set()
    for table in document.tables:
        for row in table.rows:
            row_values: list[str] = []
            for cell in row.cells:
                cell_id = id(cell._tc)
                if cell_id in seen_cells:
                    continue
                seen_cells.add(cell_id)
                cell_text = cell.text.strip()
                if cell_text:
                    row_values.append(cell_text)
            if row_values:
                parts.append(" | ".join(row_values))

    for section in document.sections:
        for paragraph in section.footer.paragraphs:
            if paragraph.text.strip():
                parts.append(paragraph.text)

    # Extract clickable external hyperlinks stored in DOCX XML relationships
    links: list[str] = []
    for rel in document.part.rels.values():
        if getattr(rel, "is_external", False) and "hyperlink" in rel.reltype.lower():
            target = getattr(rel, "target_ref", "")
            if isinstance(target, str) and target.strip():
                links.append(target.strip())

    parts = _append_unique_links(parts, links)
    return _clean_text("\n".join(parts))


def extract_resume_text(
    file_path: Path,
    file_type: ResumeFileType,
) -> str:
    if not file_path.exists():
        raise ResumeParsingError("Resume file not found on storage")

    if file_type == "PDF":
        text = extract_text_from_pdf(file_path)
    elif file_type == "DOCX":
        text = extract_text_from_docx(file_path)
    else:
        raise ResumeParsingError(f"Unsupported file type: {file_type}")

    if not text:
        raise ResumeParsingError(
            "No readable text found (file may be empty or a scanned image)"
        )

    return text


def extract_email_from_text(text: str) -> str | None:
    match = EMAIL_PATTERN.search(text)
    if not match:
        return None
    return normalize_email(match.group(0))
