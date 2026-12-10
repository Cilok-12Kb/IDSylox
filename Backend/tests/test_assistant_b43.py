"""B4.3 lewat endpoint: language (422), cache di DB, fallback/error/terpotong tidak di-cache, restart."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.llm import prompts
from app.llm.cache import answers
from app.llm.fake import FakeLLMProvider
from app.llm.history import histories
from app.main import app
from tests.test_assistant_api import events, post

BODY = {"alertId": "alert-0001", "message": "jelaskan", "intent": "explain"}


@pytest.fixture(autouse=True)
def _rate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_RATE_LIMIT_PER_MIN", "200")
    get_settings.cache_clear()


def done(r: Any) -> dict[str, Any]:
    return events(r.text)[-1][1]  # type: ignore[no-any-return]


def test_invalid_language_is_422_without_echo(analyst: TestClient, ai_on: None) -> None:
    app.state.llm_provider = FakeLLMProvider()
    r = post(analyst, {**BODY, "language": "SECRET-LANG-<script>"})
    assert r.status_code == 422
    assert "SECRET-LANG" not in r.text and "<script>" not in r.text
    assert post(analyst, {**BODY, "language": "fr"}).status_code == 422
    assert post(analyst, {**BODY, "language": "id"}).status_code == 200
    assert post(analyst, BODY).status_code == 200  # default en


def test_language_goes_to_prompt_and_cache_key(
    analyst: TestClient, ai_on: None
) -> None:
    fake = FakeLLMProvider(["jawab"])
    app.state.llm_provider = fake
    post(analyst, {**BODY, "language": "en"})
    en_prompt = fake.calls[-1][1][-1].text
    assert "<answer_language>" in en_prompt and "Reply in English" in en_prompt
    r = post(analyst, {**BODY, "language": "id"})  # jawaban en tidak dipakai untuk id
    assert done(r)["cached"] is False and len(fake.calls) == 2
    assert "Reply in Indonesian" in fake.calls[-1][1][-1].text
    assert done(post(analyst, {**BODY, "language": "en"}))["cached"] is True
    assert done(post(analyst, {**BODY, "language": "id"}))["cached"] is True
    assert len(fake.calls) == 2 and answers.count() == 2


def test_cache_is_shared_by_accounts_and_hit_is_marked_cached(
    analyst: TestClient, admin: TestClient, ai_on: None
) -> None:
    fake = FakeLLMProvider(["Jawaban ", "pertama."])
    app.state.llm_provider = fake
    assert done(post(analyst, BODY))["cached"] is False
    ev = events(post(admin, BODY).text)
    assert ev[-1][1]["cached"] is True and len(fake.calls) == 1
    assert "".join(d["text"] for e, d in ev if e == "delta") == "Jawaban pertama."
    assert set(ev[-1][1]) >= {"messageId", "fallback", "cached", "reportable", "model"}


def test_regenerate_bypasses_cache_overwrites_entry_and_supersedes_history(
    analyst: TestClient, ai_on: None
) -> None:
    fake = FakeLLMProvider(["lama"])
    app.state.llm_provider = fake
    post(analyst, BODY)
    fake.chunks = ["baru"]
    assert done(post(analyst, {**BODY, "regenerate": True}))["cached"] is False
    again = events(post(analyst, BODY).text)
    assert "".join(d["text"] for e, d in again if e == "delta") == "baru"
    assert answers.count() == 1
    uid = analyst.get("/api/auth/me").json()["id"]
    page = histories.page(uid, "alert-0001")[0]
    bots = [m.content for m in page if m.author == "assistant"]
    assert bots == ["baru", "baru"]  # versi lama disembunyikan; hit cache ikut tercatat
    every = histories.page(uid, "alert-0001", include_superseded=True)[0]
    assert [m.content for m in every if m.author == "assistant"] == [
        "lama",
        "baru",
        "baru",
    ]


def test_fallback_error_and_truncated_are_not_cached(
    analyst: TestClient, ai_on: None
) -> None:
    app.state.llm_provider = FakeLLMProvider(fail_before="timeout")
    assert done(post(analyst, BODY))["fallback"] is True
    app.state.llm_provider = FakeLLMProvider(["x"], fail_after="upstream_error")
    assert events(post(analyst, BODY).text)[-1][0] == "error"
    app.state.llm_provider = FakeLLMProvider(["x"], fail_before="blocked")
    assert done(post(analyst, BODY))["fallback"] is True
    app.state.llm_provider = FakeLLMProvider(["x"], fail_before="invalid_output")
    assert done(post(analyst, BODY))["fallback"] is True
    app.state.llm_provider = FakeLLMProvider(["x"], finish_reason="length")
    assert done(post(analyst, BODY))["truncated"] is True
    assert answers.count() == 0
    app.state.llm_provider = FakeLLMProvider(["lengkap"])
    assert done(post(analyst, BODY))["cached"] is False
    assert answers.count() == 1


def test_free_intent_is_never_cached(analyst: TestClient, ai_on: None) -> None:
    fake = FakeLLMProvider()
    app.state.llm_provider = fake
    for _ in range(2):
        post(analyst, {**BODY, "intent": "free"})
    assert len(fake.calls) == 2 and answers.count() == 0


def test_cache_and_history_survive_a_restart(analyst: TestClient, ai_on: None) -> None:
    fake = FakeLLMProvider(["tahan restart"])
    app.state.llm_provider = fake
    post(analyst, BODY)
    from app.db.session import close_db

    close_db()  # engine ditutup; dibuka lagi pada akses berikutnya
    assert done(post(analyst, BODY))["cached"] is True and len(fake.calls) == 1
    h = analyst.get("/api/assistant/history", params={"alertId": "alert-0001"}).json()
    assert [m["author"] for m in h["messages"]] == ["user", "assistant"] * 2


def test_prompt_version_change_misses(
    analyst: TestClient, ai_on: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeLLMProvider(["a"])
    app.state.llm_provider = fake
    post(analyst, BODY)
    monkeypatch.setattr(prompts, "PROMPT_VERSION", prompts.PROMPT_VERSION + "x")
    assert done(post(analyst, BODY))["cached"] is False and len(fake.calls) == 2
