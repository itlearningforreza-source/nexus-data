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
    token = create_access_token(user.id)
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
    token = create_access_token(user.id)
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
        db.add(AuditLog(**audit_log_entry(user_id, None, "auth.logout", "user", user_id)))
        db.commit()
    return response


@router.post("/change-password")
def change_password(payload: ChangePassword, user=Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(payload.current_password, user.password_hash):
        raise ValidationError("Current password is incorrect.")
    user.password_hash = hash_password(payload.new_password)
    db.add(AuditLog(**audit_log_entry(user.id, None, "auth.change_password", "user", user.id)))
    db.commit()
    return {"ok": True, "changed_at": _utcnow_iso()}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {"user": _user_dict(user)}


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
    from datetime import datetime as _dt
    return _dt.utcnow().isoformat()
