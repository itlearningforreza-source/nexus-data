from __future__ import annotations

from fastapi import Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AuthError
from app.core.security import decode_token, is_token_revoked, rate_limit, get_current_token
from app.models import User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    # Browser sessions use the HttpOnly auth cookie; API clients may use a
    # bearer token. Cookie takes precedence when present.
    token = get_current_token(request)
    if token is None and credentials is not None:
        token = credentials.credentials
    if token is None:
        raise AuthError("Authentication required.")
    payload = decode_token(token)
    if not payload or is_token_revoked(token):
        raise AuthError("Invalid, expired, or revoked token.")
    try:
        user_id = int(payload.get("sub"))
    except (TypeError, ValueError):
        raise AuthError("Invalid token subject.") from None
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise AuthError("Account is inactive or not found.")
    # Persistent revocation: token's embedded `tv` must match current token_version.
    if int(payload.get("tv", 0) or 0) != int(getattr(user, "token_version", 0) or 0):
        raise AuthError("Invalid, expired, or revoked token.")
    return user


def rate_limited(key_prefix: str):
    def dep(request: Request, user=Depends(get_current_user)):
        key = f"{key_prefix}:{getattr(user, 'id', 'anon')}:{request.client.host if request.client else 'local'}"
        if not rate_limit(key):
            from app.core.errors import RateLimitError
            raise RateLimitError("Too many requests. Please slow down.")
        return user
    return dep


def get_optional_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    token = get_current_token(request)
    if token is None and credentials is not None:
        token = credentials.credentials
    if token is None:
        return None
    payload = decode_token(token)
    if not payload or is_token_revoked(token):
        return None
    try:
        user_id = int(payload.get("sub"))
    except (TypeError, ValueError):
        return None
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return None
    if int(payload.get("tv", 0) or 0) != int(getattr(user, "token_version", 0) or 0):
        return None
    return user
