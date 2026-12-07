"""Fixture pytest. Environment diatur SEBELUM app diimpor; tidak ada akun default di kode."""
from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="idsylox-test-"))
os.environ.update({
    "APP_ENV": "dev",
    "SECRET_KEY": "test-secret-key-not-for-production-0123456789",
    "DATABASE_URL": f"sqlite:///{(_TMP / 'test.db').as_posix()}",
    "CORS_ORIGINS": "http://localhost:5173",
    "GEMINI_API_KEY": "",
    "LIVE_SOURCE": "mock",  # test replay membuat ReplayStore sendiri
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.models import User  # noqa: E402
from app.db.session import get_session_factory, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.routers.auth import limiter  # noqa: E402

ORIGIN = {"Origin": "http://localhost:5173"}
ADMIN = ("admin@test.local", "admin-password-123")
ANALYST = ("analyst@test.local", "analyst-password-123")


@pytest.fixture(scope="session", autouse=True)
def _users() -> None:
    init_db()
    with get_session_factory()() as db:
        db.add(User(email=ADMIN[0], name="Test Admin", role="admin", password_hash=hash_password(ADMIN[1])))
        db.add(User(email=ANALYST[0], name="Test Analyst", role="analyst", password_hash=hash_password(ANALYST[1])))
        db.commit()


@pytest.fixture(autouse=True)
def _reset_limiter() -> None:
    limiter.reset()


@pytest.fixture
def anon() -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


def _login(c: TestClient, creds: tuple[str, str]) -> TestClient:
    r = c.post("/api/auth/login", json={"email": creds[0], "password": creds[1], "remember": False}, headers=ORIGIN)
    assert r.status_code == 200, r.text
    return c


@pytest.fixture
def analyst(anon: TestClient) -> TestClient:
    return _login(anon, ANALYST)


@pytest.fixture
def admin() -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield _login(c, ADMIN)
