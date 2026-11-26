"""End-to-end workflow tests over the HTTP API: import → profile → clean → analyze → export → reopen."""
from __future__ import annotations

from tests.conftest import csrf_header, unique_email, unique_project_name


def _register(client, prefix="e2e"):
    email = unique_email(prefix)
    r = client.post("/api/v1/auth/register",
                    json={"name": "Tester", "email": email, "password": "password123"})
    assert r.status_code == 200, r.text
    return email, csrf_header(client)


def test_full_workflow(client):
    _register(client)
    H = csrf_header(client)

    # 1. Create project
    r = client.post("/api/v1/projects", json={"name": unique_project_name()}, headers=H)
    assert r.status_code == 200, r.text
    project_id = r.json()["project"]["id"]

    # 2. Import demo dataset
    r = client.post("/api/v1/datasets/import-demo",
                    json={"name": "students", "project_id": project_id}, headers=H)
    assert r.status_code == 200, r.text
    ds = r.json()["dataset"]
    ds_id, ds_name = ds["id"], ds["name"]
    assert ds["row_count"] > 0
    assert "age" in ds["columns"] if "columns" in ds else True

    # 3. List datasets (tenant-filtered)
    r = client.get("/api/v1/datasets")
    assert any(d["id"] == ds_id for d in r.json()["datasets"])

    # 4. Get dataset with schema
    r = client.get(f"/api/v1/datasets/{ds_id}")
    assert r.status_code == 200
    cols = [c["name"] for c in r.json()["dataset"]["columns"]]
    assert "age" in cols

    # 5. Preview
    r = client.post(f"/api/v1/datasets/{ds_id}/preview", json={}, headers=H)
    assert r.status_code == 200
    assert r.json()["row_count"] > 0

    # 6. Profile + quality
    r = client.get(f"/api/v1/datasets/{ds_id}/profile")
    assert r.status_code == 200
    assert r.json()["profile"]["row_count"] > 0
    assert "quality" in r.json()

    # 7. Descriptive statistics
    r = client.get("/api/v1/statistics/descriptive", params={"dataset_id": ds_id})
    assert r.status_code == 200
    assert r.json()["result"]["columns"]

    # 8. Correlation
    r = client.get("/api/v1/statistics/correlation", params={"dataset_id": ds_id})
    assert r.status_code == 200

    # 9. SQL
    r = client.post("/api/v1/sql/run",
                    json={"sql": f"SELECT age, gpa FROM {ds_name} LIMIT 5", "dataset_ids": [ds_id]},
                    headers=H)
    assert r.status_code == 200, r.text
    assert r.json()["row_count"] >= 1
    r = client.get("/api/v1/sql/schema")
    assert any(t["name"] == ds_name for t in r.json()["tables"])

    # 10. Export
    r = client.post("/api/v1/export", json={"dataset_id": ds_id, "format": "csv"}, headers=H)
    assert r.status_code == 200, r.text
    assert r.json()["file"].endswith(".csv")

    # 11. Clean
    r = client.post(f"/api/v1/datasets/{ds_id}/clean",
                    json={"operations": [{"op": "drop_missing", "params": {}}]}, headers=H)
    assert r.status_code == 200, r.text

    # 12. Transform (select columns)
    r = client.post(f"/api/v1/datasets/{ds_id}/transform",
                    json={"steps": [{"op": "select", "params": {"columns": ["age", "gpa", "study_hours"]}}]},
                    headers=H)
    assert r.status_code == 200, r.text
    assert r.json()["dataset"]["column_count"] == 3

    # 13. Versions + restore
    r = client.get(f"/api/v1/datasets/{ds_id}/versions")
    assert r.status_code == 200
    versions = r.json()["versions"]
    assert versions
    r = client.post(f"/api/v1/datasets/{ds_id}/restore/{versions[0]['id']}", headers=H)
    assert r.status_code == 200

    # 14. Duplicate project
    r = client.post(f"/api/v1/projects/{project_id}/duplicate", headers=H)
    assert r.status_code == 200

    # 15. Delete + cleanup
    r = client.delete(f"/api/v1/datasets/{ds_id}", headers=H)
    assert r.status_code == 200
    r = client.delete(f"/api/v1/projects/{project_id}", headers=H)
    assert r.status_code == 200


def test_upload_invalid_file_rejected(client):
    _register(client)
    H = csrf_header(client)
    r = client.post("/api/v1/projects", json={"name": unique_project_name()}, headers=H)
    project_id = r.json()["project"]["id"]

    # Bad extension
    r = client.post(
        "/api/v1/datasets/upload",
        data={"project_id": project_id},
        files={"file": ("evil.exe", b"MZ", "application/octet-stream")},
        headers=H,
    )
    assert r.status_code in (400, 422)

    # Empty file
    r = client.post(
        "/api/v1/datasets/upload",
        data={"project_id": project_id},
        files={"file": ("empty.csv", b"", "text/csv")},
        headers=H,
    )
    assert r.status_code in (400, 422)


def test_upload_csv_via_api(client):
    _register(client)
    H = csrf_header(client)
    r = client.post("/api/v1/projects", json={"name": unique_project_name()}, headers=H)
    project_id = r.json()["project"]["id"]

    csv_bytes = b"name,score\nalice,92\nbob,87\ncarol,95\n"
    r = client.post(
        "/api/v1/datasets/upload",
        data={"project_id": project_id},
        files={"file": ("scores.csv", csv_bytes, "text/csv")},
        headers=H,
    )
    assert r.status_code == 200, r.text
    ds = r.json()["dataset"]
    assert ds["row_count"] == 3
    assert ds["column_count"] == 2

    r = client.post(f"/api/v1/datasets/{ds['id']}/preview", json={}, headers=H)
    assert r.json()["rows"]
