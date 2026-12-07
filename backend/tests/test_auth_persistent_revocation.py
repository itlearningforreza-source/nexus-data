"""Fase 2 (C5): persistent token/session revocation."""
from __future__ import annotations

from tests.conftest import unique_email, csrf_header


def _register(client, password="password123"):
    email = unique_email("rev")
    r = client.post("/api/v1/auth/register",
                    json={"name": "Rev", "email": email, "password": password})
    assert r.status_code == 200, r.text
    return email, password


def test_change_password_invalidates_existing_tokens(client):
    email, password = _register(client)
    old_token = client.cookies.get("nexus_token")
    assert old_token

    # token works before change
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 200, r.text

    # change password (CSRF required for cookie session)
    r = client.post("/api/v1/auth/change-password",
                    json={"current_password": password, "new_password": "newpassword456"},
                    headers=csrf_header(client))
    assert r.status_code == 200, r.text

    # current session is re-issued a fresh token and stays logged in
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 200, r.text
    assert client.cookies.get("nexus_token") != old_token

    # OLD token must now be rejected (token_version bumped + jti revoked).
    # clear session cookies so the OLD bearer token is actually evaluated.
    saved = {k: v for k, v in client.cookies.items()}
    client.cookies.clear()
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"})
    assert r.status_code == 401, r.text
    for k, v in saved.items():
        client.cookies.set(k, v)


def test_logout_persists_revocation(client):
    email, password = _register(client)
    old_token = client.cookies.get("nexus_token")
    assert old_token

    r = client.post("/api/v1/auth/logout", headers=csrf_header(client))
    assert r.status_code == 200, r.text

    # after logout, previously issued token rejected (in-memory jti + token_version)
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"})
    assert r.status_code == 401, r.text


def test_token_version_zero_default_for_new_user(client):
    email, password = _register(client)
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 200, r.text


def test_logout_all_revokes_every_session(client):
    email, password = _register(client)
    first = client.cookies.get("nexus_token")
    # a second independent session for the same user
    from fastapi.testclient import TestClient
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200
    second = client.cookies.get("nexus_token")

    # logout-all from current session
    r = client.post("/api/v1/auth/logout-all", headers=csrf_header(client))
    assert r.status_code == 200, r.text
    assert r.json()["ok"] is True

    # every previously issued token rejected
    saved = {k: v for k, v in client.cookies.items()}
    client.cookies.clear()
    for tok in (first, second):
        r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"})
        assert r.status_code == 401, r.text
