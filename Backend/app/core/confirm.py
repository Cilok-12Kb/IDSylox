"""Konfirmasi ulang password untuk aksi sensitif + audit log (metadata saja, ke stdout).

Pendekatan: header `X-Confirm-Password` pada request aksi itu sendiri (bukan step-up token).
Alasan: stateless (tidak ada cookie/token tambahan yang bisa dicuri atau kedaluwarsa), password hanya
hidup selama satu request, dan setiap aksi sensitif harus dikonfirmasi eksplisit. Header dipilih
dibanding body karena DELETE tidak punya body dan SettingsUpdate memakai extra="forbid".
Setiap percobaan dihitung ke rate limit 5/menit per user agar password tidak bisa ditebak.
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import Depends, Header, HTTPException

from app.core.deps import CurrentUser
from app.core.security import RateLimiter, verify_password

CONFIRM_HEADER = "X-Confirm-Password"
FAILED = "Password confirmation failed"
MAX_PASSWORD_LEN = 256

audit_logger = logging.getLogger("idsylox.audit")
confirm_limiter = RateLimiter(limit=5, window=60.0)


def audit(user_id: str, action: str, target: str, outcome: str) -> None:
    """Satu baris per aksi: user id, aksi, target, hasil. Waktu dari formatter log. Tanpa password."""
    audit_logger.info(
        "audit user=%s action=%s target=%s outcome=%s", user_id, action, target, outcome
    )


def confirm_password(
    user: CurrentUser, password: str | None, action: str, target: str
) -> None:
    """Verifikasi password saat ini (Argon2). Gagal -> 403; terlalu sering -> 429. Selalu diaudit."""
    wait = confirm_limiter.hit(user.id)
    if wait is not None:
        audit(user.id, action, target, "rate_limited")
        raise HTTPException(
            status_code=429,
            detail="Too many attempts, try again later",
            headers={"Retry-After": str(int(wait))},
        )
    if (
        not password
        or len(password) > MAX_PASSWORD_LEN
        or not verify_password(password, user.password_hash)
    ):
        audit(user.id, action, target, "denied")
        raise HTTPException(status_code=403, detail=FAILED)


def _confirm_header(
    x_confirm_password: Annotated[str | None, Header()] = None,
) -> str | None:
    # Tanpa max_length di sini: error validasi FastAPI (422) akan memantulkan nilai header ke respons.
    return x_confirm_password


ConfirmHeader = Annotated[str | None, Depends(_confirm_header)]
