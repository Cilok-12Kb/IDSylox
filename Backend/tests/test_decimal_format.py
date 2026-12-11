"""B4.6: aturan desimal titik: find_decimal_comma, angka yang disisipkan backend, prompt chat, log tanpa isi."""

from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.i18n import integer, num
from app.llm import prompts
from app.llm.fake import FakeLLMProvider
from app.llm.fallback import _pct, explain, false_positive, free, mitigate
from app.llm.numfmt import find_decimal_comma, has_mixed_decimals
from app.main import app
from tests.test_assistant_api import events, post

DEC_COMMA = re.compile(
    r"\d,\d"
)  # contoh desimal koma yang tidak boleh ada di angka sisipan
CTX = {
    "dataSource": "replay",
    "displayFieldsSynthetic": True,
    "alert": {"id": "alert-1", "severity": "high"},
    "prediction": {
        "class": "Fuzzers",
        "confidence": 0.4321,
        "top3": [{"class": "Fuzzers", "p": 0.4321}, {"class": "DoS", "p": 0.2}],
    },
    "flow": {"srcIp": "192.168.56.110", "dstIp": "192.168.56.102", "dstPort": 80},
    "modelPerformanceForPredictedClass": {
        "class": "Fuzzers",
        "support": 3304,
        "precision": 0.6712,
        "recall": 0.9301,
        "f1": 0.7798,
        "prAuc": 0.7901,
        "mostConfusedWith": "Backdoor",
    },
    "pipelineWarnings": [],
    "knownModelLimitations": {"note": None},
    "heuristicContributions": None,
}


def test_find_decimal_comma_flags_decimals_but_not_thousands_lists_or_code() -> None:
    assert find_decimal_comma("confidence 0,93 dan 93,5%") == ["0,93", "93,5"]
    assert find_decimal_comma("0.93 dan 135,622 flow") == []  # titik + ribuan
    assert find_decimal_comma("port 22, 80, 443 dan 1, 2, 3") == []  # daftar biasa
    assert (
        find_decimal_comma("`0,93` dan ```\n0,5\n``` bukan teks") == []
    )  # kode diabaikan
    assert find_decimal_comma("nilai 1,2345") == []  # bukan desimal 1-2 digit
    assert find_decimal_comma("") == []


def test_mixed_decimals_in_one_answer_are_detected() -> None:
    assert has_mixed_decimals("precision 0.67 dan recall 0,93") is True
    assert has_mixed_decimals("precision 0.67 dan recall 0.93") is False
    assert has_mixed_decimals("hanya 0,93") is False


@pytest.mark.parametrize("lang", ["en", "id"])
def test_numbers_inserted_by_the_backend_use_a_dot_in_both_languages(lang: str) -> None:
    assert _pct(0.4321, lang) == "43.2%" and _pct(None, lang) == "n/a"
    assert num(0.6712, lang) == "0.67" and integer(135622, lang) == "135\u202f622"
    for fn in (
        explain,
        false_positive,
        free,
    ):  # intent yang memuat fakta kelas (angka disisipkan)
        text = fn(CTX, lang)
        assert (
            "43.2%" in text and "0.67" in text and "0.93" in text and "0.78" in text
        ), (fn, lang)
        assert not find_decimal_comma(text) and not DEC_COMMA.search(text), (fn, lang)
        assert not has_mixed_decimals(text)
    text = mitigate(CTX, lang)  # tanpa fakta kelas, tetap tanpa desimal-koma
    assert not find_decimal_comma(text) and not has_mixed_decimals(text)
    assert "3,304" not in explain(
        CTX, lang
    )  # jumlah sampel (3304) hanya muncul bila < 100; tak ada koma liar


def test_chat_prompt_forces_dot_decimals_for_every_intent_and_language() -> None:
    for lang in ("en", "id"):
        assert "decimals with a dot (0.93)" in prompts.ANSWER_LANGUAGES[lang]
        for intent in prompts.INTENTS:
            turns = prompts.build_turns([], "q", {"a": 1}, intent, lang)
            last = turns[-1].text
            assert (
                "<answer_language>" in last and "decimals with a dot (0.93)" in last
            ), (intent, lang)
    assert "not a comma" in prompts.ANSWER_LANGUAGES["id"]
    assert (
        "<answer_language>"
        not in prompts.build_turns([], "q", {"a": 1}, "free", None)[-1].text
    )


def test_comma_in_an_llm_answer_is_logged_by_count_without_the_answer_text(
    analyst: TestClient,
    ai_on: None,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_RATE_LIMIT_PER_MIN", "200")
    get_settings.cache_clear()
    secret = "RAHASIA-JAWABAN"
    app.state.llm_provider = FakeLLMProvider([f"{secret} confidence 0,93 dan 93,5%."])
    caplog.set_level("WARNING", logger="idsylox.llm.service")
    r = post(
        analyst,
        {
            "alertId": "alert-0001",
            "message": "q",
            "intent": "explain",
            "language": "id",
        },
    )
    answer = "".join(d["text"] for e, d in events(r.text) if e == "delta")
    assert (
        answer == f"{secret} confidence 0,93 dan 93,5%."
    )  # teks TIDAK diubah otomatis
    logs = [m for m in caplog.messages if "desimal-koma" in m]
    assert (
        logs
        and "2 desimal-koma" in logs[0]
        and "intent=explain" in logs[0]
        and "lang=id" in logs[0]
    )
    assert all(
        secret not in m and "0,93" not in m for m in caplog.messages
    )  # isi jawaban tidak dicatat


def test_a_clean_answer_logs_nothing(
    analyst: TestClient,
    ai_on: None,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_RATE_LIMIT_PER_MIN", "200")
    get_settings.cache_clear()
    app.state.llm_provider = FakeLLMProvider(["confidence 0.93 dan 135,622 flow."])
    caplog.set_level("WARNING", logger="idsylox.llm.service")
    post(analyst, {"alertId": "alert-0001", "message": "q", "intent": "explain"})
    assert not [m for m in caplog.messages if "desimal-koma" in m]
