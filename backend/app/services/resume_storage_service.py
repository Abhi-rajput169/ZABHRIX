from dataclasses import dataclass
import hashlib
import io
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4
import zipfile


ResumeFileType = Literal["PDF", "DOCX"]

BACKEND_DIR = Path(__file__).resolve().parents[2]
RESUME_STORAGE_DIR = BACKEND_DIR / "storage" / "resumes"
MAX_RESUME_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB

ALLOWED_FILE_TYPES: dict[str, tuple[ResumeFileType, set[str]]] = {
    ".pdf": ("PDF", {"application/pdf"}),
    ".docx": (
        "DOCX",
        {
            "application/vnd.openxmlformats-officedocument"
            ".wordprocessingml.document"
        },
    ),
}

REQUIRED_DOCX_ENTRIES = {"[Content_Types].xml", "word/document.xml"}


@dataclass(frozen=True)
class StoredResumeFile:
    original_filename: str
    stored_filename: str
    storage_path: str
    file_type: ResumeFileType
    file_size_bytes: int
    file_hash: str


def sanitize_original_filename(filename: str | None) -> str:
    if not filename:
        raise ValueError("Filename is required")

    # Normalize backslashes so Windows paths are stripped safely on Linux too
    cleaned = Path(filename.replace("\\", "/")).name.strip()

    if not cleaned or cleaned in {".", ".."}:
        raise ValueError("Invalid filename")

    if len(cleaned) <= 255:
        return cleaned

    ext = Path(cleaned).suffix
    stem_limit = max(1, 255 - len(ext))
    return f"{Path(cleaned).stem[:stem_limit]}{ext}"[:255]


def _validate_file_signature(file_type: ResumeFileType, content: bytes) -> None:
    if file_type == "PDF":
        if not content.startswith(b"%PDF-"):
            raise ValueError("File content is not a valid PDF")
        return

    # DOCX files are ZIP archives; verify both header and internal structure
    if not content.startswith(b"PK\x03\x04"):
        raise ValueError("File content is not a valid DOCX")

    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            entries = set(archive.namelist())
    except zipfile.BadZipFile as exc:
        raise ValueError("File content is not a valid DOCX archive") from exc

    if not REQUIRED_DOCX_ENTRIES.issubset(entries):
        raise ValueError("ZIP file is missing required DOCX structure")


def validate_resume_file(
    filename: str | None,
    content_type: str | None,
    content: bytes,
) -> tuple[str, ResumeFileType]:
    safe_name = sanitize_original_filename(filename)
    ext = Path(safe_name).suffix.lower()

    file_rule = ALLOWED_FILE_TYPES.get(ext)
    if file_rule is None:
        raise ValueError("Only PDF and DOCX files are allowed")

    file_type, allowed_mimes = file_rule

    normalized_mime = (content_type or "").split(";", 1)[0].strip().lower()
    if normalized_mime not in allowed_mimes:
        raise ValueError(f"Invalid MIME type for {file_type}: {normalized_mime or 'missing'}")

    if len(content) == 0:
        raise ValueError("Uploaded file is empty")

    if len(content) > MAX_RESUME_SIZE_BYTES:
        raise ValueError("File exceeds maximum allowed size of 10 MB")

    _validate_file_signature(file_type, content)

    return safe_name, file_type


def resolve_storage_path(relative_path: str) -> Path:
    base_dir = RESUME_STORAGE_DIR.resolve()
    target_path = (base_dir / relative_path).resolve()

    if not target_path.is_relative_to(base_dir):
        raise ValueError("Invalid storage path")

    return target_path


def save_resume_file(
    organization_id: UUID,
    filename: str | None,
    content_type: str | None,
    content: bytes,
) -> StoredResumeFile:
    safe_name, file_type = validate_resume_file(filename, content_type, content)

    ext = ".pdf" if file_type == "PDF" else ".docx"
    stored_filename = f"{uuid4().hex}{ext}"
    relative_path = f"{organization_id}/{stored_filename}"

    target_path = resolve_storage_path(relative_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(content)

    return StoredResumeFile(
        original_filename=safe_name,
        stored_filename=stored_filename,
        storage_path=relative_path,
        file_type=file_type,
        file_size_bytes=len(content),
        file_hash=hashlib.sha256(content).hexdigest(),
    )


def delete_stored_resume(storage_path: str) -> None:
    target_path = resolve_storage_path(storage_path)
    target_path.unlink(missing_ok=True)