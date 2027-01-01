from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4


BACKEND_DIR = Path(__file__).resolve().parents[2]
INTERVIEW_RECORDINGS_DIR = BACKEND_DIR / "storage" / "interviews"
MAX_RECORDING_SIZE_BYTES = 100 * 1024 * 1024  # 100 MB

WEBM_MAGIC = b"\x1a\x45\xdf\xa3"  # EBML header for WebM/Matroska

ALLOWED_RECORDING_TYPES: dict[str, str] = {
    ".webm": "video/webm",
    ".mp4": "video/mp4",
}


@dataclass(frozen=True)
class StoredInterviewRecording:
    storage_path: str
    content_type: str
    size_bytes: int


def resolve_recording_path(relative_path: str) -> Path:
    base_dir = INTERVIEW_RECORDINGS_DIR.resolve()
    target_path = (base_dir / relative_path).resolve()

    if not target_path.is_relative_to(base_dir):
        raise ValueError("Invalid recording storage path")

    return target_path


def _validate_video_content(
    filename: str | None,
    content_type: str | None,
    content: bytes,
) -> tuple[str, str]:
    safe_name = Path((filename or "recording.webm").replace("\\", "/")).name
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_RECORDING_TYPES:
        raise ValueError("Only WebM and MP4 video recordings are supported")

    if len(content) == 0:
        raise ValueError("Recording file is empty")

    if len(content) > MAX_RECORDING_SIZE_BYTES:
        raise ValueError("Recording exceeds maximum allowed size of 100 MB")

    # Verify container signature (magic bytes)
    if ext == ".webm" and not content.startswith(WEBM_MAGIC):
        raise ValueError("File content is not a valid WebM video recording")

    if ext == ".mp4" and (len(content) < 12 or content[4:8] != b"ftyp"):
        raise ValueError("File content is not a valid MP4 video recording")

    normalized_mime = (content_type or "").split(";", 1)[0].strip().lower()
    expected_mime = ALLOWED_RECORDING_TYPES[ext]
    if normalized_mime and normalized_mime not in {expected_mime, "audio/webm"}:
        raise ValueError(f"Unexpected recording MIME type: {normalized_mime}")

    return ext, expected_mime


def save_interview_recording(
    organization_id: UUID,
    interview_id: UUID,
    filename: str | None,
    content_type: str | None,
    content: bytes,
) -> StoredInterviewRecording:
    ext, canonical_mime = _validate_video_content(filename, content_type, content)

    stored_filename = f"{interview_id}_{uuid4().hex[:12]}{ext}"
    relative_path = f"{organization_id}/{stored_filename}"

    target_path = resolve_recording_path(relative_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(content)

    return StoredInterviewRecording(
        storage_path=relative_path,
        content_type=canonical_mime,
        size_bytes=len(content),
    )


def delete_interview_recording(storage_path: str) -> None:
    target_path = resolve_recording_path(storage_path)
    target_path.unlink(missing_ok=True)
