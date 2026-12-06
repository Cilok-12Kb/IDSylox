"""Dependency FastAPI: sesi, RBAC, proteksi Origin."""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import COOKIE_NAME, decode_token
from app.db.models import User
from app.db.session import get_db

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def origin_allowed(origin: str | None, settings: Settings) -> bool:
    if origin is None:
        return False
    origin = origin.rstrip("/")
    if origin in settings.origins:
        return True
    return (not settings.is_prod) and origin in settings.self_origins


def check_origin(request: Request, settings: Annotated[Settings, Depends(get_settings)]) -> None:
    """Tolak metode pengubah data bila Origin tidak ada di daftar yang diizinkan."""
    if request.method in UNSAFE_METHODS and not origin_allowed(request.headers.get("origin"), settings):
        raise HTTPException(status_code=403, detail="Origin not allowed")


def user_from_token(token: str | None, settings: Settings, db: Session) -> User | None:
    if not token:
        return None
    uid = decode_token(token, settings.secret_key)
    return db.get(User, uid) if uid else None


def current_user(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    user = user_from_token(request.cookies.get(COOKIE_NAME), settings, db)
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user


def require_admin(user: Annotated[User, Depends(current_user)]) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin role required")
    return user


CurrentUser = Annotated[User, Depends(current_user)]
AdminUser = Annotated[User, Depends(require_admin)]
DbSession = Annotated[Session, Depends(get_db)]
