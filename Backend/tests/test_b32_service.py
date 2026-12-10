"""B3.2: pemangkasan konteks (urutan), cache + Regenerate, pengecualian cache, konteks tanpa secret."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.llm.budget import fit_prompt
from app.llm.cache import answers
from app.llm.context import prune_context
from app.llm.fake import FakeLLMProvider
from app.llm.prompts import ChatTurn, build_turns, estimate_tokens
from app.main import app
from tests.test_assistant_api import events, post


def _ctx() -> dict[str, Any]:
    return {
        "dataSource": "replay",
        "alert": {"id": "a", "severity": "high"},
        "prediction": {
            "class": "Exploits",
            "confidence": 0.8,
            "top3": [{"class": c, "p": 0.3} for c in ("A", "B", "C")],
        },
        "flow": {"srcIp": "192.168.56.110"},
        "pipelineWarnings": [],
        "heuristicContributions": {
            "topNumeric": [
                {"feature": f"F{i}", "rawValue": i * 1000, "trainingMedian": i}
                for i in range(8)
            ],
            "activeCategorical": [],
        },
        "lab": {"hosts": []},
    }


def _build(ctx: dict[str, Any]) -> Any:
    def build(h: list[ChatTurn], level: int) -> list[ChatTurn]:
        return build_turns(
            h, "hi", prune_context(ctx, level) if level else ctx, "explain"
        )

    return build


def test_context_pruning_order_history_then_heuristic_then_top3() -> None:
    build = _build(_ctx())
    hist = [ChatTurn("user", "q" * 400), ChatTurn("model", "a" * 400)] * 3
    full = estimate_tokens("sys", build(hist, 0))
    turns, steps = fit_prompt("sys", build, hist, full + 10)
    assert steps == [] and len(turns) == 7  # muat: tidak ada pemangkasan
    no_hist = estimate_tokens("sys", build([], 0))
    turns, steps = fit_prompt("sys", build, hist, no_hist + 5)
    assert (
        steps == ["history 3->0"] and len(turns) == 1
    )  # hanya riwayat yang perlu dibuang
    _, steps = fit_prompt(
        "sys", build, hist, 1
    )  # sangat ketat: urutan sesuai spesifikasi
    assert steps == ["history 3->0", "heuristic 8->5", "top3->top2"]
    last = build([], 2)[0].text
    assert (
        last.count('"feature"') == 5 and last.count('"class"') == 1 + 2
    )  # prediksi + top-2


def test_prune_does_not_mutate_the_original_context() -> None:
    ctx = _ctx()
    prune_context(ctx, 2)
    assert (
        len(ctx["heuristicContributions"]["topNumeric"]) == 8
        and len(ctx["prediction"]["top3"]) == 3
    )


def test_tight_budget_drops_history_in_the_real_endpoint(
    analyst: TestClient, ai_on: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_RATE_LIMIT_PER_MIN", "100")
    get_settings.cache_clear()
    fake = FakeLLMProvider(["ok"], budget=900)  # sangat kecil -> memaksa pemangkasan
    app.state.llm_provider = fake
    for _ in range(3):
        post(
            analyst,
            {"alertId": "alert-0001", "message": "pertanyaan " * 30, "intent": "free"},
        )
    assert len(fake.calls[-1][1]) < 5  # riwayat lama dibuang agar muat


def test_cache_hit_regenerate_and_key_separation(
    analyst: TestClient, ai_on: None
) -> None:
    fake = FakeLLMProvider(["Jawaban ", "pertama."])
    app.state.llm_provider = fake
    body = {"alertId": "alert-0001", "message": "jelaskan", "intent": "explain"}
    first = events(post(analyst, body).text)
    assert first[-1][1]["cached"] is False and len(fake.calls) == 1
    again = events(post(analyst, body).text)
    assert (
        again[-1][1]["cached"] is True and len(fake.calls) == 1
    )  # tanpa panggilan LLM
    assert "".join(d["text"] for e, d in again if e == "delta") == "Jawaban pertama."
    regen = events(post(analyst, {**body, "regenerate": True}).text)
    assert regen[-1][1]["cached"] is False and len(fake.calls) == 2
    post(analyst, {**body, "intent": "mitigate"})
    post(analyst, {**body, "alertId": "alert-0002"})
    assert len(fake.calls) == 4  # intent/alert lain = kunci lain
    for _ in range(2):  # free tidak di-cache
        post(analyst, {**body, "intent": "free"})
    assert len(fake.calls) == 6


def test_truncated_and_fallback_are_not_cached(
    analyst: TestClient, ai_on: None
) -> None:
    body = {"alertId": "alert-0001", "message": "x", "intent": "explain"}
    app.state.llm_provider = FakeLLMProvider(["terpotong"], finish_reason="length")
    assert events(post(analyst, body).text)[-1][1]["truncated"] is True
    assert answers.count() == 0  # tidak ada yang tertulis (terpotong / fallback)
    app.state.llm_provider = FakeLLMProvider(fail_before="timeout")
    assert events(post(analyst, body).text)[-1][1]["fallback"] is True
    assert answers.count() == 0  # tidak ada yang tertulis (terpotong / fallback)


def test_context_sent_to_llm_has_no_ground_truth_or_secrets(
    analyst: TestClient, ai_on: None
) -> None:
    fake = FakeLLMProvider()
    app.state.llm_provider = fake
    post(analyst, {"alertId": "alert-0001", "message": "x", "intent": "explain"})
    system, turns = fake.calls[0]
    blob = (system + "".join(t.text for t in turns)).lower()
    assert (
        "groundtruth" not in blob
        and "test-fake-key" not in blob
        and "secret_key" not in blob
    )
    assert "knownmodellimitations" in blob
