import io
from pathlib import Path
import zipfile

from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from fastapi.testclient import TestClient
import pymupdf
import pytest

from app.core.config import settings
from app.services.resume_parser_service import extract_resume_text
from tests.conftest import (
    auth_headers,
    make_pdf_bytes,
    register_candidate,
    register_org,
)


def test_pdf_and_docx_hyperlink_extraction(tmp_path: Path):
    # 1. PDF with clickable LinkedIn link behind plain label "LinkedIn"
    pdf_path = tmp_path / "linked.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    rect = pymupdf.Rect(72, 72, 160, 92)
    page.insert_text((72, 86), "LinkedIn Profile")
    page.insert_link(
        {
            "kind": pymupdf.LINK_URI,
            "from": rect,
            "uri": "https://www.linkedin.com/in/hyperlink-candidate",
        }
    )
    doc.save(pdf_path)
    doc.close()

    pdf_text = extract_resume_text(pdf_path, "PDF")
    assert "https://www.linkedin.com/in/hyperlink-candidate" in pdf_text

    # 2. DOCX with external hyperlink relationship
    docx_path = tmp_path / "linked.docx"
    wdoc = Document()
    wdoc.add_paragraph("Abhishek Candidate")
    wdoc.part.relate_to(
        "https://www.linkedin.com/in/docx-hyperlink",
        RT.HYPERLINK,
        is_external=True,
    )
    buf = io.BytesIO()
    wdoc.save(buf)
    docx_path.write_bytes(buf.getvalue())

    # Sanity check archive is valid zip
    assert zipfile.is_zipfile(docx_path)
    docx_text = extract_resume_text(docx_path, "DOCX")
    assert "https://www.linkedin.com/in/docx-hyperlink" in docx_text


