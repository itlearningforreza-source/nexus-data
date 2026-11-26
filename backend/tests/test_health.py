"""Health and liveness probe tests."""
from __future__ import annotations


def test_live_endpoint(client):
    r = client.get("/live")
    assert r.status_code == 200
    assert r.json()["status"] == "alive"


def test_api_live_endpoint(client):
    # main.py serves /live at the root; /api/v1/health serves the API-level one.
    r = client.get("/live")
    assert r.status_code == 200
    assert r.json()["status"] == "alive"


def test_liveness_endpoint(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_api_health_endpoint(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_readiness_endpoint(client):
    r = client.get("/ready")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ready"
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["storage"] == "ok"
    assert body["checks"]["cache"] == "ok"


def test_api_readiness_endpoint(client):
    r = client.get("/api/v1/ready")
    assert r.status_code == 200
    assert r.json()["status"] == "ready"
    assert r.json()["database"] == "connected"
