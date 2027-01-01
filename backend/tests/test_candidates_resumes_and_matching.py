from fastapi.testclient import TestClient

from tests.conftest import (
    auth_headers,
    make_docx_bytes,
    make_pdf_bytes,
    register_org,
)


def test_bulk_upload_parse_verify_download_and_matching(client: TestClient):
    org_a = register_org(client, "matcha")
    org_b = register_org(client, "matchb")
    headers_a = auth_headers(org_a["access_token"])
    headers_b = auth_headers(org_b["access_token"])

    # Create job with mandatory, optional, experience & education requirements
    job_resp = client.post(
        "/api/v1/jobs/",
        headers=headers_a,
        json={
            "title": "Backend Engineer",
            "description": "FastAPI, PostgreSQL, Docker, AWS backend systems.",
            "requirements": [
                {"requirement_type": "SKILL", "name": "Python", "is_mandatory": True},
                {"requirement_type": "SKILL", "name": "FastAPI", "is_mandatory": True},
                {"requirement_type": "SKILL", "name": "Kubernetes", "is_mandatory": False},
                {
                    "requirement_type": "EXPERIENCE",
                    "name": "Backend experience",
                    "is_mandatory": True,
                    "min_years": 3,
                },
                {
                    "requirement_type": "EDUCATION",
                    "name": "B.Tech",
                    "is_mandatory": False,
                },
            ],
        },
    )
    assert job_resp.status_code == 201
    job_id = job_resp.json()["id"]

    pdf_bytes = make_pdf_bytes(
        "Alice Doe\n"
        "ALICE.DOE@Example.COM\n"
        "+91 9876543210\n"
        "Location: Pune, India\n\n"
        "SKILLS\n"
        "Python, FastAPI, PostgreSQL, Docker\n\n"
        "EXPERIENCE\n"
        "Backend Engineer with 4 years of experience at Acme Corp.\n\n"
        "EDUCATION\n"
        "B.Tech Computer Science, 2022\n"
    )
    docx_bytes = make_docx_bytes(
        ["Bob Smith", "bob@example.org", "SKILLS", "Excel, SQL"],
        table_cells=["Data Analyst", "2 years experience"],
    )

    # Mixed batch: valid PDF + valid DOCX + invalid .txt
    upload_resp = client.post(
        f"/api/v1/candidates/jobs/{job_id}/resumes/bulk-upload",
        headers=headers_a,
        files=[
            ("files", ("alice.pdf", pdf_bytes, "application/pdf")),
            (
                "files",
                (
                    "bob.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ),
            ),
            ("files", ("evil.txt", b"hello", "text/plain")),
        ],
    )
    assert upload_resp.status_code == 200, upload_resp.text
    body = upload_resp.json()
    assert body["total_files"] == 3
    assert body["processed_count"] == 2
    assert body["rejected_count"] == 1

    alice_item = next(r for r in body["results"] if r["filename"] == "alice.pdf")
    bob_item = next(r for r in body["results"] if r["filename"] == "bob.docx")
    alice_resume_id = alice_item["resume"]["id"]
    alice_candidate_id = alice_item["candidate"]["id"]
    bob_candidate_id = bob_item["candidate"]["id"]

    # Internal storage fields never exposed
    assert "storage_path" not in alice_item["resume"]
    assert "stored_filename" not in alice_item["resume"]
    assert "file_hash" not in alice_item["resume"]

    # Re-uploading exact same PDF detects duplicate cleanly
    dup_resp = client.post(
        f"/api/v1/candidates/jobs/{job_id}/resumes/bulk-upload",
        headers=headers_a,
        files=[("files", ("alice_copy.pdf", pdf_bytes, "application/pdf"))],
    )
    assert dup_resp.status_code == 200
    assert dup_resp.json()["duplicate_count"] == 1
    assert dup_resp.json()["results"][0]["resume"]["id"] == alice_resume_id

    # Secure download works for Org A and returns nosniff; Org B gets 404
    dl_ok = client.get(
        f"/api/v1/candidates/resumes/{alice_resume_id}/download",
        headers=headers_a,
    )
    assert dl_ok.status_code == 200
    assert dl_ok.headers["x-content-type-options"] == "nosniff"
    assert dl_ok.content.startswith(b"%PDF-")

    assert (
        client.get(
            f"/api/v1/candidates/resumes/{alice_resume_id}/download",
            headers=headers_b,
        ).status_code
        == 404
    )

    # Phase B parsed data was automatically created on upload
    parsed = client.get(
        f"/api/v1/candidates/resumes/{alice_resume_id}/parsed-data",
        headers=headers_a,
    )
    assert parsed.status_code == 200, parsed.text
    assert parsed.json()["email"] == "alice.doe@example.com"
    assert "Python" in parsed.json()["skills"]
    assert parsed.json()["is_human_verified"] is False

    # Human correction marks verified and syncs to Candidate profile
    verify_resp = client.patch(
        f"/api/v1/candidates/resumes/{alice_resume_id}/parsed-data",
        headers=headers_a,
        json={"full_name": "Alice M. Doe", "location": "Mumbai, India"},
    )
    assert verify_resp.status_code == 200, verify_resp.text
    assert verify_resp.json()["is_human_verified"] is True
    assert verify_resp.json()["full_name"] == "Alice M. Doe"

    cand_profile = client.get(
        f"/api/v1/candidates/{alice_candidate_id}",
        headers=headers_a,
    )
    assert cand_profile.json()["full_name"] == "Alice M. Doe"
    assert cand_profile.json()["location"] == "Mumbai, India"

    # Re-parsing without force=true preserves human-verified edits
    reparse = client.post(
        f"/api/v1/candidates/resumes/{alice_resume_id}/parse",
        headers=headers_a,
    )
    assert reparse.status_code == 200
    assert reparse.json()["is_human_verified"] is True
    assert reparse.json()["full_name"] == "Alice M. Doe"

    # Phase C evaluate-all scores Alice significantly higher than Bob with evidence
    eval_resp = client.post(
        f"/api/v1/assessments/jobs/{job_id}/evaluate-all",
        headers=headers_a,
    )
    assert eval_resp.status_code == 200, eval_resp.text
    ranked = eval_resp.json()
    assert len(ranked) == 2
    assert ranked[0]["candidate_id"] == alice_candidate_id
    assert ranked[1]["candidate_id"] == bob_candidate_id
    assert float(ranked[0]["overall_score"]) > float(ranked[1]["overall_score"])
    assert len(ranked[0]["evidence_snippets"]) >= 2
    assert "human recruiters retain final hiring authority" in ranked[0]["summary"].lower()

    # Org B cannot view Org A's assessments
    assert (
        client.get(
            f"/api/v1/assessments/{ranked[0]['id']}",
            headers=headers_b,
        ).status_code
        == 404
    )
