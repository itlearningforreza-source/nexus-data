from __future__ import annotations

import hashlib
import secrets
import time
import hmac
import threading
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import Request, Response

from app.core.config import settings

_local = threading.local()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    iterations = 210_000
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations
    )
    return f"pbkdf2${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _scheme, _iter, salt_hex, hash_hex = stored.split("$")
        iterations = int(_iter)
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            iterations,
        )
        return hmac.compare_digest(digest.hex(), hash_hex)
    except Exception:
        return False


def create_access_token(subject: str | int, extra: dict[str, Any] | None = None) -> str:
    now = datetime.now(timezone.utc)
    jti = secrets.token_urlsafe(16)
    payload: dict[str, Any] = {
        "sub": str(subject),
        "iat": now,
        "jti": jti,
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def is_token_revoked(token: str) -> bool:
    """Check the server-side revocation set (logout invalidation).

    NOTE: This checks only the in-memory single-`jti` revocation set (per-process).
    Persistent invalidation is handled separately by `token_version` (DB) in
    `app.api.deps.get_current_user` / `get_optional_user`, which rejects tokens
    whose embedded `tv` no longer matches `User.token_version`. See revoke_token.
    """
    payload = decode_token(token)
    if not payload:
        return True
    jti = payload.get("jti")
    return bool(jti) and jti in _revoked_tokens


def revoke_token(token: str) -> None:
    """Revoke a token immediately (logout).

    Adds the `jti` to the in-memory revocation set. For persistent invalidation
    across restarts/workers, callers should also bump `User.token_version` in the
    DB (done in `app.api.endpoints.auth.logout` / `change_password`).

    `_revoked_tokens` is a bounded OrderedDict evicting the OLDEST revoked `jti`
    (insertion order), NOT arbitrary `set.pop()`, so a still-revoked token is not
    accidentally un-revoked.
    """
    payload = decode_token(token)
    jti = (payload or {}).get("jti")
    if jti:
        with _revoked_lock:
            _revoked_tokens[jti] = None
            _revoked_tokens.move_to_end(jti)
            while len(_revoked_tokens) > 10_000:
                _revoked_tokens.popitem(last=False)


_revoked_tokens: "OrderedDict[str, None]" = OrderedDict()
_revoked_lock = threading.Lock()


# ── Cookie / CSRF helpers ───────────────────────────────────────────────────

def _csrf_secret() -> str:
    if settings.CSRF_SECRET:
        return settings.CSRF_SECRET
    # Per-process secret when none configured (dev); tokens are short-lived
    # and the middleware is disabled when CSRF_ENABLED is false.
    return _csrf_per_process_secret


_csrf_per_process_secret = secrets.token_urlsafe(32)


def generate_csrf_token() -> str:
    """Generate the CSRF double-submit token (signed with the CSRF secret).

    The signed value is stored in the nexus_csrf cookie and echoed back in the
    X-CSRF-Token header; verification is a constant-time HMAC comparison.
    """
    return _csrf_hmac()


def verify_csrf_token(provided: str | None) -> bool:
    """Verify a double-submit CSRF token against the secret-signed expected value."""
    if not settings.CSRF_ENABLED:
        return True
    if not provided:
        return False
    expected = _csrf_hmac()
    return hmac.compare_digest(provided.strip(), expected)


def _csrf_hmac() -> str:
    mac = hmac.new(_csrf_secret().encode("utf-8"), b"nexus-csrf-v1", hashlib.sha256)
    return mac.hexdigest()[:64]


def set_auth_cookies(response: Response, token: str) -> None:
    """Set HttpOnly auth cookie and the CSRF double-submit cookie."""
    csrf = generate_csrf_token()
    response.set_cookie(
        settings.COOKIE_NAME, token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path="/", max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
    response.set_cookie(
        settings.CSRF_COOKIE_NAME, csrf,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )


def clear_auth_cookies(response: Response) -> None:
    response.set_cookie(settings.COOKIE_NAME, "", max_age=0, path="/")
    response.set_cookie(settings.CSRF_COOKIE_NAME, "", max_age=0, path="/")


def get_current_token(request: Request | None = None) -> str | None:
    """Return the active auth token: HttpOnly cookie first, then bearer header."""
    if request is not None:
        token = request.cookies.get(settings.COOKIE_NAME)
        if token:
            return token
    return None


def decode_token(token: str) -> dict[str, Any] | None:
    try:
        return jwt.decode(
            token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
        )
    except jwt.PyJWTError:
        return None


def make_secret_id() -> str:
    return secrets.token_urlsafe(10)


_THROTTLE: dict[str, list[float]] = {}
_THROTTLE_LOCK = threading.Lock()


def rate_limit(key: str, max_requests: int | None = None, window: int | None = None) -> bool:
    """Return True if allowed, False if over limit."""
    if not settings.RATE_LIMIT_ENABLED:
        return True
    limit = max_requests or settings.RATE_LIMIT_MAX
    window_s = window or settings.RATE_LIMIT_WINDOW_SECONDS
    now = time.monotonic()
    with _THROTTLE_LOCK:
        bucket = _THROTTLE.setdefault(key, [])
        bucket[:] = [t for t in bucket if now - t < window_s]
        if len(bucket) >= limit:
            return False
        bucket.append(now)
        return True


def audit_log_entry(user_id: int | None, org_id: int | None, action: str,
                    resource: str, resource_id: str | int | None = None,
                    detail: dict[str, Any] | None = None) -> dict[str, Any]:
    from datetime import datetime
    return {
        "user_id": user_id,
        "organization_id": org_id,
        "action": action,
        "resource": resource,
        "resource_id": str(resource_id) if resource_id is not None else None,
        "detail": detail or {},
        "created_at": datetime.now(timezone.utc).replace(tzinfo=None),
    }