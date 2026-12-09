"""Fallback template (disabled/not_configured/timeout/5xx/blocked) dan rate limit 429 pada chat."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.llm.fake import FakeLLMProvider
from app.main import app
from tests.test_assistant_api import events, post


@pytest.mark.parametrize(
    "reason", ["timeout", "upstream_error", "auth_error", "blocked"]
)
def test_failure_before_first_delta_falls_back_to_template(
    analyst: TestClient, ai_on: None, reason: str
) -> None:
    app.state.llm_provider = FakeLLMProvider(fail_before=reason)
    ev = events(post(analyst).text)
    assert ev[0][0] == "delta" and ev[-1][0] == "done"
    assert ev[-1][1]["fallback"] is True and ev[-1][1]["reason"] == reason


def test_disabled_fallback(analyst: TestClient) -> None:
    done = events(post(analyst).text)[-1][1]  # default env test: LLM_PROVIDER=none
    assert (
        done["fallback"] is True
        and done["reason"] == "disabled"
        and done["model"] is None
    )


def test_not_configured_when_key_or_model_empty(
    analyst: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "gemini")  # key & model kosong
    get_settings.cache_clear()
    try:
        assert events(post(analyst).text)[-1][1]["reason"] == "not_configured"
        st = analyst.get("/api/assistant/status").json()
        assert (st["provider"], st["model"], st["configured"], st["available"]) == (
            "gemini",
            None,
            False,
            None,
        )
    finally:
        get_settings.cache_clear()


def test_template_fallback_does_not_consume_rate_limit(
    analyst: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_RATE_LIMIT_PER_MIN", "1")
    get_settings.cache_clear()
    try:
        assert [post(analyst).status_code for _ in range(4)] == [200] * 4
    finally:
        get_settings.cache_clear()


def test_rate_limit_429_counts_real_requests_including_failures(
    analyst: TestClient, ai_on: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_RATE_LIMIT_PER_MIN", "3")
    get_settings.cache_clear()
    app.state.llm_provider = FakeLLMProvider(
        fail_before="timeout"
    )  # request gagal tetap dihitung
    assert [post(analyst).status_code for _ in range(3)] == [200, 200, 200]
    r = post(analyst)
    assert r.status_code == 429 and int(r.headers["retry-after"]) >= 1


def test_rate_limit_is_per_user(
    analyst: TestClient, admin: TestClient, ai_on: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_RATE_LIMIT_PER_MIN", "1")
    get_settings.cache_clear()
    app.state.llm_provider = FakeLLMProvider()
    assert post(analyst).status_code == 200 and post(analyst).status_code == 429
    assert post(admin).status_code == 200
