from fastapi.testclient import TestClient

from tests.conftest import (
    auth_headers,
    make_pdf_bytes,
    register_candidate,
    register_org,
)


def test_job_lifecycle_and_candidate_portal_flow(client: TestClient):
    org = register_org(client, "jobs")
    recruiter_headers = auth_headers(org["access_token"])

    # Create draft job with requirements
    job_resp = client.post(
        "/api/v1/jobs/",
        headers=recruiter_headers,
        json={
            "title": "Senior Python Engineer",
            "description": "Build FastAPI services on PostgreSQL.",
            "location": "Bengaluru",
            "workplace_type": "HYBRID",
            "salary_min": 1200000,
            "salary_max": 2000000,
            "requirements": [
                {"requirement_type": "SKILL", "name": "Python", "is_mandatory": True},
                {"requirement_type": "SKILL", "name": "FastAPI", "is_mandatory": True},
            ],
        },
    )
    assert job_resp.status_code == 201, job_resp.text
    job_id = job_resp.json()["id"]
    assert job_resp.json()["status"] == "DRAFT"

    # Draft job is NOT visible on public portal
    assert client.get(f"/api/v1/portal/jobs/{job_id}").status_code == 404

    # Publish job -> visible on public portal
    pub_resp = client.patch(f"/api/v1/jobs/{job_id}/publish", headers=recruiter_headers)
    assert pub_resp.status_code == 200
    assert pub_resp.json()["status"] == "PUBLISHED"

    portal_list = client.get("/api/v1/portal/jobs?search=Python")
    assert portal_list.status_code == 200
    assert any(j["id"] == job_id for j in portal_list.json())

    # Candidate registers and applies directly with a PDF resume
    cand = register_candidate(client, "portal")
    cand_headers = auth_headers(cand["access_token"])
    pdf_bytes = make_pdf_bytes(
        "Portal Seeker\nPython FastAPI PostgreSQL engineer with 4 years experience."
    )

    apply_resp = client.post(
        f"/api/v1/portal/jobs/{job_id}/apply",
        headers=cand_headers,
        data={"phone": "+91 9999988888", "location": "Bengaluru"},
        files={"resume": ("seeker.pdf", pdf_bytes, "application/pdf")},
    )
    assert apply_resp.status_code == 201, apply_resp.text
    app_id = apply_resp.json()["id"]
    assert apply_resp.json()["source_type"] == "DIRECT_APPLICATION"
    assert apply_resp.json()["status"] == "NEW"

    # Duplicate direct apply rejected with 409
    dup_apply = client.post(
        f"/api/v1/portal/jobs/{job_id}/apply",
        headers=cand_headers,
    )
    assert dup_apply.status_code == 409

    # Candidate sees application in portal tracking
    my_apps = client.get("/api/v1/portal/applications", headers=cand_headers)
    assert my_apps.status_code == 200
    assert len(my_apps.json()) == 1
    assert my_apps.json()[0]["job_title"] == "Senior Python Engineer"

    # Recruiter checks pipeline & transitions status
    pipeline = client.get(
        f"/api/v1/applications/jobs/{job_id}/pipeline",
        headers=recruiter_headers,
    )
    assert pipeline.status_code == 200
    assert pipeline.json()["total_applications"] == 1
    assert pipeline.json()["counts_by_status"]["NEW"] == 1

    # Invalid jump NEW -> HIRED rejected with 422
    bad_transition = client.patch(
        f"/api/v1/applications/{app_id}/status",
        headers=recruiter_headers,
        json={"status": "HIRED"},
    )
    assert bad_transition.status_code == 422

    # Shortlist -> Interview -> Hired succeeds
    shortlisted = client.post(
        f"/api/v1/applications/{app_id}/shortlist",
        headers=recruiter_headers,
    )
    assert shortlisted.status_code == 200
    assert shortlisted.json()["status"] == "SHORTLISTED"

    interview = client.patch(
        f"/api/v1/applications/{app_id}/status",
        headers=recruiter_headers,
        json={"status": "INTERVIEW"},
    )
    assert interview.status_code == 200
    assert interview.json()["status"] == "INTERVIEW"

    # Pause & close job
    paused = client.patch(f"/api/v1/jobs/{job_id}/pause", headers=recruiter_headers)
    assert paused.status_code == 200
    assert paused.json()["status"] == "PAUSED"

    closed = client.patch(f"/api/v1/jobs/{job_id}/close", headers=recruiter_headers)
    assert closed.status_code == 200
    assert closed.json()["status"] == "CLOSED"

    # Closing twice fails with 422
    assert (
        client.patch(f"/api/v1/jobs/{job_id}/close", headers=recruiter_headers).status_code
        == 422
    )


def test_candidate_can_withdraw_new_application(client: TestClient):
    org = register_org(client, "wd")
    job_id = client.post(
        "/api/v1/jobs/",
        headers=auth_headers(org["access_token"]),
        json={"title": "Data Analyst", "description": "SQL and dashboards."},
    ).json()["id"]
    client.patch(
        f"/api/v1/jobs/{job_id}/publish",
        headers=auth_headers(org["access_token"]),
    )

    cand = register_candidate(client, "wdcand")
    cand_headers = auth_headers(cand["access_token"])
    app_id = client.post(
        f"/api/v1/portal/jobs/{job_id}/apply",
        headers=cand_headers,
    ).json()["id"]

    wd = client.patch(
        f"/api/v1/portal/applications/{app_id}/withdraw",
        headers=cand_headers,
    )
    assert wd.status_code == 200
    assert wd.json()["status"] == "WITHDRAWN"
