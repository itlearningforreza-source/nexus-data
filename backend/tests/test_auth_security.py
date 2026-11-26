"""Authentication security tests: password hashing, cookie auth, CSRF, logout, change-password."""
from __future__ import annotations

import uuid

import pytest

from app.core.security import (
    create_access_token,
    decode_token,
    hash_password,
    is_token_revoked,
    revoke_token,
    verify_password,
)

from tests.conftest import unique_email


# ── Password hashing ────────────────────────────────────────────────────────
def test_password_hash_roundtrip():
    h = hash_password("CorrectHorse123")
    assert verify_password("CorrectHorse123", h)
    assert not verify_password("WrongPassw0rd", h)


def test_password_hash_is_pbkdf2_with_salt():
    h = hash_password("abcdefgh")
    assert h.startswith("pbkdf2$")
    # Different salts produce different hashes for the same password
    assert h != hash_password("abcdefgh")


def test_verify_password_malformed_stored_value():
    assert not verify_password("pw", "not-a-hash")
    assert not verify_password("pw", "")


# ── Token revocation ────────────────────────────────────────────────────────
def test_token_roundtrip_and_revocation():
    token = create_access_token(1)
    payload = decode_token(token)
    assert payload is not None
    assert payload["sub"] == "1"
    assert payload["jti"]
    assert not is_token_revoked(token)
    revoke_token(token)
    assert is_token_revoked(token)


def test_decode_garbage_token():
    assert decode_token("garbage.token.here") is None


# ── Cookie auth flow ────────────────────────────────────────────────────────
def test_register_sets_auth_and_csrf_cookies(client):
    r = client.post("/api/v1/auth/register",
                    json={"name": "Tester", "email": unique_email(), "password": "password123"})
    assert r.status_code == 200
    assert client.cookies.get("nexus_token")
    assert client.cookies.get("nexus_csrf")


def test_register_response_contains_access_token(client):
    r = client.post("/api/v1/auth/register",
                    json={"name": "Tester", "email": unique_email(), "password": "password123"})
    assert r.status_code == 200
    assert r.json()["access_token"]


def test_me_requires_authentication(client):
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401


def test_me_returns_user_with_cookie_session(client):
    email = unique_email()
    client.post("/api/v1/auth/register",
                json={"name": "Tester", "email": email, "password": "password123"})
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 200
    assert r.json()["user"]["email"] == email


def test_login_with_bearer_token_still_works(client):
    email = unique_email()
    client.post("/api/v1/auth/register",
                json={"name": "Tester", "email": email, "password": "password123"})
    token = client.cookies.get("nexus_token")
    client.cookies.clear()  # drop cookie auth
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json()["user"]["email"] == email


def test_register_duplicate_email(client):
    email = unique_email()
    client.post("/api/v1/auth/register",
                json={"name": "Tester", "email": email, "password": "password123"})
    client.cookies.clear()
    r = client.post("/api/v1/auth/register",
                    json={"name": "Tester2", "email": email, "password": "password123"})
    assert r.status_code == 409


def test_register_password_too_short(client):
    r = client.post("/api/v1/auth/register",
                    json={"name": "Tester", "email": unique_email(), "password": "short"})
    assert r.status_code == 422


def test_login_wrong_password(client):
    email = unique_email()
    client.post("/api/v1/auth/register",
                json={"name": "Tester", "email": email, "password": "password123"})
    client.cookies.clear()
    r = client.post("/api/v1/auth/login", json={"email": email, "password": "nope123456"})
    assert r.status_code in (400, 422)


# ── CSRF protection ─────────────────────────────────────────────────────────
def test_csrf_required_for_state_changing_requests(client):
    # Register (exempt path) so the user has an auth cookie
    client.post("/api/v1/auth/register",
                json={"name": "Tester", "email": unique_email(), "password": "password123"})
    r = client.post("/api/v1/auth/logout")  # no X-CSRF-Token header
    assert r.status_code == 403


def test_csrf_accepted_with_valid_token(client):
    client.post("/api/v1/auth/register",
                json={"name": "Tester", "email": unique_email(), "password": "password123"})
    token = client.cookies.get("nexus_csrf")
    r = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": token})
    assert r.status_code == 200


def test_csrf_exempt_for_login_and_public_paths(client):
    email = unique_email()
    r = client.post("/api/v1/auth/login",
                    json={"email": email, "password": "password123"})
    # login/register are exempt; health/ready/live are GET anyway
    assert r.status_code in (200, 400, 422)


def test_csrf_skipped_for_bearer_clients(client):
    email = unique_email()
    client.post("/api/v1/auth/register",
                json={"name": "Tester", "email": email, "password": "password123"})
    token = client.cookies.get("nexus_token")
    client.cookies.clear()
    # Bearer-token client without auth cookie: CSRF not required
    r = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200


# ── Logout ──────────────────────────────────────────────────────────────────
def test_logout_revokes_token(client):
    client.post("/api/v1/auth/register",
                json={"name": "Tester", "email": unique_email(), "password": "password123"})
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 200

    from app.core.security import decode_token, is_token_revoked
    token = client.cookies.get("nexus_token")
    assert token and not is_token_revoked(token)

    r = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": client.cookies.get("nexus_csrf")})
    assert r.status_code == 200
    assert is_token_revoked(token)
    assert client.cookies.get("nexus_token") in (None, "")


# ── Change password ─────────────────────────────────────────────────────────
def test_change_password_flow(client):
    client.post("/api/v1/auth/register",
                json={"name": "Tester", "email": unique_email(), "password": "password123"})

    r = client.post("/api/v1/auth/change-password",
                    json={"current_password": "wrongpass", "new_password": "password456"},
                    headers={"X-CSRF-Token": client.cookies.get("nexus_csrf")})
    assert r.status_code in (400, 422)

    r = client.post("/api/v1/auth/change-password",
                    json={"current_password": "password123", "new_password": "password456"},
                    headers={"X-CSRF-Token": client.cookies.get("nexus_csrf")})
    assert r.status_code == 200
    assert r.json()["ok"] is True

    r = client.get("/api/v1/auth/me")
    assert r.status_code == 200


def test_change_password_enforces_min_length(client):
    client.post("/api/v1/auth/register",
                json={"name": "Tester", "email": unique_email(), "password": "password123"})
    r = client.post("/api/v1/auth/change-password",
                    json={"current_password": "password123", "new_password": "short"},
                    headers={"X-CSRF-Token": client.cookies.get("nexus_csrf")})
    assert r.status_code == 422


# ── Rate limiting on login ─────────────────────────────────────────────────
def test_login_rate_limit_function():
    from app.core.security import rate_limit
    from app.core.config import settings
    assert settings.RATE_LIMIT_ENABLED
    key = f"test_login_rate_limit:{uuid.uuid4().hex[:12]}"
    allowed = 0
    for _ in range(settings.RATE_LIMIT_MAX + 5):
        if rate_limit(key, max_requests=3, window=60):
            allowed += 1
    assert allowed == 3
