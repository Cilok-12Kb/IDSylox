"""B4.6 lewat endpoint: lang=id memakai template id; alasan fallback ditampilkan; budget harian punya kalimat sendiri."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.llm.base import LLMError
from app.llm.fake import FakeLLMProvider
from app.main import app
from tests.conftest import ORIGIN
from tests.test_assistant_api import events, post


def text_of(r: Any) -> str:
    return "".join(d["text"] for e, d in events(r.text) if e == "delta")


@pytest.fixture(autouse=True)
def _rate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_RATE_LIMIT_PER_MIN", "200")
    get_settings.cache_clear()


def chat(c: TestClient, **extra: Any) -> Any:
    body = {"alertId": "alert-0001", "message": "x", "intent": "mitigate", **extra}
    return c.post("/api/assistant/chat", json=body, headers=ORIGIN)


def test_language_id_serves_the_indonesian_template_and_en_the_english_one(
    analyst: TestClient,
) -> None:
    r = chat(analyst, language="id")
    done = events(r.text)[-1][1]
    assert done["fallback"] is True and done["reason"] == "disabled"
    text = text_of(r)
    assert "AI dimatikan" in text and "## Tindakan yang disarankan" in text
    assert "## Recommended actions" not in text
    en = text_of(chat(analyst))
    assert "AI is turned off" in en and "## Recommended actions" in en
    assert "## Tindakan yang disarankan" not in en


@pytest.mark.parametrize(
    ("fail", "phrase"),
    [
        ("busy", "AI lokal sedang sibuk"),
        ("timeout", "AI kehabisan waktu"),
        ("quota", "kuota AI habis"),
        ("upstream_error", "layanan AI bermasalah"),
        ("auth_error", "kredensial AI ditolak"),
        ("blocked", "respons AI diblokir atau kosong"),
        ("local_unavailable", "AI lokal tidak berjalan"),
        ("model_missing", "model lokal belum terpasang"),
    ],
)
def test_llm_failures_show_the_matching_reason_in_indonesian(
    analyst: TestClient, ai_on: None, fail: str, phrase: str
) -> None:
    app.state.llm_provider = FakeLLMProvider(fail_before=fail)
    r = post(
        analyst,
        {
            "alertId": "alert-0001",
            "message": "x",
            "intent": "explain",
            "language": "id",
        },
    )
    assert phrase in text_of(r) and events(r.text)[-1][1]["reason"] == fail


def test_daily_budget_exhaustion_gets_its_own_sentence_but_same_reason_code(
    analyst: TestClient, ai_on: None
) -> None:
    class Budget(FakeLLMProvider):
        async def stream_chat(self, system: Any, turns: Any, info: Any = None) -> Any:  # type: ignore[override]
            raise LLMError("quota", retry_after=3600.0, detail="daily_budget")
            yield ""  # pragma: no cover

    app.state.llm_provider = Budget()
    r = post(
        analyst,
        {
            "alertId": "alert-0001",
            "message": "x",
            "intent": "explain",
            "language": "id",
        },
    )
    assert "anggaran permintaan AI harian sudah habis" in text_of(r)
    done = events(r.text)[-1][1]
    assert (
        done["reason"] == "quota" and done["fallback"] is True
    )  # bentuk JSON tidak berubah
    app.state.llm_provider = FakeLLMProvider(fail_before="quota")
    plain = text_of(
        post(analyst, {"alertId": "alert-0001", "message": "y", "intent": "explain"})
    )
    assert "AI quota reached" in plain and "daily AI request budget" not in plain


def test_fallback_turn_is_stored_in_history_in_the_chosen_language(
    analyst: TestClient,
) -> None:
    chat(analyst, language="id")
    h = analyst.get("/api/assistant/history", params={"alertId": "alert-0001"}).json()
    bot = h["messages"][-1]
    assert (
        bot["language"] == "id"
        and "AI dimatikan" in bot["content"]
        and bot["fallback"] is True
    )
