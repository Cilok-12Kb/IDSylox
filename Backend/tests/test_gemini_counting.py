"""B4.2: apa yang dihitung ke budget, key tidak disimpan, ollama/none tidak terlibat, status tidak berubah."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from google.genai import errors
from sqlalchemy import Engine, text

from app.llm.base import LLMError
from app.llm.state import last_error
from app.llm.usage import restore_last_error
from tests.db_helpers import migrated_engine
from tests.test_b32_gemini import _quota
from tests.test_llm_client import FakeModels
from tests.usage_helpers import T0, TURNS, Clock, client, refused, settings, usage_of


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "n.db")
    yield e
    e.dispose()


def test_requests_sent_to_gemini_count_even_when_upstream_fails(engine: Engine) -> None:
    u = usage_of(engine, Clock(T0))
    body = {"error": {"code": 503, "message": "x", "status": "X"}}
    e503 = errors.ServerError(503, body)
    assert refused(client(u, FakeModels([e503, e503, e503]))).reason == "upstream_error"
    assert u.used_today("gemini", "m1") == 3  # 1 percobaan + 2 retry, semuanya terkirim
    c2 = client(u, FakeModels([_quota("10s")]))
    assert refused(c2).reason == "quota"
    assert u.used_today("gemini", "m1") == 4  # 429 yang terkirim ikut dihitung
    assert refused(c2).reason == "quota"  # kini cooldown: ditolak lokal
    assert u.used_today("gemini", "m1") == 4


def test_stream_counts_the_sent_request_and_cools_down_on_429(engine: Engine) -> None:
    u = usage_of(engine, Clock(T0))
    c = client(u, FakeModels([_quota("5s")]))

    async def run() -> None:
        _ = [d async for d in c.stream_chat("s", TURNS)]

    with pytest.raises(LLMError) as ei:
        asyncio.run(run())
    assert ei.value.reason == "quota" and u.used_today("gemini", "m1") == 1
    assert u.cooldown_remaining("gemini", "m1") == 5.0


def test_api_key_never_stored_in_db(engine: Engine) -> None:
    refused(client(usage_of(engine, Clock(T0)), FakeModels([_quota("5s")])))
    with engine.connect() as conn:
        dump = " ".join(
            str(v)
            for t in ("llm_usage", "llm_cooldown")
            for row in conn.execute(text(f"SELECT * FROM {t}"))
            for v in row
        )
    assert "AIza" not in dump and "DO-NOT-STORE" not in dump


def test_ollama_module_does_not_use_gemini_usage() -> None:
    import inspect

    from app.llm import ollama_client

    src = inspect.getsource(ollama_client)
    assert "GeminiUsage" not in src and "llm_usage" not in src


def test_restore_last_error_from_active_cooldown(engine: Engine) -> None:
    u = usage_of(engine, Clock(T0))
    last_error.clear()
    restore_last_error(settings(), u)
    assert last_error.get() is None  # tidak ada cooldown
    u.set_cooldown("gemini", "m1", 90)
    restore_last_error(settings(), u)
    got: Any = last_error.get()
    assert got is not None and got["reason"] == "quota" and got["retryAt"]
    last_error.clear()
    restore_last_error(settings(llm_provider="none"), u)  # bukan gemini: tidak ada efek
    assert last_error.get() is None


def test_status_json_shape_unchanged(analyst: Any) -> None:
    body = analyst.get("/api/assistant/status").json()
    assert set(body["effectiveConfig"]["gemini"]) >= {
        "dailyRequestBudget",
        "quotaCooldownSec",
        "keyConfigured",
    }
    assert set(body) >= {"provider", "model", "lastError", "effectiveConfig", "privacy"}
