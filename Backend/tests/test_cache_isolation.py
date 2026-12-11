"""B4.3 perbaikan: jawaban yang di-cache (dipakai bersama semua akun) dibangun tanpa teks apa pun dari thread
pengguna; riwayat hanya untuk intent free. Regenerate menandai superseded (aditif di JSON history)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.llm import prompts
from app.llm.fake import FakeLLMProvider
from app.main import app
from tests.test_assistant_api import events, post

A_SECRET = "SENTINEL-PERTANYAAN-A-9d41"
BODY = {"alertId": "alert-0001", "intent": "explain", "message": "jelaskan"}
URL = "/api/assistant/history"


@pytest.fixture(autouse=True)
def _rate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_RATE_LIMIT_PER_MIN", "200")
    get_settings.cache_clear()


def blob(call: tuple[str, list[prompts.ChatTurn]]) -> str:
    return call[0] + "\n".join(t.text for t in call[1])


def test_prompt_version_is_p4() -> None:
    assert prompts.PROMPT_VERSION == "p4"  # naik karena aturan ribuan masuk prompt


@pytest.mark.parametrize("intent", ["explain", "mitigate", "false_positive"])
def test_cached_intents_are_built_without_thread_history_or_user_text(
    analyst: TestClient, ai_on: None, intent: str
) -> None:
    fake = FakeLLMProvider(["analisis standalone"])
    app.state.llm_provider = fake
    # user A punya thread berisi teks sentinel (free = riwayat dipakai) dan menekan quick action
    for i in range(2):
        post(analyst, {**BODY, "intent": "free", "message": f"{A_SECRET}-{i}"})
    n = len(fake.calls)
    post(analyst, {**BODY, "intent": intent, "message": f"{A_SECRET}-quick"})
    cached_call = fake.calls[n]
    text = blob(cached_call)
    assert A_SECRET not in text  # tak ada teks thread / pesan bebas A
    assert len(cached_call[1]) == 1  # hanya satu turn: tanpa riwayat
    assert prompts.CANONICAL_QUESTIONS[intent] in text and "<alert_context>" in text


def test_cached_answer_for_user_a_is_served_to_b_and_carries_nothing_from_a(
    analyst: TestClient, admin: TestClient, ai_on: None
) -> None:
    fake = FakeLLMProvider(["jawaban netral"])
    app.state.llm_provider = fake
    post(analyst, {**BODY, "intent": "free", "message": A_SECRET})
    post(
        analyst, {**BODY, "message": A_SECRET}
    )  # explain oleh A: membangun entri cache
    assert all(A_SECRET not in blob(c) for c in fake.calls[1:])
    r = post(admin, {**BODY, "message": "pesan admin"})
    assert events(r.text)[-1][1]["cached"] is True
    assert A_SECRET not in r.text
    assert A_SECRET not in admin.get(URL, params={"alertId": "alert-0001"}).text


def test_free_intent_still_uses_the_thread_history(
    analyst: TestClient, ai_on: None
) -> None:
    fake = FakeLLMProvider(["ok"])
    app.state.llm_provider = fake
    post(analyst, {**BODY, "intent": "free", "message": "pertama"})
    post(analyst, {**BODY, "intent": "free", "message": "kedua"})
    turns = fake.calls[-1][1]
    assert len(turns) == 3 and "pertama" in turns[0].text and "kedua" in turns[-1].text


def test_regenerate_marks_superseded_and_json_stays_compatible(
    analyst: TestClient, ai_on: None
) -> None:
    fake = FakeLLMProvider(["lama"])
    app.state.llm_provider = fake
    post(analyst, BODY)
    fake.chunks = ["baru"]
    post(analyst, {**BODY, "regenerate": True})
    default = analyst.get(URL, params={"alertId": "alert-0001"}).json()
    assert [
        m["content"] for m in default["messages"] if m["author"] == "assistant"
    ] == ["baru"]
    assert all(m["superseded"] is False for m in default["messages"])
    assert set(default) == {"alertId", "messages", "hasMore"}  # bentuk tetap
    full = analyst.get(
        URL, params={"alertId": "alert-0001", "includeSuperseded": "true"}
    ).json()
    bots = [
        (m["content"], m["superseded"])
        for m in full["messages"]
        if m["author"] == "assistant"
    ]
    assert bots == [("lama", True), ("baru", False)]
    assert set(full["messages"][0]) >= {
        "id",
        "seq",
        "author",
        "content",
        "timestamp",
        "superseded",
    }


def test_superseded_answer_is_not_in_llm_context(
    analyst: TestClient, ai_on: None
) -> None:
    fake = FakeLLMProvider(["JAWABAN-LAMA"])
    app.state.llm_provider = fake
    post(analyst, {**BODY, "intent": "free", "message": "q"})
    fake.chunks = ["jawaban-baru"]
    post(analyst, {**BODY, "intent": "free", "message": "q", "regenerate": True})
    post(analyst, {**BODY, "intent": "free", "message": "lanjut"})
    last = blob(fake.calls[-1])
    assert "JAWABAN-LAMA" not in last and "jawaban-baru" in last
