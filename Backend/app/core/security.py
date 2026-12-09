"""Hash password (Argon2), JWT sesi, dan rate limiter login."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

COOKIE_NAME = "idsylox_session"
ALGORITHM = "HS256"
SESSION_SHORT = timedelta(hours=8)
SESSION_LONG = timedelta(days=7)

_hasher = PasswordHasher()
# Hash palsu supaya waktu respons sama untuk email yang tidak ada.
_DUMMY_HASH = _hasher.hash("dummy-password-for-timing")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        return (
            _hasher.verify(password_hash or _DUMMY_HASH, password)
            and password_hash is not None
        )
    except (VerificationError, InvalidHashError):
        return False


def session_lifetime(remember: bool) -> timedelta:
    return SESSION_LONG if remember else SESSION_SHORT


def create_token(user_id: str, secret: str, remember: bool) -> str:
    now = datetime.now(UTC)
    payload = {"sub": user_id, "iat": now, "exp": now + session_lifetime(remember)}
    return jwt.encode(payload, secret, algorithm=ALGORITHM)


def decode_token(token: str, secret: str) -> str | None:
    """Kembalikan user id, atau None bila token tidak valid/kedaluwarsa."""
    try:
        data = jwt.decode(
            token, secret, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]}
        )
    except jwt.PyJWTError:
        return None
    sub = data.get("sub")
    return sub if isinstance(sub, str) else None


class RateLimiter:
    """Jendela geser in-memory: maks `limit` percobaan per `window` detik per kunci."""

    def __init__(self, limit: int = 5, window: float = 60.0) -> None:
        self.limit = limit
        self.window = window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str) -> float | None:
        """Catat percobaan. Kembalikan None bila boleh, atau detik tunggu bila diblokir."""
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] >= self.window:
                q.popleft()
            if len(q) >= self.limit:
                return max(1.0, self.window - (now - q[0]))
            q.append(now)
            return None

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
