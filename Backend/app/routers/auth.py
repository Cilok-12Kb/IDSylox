"""Endpoint autentikasi: login, logout, me."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.core.deps import CurrentUser, DbSession
from app.core.security import (
    COOKIE_NAME,
    RateLimiter,
    create_token,
    session_lifetime,
    verify_password,
)
from app.db.models import User
from app.schemas.api import LoginBody, UserOut

logger = logging.getLogger("idsylox.auth")
router = APIRouter(prefix="/auth", tags=["auth"])
limiter = RateLimiter(limit=5, window=60.0)
GENERIC_ERROR = "Invalid email or password"


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _user_out(u: User) -> UserOut:
    return UserOut(id=u.id, name=u.name, email=u.email)


@router.post("/login", response_model=UserOut)
def login(
    body: LoginBody,
    request: Request,
    response: Response,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> UserOut:
    email = body.email.strip().lower()
    wait = limiter.hit(f"{_client_ip(request)}|{email}")
    if wait is not None:
        logger.warning("login rate-limited ip=%s", _client_ip(request))
        raise HTTPException(
            status_code=429,
            detail="Too many attempts, try again later",
            headers={"Retry-After": str(int(wait))},
        )
    user = db.scalar(select(User).where(User.email == email))
    ok = verify_password(body.password, user.password_hash if user else None)
    if not user or not ok:
        logger.info("login failed ip=%s", _client_ip(request))
        raise HTTPException(status_code=401, detail=GENERIC_ERROR)
    token = create_token(user.id, settings.secret_key, body.remember)
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(session_lifetime(body.remember).total_seconds()),
        httponly=True,
        samesite="strict",
        secure=settings.is_prod,
        path="/",
    )
    logger.info("login ok user=%s", user.id)
    return _user_out(user)


@router.post("/logout", status_code=204)
def logout(settings: Annotated[Settings, Depends(get_settings)]) -> Response:
    """Idempoten: tidak butuh sesi, selalu 204 dan menghapus cookie."""
    resp = Response(status_code=204)
    resp.delete_cookie(
        COOKIE_NAME, path="/", httponly=True, samesite="strict", secure=settings.is_prod
    )
    return resp


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return _user_out(user)
