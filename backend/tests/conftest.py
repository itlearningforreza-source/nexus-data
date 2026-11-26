"""Shared test fixtures for the Nexus Data backend test suite.

Environment is configured BEFORE any app import: the app uses a throwaway
SQLite database, generated development secrets, and real storage directories
under a temp folder. User data in backend/nexus.db is never touched.
"""
from __future__ import annotations

import os
import sys
import tempfile
import uuid
from pathlib import Path

import pytest

# ── Path & environment bootstrap (must precede app imports) ────────────────
BACKEND_DIR = Path(__file__).resolve().parent.parent
_TEST_TMP = Path(tempfile.mkdtemp(prefix="nexus_test_"))

os.environ["ENV"] = "test"
os.environ["DEBUG"] = "false"
os.environ["SECRET_KEY"] = "test-secret-key-test-secret-key-1234567890abcd"
os.environ["JWT_SECRET"] = "test-jwt-secret-key-test-jwt-secret-key-1234567890abcd"
os.environ["CSRF_SECRET"] = "test-csrf-secret-key-test-csrf-secret-key-1234567890abcd"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_TMP / 'nexus_test.db'}"
os.environ["STORAGE_PATH"] = str(_TEST_TMP / "storage")
os.environ["CACHE_PATH"] = str(_TEST_TMP / "cache")
os.environ["EXPORT_PATH"] = str(_TEST_TMP / "exports")
os.environ["CSP_ENABLED"] = "false"
os.environ["RATE_LIMIT_ENABLED"] = "true"
os.environ["WORKER_INLINE"] = "true"
os.environ["CSRF_ENABLED"] = "true"

sys.path.insert(0, str(BACKEND_DIR))


def unique_email(prefix: str = "user") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}@nexus-test.example"


def unique_project_name() -> str:
    return f"proj_{uuid.uuid4().hex[:8]}"


@pytest.fixture(scope="session")
def app():
    from main import app as fastapi_app
    return fastapi_app


@pytest.fixture()
def client(app):
    from fastapi.testclient import TestClient
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db():
    from app.core.database import SessionLocal
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def auth_client(client):
    """A client with an authenticated (cookie) user; returns (client, user_info)."""
    email = unique_email("authuser")
    r = client.post("/api/v1/auth/register",
                    json={"name": "Test User", "email": email, "password": "password123"})
    assert r.status_code == 200, r.text
    return client, r.json()["user"]


def csrf_header(client) -> dict:
    """Return an X-CSRF-Token header using the client's current CSRF cookie."""
    token = client.cookies.get("nexus_csrf")
    return {"X-CSRF-Token": token} if token else {}


def register(client, name="Tester", password="password123", email=None):
    r = client.post("/api/v1/auth/register",
                    json={"name": name, "email": email or unique_email("user"), "password": password})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(autouse=True)
def _clean_jobs_table():
    """Ensure tables exist and isolate job tests: empty jobs table per test."""
    from app.core.database import SessionLocal, init_db
    from app.models import Job
    init_db()
    db = SessionLocal()
    try:
        db.query(Job).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()
    yield
