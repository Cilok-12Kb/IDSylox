"""Fixture pytest. Environment diatur SEBELUM app diimpor; tidak ada akun default di kode."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="idsylox-test-"))
os.environ.update(
    {
        "APP_ENV": "dev",
        "SECRET_KEY": "test-secret-key-not-for-production-0123456789",
        "DATABASE_URL": f"sqlite:///{(_TMP / 'test.db').as_posix()}",
        "CORS_ORIGINS": "http://localhost:5173",
        "GEMINI_API_KEY": "",
        "GEMINI_MODEL": "",
        "REPORTS_DIR": str(
            _TMP / "reports"
        ),  # PDF test TIDAK menulis ke Backend/data/reports
        "LLM_PROVIDER": "none",
        "GEMINI_RATE_LIMIT_PER_MIN": "50",  # test tidak boleh bergantung pada nilai di Backend/.env
        "OLLAMA_MODEL": "",
        "LIVE_SOURCE": "mock",  # test replay membuat ReplayStore sendiri
        # DB test dipakai bersama: tanpa ini posisi replay dari test sebelumnya membuat start berikutnya
        # "melanjutkan" tanpa prefill. Test resume menimpa dengan REPLAY_RESET_ON_START=false.
        "REPLAY_RESET_ON_START": "true",
    }
)

import pytest
from fastapi.testclient import TestClient

from app.core.confirm import confirm_limiter
from app.core.security import hash_password
from app.db.models import User
from app.db.session import get_session_factory, init_db
from app.main import app
from app.routers.auth import limiter

ORIGIN = {"Origin": "http://localhost:5173"}
ADMIN = ("admin@test.local", "admin-password-123")
ANALYST = ("analyst@test.local", "analyst-password-123")


@pytest.fixture(scope="session", autouse=True)
def _users() -> None:
    init_db()
    with get_session_factory()() as db:
        db.add(
            User(
                email=ADMIN[0], name="Test Admin", password_hash=hash_password(ADMIN[1])
            )
        )
        db.add(
            User(
                email=ANALYST[0],
                name="Test Analyst",
                password_hash=hash_password(ANALYST[1]),
            )
        )
        db.commit()


@pytest.fixture(autouse=True)
def _reset_limiter() -> None:
    from app.llm.cache import answers
    from app.llm.history import histories
    from app.llm.providers import limiter as assistant_limiter
    from app.llm.state import last_error

    limiter.reset()
    confirm_limiter.reset()
    assistant_limiter.reset()
    histories.clear()
    answers.clear()
    last_error.clear()
    from app.core.config import get_settings
    from app.reports.store import get_report_store

    get_report_store(str(get_settings().reports_path)).clear()
    # Budget/cooldown Gemini kini di DB (B4.2): kosongkan agar state tidak bocor antar test.
    from sqlalchemy import delete

    from app.db.models import LlmCooldown, LlmUsage

    with get_session_factory()() as db:
        db.execute(delete(LlmCooldown))
        db.execute(delete(LlmUsage))
        db.commit()


@pytest.fixture
def anon() -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


def _login(c: TestClient, creds: tuple[str, str]) -> TestClient:
    r = c.post(
        "/api/auth/login",
        json={"email": creds[0], "password": creds[1], "remember": False},
        headers=ORIGIN,
    )
    assert r.status_code == 200, r.text
    return c


@pytest.fixture
def analyst(anon: TestClient) -> TestClient:
    return _login(anon, ANALYST)


@pytest.fixture
def admin() -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield _login(c, ADMIN)


@pytest.fixture
def ai_on(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Asisten AKTIF (key & model palsu). Provider diganti FakeLLMProvider lewat `app.state.llm_provider`."""
    from app.core.config import get_settings

    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-fake-key-DO-NOT-LEAK-123")
    monkeypatch.setenv("GEMINI_MODEL", "fake-model")
    get_settings.cache_clear()
    yield
    app.state.llm_provider = None
    get_settings.cache_clear()
