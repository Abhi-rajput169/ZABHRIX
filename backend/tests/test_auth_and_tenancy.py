import uuid

from fastapi.testclient import TestClient

from tests.conftest import auth_headers, register_candidate, register_org


def test_health_and_root(client: TestClient):
    assert client.get("/").status_code == 200
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"


def test_register_login_and_me(client: TestClient):
    org_data = register_org(client, "alpha")
    token = org_data["access_token"]
    assert org_data["role"] == "ADMIN"

    # Wrong password rejected
    bad_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": org_data["user"]["email"],
            "password": "WrongPassword!",
        },
    )
    assert bad_login.status_code == 401

    # Good login succeeds
    good_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": org_data["user"]["email"],
            "password": "StrongPassword123!",
        },
    )
    assert good_login.status_code == 200
    assert good_login.json()["role"] == "ADMIN"

    # /me returns memberships and active org
    me = client.get("/api/v1/auth/me", headers=auth_headers(token))
    assert me.status_code == 200
    assert me.json()["active_organization_id"] == org_data["organization"]["id"]
    assert len(me.json()["memberships"]) == 1


def test_unauthenticated_and_rbac_enforced(client: TestClient):
    # No token -> 401
    assert client.get("/api/v1/jobs/").status_code == 401
    assert client.get("/api/v1/candidates/").status_code == 401

    # Candidate user trying recruiter endpoint -> 403
    cand_data = register_candidate(client)
    cand_token = cand_data["access_token"]
    assert client.get("/api/v1/jobs/", headers=auth_headers(cand_token)).status_code == 403
    assert client.get("/api/v1/candidates/", headers=auth_headers(cand_token)).status_code == 403

    # Admin adds a HIRING_MANAGER -> can read jobs, cannot create jobs or add members
    org_data = register_org(client, "rbac")
    admin_token = org_data["access_token"]
    hm_email = f"hm-{uuid.uuid4().hex[:8]}@example.com"

    add_resp = client.post(
        "/api/v1/auth/members",
        headers=auth_headers(admin_token),
        json={
            "full_name": "Hiring Manager",
            "email": hm_email,
            "password": "StrongPassword123!",
            "role": "HIRING_MANAGER",
        },
    )
    assert add_resp.status_code == 201, add_resp.text

    hm_login = client.post(
        "/api/v1/auth/login",
        json={"email": hm_email, "password": "StrongPassword123!"},
    )
    hm_token = hm_login.json()["access_token"]

    assert client.get("/api/v1/jobs/", headers=auth_headers(hm_token)).status_code == 200
    assert (
        client.post(
            "/api/v1/jobs/",
            headers=auth_headers(hm_token),
            json={"title": "Blocked", "description": "Should fail"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/auth/members",
            headers=auth_headers(hm_token),
            json={
                "full_name": "Nope",
                "email": f"nope-{uuid.uuid4().hex[:6]}@example.com",
                "password": "StrongPassword123!",
                "role": "RECRUITER",
            },
        ).status_code
        == 403
    )


def test_cross_tenant_isolation_for_jobs(client: TestClient):
    org_a = register_org(client, "orga")
    org_b = register_org(client, "orgb")

    create_resp = client.post(
        "/api/v1/jobs/",
        headers=auth_headers(org_a["access_token"]),
        json={
            "title": "Tenant A Secret Job",
            "description": "Only Org A should see this",
        },
    )
    assert create_resp.status_code == 201
    job_id = create_resp.json()["id"]

    # Org B cannot read or modify Org A's job
    assert (
        client.get(
            f"/api/v1/jobs/{job_id}",
            headers=auth_headers(org_b["access_token"]),
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/jobs/{job_id}/publish",
            headers=auth_headers(org_b["access_token"]),
        ).status_code
        == 404
    )
    assert client.get("/api/v1/jobs/", headers=auth_headers(org_b["access_token"])).json() == []


def test_switch_organization_checks_membership(client: TestClient):
    org_a = register_org(client, "swa")
    org_b = register_org(client, "swb")

    # Org A admin cannot switch into Org B
    forbidden = client.post(
        "/api/v1/auth/switch-organization",
        headers=auth_headers(org_a["access_token"]),
        json={"organization_id": org_b["organization"]["id"]},
    )
    assert forbidden.status_code == 403

    # Add Org A admin as RECRUITER in Org B -> switch succeeds with RECRUITER role
    add_existing = client.post(
        "/api/v1/auth/members",
        headers=auth_headers(org_b["access_token"]),
        json={
            "full_name": org_a["user"]["full_name"],
            "email": org_a["user"]["email"],
            "password": "UnusedPassword123!",
            "role": "RECRUITER",
        },
    )
    assert add_existing.status_code == 201

    switched = client.post(
        "/api/v1/auth/switch-organization",
        headers=auth_headers(org_a["access_token"]),
        json={"organization_id": org_b["organization"]["id"]},
    )
    assert switched.status_code == 200
    assert switched.json()["organization"]["id"] == org_b["organization"]["id"]
    assert switched.json()["role"] == "RECRUITER"
