import io
from pathlib import Path
import uuid

from docx import Document
from fastapi.testclient import TestClient
import pymupdf
import pytest
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.dependencies import get_db
from app.db.session import engine
from app.main import app
from app.services import interview_storage_service, resume_storage_service


@pytest.fixture()
def db_session():
    """Run every test inside a rolled-back PostgreSQL transaction.

    join_transaction_mode="create_savepoint" lets routes/services call
    db.commit() and db.begin_nested() normally while leaving zero test
    rows behind in PostgreSQL.
    """
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")

    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture()
def client(db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    storage_dir = tmp_path / "resumes"
    storage_dir.mkdir(parents=True, exist_ok=True)
    recordings_dir = tmp_path / "interviews"
    recordings_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(resume_storage_service, "RESUME_STORAGE_DIR", storage_dir)
    monkeypatch.setattr(
        interview_storage_service, "INTERVIEW_RECORDINGS_DIR", recordings_dir
    )
    monkeypatch.setattr(settings, "AI_PROVIDER", "offline")

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def make_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def make_docx_bytes(lines: list[str], table_cells: list[str] | None = None) -> bytes:
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    if table_cells:
        table = doc.add_table(rows=1, cols=len(table_cells))
        for idx, value in enumerate(table_cells):
            table.cell(0, idx).text = value

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def register_org(client: TestClient, prefix: str = "org") -> dict:
    suffix = uuid.uuid4().hex[:8]
    response = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": f"{prefix.title()} Corp {suffix}",
            "organization_slug": f"{prefix}-{suffix}",
            "full_name": f"{prefix.title()} Admin",
            "email": f"admin-{prefix}-{suffix}@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def register_candidate(client: TestClient, prefix: str = "cand") -> dict:
    suffix = uuid.uuid4().hex[:8]
    response = client.post(
        "/api/v1/auth/register-candidate",
        json={
            "full_name": f"{prefix.title()} Seeker",
            "email": f"cand-{prefix}-{suffix}@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()