def test_ai_interview_full_lifecycle_and_tenant_isolation(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    # Keep unit/integration tests fast and deterministic without spending API quota
    monkeypatch.setattr(settings, "AI_PROVIDER", "offline")

    org_a = register_org(client, "iva")
    org_b = register_org(client, "ivb")
    headers_a = auth_headers(org_a["access_token"])
    headers_b = auth_headers(org_b["access_token"])

    # Create & publish job
    job_id = client.post(
        "/api/v1/jobs/",
        headers=headers_a,
        json={
            "title": "Python Backend Developer",
            "description": "Build scalable FastAPI services with PostgreSQL.",
            "requirements": [
                {"requirement_type": "SKILL", "name": "Python", "is_mandatory": True},
                {"requirement_type": "SKILL", "name": "Redis", "is_mandatory": True},
            ],
        },
    ).json()["id"]
    client.patch(f"/api/v1/jobs/{job_id}/publish", headers=headers_a)

    # Candidate registers & applies directly with PDF resume
    cand = register_candidate(client, "ivcand")
    cand_headers = auth_headers(cand["access_token"])
    pdf_bytes = make_pdf_bytes(
        "Interview Candidate\nSKILLS\nPython, FastAPI, PostgreSQL\n"
    )
    app_resp = client.post(
        f"/api/v1/portal/jobs/{job_id}/apply",
        headers=cand_headers,
        files={"resume": ("cand.pdf", pdf_bytes, "application/pdf")},
    )
    assert app_resp.status_code == 201, app_resp.text
    candidate_id = app_resp.json()["candidate_id"]

    # Recruiter evaluates candidate (flags missing mandatory Redis)
    client.post(f"/api/v1/assessments/jobs/{job_id}/evaluate-all", headers=headers_a)

    # Recruiter generates WRITTEN (TEXT) interview
    create_iv = client.post(
        "/api/v1/interviews/",
        headers=headers_a,
        json={
            "job_id": job_id,
            "candidate_id": candidate_id,
            "mode": "TEXT",
            "question_count": 4,
            "focus_notes": "Probe distributed caching fundamentals.",
        },
    )
    assert create_iv.status_code == 201, create_iv.text
    interview_id = create_iv.json()["id"]
    assert create_iv.json()["status"] == "INVITED"
    assert len(create_iv.json()["questions"]) == 4

    # Org B cannot access Org A's interview
    assert (
        client.get(f"/api/v1/interviews/{interview_id}", headers=headers_b).status_code
        == 404
    )

    # Candidate sees interview without internal rationale/expected_signals
    my_ivs = client.get("/api/v1/interviews/my", headers=cand_headers)
    assert my_ivs.status_code == 200
    assert len(my_ivs.json()) == 1
    first_q = my_ivs.json()[0]["questions"][0]
    assert "rationale" not in first_q
    assert "expected_signals" not in first_q

    # Candidate submits answers -> auto-evaluated
    answers = [
        {
            "question_id": q["id"],
            "answer": (
                "In my previous backend service I used Python, FastAPI, and PostgreSQL "
                "with proper error handling, clear root-cause debugging, security "
                "isolation, and a concrete ramp-up plan for Redis caching trade-offs."
            ),
        }
        for q in my_ivs.json()[0]["questions"]
    ]
    submit_resp = client.post(
        f"/api/v1/interviews/{interview_id}/submit",
        headers=cand_headers,
        json={"answers": answers},
    )
    assert submit_resp.status_code == 200, submit_resp.text
    assert submit_resp.json()["status"] == "COMPLETED"

    # Recruiter views full assessment report
    report_resp = client.get(
        f"/api/v1/interviews/{interview_id}",
        headers=headers_a,
    )
    assert report_resp.status_code == 200
    data = report_resp.json()
    assert data["overall_score"] is not None
    assert data["recommendation"] in {
        "STRONG_ADVANCE",
        "ADVANCE",
        "HOLD",
        "DO_NOT_ADVANCE",
    }
    assert "human recruiters" in data["assessment_report"]["summary"].lower()


def test_adaptive_video_call_interview_and_recording(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(settings, "AI_PROVIDER", "offline")

    org_a = register_org(client, "vidorg")
    org_b = register_org(client, "vidorgb")
    headers_a = auth_headers(org_a["access_token"])
    headers_b = auth_headers(org_b["access_token"])

    job_id = client.post(
        "/api/v1/jobs/",
        headers=headers_a,
        json={
            "title": "Senior FastAPI Engineer",
            "description": "Design APIs, caching, and PostgreSQL schemas.",
            "requirements": [
                {"requirement_type": "SKILL", "name": "FastAPI", "is_mandatory": True},
            ],
        },
    ).json()["id"]
    client.patch(f"/api/v1/jobs/{job_id}/publish", headers=headers_a)

    cand = register_candidate(client, "vidcand")
    cand_headers = auth_headers(cand["access_token"])
    apply_resp = client.post(
        f"/api/v1/portal/jobs/{job_id}/apply",
        headers=cand_headers,
        files={
            "resume": (
                "vid.pdf",
                make_pdf_bytes("Video Candidate\nSKILLS\nPython, FastAPI, PostgreSQL"),
                "application/pdf",
            )
        },
    )
    candidate_id = apply_resp.json()["candidate_id"]

    # Create VIDEO_CALL interview -> generates ONLY the personalized opening question
    iv_resp = client.post(
        "/api/v1/interviews/",
        headers=headers_a,
        json={
            "job_id": job_id,
            "candidate_id": candidate_id,
            "mode": "VIDEO_CALL",
            "question_count": 3,
        },
    )
    assert iv_resp.status_code == 201, iv_resp.text
    interview_id = iv_resp.json()["id"]
    assert iv_resp.json()["mode"] == "VIDEO_CALL"
    assert iv_resp.json()["max_questions"] == 3
    assert len(iv_resp.json()["questions"]) == 1

    # Consent required to start video call
    no_consent = client.post(
        f"/api/v1/interviews/{interview_id}/start",
        headers=cand_headers,
        json={"recording_consent": False},
    )
    assert no_consent.status_code == 422

    # Start with consent
    started = client.post(
        f"/api/v1/interviews/{interview_id}/start",
        headers=cand_headers,
        json={"recording_consent": True},
    )
    assert started.status_code == 200
    assert started.json()["status"] == "IN_PROGRESS"
    assert started.json()["candidate_consent_given_at"] is not None
    q1_id = started.json()["questions"][0]["id"]

    # Turn 1 -> adaptive follow-up Q2
    turn1 = client.post(
        f"/api/v1/interviews/{interview_id}/next-turn",
        headers=cand_headers,
        json={
            "question_id": q1_id,
            "answer": "I built production FastAPI microservices backed by PostgreSQL indexing.",
        },
    )
    assert turn1.status_code == 200, turn1.text
    assert turn1.json()["done"] is False
    q2 = turn1.json()["next_question"]
    assert q2 is not None
    assert q2["order_index"] == 2

    # Turn 2 with end_early=True -> completes & evaluates automatically
    turn2 = client.post(
        f"/api/v1/interviews/{interview_id}/next-turn",
        headers=cand_headers,
        json={
            "question_id": q2["id"],
            "answer": "We monitored latency with structured logs and isolated tenant queries.",
            "end_early": True,
        },
    )
    assert turn2.status_code == 200, turn2.text
    assert turn2.json()["done"] is True
    assert turn2.json()["interview"]["status"] == "COMPLETED"

    # Invalid recording bytes rejected
    bad_rec = client.post(
        f"/api/v1/interviews/{interview_id}/recording",
        headers=cand_headers,
        files={"recording": ("fake.webm", b"not a webm video", "video/webm")},
    )
    assert bad_rec.status_code == 422

    # Valid WebM recording (EBML header \x1a\x45\xdf\xa3) accepted & stored privately
    webm_bytes = b"\x1a\x45\xdf\xa3\x93B\x82\x84webm" + b"\x00" * 64
    up_rec = client.post(
        f"/api/v1/interviews/{interview_id}/recording",
        headers=cand_headers,
        data={"duration_seconds": "42"},
        files={"recording": ("session.webm", webm_bytes, "video/webm")},
    )
    assert up_rec.status_code == 200, up_rec.text
    assert up_rec.json()["has_recording"] is True

    # Recruiter streams recording safely with nosniff; Org B blocked (404)
    stream_ok = client.get(
        f"/api/v1/interviews/{interview_id}/recording",
        headers=headers_a,
    )
    assert stream_ok.status_code == 200
    assert stream_ok.headers["x-content-type-options"] == "nosniff"
    assert stream_ok.content.startswith(b"\x1a\x45\xdf\xa3")

    assert (
        client.get(
            f"/api/v1/interviews/{interview_id}/recording",
            headers=headers_b,
        ).status_code
        == 404
    )

    # Storage path never exposed in recruiter JSON
    rec_meta = client.get(f"/api/v1/interviews/{interview_id}", headers=headers_a).json()
    assert "recording_storage_path" not in rec_meta
    assert rec_meta["has_recording"] is True
    assert rec_meta["recording_duration_seconds"] == 42
