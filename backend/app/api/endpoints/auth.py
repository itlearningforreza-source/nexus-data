from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.errors import AppError, ConflictError, ValidationError
from app.core.security import (
    audit_log_entry,
    clear_auth_cookies,
    create_access_token,
    decode_token,
    get_current_token,
    hash_password,
    revoke_token,
    set_auth_cookies,
    verify_password,
    rate_limit,
)
from app.models import AuditLog, User
from app.schemas import AuthLogin, AuthRegister, ChangePassword

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register")
def register(payload: AuthRegister, request: Request, db: Session = Depends(get_db)):
    if not rate_limit(f"register:{request.client.host if request.client else 'local'}"):
        raise AppError("Too many requests. Please slow down.", code="rate_limited", status_code=429)
    _enforce_beta_registration(payload, db)
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise ConflictError("An account with this email already exists.")
    user = User(
        email=payload.email.lower(),
        name=payload.name.strip(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, extra={"tv": user.token_version})
    db.add(AuditLog(**audit_log_entry(user.id, None, "auth.register", "user", user.id, {"email": user.email})))
    db.commit()
    response = JSONResponse({"access_token": token, "token_type": "bearer", "user": _user_dict(user)})
    set_auth_cookies(response, token)
    return response


@router.post("/login")
def login(payload: AuthLogin, request: Request, db: Session = Depends(get_db)):
    if not rate_limit(f"login:{payload.email.lower()}:{request.client.host if request.client else 'local'}"):
        raise AppError("Too many login attempts. Please slow down.", code="rate_limited", status_code=429)
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise ValidationError("Incorrect email or password.")
    if not user.is_active:
        raise ValidationError("This account has been deactivated.")
    from datetime import datetime as _dt
    user.last_login = _dt.utcnow()
    db.add(AuditLog(**audit_log_entry(user.id, None, "auth.login", "user", user.id)))
    db.commit()
    token = create_access_token(user.id, extra={"tv": user.token_version})
    response = JSONResponse({"access_token": token, "token_type": "bearer", "user": _user_dict(user)})
    set_auth_cookies(response, token)
    return response


@router.post("/logout")
def logout(request: Request, db: Session = Depends(get_db)):
    token = get_current_token(request)
    if token is None:
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
    user_id = None
    if token:
        revoke_token(token)
        payload = decode_token(token)
        if payload:
            user_id = int(payload.get("sub")) if payload.get("sub") else None
    response = JSONResponse({"ok": True})
    clear_auth_cookies(response)
    if user_id:
        # Persistent revocation: bump token_version so ALL previously issued
        # tokens for this user are invalidated across restarts/workers.
        user = db.query(User).filter(User.id == user_id).first()
        if user is not None:
            user.token_version = int(getattr(user, "token_version", 0) or 0) + 1
        db.add(AuditLog(**audit_log_entry(user_id, None, "auth.logout", "user", user_id)))
        db.commit()
    return response


@router.post("/logout-all")
def logout_all(request: Request, user=Depends(get_current_user), db: Session = Depends(get_db)):
    """Revoke ALL previously issued tokens for this user (persistent) + clear cookies."""
    user.token_version = int(getattr(user, "token_version", 0) or 0) + 1
    token = get_current_token(request)
    if token is None:
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
    if token:
        revoke_token(token)
    db.add(AuditLog(**audit_log_entry(user.id, None, "auth.logout_all", "user", user.id)))
    db.commit()
    response = JSONResponse({"ok": True, "token_version": user.token_version})
    clear_auth_cookies(response)
    return response


@router.post("/change-password")
def change_password(payload: ChangePassword, request: Request, user=Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(payload.current_password, user.password_hash):
        raise ValidationError("Current password is incorrect.")
    user.password_hash = hash_password(payload.new_password)
    # Security: invalidate ALL previously issued tokens for this user by bumping
    # token_version. Then re-issue a fresh token for THIS session so it stays
    # logged in; every OTHER session + the old current token are revoked.
    user.token_version = int(getattr(user, "token_version", 0) or 0) + 1
    old_token = get_current_token(request)
    if old_token is None:
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            old_token = auth_header[7:].strip()
    db.add(AuditLog(**audit_log_entry(user.id, None, "auth.change_password", "user", user.id)))
    db.commit()
    if old_token:
        revoke_token(old_token)
    new_token = create_access_token(user.id, extra={"tv": user.token_version})
    response = JSONResponse({"ok": True, "changed_at": _utcnow_iso()})
    set_auth_cookies(response, new_token)
    return response


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {"user": _user_dict(user)}


def _enforce_beta_registration(payload, db) -> None:
    """Limited-public-beta registration controls. Server-side."""
    from app.core.config import settings
    email = payload.email.lower()
    if not settings.REGISTRATION_OPEN:
        # optional invite code
        invite = getattr(payload, "invite_code", None)
        allowed = [e.strip().lower() for e in settings.BETA_ALLOWED_EMAILS.split(",") if e.strip()]
        if settings.BETA_INVITE_CODE and invite and invite == settings.BETA_INVITE_CODE:
            return
        if email in allowed:
            return
        raise AppError("Registration is currently closed for the limited beta.", code="registration_closed", status_code=403)
    allowed = [e.strip().lower() for e in settings.BETA_ALLOWED_EMAILS.split(",") if e.strip()]
    if allowed and email not in allowed:
        raise AppError("Registration is restricted to the beta allowlist.", code="not_allowed", status_code=403)
    if settings.MAX_USERS and settings.MAX_USERS > 0:
        count = db.query(User).count()
        if count >= settings.MAX_USERS:
            raise AppError("Beta user capacity reached.", code="capacity", status_code=403)


def _user_dict(u: User) -> dict:
    return {
        "id": u.id,
        "email": u.email,
        "name": u.name,
        "avatar_color": u.avatar_color,
        "is_active": u.is_active,
        "created_at": u.created_at.isoformat() if u.created_at else None,
    }


def _utcnow_iso() -> str:
    from datetime import datetime as _dt, timezone
    return _dt.now(timezone.utc).replace(tzinfo=None).isoformat()
