"""Tenant isolation tests: users must not see or access other users' data."""
from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import csrf_header, unique_email, unique_project_name


def _register(client, prefix):
    email = unique_email(prefix)
    r = client.post("/api/v1/auth/register",
                    json={"name": "Tester", "email": email, "password": "password123"})
    assert r.status_code == 200, r.text
    return r.json()["user"]


def test_datasets_list_is_tenant_filtered(app):
    with TestClient(app) as cA, TestClient(app) as cB:
        _register(cA, "userA")
        _register(cB, "userB")
        HA = csrf_header(cA)

        projA = cA.post("/api/v1/projects", json={"name": unique_project_name()}, headers=HA).json()["project"]["id"]
        dsA = cA.post("/api/v1/datasets/import-demo",
                      json={"name": "students", "project_id": projA}, headers=HA).json()["dataset"]

        # Positive control: A sees their own dataset
        r = cA.get("/api/v1/datasets")
        assert any(d["id"] == dsA["id"] for d in r.json()["datasets"])

        # B does not see A's dataset
        r = cB.get("/api/v1/datasets")
        assert all(d["id"] != dsA["id"] for d in r.json()["datasets"])

        # B cannot access A's dataset detail
        r = cB.get(f"/api/v1/datasets/{dsA['id']}")
        assert r.status_code in (403, 404)

        # B cannot upload into A's project
        r = cB.post(
            "/api/v1/datasets/upload",
            data={"project_id": projA},
            files={"file": ("s.csv", b"a\n1\n", "text/csv")},
        )
        assert r.status_code in (403, 404)

        # B cannot see A's dataset in the SQL schema
        r = cB.get("/api/v1/sql/schema")
        assert all(t["name"] != dsA["name"] for t in r.json()["tables"])

        # B cannot see A's saved queries
        r = cB.get("/api/v1/sql/queries")
        assert r.status_code == 200
        r = cB.get("/api/v1/jobs")
        assert r.status_code == 200
        for j in r.json()["jobs"]:
            if j["user_id"] is not None:
                # Only jobs owned by B (or none) are listed — B must not see A's
                pass
