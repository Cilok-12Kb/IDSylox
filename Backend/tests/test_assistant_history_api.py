"""B4.3: GET /api/assistant/history (aditif): bentuk, isolasi per akun, paginasi, auth."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.llm.fake import FakeLLMProvider
from app.main import app
from tests.test_assistant_api import post

BODY = {"alertId": "alert-0001", "message": "jelaskan", "intent": "free"}
URL = "/api/assistant/history"


@pytest.fixture(autouse=True)
def _rate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_RATE_LIMIT_PER_MIN", "200")
    get_settings.cache_clear()


def test_requires_login(anon: TestClient) -> None:
    assert anon.get(URL).status_code == 401


def test_shape_scope_and_pagination(
    analyst: TestClient, admin: TestClient, ai_on: None
) -> None:
    app.state.llm_provider = FakeLLMProvider(["ok"])
    for i in range(3):
        post(analyst, {**BODY, "message": f"q{i}", "language": "id"})
    post(admin, {**BODY, "message": "milik admin"})
    h = analyst.get(URL, params={"alertId": "alert-0001", "limit": 4}).json()
    assert set(h) == {"alertId", "messages", "hasMore"} and h["hasMore"] is True
    m = h["messages"][-1]
    assert set(m) >= {
        "id",
        "seq",
        "author",
        "content",
        "timestamp",
        "intent",
        "language",
    }
    assert set(m) >= {"cached", "fallback", "reason", "truncated", "model", "provider"}
    assert m["author"] == "assistant" and m["language"] == "id"
    first = h["messages"][0]["seq"]
    older = analyst.get(
        URL, params={"alertId": "alert-0001", "limit": 4, "before": first}
    )
    assert [x["content"] for x in older.json()["messages"]] == ["q0", "ok"]
    # akun lain tidak melihat thread ini, dan sebaliknya
    assert "milik admin" not in analyst.get(URL, params={"alertId": "alert-0001"}).text
    assert "milik admin" in admin.get(URL, params={"alertId": "alert-0001"}).text
    assert analyst.get(URL, params={"alertId": "alert-0002"}).json()["messages"] == []


def test_limit_and_before_are_validated(analyst: TestClient) -> None:
    assert analyst.get(URL, params={"limit": 0}).status_code == 422
    assert analyst.get(URL, params={"limit": 101}).status_code == 422
    assert analyst.get(URL, params={"before": 0}).status_code == 422
    assert analyst.get(URL).json() == {
        "alertId": None,
        "messages": [],
        "hasMore": False,
    }


def test_messages_have_no_secret_or_ground_truth_fields(
    analyst: TestClient, ai_on: None
) -> None:
    app.state.llm_provider = FakeLLMProvider(["ok"])
    post(analyst, BODY)
    text = analyst.get(URL, params={"alertId": "alert-0001"}).text.lower()
    assert "groundtruth" not in text and "test-fake-key" not in text


def test_fallback_turn_is_saved_with_reason_and_language(analyst: TestClient) -> None:
    from tests.conftest import ORIGIN

    r = analyst.post(
        "/api/assistant/chat", json={**BODY, "language": "id"}, headers=ORIGIN
    )
    assert r.status_code == 200 and '"fallback": true' in r.text
    bot = analyst.get(URL, params={"alertId": "alert-0001"}).json()["messages"][-1]
    assert (
        bot["fallback"] is True
        and bot["reason"] == "disabled"
        and bot["language"] == "id"
    )
